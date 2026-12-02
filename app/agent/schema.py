"""The answer contract. Every claim must point at evidence the system actually retrieved."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EvidenceItem(BaseModel):
    id: str
    source_id: str
    source_type: Literal["runbook", "incident"]
    title: str
    section: str
    version: str
    snippet: str
    coverage: float
    scores: dict[str, float] = {}


class Cause(BaseModel):
    text: str = Field(min_length=3, max_length=400)
    evidence_ids: list[str] = Field(min_length=1)
    kind: Literal["hypothesis"] = "hypothesis"  # causes are never stated as facts


class Step(BaseModel):
    text: str = Field(min_length=3, max_length=500)
    evidence_ids: list[str] = Field(min_length=1)


class Risk(BaseModel):
    level: Literal["low", "medium", "high"]
    reasons: list[str] = []


class Escalation(BaseModel):
    recommended: bool
    team: str
    reason: str = ""


class Recommendation(BaseModel):
    summary: str
    likely_causes: list[Cause] = []
    next_steps: list[Step] = []
    evidence: list[EvidenceItem] = []
    operational_notes: list[str] = []
    uncertainty: list[str] = []
    missing_information: list[str] = []
    conflicting_evidence: list[str] = []
    risk: Risk
    escalation: Escalation
    generator: Literal["extractive", "llm", "none"] = "none"


class LLMDraft(BaseModel):
    """What a language model may return. Unknown keys are rejected, not ignored."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=3, max_length=400)
    likely_causes: list[Cause] = []
    next_steps: list[Step] = []
    uncertainty: list[str] = []
