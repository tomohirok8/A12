"use client";

import { useTransition } from "react";

/** サーバーアクションを呼ぶだけのボタン */
export function ActionButton({
  action,
  children,
  done,
  doneLabel,
  confirmMessage,
  className = "button",
}: {
  action: () => Promise<void>;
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
        startTransition(() => action());
      }}
    >
      {pending ? "保存中…" : children}
    </button>
  );
}
