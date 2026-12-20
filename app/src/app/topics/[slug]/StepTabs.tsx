"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

type Tab = { id: string; label: string; rpg: string; done: boolean };

export function StepTabs({
  slug,
  steps,
  ura,
}: {
  slug: string;
  steps: Tab[];
  /** 裏ステージのタブ。null なら表示しない */
  ura: { locked: boolean; done: boolean } | null;
}) {
  const pathname = usePathname();
  return (
    <nav className="step-tabs">
      {steps.map((s, i) => {
        const href = `/topics/${slug}/${s.id}`;
        return (
          <Link key={s.id} href={href} className={`step-tab ${pathname === href ? "active" : ""} ${s.done ? "done" : ""}`}>
            <span className="step-num">{s.done ? "✓" : i + 1}</span>
            {s.rpg}
            <span className="step-sub">{s.label}</span>
          </Link>
        );
      })}
      {ura && (
        <Link
          href={`/topics/${slug}/ura`}
          className={`step-tab ura-tab ${pathname === `/topics/${slug}/ura` ? "active" : ""} ${ura.done ? "done" : ""} ${ura.locked ? "locked" : ""}`}
        >
          <span className="step-num">{ura.done ? "👑" : ura.locked ? "🔒" : "🗝️"}</span>
          裏ステージ
        </Link>
      )}
    </nav>
  );
}
