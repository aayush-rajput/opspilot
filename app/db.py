"""Storage with SQLAlchemy. SQLite by default; PostgreSQL when DATABASE_URL is set.

Only masked text is ever stored. Tables: tickets, predictions, investigations, evidence,
recommendations, feedback, model_registry, audit_log.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    func,
    select,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_URL = f"sqlite:///{ROOT / 'data' / 'opspilot.db'}"


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Ticket(Base):
    __tablename__ = "tickets"
    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime(timezone=True), default=now)
    masked_text = Column(Text, nullable=False)
    masked_entities = Column(JSON, default=dict)
    affected_users = Column(Integer)
    site = Column(String(80))
    request_id = Column(String(64))


class Prediction(Base):
    __tablename__ = "predictions"
    id = Column(Integer, primary_key=True)
    ticket_id = Column(ForeignKey("tickets.id"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=now)
    category = Column(String(40), nullable=False)
    confidence = Column(Float, nullable=False)
    confident = Column(Boolean, nullable=False)
    priority = Column(String(20), nullable=False)
    routing = Column(String(80), nullable=False)
    model_version = Column(String(40))


class Investigation(Base):
    __tablename__ = "investigations"
    id = Column(Integer, primary_key=True)
    ticket_id = Column(ForeignKey("tickets.id"), nullable=False, index=True)
    status = Column(String(30), nullable=False)
    trace = Column(JSON)
    tool_log = Column(JSON)
    notes = Column(JSON)
    duration_ms = Column(Float)


class Evidence(Base):
    __tablename__ = "evidence"
    id = Column(Integer, primary_key=True)
    investigation_id = Column(ForeignKey("investigations.id"), nullable=False, index=True)
    label = Column(String(8))
    source_id = Column(String(120))
    source_type = Column(String(20))
    version = Column(String(20))
    snippet = Column(Text)
    coverage = Column(Float)


class RecommendationRow(Base):
    __tablename__ = "recommendations"
    id = Column(Integer, primary_key=True)
    ticket_id = Column(ForeignKey("tickets.id"), nullable=False, index=True)
    payload = Column(JSON, nullable=False)
    generator = Column(String(20))
    risk = Column(String(10))
    escalation_recommended = Column(Boolean)


class Feedback(Base):
    __tablename__ = "feedback"
    id = Column(Integer, primary_key=True)
    ticket_id = Column(ForeignKey("tickets.id"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=now)
    decision = Column(String(10), nullable=False)
    corrected_category = Column(String(40))
    corrected_priority = Column(String(20))
    edited_recommendation = Column(Text)
    comment = Column(Text, default="")


class ModelRegistry(Base):
    __tablename__ = "model_registry"
    id = Column(Integer, primary_key=True)
    version = Column(String(40), unique=True)
    registered_at = Column(DateTime(timezone=True), default=now)
    details = Column(JSON)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id = Column(Integer, primary_key=True)
    at = Column(DateTime(timezone=True), default=now)
    request_id = Column(String(64))
    action = Column(String(60))
    detail = Column(Text)


class Store:
    def __init__(self, url: str | None = None):
        url = url or os.getenv("DATABASE_URL") or DEFAULT_URL
        if url.startswith("sqlite:///") and ":memory:" not in url:
            Path(url.replace("sqlite:///", "", 1)).parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(url, pool_pre_ping=True)
        Base.metadata.create_all(self.engine)
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)
        self.backend = self.engine.dialect.name

    def session(self) -> Session:
        return self.sessions()

    def ping(self) -> bool:
        with self.session() as s:
            s.execute(select(1))
        return True

    def register_model(self, version: str, details: dict) -> None:
        with self.session() as s, s.begin():
            if not s.scalar(select(ModelRegistry).where(ModelRegistry.version == version)):
                s.add(ModelRegistry(version=version, details=details))

    def audit(self, request_id: str, action: str, detail: str = "") -> None:
        with self.session() as s, s.begin():
            s.add(AuditLog(request_id=request_id, action=action, detail=detail[:500]))

    def save_analysis(self, *, masked_text: str, entities: dict, request_id: str, triage: dict,
                      result: dict, model_version: str, duration_ms: float) -> int:
        features = triage["features"]
        rec = result["recommendation"]
        with self.session() as s, s.begin():
            ticket = Ticket(masked_text=masked_text, masked_entities=entities,
                            affected_users=features.get("affected_users"), site=features.get("site"),
                            request_id=request_id)
            s.add(ticket)
            s.flush()
            cat, pri = triage["category"], triage["priority"]
            s.add(Prediction(ticket_id=ticket.id, category=cat["label"], confidence=cat["confidence"],
                             confident=cat["confident"], priority=pri["level"],
                             routing=triage["routing"], model_version=model_version))
            inv = Investigation(ticket_id=ticket.id, status=result["status"], trace=result["trace"],
                                tool_log=result["tool_log"], notes=result["notes"],
                                duration_ms=duration_ms)
            s.add(inv)
            s.flush()
            for e in rec["evidence"]:
                s.add(Evidence(investigation_id=inv.id, label=e["id"], source_id=e["source_id"],
                               source_type=e["source_type"], version=e["version"],
                               snippet=e["snippet"], coverage=e["coverage"]))
            s.add(RecommendationRow(ticket_id=ticket.id, payload=rec, generator=rec["generator"],
                                    risk=rec["risk"]["level"],
                                    escalation_recommended=rec["escalation"]["recommended"]))
            return ticket.id

    def get_ticket(self, ticket_id: int) -> dict | None:
        with self.session() as s:
            ticket = s.get(Ticket, ticket_id)
            if not ticket:
                return None
            pred = s.scalar(select(Prediction).where(Prediction.ticket_id == ticket_id))
            inv = s.scalar(select(Investigation).where(Investigation.ticket_id == ticket_id))
            rec = s.scalar(select(RecommendationRow).where(RecommendationRow.ticket_id == ticket_id))
            feedback = s.scalars(select(Feedback).where(Feedback.ticket_id == ticket_id)).all()
            return {
                "ticket_id": ticket.id, "created_at": ticket.created_at.isoformat(),
                "masked_text": ticket.masked_text,
                "prediction": {"category": pred.category, "confidence": pred.confidence,
                               "confident": pred.confident, "priority": pred.priority,
                               "routing": pred.routing, "model_version": pred.model_version},
                "status": inv.status, "trace": inv.trace, "recommendation": rec.payload,
                "feedback": [{"decision": f.decision, "corrected_category": f.corrected_category,
                              "corrected_priority": f.corrected_priority, "comment": f.comment}
                             for f in feedback],
            }

    def add_feedback(self, ticket_id: int, **fields) -> bool:
        with self.session() as s, s.begin():
            if not s.get(Ticket, ticket_id):
                return False
            s.add(Feedback(ticket_id=ticket_id, **fields))
            return True

    def summary(self) -> dict:
        with self.session() as s:
            def count(model, *where):
                return s.scalar(select(func.count()).select_from(model).where(*where)) or 0
            by_status = dict(s.execute(select(Investigation.status, func.count())
                                       .group_by(Investigation.status)).all())
            by_decision = dict(s.execute(select(Feedback.decision, func.count())
                                         .group_by(Feedback.decision)).all())
            return {"tickets": count(Ticket), "investigations_by_status": by_status,
                    "feedback_by_decision": by_decision, "feedback_total": count(Feedback)}

    def recent_predictions(self, limit: int = 500) -> list[dict]:
        with self.session() as s:
            rows = s.scalars(select(Prediction).order_by(Prediction.id.desc()).limit(limit)).all()
            return [{"category": r.category, "confidence": r.confidence, "confident": r.confident}
                    for r in rows]

    def labelled_feedback(self) -> list[dict]:
        """Pairs of predicted and engineer-corrected category (delayed ground truth)."""
        with self.session() as s:
            rows = s.execute(select(Prediction.category, Feedback.corrected_category)
                             .join(Feedback, Feedback.ticket_id == Prediction.ticket_id)
                             .where(Feedback.corrected_category.is_not(None))).all()
            return [{"predicted": p, "actual": a} for p, a in rows]

    def request_log_json(self) -> str:
        return json.dumps(self.summary())
