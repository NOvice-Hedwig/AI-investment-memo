from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class MemoRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=100, description="Company name or ticker")


class WorkflowStep(BaseModel):
    id: str
    label: str
    status: Literal["pending", "queued", "running", "completed", "failed"]
    summary: str = ""


class EvidenceItem(BaseModel):
    title: str
    source: str
    url: str
    snippet: str
    published_at: str | None = None


class MarketQuote(BaseModel):
    current_price: float | None = None
    currency: str | None = None
    change: float | None = None
    change_percent: float | None = None
    previous_close: float | None = None
    market_cap: float | None = None
    exchange: str | None = None
    as_of: str | None = None


class CompanyProfile(BaseModel):
    company_name: str
    ticker: str
    exchange: str | None = None
    sector: str | None = None
    industry: str | None = None
    website: str | None = None
    country: str | None = None
    current_price: float | None = None
    market_cap: float | None = None
    currency: str | None = None


class ResearchOutput(BaseModel):
    company_name: str
    ticker: str
    sector: str
    summary: str
    company_profile: CompanyProfile
    market_quote: MarketQuote | None = None
    evidence: list[EvidenceItem]
    warnings: list[str] = Field(default_factory=list)
    raw_context: dict[str, Any] = Field(default_factory=dict)


class FinancialSignal(BaseModel):
    name: str
    value: str
    interpretation: str


class RiskItem(BaseModel):
    title: str
    severity: Literal["low", "medium", "high"]
    rationale: str


class MemoSections(BaseModel):
    company_snapshot: str
    investment_memo: str
    bull_case: list[str]
    bear_case: list[str]
    next_questions: list[str]


class CriticFinding(BaseModel):
    issue: str
    resolution: str


class MemoResponse(BaseModel):
    query: str
    workflow: list[WorkflowStep]
    research: ResearchOutput
    financial_signals: list[FinancialSignal]
    risks: list[RiskItem]
    memo: MemoSections
    critic_findings: list[CriticFinding]


class JobResponse(BaseModel):
    job_id: str
    status: Literal["queued", "started", "finished", "failed", "completed"]
    cached: bool = False
    query: str
    workflow: list[WorkflowStep] = Field(default_factory=list)
    result: MemoResponse | None = None
    error: str | None = None


class HealthResponse(BaseModel):
    ok: bool
    redis: bool
    queue_name: str


def initial_workflow() -> list[WorkflowStep]:
    return [
        WorkflowStep(id="planner", label="Planner", status="queued", summary="Preparing execution plan."),
        WorkflowStep(id="research", label="Research Agent", status="pending", summary="Waiting to fetch company profile and recent news."),
        WorkflowStep(id="financial", label="Financial Signal Agent", status="pending", summary="Waiting to derive business and financial signals."),
        WorkflowStep(id="risk", label="Risk Agent", status="pending", summary="Waiting to identify major diligence risks."),
        WorkflowStep(id="synthesis", label="Synthesis Agent", status="pending", summary="Waiting to merge evidence into a memo."),
        WorkflowStep(id="critic", label="Critic Agent", status="pending", summary="Waiting to validate support and remove generic claims."),
    ]
