import type { UraState } from "@/lib/rpg";

/** 裏ステージの状態を短く表示する */
export function UraBadge({ state, requiredLevel }: { state: UraState; requiredLevel?: number }) {
  switch (state) {
    case "none":
      return <span className="ura-badge none">裏ステージ準備中</span>;
    case "sealed":
      return <span className="ura-badge sealed">🔒 裏ステージ: 本編クリアで出現</span>;
    case "locked":
      return <span className="ura-badge locked">🔒 裏ステージ: Lv {requiredLevel} で解放</span>;
    case "open":
      return <span className="ura-badge open">🗝️ 裏ステージに挑戦できます</span>;
    case "cleared":
      return <span className="ura-badge cleared">👑 裏ステージ制覇</span>;
  }
}
