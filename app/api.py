"""REST API.  Run:  uvicorn app.api:app --reload  then open /docs"""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from app import answer, classifier, db, masking, retriever

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "opspilot.db"

# Search only the predicted category when the classifier is at least this sure.
CATEGORY_CONFIDENCE = 0.6


class Ticket(BaseModel):
    text: str = Field(min_length=5, max_length=4000)


class Feedback(BaseModel):
    ticket_id: int
    decision: Literal["approve", "edit", "reject"]
    comment: str = Field(default="", max_length=2000)


def create_app(db_path: Path = DB_PATH, model_path: Path = classifier.MODEL_PATH,
               llm=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.init(db_path)
        app.state.models = classifier.load(model_path)
        app.state.retriever = retriever.Retriever(retriever.load_sections())
        app.state.llm = llm or answer.get_llm()
        yield

    app = FastAPI(title="OpsPilot", lifespan=lifespan)

    @app.get("/health")
    def health(request: Request):
        return {"status": "ok", "llm_configured": request.app.state.llm is not None}

    @app.post("/classify")
    def classify(ticket: Ticket, request: Request):
        return classifier.predict(request.app.state.models, masking.mask(ticket.text))

    @app.post("/resolve")
    def resolve(ticket: Ticket, request: Request):
        state = request.app.state
        text = masking.mask(ticket.text)  # mask BEFORE any model or database sees it
        labels = classifier.predict(state.models, text)

        category = labels["category"]
        confident = category["confidence"] >= CATEGORY_CONFIDENCE
        hits = state.retriever.search(text, category["label"] if confident else None)
        if confident and not hits:  # the classifier may be wrong: search everything
            hits = state.retriever.search(text)

        result = answer.suggest(text, hits, state.llm)
        ticket_id = db.save_ticket(
            db_path, text, category["label"], labels["priority"]["label"],
            result["status"], result["answer"],
        )
        return {"ticket_id": ticket_id, "masked_text": text, "classification": labels,
                **result, "needs_human_approval": True}

    @app.post("/feedback")
    def feedback(item: Feedback):
        saved = db.save_feedback(db_path, item.ticket_id, item.decision,
                                 masking.mask(item.comment))
        if not saved:
            raise HTTPException(status_code=404, detail="Ticket not found")
        return {"saved": True}

    return app


app = create_app()
