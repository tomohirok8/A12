"use client";

import { useState, useTransition } from "react";
import { submitFlag, submitUraFlag, type FlagResult } from "@/lib/actions";
import { emitReward } from "./reward";

export function FlagForm({
  slug,
  flags,
  ura = false,
}: {
  slug: string;
  flags: { label: string; captured: boolean }[];
  /** true なら裏ステージのフラグとして提出する */
  ura?: boolean;
}) {
  const [value, setValue] = useState("");
  const [result, setResult] = useState<FlagResult | null>(null);
  const [pending, startTransition] = useTransition();

  return (
    <div className="flag-box">
      <ul className="flag-list">
        {flags.map((f) => (
          <li key={f.label} className={f.captured ? "captured" : ""}>
            {f.captured ? "💎" : "📦"} {f.label}
          </li>
        ))}
      </ul>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          startTransition(async () => {
            const r = await (ura ? submitUraFlag : submitFlag)(slug, value);
            setResult(r);
            emitReward(r.reward);
            if (r.ok) setValue("");
          });
        }}
      >
        <input
          className="flag-input"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="A12{...}"
          autoComplete="off"
          spellCheck={false}
        />
        <button className="button" disabled={!value.trim() || pending}>
          {pending ? "確認中…" : "提出"}
        </button>
      </form>
      {result && <p className={result.ok ? "msg-ok" : "msg-ng"}>{result.message}</p>}
    </div>
  );
}
