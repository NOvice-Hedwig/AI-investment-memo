from __future__ import annotations

import json
from typing import Callable

from app.models.schemas import CriticFinding, FinancialSignal, MemoSections, ResearchOutput, RiskItem
from app.services.llm import llm_client
from app.services.research import research_agent as real_research_agent


ProgressCallback = Callable[[str, str], None] | None


def planner_agent(query: str, progress: ProgressCallback = None) -> dict:
    normalized = query.strip()
    if progress:
        progress("planner", f"Prepared execution plan for {normalized}.")
    return {
        "normalized_query": normalized,
        "tasks": [
            "research",
            "financial_signals",
            "risk_analysis",
            "synthesis",
            "critic",
        ],
    }


def research_agent(query: str, progress: ProgressCallback = None) -> ResearchOutput:
    if progress:
        progress("research", "Fetching live company profile and recent news.")
    result = real_research_agent(query)
    if progress:
        progress("research", f"Retrieved profile for {result.company_name} ({result.ticker}) and {len(result.evidence)} recent news items.")
    return result


def financial_signal_agent(research: ResearchOutput, progress: ProgressCallback = None) -> list[FinancialSignal]:
    if progress:
        progress("financial", "Deriving operating and valuation signals from retrieved company data.")

    raw = research.raw_context
    financial_data = raw.get("financialData", {})
    summary_detail = raw.get("summaryDetail", {})
    price = raw.get("price", {})
    chart_meta = raw.get("chartMeta", {})

    signals: list[FinancialSignal] = []
    revenue_growth = financial_data.get("revenueGrowth")
    gross_margins = financial_data.get("grossMargins")
    operating_margins = financial_data.get("operatingMargins")
    current_ratio = financial_data.get("currentRatio")
    debt_to_equity = financial_data.get("debtToEquity")
    trailing_pe = summary_detail.get("trailingPE")
    forward_pe = summary_detail.get("forwardPE")
    beta = summary_detail.get("beta")
    analyst_target = financial_data.get("targetMeanPrice")
    current_price = price.get("regularMarketPrice") or chart_meta.get("regularMarketPrice")

    if revenue_growth is not None:
        signals.append(FinancialSignal(
            name="Revenue Growth",
            value=str(revenue_growth),
            interpretation="Positive revenue growth can support the growth narrative, but it still needs to be weighed against margin durability and concentration risk." if revenue_growth > 0 else "Flat or negative revenue growth weakens the near-term upside case and raises questions around demand durability.",
        ))
    if operating_margins is not None or gross_margins is not None:
        margin_value = operating_margins if operating_margins is not None else gross_margins
        signals.append(FinancialSignal(
            name="Margin Profile",
            value=str(margin_value),
            interpretation="Healthy margins suggest better operating leverage and more room to absorb execution pressure." if (margin_value or 0) > 0 else "Weak or negative margins point to cost-to-serve pressure and less room for execution mistakes.",
        ))
    if debt_to_equity is not None or current_ratio is not None:
        liquidity_view = []
        if debt_to_equity is not None:
            liquidity_view.append(f"debt/equity={debt_to_equity}")
        if current_ratio is not None:
            liquidity_view.append(f"current_ratio={current_ratio}")
        signals.append(FinancialSignal(
            name="Balance Sheet",
            value=", ".join(liquidity_view),
            interpretation="Balance-sheet flexibility matters because it determines how much room the company has to absorb slower growth or execution friction.",
        ))
    if trailing_pe is not None or forward_pe is not None:
        valuation_parts = []
        if trailing_pe is not None:
            valuation_parts.append(f"trailing PE={trailing_pe}")
        if forward_pe is not None:
            valuation_parts.append(f"forward PE={forward_pe}")
        signals.append(FinancialSignal(
            name="Valuation Pressure",
            value=", ".join(valuation_parts),
            interpretation="The valuation setup matters because richly priced names need cleaner execution and stronger proof points to sustain the multiple.",
        ))
    if analyst_target is not None and current_price is not None:
        upside = None
        try:
            upside = round(((analyst_target - current_price) / current_price) * 100, 2)
        except Exception:
            upside = None
        signals.append(FinancialSignal(
            name="Street Implied Upside",
            value=f"{upside}%" if upside is not None else "N/A",
            interpretation="Analyst targets are not facts, but they are useful for understanding how much good news may already be implied in the current debate.",
        ))
    if beta is not None:
        signals.append(FinancialSignal(
            name="Volatility",
            value=str(beta),
            interpretation="Higher beta suggests the name may be more sensitive to market regime changes and narrative-driven swings.",
        ))

    if not signals:
        signals = [
            FinancialSignal(
                name="Data Availability",
                value="Limited",
                interpretation="The retrieved data did not expose enough finance-specific fields, so the system is falling back to a conservative diligence read.",
            )
        ]

    if progress:
        progress("financial", f"Generated {len(signals)} financial signals.")
    return signals


def risk_agent(research: ResearchOutput, financials: list[FinancialSignal], progress: ProgressCallback = None) -> list[RiskItem]:
    if progress:
        progress("risk", "Evaluating execution, valuation, and evidence risks.")

    raw = research.raw_context
    financial_data = raw.get("financialData", {})
    summary_detail = raw.get("summaryDetail", {})

    risks: list[RiskItem] = []
    debt_to_equity = financial_data.get("debtToEquity")
    operating_margins = financial_data.get("operatingMargins")
    revenue_growth = financial_data.get("revenueGrowth")
    trailing_pe = summary_detail.get("trailingPE")

    if trailing_pe and trailing_pe > 30:
        risks.append(RiskItem(
            title="Valuation compression",
            severity="high",
            rationale="A high valuation multiple can amplify downside if execution misses, growth cools, or guidance quality weakens.",
        ))
    if operating_margins is not None and operating_margins < 0:
        risks.append(RiskItem(
            title="Weak operating leverage",
            severity="high",
            rationale="Negative operating margins suggest the business still needs to prove that growth can translate into economically attractive scale.",
        ))
    if debt_to_equity is not None and debt_to_equity > 100:
        risks.append(RiskItem(
            title="Balance-sheet pressure",
            severity="medium",
            rationale="Higher leverage can narrow strategic flexibility if market conditions or operating performance deteriorate.",
        ))
    if revenue_growth is not None and revenue_growth < 0:
        risks.append(RiskItem(
            title="Demand slowdown",
            severity="medium",
            rationale="Negative growth weakens the upside case and raises the bar for narrative-driven optimism.",
        ))
    if len(research.evidence) < 3:
        risks.append(RiskItem(
            title="Thin evidence coverage",
            severity="medium",
            rationale="Limited recent news coverage can make the memo more dependent on stale or incomplete public signals.",
        ))

    if not risks:
        risks = [
            RiskItem(
                title="Narrative may outrun evidence",
                severity="medium",
                rationale="Even when the data looks constructive, the core diligence question is whether narrative strength is backed by durable operating proof points.",
            ),
            RiskItem(
                title="Competitive intensity",
                severity="medium",
                rationale="The company still has to sustain differentiation against peers with capital, distribution, or platform advantages.",
            ),
        ]

    if progress:
        progress("risk", f"Ranked {len(risks)} key risks.")
    return risks


def synthesis_agent(query: str, research: ResearchOutput, financials: list[FinancialSignal], risks: list[RiskItem], progress: ProgressCallback = None) -> MemoSections:
    if progress:
        progress("synthesis", "Using OpenAI to draft the structured diligence memo.")

    fallback = {
        "company_snapshot": f"{research.company_name} ({research.ticker}) operates in {research.sector}. The system combined live profile retrieval, recent news, and structured financial/risk analysis to build this memo.",
        "investment_memo": f"The preliminary view on {research.company_name} is balanced. The upside case depends on whether the company can convert its strategic narrative into durable operating proof points, while the downside case centers on margin discipline, valuation sensitivity, and execution risk.",
        "bull_case": [
            "The company appears to participate in a market with meaningful strategic demand.",
            "If execution remains strong, operating leverage and market confidence could improve further.",
            "Recent coverage and profile data suggest a business with visible investor attention.",
        ],
        "bear_case": [
            "Valuation or expectations may already reflect a large share of near-term optimism.",
            "Operating weakness or weaker-than-expected demand could re-rate the name quickly.",
            "Public evidence can still be incomplete, especially without filings or management commentary in scope.",
        ],
        "next_questions": [
            "What are the best proof points for retention, product stickiness, or recurring demand?",
            "How strong is the margin structure if revenue growth slows?",
            "Which risks are cyclical, and which are structural?",
        ],
    }

    prompt = f"""Return JSON only with keys: company_snapshot, investment_memo, bull_case, bear_case, next_questions.

Company under review: {query}

Research summary:
{research.summary}

Company profile:
{research.company_profile.model_dump_json(indent=2)}

Financial signals:
{json.dumps([item.model_dump() for item in financials], indent=2)}

Risks:
{json.dumps([item.model_dump() for item in risks], indent=2)}

Recent evidence:
{json.dumps([item.model_dump() for item in research.evidence[:5]], indent=2)}

Write a concise investment memo for a professional reader. Avoid hype, avoid unsupported claims, and be explicit that this is a preliminary public-data diligence read.
"""
    raw = llm_client.complete_json(
        system_prompt="You are a senior buy-side research associate. Output valid JSON only.",
        user_prompt=prompt,
        fallback=fallback,
    )
    result = MemoSections(**{**fallback, **raw})
    if progress:
        progress("synthesis", "Structured memo draft completed.")
    return result


def critic_agent(memo: MemoSections, research: ResearchOutput, progress: ProgressCallback = None) -> list[CriticFinding]:
    if progress:
        progress("critic", "Running an evidence-grounding review over the generated memo.")

    fallback = {
        "critic_findings": [
            {
                "issue": "Public-data scope is limited",
                "resolution": "Treat the memo as a first-pass diligence brief until filings, transcripts, or internal sources are added.",
            },
            {
                "issue": "Potential for generic claims",
                "resolution": "Cross-check any broad industry statement against concrete evidence snippets before using it in a final investment write-up.",
            },
        ]
    }

    prompt = f"""Return JSON only with one key: critic_findings. The value must be a list of objects with issue and resolution.

Memo:
{memo.model_dump_json(indent=2)}

Evidence:
{json.dumps([item.model_dump() for item in research.evidence[:6]], indent=2)}

Review the memo for unsupported claims, duplicated logic, generic language, or places where the evidence is too thin. Keep the review concise and practical.
"""
    raw = llm_client.complete_json(
        system_prompt="You are a precise diligence reviewer. Output valid JSON only.",
        user_prompt=prompt,
        fallback=fallback,
    )

    findings = raw.get("critic_findings") or fallback["critic_findings"]
    result = [CriticFinding(**item) for item in findings]
    if progress:
        progress("critic", f"Critic completed with {len(result)} findings.")
    return result
