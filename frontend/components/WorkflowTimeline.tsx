import { WorkflowStep } from "@/lib/types";

type Props = {
  steps: WorkflowStep[];
};

export function WorkflowTimeline({ steps }: Props) {
  return (
    <section className="panel">
      <div className="panel-header">Agent Workflow</div>
      <div className="timeline">
        {steps.map((step) => (
          <div key={step.id} className="timeline-item">
            <div className={`status-dot ${step.status}`} />
            <div>
              <div className="timeline-title">{step.label}</div>
              <div className="timeline-summary">{step.summary}</div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
