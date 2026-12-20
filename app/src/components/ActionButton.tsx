"use client";

import { useTransition } from "react";
import type { Reward } from "@/lib/rpg";
import { emitReward } from "./reward";

/** サーバーアクションを呼ぶだけのボタン。経験値を得たら通知する */
export function ActionButton({
  action,
  children,
  done,
  doneLabel,
  confirmMessage,
  className = "button",
}: {
  action: () => Promise<Reward | void>;
  children: React.ReactNode;
  done?: boolean;
  doneLabel?: string;
  confirmMessage?: string;
  className?: string;
}) {
  const [pending, startTransition] = useTransition();
  if (done) return <p className="done-badge">✓ {doneLabel ?? "完了"}</p>;
  return (
    <button
      className={className}
      disabled={pending}
      onClick={() => {
        if (confirmMessage && !window.confirm(confirmMessage)) return;
        startTransition(async () => emitReward(await action()));
      }}
    >
      {pending ? "保存中…" : children}
    </button>
  );
}
