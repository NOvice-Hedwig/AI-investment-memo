"use client";

import { motion, AnimatePresence } from "framer-motion";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { SearchForm } from "@/components/SearchForm";
import { SectionCard } from "@/components/SectionCard";
import { WorkflowTimeline } from "@/components/WorkflowTimeline";
import { createMemoJob, getJobStatus } from "@/lib/api";
import { JobResponse, MemoResponse, WorkflowStep } from "@/lib/types";
import "./page.css";

const POLL_INTERVAL_MS = Number(process.env.NEXT_PUBLIC_POLL_INTERVAL_MS || 1500);

export default function HomePage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryFromUrl = searchParams.get("q") || "";

  const [data, setData] = useState<MemoResponse | null>(null);
  const [workflow, setWorkflow] = useState<WorkflowStep[]>([]);
  const [job, setJob] = useState<JobResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const activeQueryRef = useRef<string>("");

  function handleSearch(nextQuery: string) {
    router.push(`/?q=${encodeURIComponent(nextQuery)}`);
  }

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    async function run() {
      if (!queryFromUrl || activeQueryRef.current === queryFromUrl) return;
      activeQueryRef.current = queryFromUrl;
      setLoading(true);
      setError(null);
      setData(null);
      setJob(null);
      setWorkflow([]);

      try {
        const created = await createMemoJob(queryFromUrl);
        if (cancelled) return;
        setJob(created);
        setWorkflow(created.workflow || []);

        if (created.result) {
          setData(created.result);
          setLoading(false);
          return;
        }

        const poll = async (jobId: string) => {
          const next = await getJobStatus(jobId);
          if (cancelled) return;
          setJob(next);
          setWorkflow(next.workflow || []);
          if (next.result) {
            setData(next.result);
            setLoading(false);
            return;
          }
          if (next.status === "failed") {
            setError(next.error || "Job failed.");
            setLoading(false);
            return;
          }
          timer = setTimeout(() => poll(jobId), POLL_INTERVAL_MS);
        };

        timer = setTimeout(() => poll(created.job_id), POLL_INTERVAL_MS);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Unknown error");
          setLoading(false);
        }
      }
    }

    run();

    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [queryFromUrl]);

  const headline = useMemo(() => queryFromUrl || "NVIDIA", [queryFromUrl]);

  return (
    <main className="page-shell">
      <motion.section
        className="hero"
        initial={{ opacity: 0, y: 18 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.55, ease: "easeOut" }}
      >
        <div className="hero-badge">AI Diligence Workstation</div>
        <h1>AI Investment Memo Copilot</h1>
        <p>
          Enter one company name or ticker. The system fetches live company profile data and recent public news, runs a
          planner-led multi-agent workflow, and returns a structured diligence memo with risks, bull/bear framing, and
          next questions.
        </p>
        <SearchForm onSubmit={handleSearch} loading={loading} initialValue={headline} />
        <div className="hero-note">
          Production-style MVP: OpenAI-backed synthesis, Redis cache, RQ background jobs, and animated result transitions.
        </div>
      </motion.section>

      {error && <div className="error-banner">{error}</div>}

      <AnimatePresence mode="wait">
        {loading ? (
          <motion.section
            key={`loading-${headline}`}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.35 }}
            className="results-grid"
          >
            <div className="left-column">
              <WorkflowTimeline steps={workflow.length ? workflow : [
                { id: "planner", label: "Planner", status: "running", summary: `Building execution plan for ${headline}.` },
                { id: "research", label: "Research Agent", status: "queued", summary: "Waiting for company and news retrieval." },
              ]} />
              <SectionCard title="Processing">
                <div className="loading-stage">
                  <div className="shine-block tall" />
                  <div className="shine-block" />
                  <div className="shine-block" />
                </div>
              </SectionCard>
            </div>
            <div className="right-column">
              <SectionCard title="Live Job Status">
                <div className="stack-card">
                  <strong>{job?.status || "queued"}</strong>
                  <p>{job?.cached ? "Cache hit returned immediately." : "Background job is running. The UI polls Redis-backed job state until the final memo is ready."}</p>
                </div>
              </SectionCard>
            </div>
          </motion.section>
        ) : data ? (
          <motion.section
            key={`result-${data.query}`}
            initial={{ opacity: 0, y: 18, scale: 0.99 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.45, ease: "easeOut" }}
            className="results-grid"
          >
            <div className="left-column">
              <WorkflowTimeline steps={data.workflow} />

              <SectionCard title="Company Snapshot">
                <p className="body-copy">{data.memo.company_snapshot}</p>
                <div className="kv-grid">
                  <div><span>Company</span><strong>{data.research.company_name}</strong></div>
                  <div><span>Ticker</span><strong>{data.research.ticker}</strong></div>
                  <div><span>Sector</span><strong>{data.research.sector || "Unknown"}</strong></div>
                  <div><span>Industry</span><strong>{data.research.company_profile.industry || "N/A"}</strong></div>
                  <div><span>Exchange</span><strong>{data.research.company_profile.exchange || data.research.market_quote?.exchange || "N/A"}</strong></div>
                  <div><span>Website</span><strong>{data.research.company_profile.website || "N/A"}</strong></div>
                </div>
              </SectionCard>

              <SectionCard title="Market Snapshot">
                <div className="kv-grid">
                  <div><span>Current Price</span><strong>{data.research.market_quote?.current_price != null ? `${data.research.market_quote.current_price.toFixed(2)} ${data.research.market_quote.currency || ""}`.trim() : "N/A"}</strong></div>
                  <div><span>Daily Change</span><strong>{data.research.market_quote?.change != null ? data.research.market_quote.change.toFixed(2) : "N/A"}</strong></div>
                  <div><span>Change %</span><strong>{data.research.market_quote?.change_percent != null ? `${data.research.market_quote.change_percent.toFixed(2)}%` : "N/A"}</strong></div>
                  <div><span>Previous Close</span><strong>{data.research.market_quote?.previous_close != null ? data.research.market_quote.previous_close.toFixed(2) : "N/A"}</strong></div>
                  <div><span>Market Cap</span><strong>{data.research.market_quote?.market_cap != null ? Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 2 }).format(data.research.market_quote.market_cap) : "N/A"}</strong></div>
                  <div><span>Currency</span><strong>{data.research.market_quote?.currency || "N/A"}</strong></div>
                </div>
              </SectionCard>

              <SectionCard title="Investment Memo">
                <p className="body-copy">{data.memo.investment_memo}</p>
              </SectionCard>

              <SectionCard title="Research Summary">
                <p className="body-copy">{data.research.summary}</p>
                {data.research.warnings?.length ? (
                  <ul className="clean-list" style={{ marginTop: 16 }}>
                    {data.research.warnings.map((warning) => <li key={warning}>{warning}</li>)}
                  </ul>
                ) : null}
              </SectionCard>

              <SectionCard title="Financial Signals">
                <div className="signal-grid">
                  {data.financial_signals.map((signal) => (
                    <div key={signal.name} className="signal-card">
                      <div className="signal-head">
                        <h3>{signal.name}</h3>
                        <span>{signal.value}</span>
                      </div>
                      <p>{signal.interpretation}</p>
                    </div>
                  ))}
                </div>
              </SectionCard>
            </div>

            <div className="right-column">
              <SectionCard title="Top Risks">
                <div className="stack-list">
                  {data.risks.map((risk) => (
                    <div key={risk.title} className="stack-card">
                      <div className="stack-header">
                        <strong>{risk.title}</strong>
                        <span className={`pill ${risk.severity}`}>{risk.severity}</span>
                      </div>
                      <p>{risk.rationale}</p>
                    </div>
                  ))}
                </div>
              </SectionCard>

              <SectionCard title="Bull Case">
                <ul className="clean-list">
                  {data.memo.bull_case.map((item) => <li key={item}>{item}</li>)}
                </ul>
              </SectionCard>

              <SectionCard title="Bear Case">
                <ul className="clean-list">
                  {data.memo.bear_case.map((item) => <li key={item}>{item}</li>)}
                </ul>
              </SectionCard>

              <SectionCard title="Next Questions">
                <ul className="clean-list">
                  {data.memo.next_questions.map((item) => <li key={item}>{item}</li>)}
                </ul>
              </SectionCard>

              <SectionCard title="Critic Findings">
                <div className="stack-list">
                  {data.critic_findings.map((finding) => (
                    <div key={finding.issue} className="stack-card">
                      <strong>{finding.issue}</strong>
                      <p>{finding.resolution}</p>
                    </div>
                  ))}
                </div>
              </SectionCard>

              <SectionCard title="Evidence Preview">
                <div className="stack-list">
                  {data.research.evidence.map((item) => (
                    <a key={item.url + item.title} href={item.url} target="_blank" rel="noreferrer" className="stack-card evidence-link">
                      <strong>{item.title}</strong>
                      <p>{item.snippet}</p>
                      <small>{item.source}{item.published_at ? ` • ${item.published_at}` : ""}</small>
                    </a>
                  ))}
                </div>
              </SectionCard>
            </div>
          </motion.section>
        ) : (
          <motion.section
            key="empty"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="empty-state panel"
          >
            <div className="panel-header">What this upgraded MVP demonstrates</div>
            <div className="empty-grid">
              <div>Planner-driven orchestration instead of a single prompt</div>
              <div>Live Yahoo profile retrieval plus recent news discovery</div>
              <div>OpenAI-backed synthesis and critic passes</div>
              <div>Redis cache and RQ background jobs for production-style flow</div>
              <div>White-and-silver futuristic interface with animated transitions</div>
              <div>Web deployment-friendly split across Next.js and FastAPI</div>
            </div>
          </motion.section>
        )}
      </AnimatePresence>
    </main>
  );
}
