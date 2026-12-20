import type { ReactNode } from "react";

const labels = { point: "ポイント", warn: "注意", info: "メモ" } as const;

export function Callout({ type = "info", children }: { type?: keyof typeof labels; children: ReactNode }) {
  return (
    <aside className={`callout callout-${type}`}>
      <strong className="callout-label">{labels[type]}</strong>
      <div>{children}</div>
    </aside>
  );
}
