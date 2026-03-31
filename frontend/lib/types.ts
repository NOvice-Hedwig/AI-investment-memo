export type WorkflowStep = {
  id: string;
  label: string;
  status: "pending" | "queued" | "running" | "completed" | "failed";
  summary: string;
};

export type EvidenceItem = {
  title: string;
  source: string;
  url: string;
  snippet: string;
  published_at?: string | null;
};

export type MarketQuote = {
  current_price?: number | null;
  currency?: string | null;
  change?: number | null;
  change_percent?: number | null;
  previous_close?: number | null;
  market_cap?: number | null;
  exchange?: string | null;
  as_of?: string | null;
};

export type CompanyProfile = {
  company_name: string;
  ticker: string;
  exchange?: string | null;
  sector?: string | null;
  industry?: string | null;
  website?: string | null;
  country?: string | null;
  current_price?: number | null;
  market_cap?: number | null;
  currency?: string | null;
};

export type ResearchOutput = {
  company_name: string;
  ticker: string;
  sector: string;
  summary: string;
  company_profile: CompanyProfile;
  market_quote?: MarketQuote | null;
  evidence: EvidenceItem[];
  warnings: string[];
  raw_context: Record<string, unknown>;
};

export type FinancialSignal = {
  name: string;
  value: string;
  interpretation: string;
};

export type RiskItem = {
  title: string;
  severity: "low" | "medium" | "high";
  rationale: string;
};

export type MemoSections = {
  company_snapshot: string;
  investment_memo: string;
  bull_case: string[];
  bear_case: string[];
  next_questions: string[];
};

export type CriticFinding = {
  issue: string;
  resolution: string;
};

export type MemoResponse = {
  query: string;
  workflow: WorkflowStep[];
  research: ResearchOutput;
  financial_signals: FinancialSignal[];
  risks: RiskItem[];
  memo: MemoSections;
  critic_findings: CriticFinding[];
};

export type JobResponse = {
  job_id: string;
  status: "queued" | "started" | "finished" | "failed" | "completed";
  cached: boolean;
  query: string;
  workflow: WorkflowStep[];
  result?: MemoResponse | null;
  error?: string | null;
};
