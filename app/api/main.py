"""OpsPilot API v1. Every ticket is masked before any model, log or database sees it."""
import hmac
import json
import os
import threading
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import APIRouter, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import classifier, llm, masking, monitoring
from app import triage as triage_module
from app.agent import generate
from app.agent.graph import Deps, Investigator
from app.agent.tools import Tools
from app.api.schemas import FeedbackIn, IngestIn, SearchIn, TicketIn
from app.db import Store
from app.retrieval.corpus import KNOWLEDGE_DIR, load_corpus
from app.retrieval.embedders import get_embedder
from app.retrieval.hybrid import HybridRetriever

RATE_LIMIT = int(os.getenv("OPSPILOT_RATE_LIMIT", "60"))  # requests per minute per client


class RateLimiter:
    def __init__(self, limit: int, window: float = 60.0):
        self.limit, self.window = limit, window
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True


def error_body(code: str, message: str, request_id: str, details=None) -> dict:
    body = {"error": {"code": code, "message": message, "request_id": request_id}}
    if details:
        body["error"]["details"] = details
    return body


def build_retriever(root: Path):
    chunks, report = load_corpus(root)
    return HybridRetriever(chunks, get_embedder(), report, qdrant_url=os.getenv("QDRANT_URL"))


def create_app(db_url: str | None = None, model_path: Path = classifier.MODEL_PATH,
               knowledge_dir: Path = KNOWLEDGE_DIR, language_model=None,
               rate_limit: int = RATE_LIMIT) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        state = app.state
        state.store = Store(db_url)
        state.model = classifier.load(model_path)
        state.store.register_model(state.model.get("version", "unknown"),
                                   {"selected": state.model["selected"],
                                    "threshold": state.model["threshold"]})
        masking.mask("warm up the name model")
        state.knowledge_dir = knowledge_dir
        state.retriever = build_retriever(knowledge_dir)
        state.llm = language_model or llm.get_llm()
        state.health = monitoring.HealthRecorder()
        state.limiter = RateLimiter(rate_limit)
        state.ingest_lock = threading.Lock()
        make_investigator(state)
        yield

    def make_investigator(state):
        generator = generate.make_llm_generator(state.llm) if state.llm else None
        model = state.model
        state.investigator = Investigator(Deps(
            triage_fn=lambda text, overrides=None: triage_module.triage(model, text, overrides),
            tools=Tools(state.retriever), generator=generator))

    app = FastAPI(title="OpsPilot", version="1.0.0", lifespan=lifespan)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        request.state.request_id = request_id
        client = request.client.host if request.client else "unknown"
        started = time.perf_counter()
        limiter = getattr(request.app.state, "limiter", None)
        if limiter and request.url.path.startswith("/api/") and not limiter.allow(client):
            response = JSONResponse(error_body("rate_limited", "Too many requests", request_id),
                                    status_code=429, headers={"Retry-After": "60"})
        else:
            try:
                response = await call_next(request)
            except Exception:  # never leak internals; the request id links to the server log
                response = JSONResponse(error_body("internal_error", "Unexpected server error",
                                                   request_id), status_code=500)
        ms = (time.perf_counter() - started) * 1000
        health = getattr(request.app.state, "health", None)
        if health and request.url.path.startswith("/api/"):
            health.record(ms, response.status_code >= 500)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return JSONResponse(error_body(f"http_{exc.status_code}", str(exc.detail),
                                       request.state.request_id), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        details = [{"field": ".".join(str(p) for p in e["loc"][1:]), "problem": e["msg"]}
                   for e in exc.errors()]
        return JSONResponse(error_body("invalid_request", "Request validation failed",
                                       request.state.request_id, details), status_code=422)

    v1 = APIRouter(prefix="/api/v1")

    def analyze(request: Request, ticket: TicketIn):
        state = request.app.state
        text, entities = masking.mask_with_report(ticket.text)  # before anything else
        overrides = {"affected_users": ticket.affected_users, "site": ticket.site}
        started = time.perf_counter()
        result = state.investigator.run(text, overrides)
        ms = round((time.perf_counter() - started) * 1000, 1)
        ticket_id = state.store.save_analysis(
            masked_text=text, entities=entities, request_id=request.state.request_id,
            triage=result["triage"], result=result,
            model_version=state.model.get("version", "unknown"), duration_ms=ms)
        state.store.audit(request.state.request_id, "analyze", f"ticket {ticket_id}")
        return {"ticket_id": ticket_id, "masked_text": text, "masked_entities": entities,
                "status": result["status"], "triage": result["triage"],
                "recommendation": result["recommendation"], "trace": result["trace"],
                "notes": result["notes"], "duration_ms": ms, "needs_human_approval": True}

    @v1.post("/tickets/analyze")
    def analyze_ticket(ticket: TicketIn, request: Request):
        return analyze(request, ticket)

    @v1.post("/tickets/classify")
    def classify_ticket(ticket: TicketIn, request: Request):
        text, entities = masking.mask_with_report(ticket.text)
        found = triage_module.triage(request.app.state.model, text,
                                     {"affected_users": ticket.affected_users, "site": ticket.site})
        return {"masked_text": text, "masked_entities": entities, **found}

    @v1.get("/tickets/{ticket_id}")
    def get_ticket(ticket_id: int, request: Request):
        found = request.app.state.store.get_ticket(ticket_id)
        if not found:
            raise HTTPException(404, "Ticket not found")
        return found

    @v1.post("/tickets/{ticket_id}/feedback")
    def add_feedback(ticket_id: int, item: FeedbackIn, request: Request):
        fields = item.model_dump()
        for key in ("comment", "edited_recommendation"):  # free text is masked too
            if fields[key]:
                fields[key] = masking.mask(fields[key])
        if not request.app.state.store.add_feedback(ticket_id, **fields):
            raise HTTPException(404, "Ticket not found")
        request.app.state.store.audit(request.state.request_id, "feedback", f"ticket {ticket_id}")
        return {"saved": True}

    @v1.post("/knowledge/search")
    def search_knowledge(query: SearchIn, request: Request):
        text = masking.mask(query.query)
        hits = request.app.state.retriever.search(text, k=query.k, category=query.category)
        return {"query": text, "hits": [{"source_id": h.chunk.source_id, "type": h.chunk.source_type,
                                         "section": h.chunk.section, "version": h.chunk.version,
                                         "coverage": round(h.coverage, 2), "strong": h.strong,
                                         "text": h.chunk.text[:400]} for h in hits]}

    @v1.post("/knowledge/ingest")
    def ingest(item: IngestIn, request: Request, x_admin_key: str | None = Header(default=None)):
        state = request.app.state
        configured = os.getenv("OPSPILOT_ADMIN_KEY")
        if not configured:
            raise HTTPException(403, "Ingestion is disabled: OPSPILOT_ADMIN_KEY is not set")
        if not x_admin_key or not hmac.compare_digest(x_admin_key, configured):
            raise HTTPException(401, "Invalid admin key")
        _, found = masking.mask_with_report(item.content)
        if found:
            raise HTTPException(422, f"Document contains personal data ({found}); remove it first")
        if "\n## " not in "\n" + item.content:
            raise HTTPException(422, "Document needs at least one '## Section' heading")
        folder = state.knowledge_dir / "runbooks"
        path = folder / item.file_name
        with state.ingest_lock:
            if path.exists():
                raise HTTPException(409, "A document with this name already exists")
            folder.mkdir(parents=True, exist_ok=True)
            manifest_path = state.knowledge_dir / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
            path.write_text(item.content, encoding="utf-8")
            manifest[item.file_name] = {"version": item.version, "status": "active",
                                        "updated": date.today().isoformat(), "access": "internal"}
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            state.retriever = build_retriever(state.knowledge_dir)
            make_investigator(state)
        state.store.audit(request.state.request_id, "ingest", item.file_name)
        return {"ingested": item.file_name, "chunks_total": len(state.retriever.chunks)}

    @v1.get("/metrics/summary")
    def metrics(request: Request):
        state = request.app.state
        reference = state.model.get("reference", {})
        recent = state.store.recent_predictions()
        return {
            "usage": state.store.summary(),
            "service": state.health.snapshot(),
            "drift": {
                "category": monitoring.category_drift(reference.get("category_share", {}), recent),
                "confidence": monitoring.confidence_drift(reference.get("confidence", []), recent),
            },
            "delayed_performance": monitoring.delayed_performance(state.store.labelled_feedback()),
            "model_version": state.model.get("version", "unknown"),
            "knowledge_base": {k: state.retriever.report.get(k)
                               for k in ("corpus_version", "chunks", "by_type", "by_status")},
        }

    @app.get("/api/v1/health")
    def health(request: Request):
        state = request.app.state
        try:
            state.store.ping()
            database = "ok"
        except Exception:
            database = "down"
        return {"status": "ok" if database == "ok" else "degraded", "database": database,
                "db_backend": state.store.backend, "llm_configured": state.llm is not None,
                "model_version": state.model.get("version", "unknown"),
                "chunks": len(state.retriever.chunks)}

    app.include_router(v1)
    return app
