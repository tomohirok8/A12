"use client";

import { useEffect, useState } from "react";
import type { Reward } from "@/lib/rpg";

/** 経験値獲得の通知と、レベルアップの演出 */
export function RewardToast() {
  const [toasts, setToasts] = useState<{ id: number; xp: number }[]>([]);
  const [levelUp, setLevelUp] = useState<Reward | null>(null);

  useEffect(() => {
    let seq = 0;
    const onReward = (e: Event) => {
      const r = (e as CustomEvent<Reward>).detail;
      const id = ++seq;
      setToasts((t) => [...t, { id, xp: r.xp }]);
      setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3000);
      if (r.levelAfter > r.levelBefore || r.unlocked.length > 0) setLevelUp(r);
    };
    window.addEventListener("a12:reward", onReward);
    return () => window.removeEventListener("a12:reward", onReward);
  }, []);

  return (
    <>
      <div className="toasts" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className="toast">
            +{t.xp} EXP
          </div>
        ))}
      </div>
      {levelUp && (
        <div className="levelup-backdrop" role="dialog" aria-modal="true" onClick={() => setLevelUp(null)}>
          <div className="levelup" onClick={(e) => e.stopPropagation()}>
            {levelUp.levelAfter > levelUp.levelBefore ? (
              <>
                <p className="levelup-head">LEVEL UP!</p>
                <p className="levelup-level">
                  Lv {levelUp.levelBefore} → <strong>Lv {levelUp.levelAfter}</strong>
                </p>
                <p className="levelup-title">称号「{levelUp.title}」</p>
              </>
            ) : (
              <p className="levelup-head">封印が解けた!</p>
            )}
            {levelUp.unlocked.length > 0 && (
              <div className="levelup-unlock">
                <p>新しい裏ステージに挑戦できるようになりました</p>
                <ul>
                  {levelUp.unlocked.map((u) => (
                    <li key={u}>🗝️ {u}</li>
                  ))}
                </ul>
              </div>
            )}
            <button className="button" onClick={() => setLevelUp(null)}>
              冒険を続ける
            </button>
          </div>
        </div>
      )}
    </>
  );
}
