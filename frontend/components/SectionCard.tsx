import { ReactNode } from "react";

type Props = {
  title: string;
  children: ReactNode;
};

export function SectionCard({ title, children }: Props) {
  return (
    <section className="panel section-card">
      <div className="panel-header">{title}</div>
      {children}
    </section>
  );
}
