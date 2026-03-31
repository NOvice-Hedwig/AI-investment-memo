from __future__ import annotations

from collections.abc import Callable

from app.models.schemas import MemoRequest, MemoResponse, initial_workflow
from app.services.agents import (
    critic_agent,
    financial_signal_agent,
    planner_agent,
    research_agent,
    risk_agent,
    synthesis_agent,
)


ProgressCallback = Callable[[list], None] | None


def _advance_step(workflow: list, step_id: str, summary: str) -> list:
    updated = []
    for step in workflow:
        if step.id == step_id:
            step.status = "running"
            step.summary = summary
        elif step.status == "running":
            step.status = "completed"
        updated.append(step)
    for step in updated:
        if step.id == step_id and step.status == "running":
            break
    return updated


def _complete_step(workflow: list, step_id: str, summary: str) -> list:
    updated = []
    for step in workflow:
        if step.id == step_id:
            step.status = "completed"
            step.summary = summary
        updated.append(step)
    return updated


def generate_memo(payload: MemoRequest, report_progress: ProgressCallback = None) -> MemoResponse:
    workflow = initial_workflow()

    def progress(step_id: str, summary: str) -> None:
        nonlocal workflow
        workflow = _advance_step(workflow, step_id, summary)
        if report_progress:
            report_progress(workflow)

    plan = planner_agent(payload.query, progress)
    workflow = _complete_step(workflow, "planner", "Planner selected research, signals, risk, synthesis, and critic modules.")
    if report_progress:
        report_progress(workflow)

    research = research_agent(plan["normalized_query"], progress)
    workflow = _complete_step(workflow, "research", f"Research completed for {research.company_name} with {len(research.evidence)} recent articles.")
    if report_progress:
        report_progress(workflow)

    financials = financial_signal_agent(research, progress)
    workflow = _complete_step(workflow, "financial", f"Extracted {len(financials)} structured financial signals.")
    if report_progress:
        report_progress(workflow)

    risks = risk_agent(research, financials, progress)
    workflow = _complete_step(workflow, "risk", f"Prioritized {len(risks)} diligence risks.")
    if report_progress:
        report_progress(workflow)

    memo = synthesis_agent(plan["normalized_query"], research, financials, risks, progress)
    workflow = _complete_step(workflow, "synthesis", "Generated the structured investment memo.")
    if report_progress:
        report_progress(workflow)

    critic_findings = critic_agent(memo, research, progress)
    workflow = _complete_step(workflow, "critic", f"Critic completed and flagged {len(critic_findings)} follow-ups.")
    if report_progress:
        report_progress(workflow)

    return MemoResponse(
        query=payload.query,
        workflow=workflow,
        research=research,
        financial_signals=financials,
        risks=risks,
        memo=memo,
        critic_findings=critic_findings,
    )
