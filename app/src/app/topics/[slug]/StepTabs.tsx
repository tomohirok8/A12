"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export function StepTabs({ slug, steps }: { slug: string; steps: { id: string; label: string; done: boolean }[] }) {
  const pathname = usePathname();
  return (
    <nav className="step-tabs">
      {steps.map((s, i) => {
        const href = `/topics/${slug}/${s.id}`;
        return (
          <Link key={s.id} href={href} className={`step-tab ${pathname === href ? "active" : ""} ${s.done ? "done" : ""}`}>
            <span className="step-num">{s.done ? "✓" : i + 1}</span>
            {s.label}
          </Link>
        );
      })}
    </nav>
  );
}
