from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Assessment(str, Enum):
    STRONG = "Strong"
    WEAK = "Weak"
    FALSIFIED = "Falsified"


class Verdict(str, Enum):
    SUPPORTS = "Supports"
    REFUTES = "Refutes"


class CheckFinding(BaseModel):
    check_id: str
    name: str
    category: str
    assessment: Assessment
    rationale: str
    evidence_spans: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class ToulminNode(BaseModel):
    role: str
    assessment: Assessment
    linked_checks: list[str] = Field(default_factory=list)
    note: str = ""


class AuditRequest(BaseModel):
    summary: str
    source_text: str = ""
    query: str = ""
    use_llm: bool = False


class AuditResult(BaseModel):
    verdict: Verdict
    query: str = ""
    findings: list[CheckFinding]
    toulmin: list[ToulminNode]
    trail: list[str]
    llm_notes: list[str] = Field(default_factory=list)
    source_chars: int = 0
