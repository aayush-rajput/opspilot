"""LangGraph investigation workflow.

triage -> plan -> gather -> validate -+-> recommend -> safety -> finalize
                    ^                 +-> broaden (once) -> gather
                    |                 +-> ask for details -> finalize
                    +-----------------+-> escalate -> finalize

Tools are read-only, calls are budgeted, retries are bounded and the graph has
one bounded loop (broaden), so it always ends.
"""
import time
from dataclasses import dataclass
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agent import generate
from app.agent.schema import Escalation, Recommendation, Risk
from app.agent.tools import ToolError, Tools, TransientToolError

MAX_ATTEMPTS = 2
FIELD_PROMPTS = {
    "affected_users": "How many people are affected?",
    "site": "Which office or site is this?",
    "error_message": "What is the exact error message (or a screenshot)?",
    "start_time": "When did it start?",
    "device": "Which device or system is involved?",
    "steps_tried": "What has already been tried?",
}
HIGH_RISK = ("renew", "certificate", "firewall", "delete", "revoke", "rotate", "restore", "grant",
             "admin rights", "disable the account", "remove the user", "end any session",
             "install it on the gateway")
MEDIUM_RISK = ("restart", "reinstall", "reset", "flush", "clear", "reboot", "re-register", "update",
               "unlock the account")
WIDESPREAD_USERS = 50


class State(TypedDict, total=False):
    text: str
    overrides: dict
    deadline: float
    triage: dict
    plan: list
    tool_log: list
    runbook_hits: list
    incident_hits: list
    ops: list
    evidence: list
    evidence_status: str
    conflicts: list
    missing: list
    attempts: int
    widespread: bool
    draft: dict
    generator: str
    recommendation: dict
    status: str
    notes: list
    trace: list
    result: dict


@dataclass
class Deps:
    triage_fn: Callable
    tools: Tools
    generator: Callable | None = None
    max_tool_calls: int = 8
    time_budget_s: float = 30.0


# ---- pure helpers (unit-tested on their own) ----

def pick_service(text: str, category: str) -> str | None:
    t = text.lower()
    if "vpn" in t:
        return "vpn_gateway"
    if "wifi" in t or "wireless" in t:
        return "wifi_controller"
    if "billing" in t:
        return "billing_app"
    if category == "database":
        return "backup_service" if "backup" in t else "order_database"
    if category == "network":
        return "branch_router"
    return {"access": "identity_provider", "hardware": "device_management"}.get(category)


def assess_evidence(runbook_hits: list[dict], incident_hits: list[dict],
                    limit: int = 6) -> tuple[list[dict], str, list[str]]:
    """Number the evidence, decide if it is strong enough, and look for conflicting versions."""
    evidence, seen = [], set()
    for hit in runbook_hits + incident_hits:
        if hit["chunk_id"] in seen or len(evidence) >= limit:
            continue
        seen.add(hit["chunk_id"])
        evidence.append({**hit, "id": f"E{len(evidence) + 1}", "snippet": hit["text"][:300]})
    versions: dict[tuple, set] = {}
    for e in evidence:
        if e["source_type"] == "runbook":
            versions.setdefault((e["section"].lower(), e["category"]), set()).add(e["version"])
    conflicts = [f"'{s}' appears in versions {sorted(v)}" for (s, _), v in versions.items() if len(v) > 1]
    status = "sufficient" if any(e["strong"] for e in evidence) else "insufficient"
    return evidence, status, conflicts


def assess_risk(step_texts: list[str], triage: dict, widespread: bool, ops: list[dict]) -> tuple[Risk, bool]:
    text = " ".join(step_texts).lower()
    reasons, level = [], "low"
    if any(w in text for w in MEDIUM_RISK):
        level = "medium"
        reasons.append("steps include restarts, resets or updates")
    if any(w in text for w in HIGH_RISK):
        level = "high"
        reasons.append("steps may change certificates, accounts, access or data")
    if triage["priority"]["level"] == "critical":
        level = "high"
        reasons.append("priority is critical")
    if widespread:
        reasons.append("many users are affected")
    bad = [o for o in ops if o.get("status") in ("outage", "degraded")]
    if bad:
        reasons.append(f"{bad[0]['service']} is {bad[0]['status']} in the simulated status data")
    escalate = level == "high" or widespread
    return Risk(level=level, reasons=reasons), escalate


def missing_fields(triage: dict) -> list[str]:
    missing = []
    if not triage["priority"]["impact_known"]:
        missing.append("affected_users")
    if not triage["features"].get("site") and triage["category"]["label"] in ("network", "hardware", "database"):
        missing.append("site")
    if not triage["category"]["confident"]:
        missing.append("error_message")
    return missing


def _ops_notes(ops: list[dict]) -> list[str]:
    return [f"{o['service']}: {o['status']} - {o['detail']}" for o in ops]


def _evidence_items(evidence: list[dict]) -> list[dict]:
    keys = ("id", "source_id", "source_type", "title", "section", "version", "snippet", "coverage")
    return [{**{k: e[k] for k in keys}, "scores": {k: v for k, v in e["scores"].items() if v is not None}}
            for e in evidence]


def build_graph(deps: Deps):
    tools = deps.tools

    def over_budget(state: State) -> bool:
        return time.monotonic() > state["deadline"]

    def trace(state: State, name: str) -> list:
        return state.get("trace", []) + [name]

    def run_tool(state: State, name: str, args: dict, log: list) -> dict | None:
        for attempt in (1, 2):  # one bounded retry for temporary failures only
            started = time.perf_counter()
            record = {"tool": name, "args": args, "attempt": attempt, "ok": False, "error": None}
            try:
                output = tools.call(name, args)
                record.update(ok=True)
                return output
            except TransientToolError as error:
                record["error"] = str(error)
                if attempt == 2:
                    return None
            except ToolError as error:
                record["error"] = str(error)
                return None
            finally:
                record["ms"] = round((time.perf_counter() - started) * 1000, 1)
                log.append(record)
        return None

    def triage_node(state: State) -> dict:
        found = deps.triage_fn(state["text"], state.get("overrides"))
        affected = found["features"].get("affected_users") or 0
        widespread = affected >= WIDESPREAD_USERS or found["priority"]["level"] == "critical"
        return {"triage": found, "widespread": widespread, "attempts": 0, "tool_log": [],
                "runbook_hits": [], "incident_hits": [], "ops": [], "notes": [],
                "trace": trace(state, "triage")}

    def plan_node(state: State) -> dict:
        found = state["triage"]
        label, confident = found["category"]["label"], found["category"]["confident"]
        site = found["features"].get("site")
        category = label if confident else None
        plan = [
            {"tool": "search_runbooks", "args": {"query": state["text"], "category": category}},
            {"tool": "search_historical_tickets",
             "args": {"query": state["text"], "filters": {"category": category, "site": site}}},
        ]
        service = pick_service(state["text"], label)
        if service:
            location = site or "all"
            plan.append({"tool": "get_service_status", "args": {"service": service, "location": location}})
            window = 72 if state["widespread"] else 24
            plan.append({"tool": "get_recent_failure_signals",
                         "args": {"system": service, "location": location, "time_window_hours": window}})
        return {"plan": plan, "trace": trace(state, "plan")}

    def gather_node(state: State) -> dict:
        log, notes = list(state["tool_log"]), list(state["notes"])
        runbooks, incidents = list(state["runbook_hits"]), list(state["incident_hits"])
        ops = list(state["ops"])
        for step in state["plan"]:
            if len(log) >= deps.max_tool_calls:
                notes.append("tool budget reached")
                break
            if over_budget(state):
                notes.append("time budget reached")
                break
            output = run_tool(state, step["tool"], step["args"], log)
            if output is None:
                continue
            if step["tool"] == "search_runbooks":
                runbooks += output["hits"]
            elif step["tool"] == "search_historical_tickets":
                incidents += output["hits"]
            elif step["tool"] == "get_service_status":
                ops += [{"service": output["service"], **row} for row in output["results"]]
            elif step["tool"] == "get_recent_failure_signals" and output["events"]:
                ops.append({"service": output["system"], "status": "signals",
                            "detail": f"{output['total_count']} events in the last "
                                      f"{output['window_hours']} hours: {output['events'][-1]['signal']}"})
        return {"tool_log": log, "notes": notes, "runbook_hits": runbooks, "incident_hits": incidents,
                "ops": ops, "plan": [], "attempts": state["attempts"] + 1, "trace": trace(state, "gather")}

    def validate_node(state: State) -> dict:
        evidence, status, conflicts = assess_evidence(state["runbook_hits"], state["incident_hits"])
        missing = missing_fields(state["triage"])
        if status == "insufficient":
            missing = missing or ["error_message", "steps_tried"]
        return {"evidence": evidence, "evidence_status": status, "conflicts": conflicts,
                "missing": missing, "trace": trace(state, "validate")}

    def route_after_validate(state: State) -> str:
        if over_budget(state) or state["conflicts"]:
            return "escalate"
        if state["evidence_status"] == "sufficient":
            return "recommend"
        if state["attempts"] < MAX_ATTEMPTS:
            return "broaden"
        if state["triage"]["priority"]["level"] != "critical" and state["missing"]:
            return "ask"
        return "escalate"

    def broaden_node(state: State) -> dict:
        plan = [{"tool": "search_runbooks", "args": {"query": state["text"], "category": None}},
                {"tool": "search_historical_tickets",
                 "args": {"query": state["text"], "filters": {"category": None, "site": None}}}]
        notes = state["notes"] + ["first search was weak, searched all categories"]
        return {"plan": plan, "notes": notes, "trace": trace(state, "broaden")}

    def recommend_node(state: State) -> dict:
        draft, source, notes = None, "extractive", list(state["notes"])
        if deps.generator is not None:
            try:
                candidate = deps.generator(state)
                draft, problems = generate.check_llm_draft(candidate, state["evidence"])
                if draft:
                    source = "llm"
                else:
                    notes.append("LLM answer rejected: " + "; ".join(problems[:3]))
            except Exception as error:  # a broken model must never break triage
                notes.append(f"LLM unavailable: {type(error).__name__}")
        if draft is None:
            draft = generate.extractive_draft(state)
            source = "extractive"
        return {"draft": draft, "generator": source, "notes": notes, "trace": trace(state, "recommend")}

    def after_recommend(state: State) -> str:
        return "safety" if state.get("draft") else "escalate"

    def safety_node(state: State) -> dict:
        draft = state["draft"]
        risk, escalate = assess_risk([s["text"] for s in draft["next_steps"]], state["triage"],
                                     state["widespread"], state["ops"])
        why = "; ".join(risk.reasons) if escalate else ""
        recommendation = Recommendation(
            summary=draft["summary"], likely_causes=draft["likely_causes"],
            next_steps=draft["next_steps"], evidence=_evidence_items(state["evidence"]),
            operational_notes=_ops_notes(state["ops"]),
            uncertainty=draft.get("uncertainty", []), missing_information=state["missing"],
            risk=risk, escalation=Escalation(recommended=escalate, team=state["triage"]["routing"],
                                             reason=why),
            generator=state["generator"],
        )
        return {"recommendation": recommendation.model_dump(), "status": "recommended",
                "trace": trace(state, "safety")}

    def ask_node(state: State) -> dict:
        fields = state["missing"][:5]
        run_tool(state, "request_diagnostic_details", {"fields": fields}, state["tool_log"])
        recommendation = Recommendation(
            summary="Not enough evidence yet. More details are needed.",
            evidence=_evidence_items(state["evidence"]), operational_notes=_ops_notes(state["ops"]),
            uncertainty=["No retrieved source covers this ticket well enough to suggest a fix."],
            missing_information=[FIELD_PROMPTS[f] for f in fields],
            risk=Risk(level="low", reasons=["no fix proposed"]),
            escalation=Escalation(recommended=False, team=state["triage"]["routing"]),
        )
        return {"recommendation": recommendation.model_dump(), "status": "needs_information",
                "trace": trace(state, "ask")}

    def escalate_node(state: State) -> dict:
        if state["conflicts"]:
            reason = "conflicting documents: " + "; ".join(state["conflicts"])
        elif over_budget(state):
            reason = "time budget exceeded"
        elif state["triage"]["priority"]["level"] == "critical":
            reason = "critical priority and no strong evidence"
        else:
            reason = "no strong evidence found"
        team = state["triage"]["routing"]
        run_tool(state, "escalate", {"reason": reason, "team": team}, state["tool_log"])
        recommendation = Recommendation(
            summary=f"Escalated to {team}: {reason}.", evidence=_evidence_items(state["evidence"]),
            operational_notes=_ops_notes(state["ops"]),
            uncertainty=["No safe recommendation could be produced."],
            conflicting_evidence=state["conflicts"], missing_information=state["missing"],
            risk=Risk(level="high" if state["widespread"] else "medium", reasons=[reason]),
            escalation=Escalation(recommended=True, team=team, reason=reason),
        )
        return {"recommendation": recommendation.model_dump(), "status": "escalated",
                "trace": trace(state, "escalate")}

    def finalize_node(state: State) -> dict:
        result = {"status": state["status"], "recommendation": state["recommendation"],
                  "tool_log": state["tool_log"], "trace": state["trace"] + ["finalize"],
                  "notes": state["notes"], "attempts": state["attempts"],
                  "evidence_status": state["evidence_status"], "triage": state["triage"]}
        return {"result": result}

    graph = StateGraph(State)
    for name, node in [("triage", triage_node), ("plan", plan_node), ("gather", gather_node),
                       ("validate", validate_node), ("broaden", broaden_node),
                       ("recommend", recommend_node), ("safety", safety_node), ("ask", ask_node),
                       ("escalate", escalate_node), ("finalize", finalize_node)]:
        graph.add_node(name, node)
    graph.add_edge(START, "triage")
    graph.add_edge("triage", "plan")
    graph.add_edge("plan", "gather")
    graph.add_edge("gather", "validate")
    graph.add_conditional_edges("validate", route_after_validate,
                                {"recommend": "recommend", "broaden": "broaden", "ask": "ask",
                                 "escalate": "escalate"})
    graph.add_edge("broaden", "gather")
    graph.add_conditional_edges("recommend", after_recommend, {"safety": "safety", "escalate": "escalate"})
    for name in ("safety", "ask", "escalate"):
        graph.add_edge(name, "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()


class Investigator:
    def __init__(self, deps: Deps):
        self.deps = deps
        self.graph = build_graph(deps)

    def run(self, text: str, overrides: dict | None = None) -> dict:
        state = {"text": text, "overrides": overrides or {},
                 "deadline": time.monotonic() + self.deps.time_budget_s}
        config = {"recursion_limit": 25}
        return self.graph.invoke(state, config=config)["result"]
