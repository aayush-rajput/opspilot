"""The only tools the agent may call. All are read-only and work on seeded demo data.

Inputs are validated and bounded. None of these tools changes any real system:
`escalate` and `request_diagnostic_details` only produce a record for the engineer.
"""
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from app.retrieval.corpus import KNOWLEDGE_DIR
from app.routing import FALLBACK_TEAM, TEAMS

OPS_DIR = KNOWLEDGE_DIR / "ops"
CATEGORIES = Literal["network", "access", "hardware", "software", "database"]
DIAGNOSTIC_FIELDS = {"error_message", "affected_users", "start_time", "site", "device", "steps_tried"}
RETRIEVAL_MODE = os.getenv("OPSPILOT_RETRIEVAL_MODE", "hybrid_rerank")


class ToolError(Exception):
    """The call is invalid or cannot work. Do not retry."""


class TransientToolError(Exception):
    """A temporary failure. One bounded retry is allowed."""


class SearchArgs(BaseModel):
    query: str = Field(min_length=3, max_length=600)
    category: CATEGORIES | None = None


class IncidentFilters(BaseModel):
    category: CATEGORIES | None = None
    site: str | None = Field(default=None, max_length=40)


class IncidentArgs(BaseModel):
    query: str = Field(min_length=3, max_length=600)
    filters: IncidentFilters = IncidentFilters()


class StatusArgs(BaseModel):
    service: str = Field(max_length=60)
    location: str = Field(default="all", max_length=40)


class SignalArgs(BaseModel):
    system: str = Field(max_length=60)
    location: str = Field(default="all", max_length=40)
    time_window_hours: int = Field(default=24, ge=1, le=72)


class DiagnosticArgs(BaseModel):
    fields: list[str] = Field(min_length=1, max_length=5)


class EscalateArgs(BaseModel):
    reason: str = Field(min_length=3, max_length=300)
    team: str = Field(max_length=60)


def hit_to_dict(hit) -> dict:
    c = hit.chunk
    return {
        "chunk_id": c.chunk_id, "source_id": c.source_id, "source_type": c.source_type,
        "title": c.title, "section": c.section, "category": c.category, "version": c.version,
        "status": c.status, "site": c.site, "text": c.text, "scores": hit.scores,
        "coverage": hit.coverage, "matched_terms": hit.matched_terms, "strong": hit.strong,
    }


class Tools:
    def __init__(self, retriever, ops_dir: Path = OPS_DIR, fail_plan: dict | None = None):
        self.retriever = retriever
        status = json.loads((ops_dir / "service_status.json").read_text(encoding="utf-8"))
        signals = json.loads((ops_dir / "failure_signals.json").read_text(encoding="utf-8"))
        self.services = status["services"]
        self.events = signals["events"]
        self.known_services = {s["service"] for s in self.services}
        self.known_systems = {e["system"] for e in self.events} | self.known_services
        self.known_locations = {s["location"] for s in self.services} | {e["location"] for e in self.events}
        # Test hook: {"tool_name": number_of_transient_failures}
        self.fail_plan = dict(fail_plan or {})
        self.registry = {
            "search_runbooks": self.search_runbooks,
            "search_historical_tickets": self.search_historical_tickets,
            "get_service_status": self.get_service_status,
            "get_recent_failure_signals": self.get_recent_failure_signals,
            "request_diagnostic_details": self.request_diagnostic_details,
            "escalate": self.escalate,
        }

    def call(self, name: str, args: dict) -> dict:
        if name not in self.registry:
            raise ToolError(f"Tool not allowed: {name}")
        if self.fail_plan.get(name, 0) > 0:
            self.fail_plan[name] -= 1
            raise TransientToolError(f"{name} temporarily unavailable")
        try:
            return self.registry[name](args)
        except ValidationError as error:
            raise ToolError(f"Invalid arguments for {name}: {error.errors()[0]['msg']}") from error

    def search_runbooks(self, args: dict) -> dict:
        a = SearchArgs(**args)
        hits = self.retriever.search(a.query, k=4, mode=RETRIEVAL_MODE, category=a.category,
                                     source_types={"runbook"})
        return {"hits": [hit_to_dict(h) for h in hits]}

    def search_historical_tickets(self, args: dict) -> dict:
        a = IncidentArgs(**args)
        hits = self.retriever.search(a.query, k=6, mode=RETRIEVAL_MODE, category=a.filters.category,
                                     source_types={"incident"})
        rows = [hit_to_dict(h) for h in hits]
        if a.filters.site:  # prefer incidents from the same site, keep order otherwise
            rows.sort(key=lambda r: r["site"].lower() != a.filters.site.lower())
        return {"hits": rows[:3]}

    def get_service_status(self, args: dict) -> dict:
        a = StatusArgs(**args)
        if a.service not in self.known_services:
            raise ToolError(f"Unknown service: {a.service}")
        rows = [s for s in self.services if s["service"] == a.service
                and s["location"] in (a.location, "all")]
        return {"service": a.service, "location": a.location,
                "results": rows or [{"status": "unknown", "detail": "No record for this location"}],
                "simulated": True}

    def get_recent_failure_signals(self, args: dict) -> dict:
        a = SignalArgs(**args)
        if a.system not in self.known_systems:
            raise ToolError(f"Unknown system: {a.system}")
        now = max(datetime.fromisoformat(e["time"]) for e in self.events)  # simulated clock
        start = now - timedelta(hours=a.time_window_hours)
        rows = [e for e in self.events if e["system"] == a.system
                and e["location"] in (a.location, "all") and datetime.fromisoformat(e["time"]) >= start]
        return {"system": a.system, "location": a.location, "window_hours": a.time_window_hours,
                "events": rows, "total_count": sum(e["count"] for e in rows), "simulated": True}

    def request_diagnostic_details(self, args: dict) -> dict:
        a = DiagnosticArgs(**args)
        bad = [f for f in a.fields if f not in DIAGNOSTIC_FIELDS]
        if bad:
            raise ToolError(f"Unsupported fields: {bad}")
        return {"requested": a.fields}

    def escalate(self, args: dict) -> dict:
        a = EscalateArgs(**args)
        team = a.team if a.team in set(TEAMS.values()) | {FALLBACK_TEAM} else FALLBACK_TEAM
        return {"escalate_to": team, "reason": a.reason, "action_taken": "none (record only)"}


def timed(fn, *args):
    started = time.perf_counter()
    result = fn(*args)
    return result, round((time.perf_counter() - started) * 1000, 1)
