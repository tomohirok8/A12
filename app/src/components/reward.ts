import type { Reward } from "@/lib/rpg";

/** 経験値の獲得を画面に知らせる(RewardToast が受け取って表示する) */
export function emitReward(reward: Reward | void | undefined): void {
  if (!reward || reward.xp <= 0) return;
  window.dispatchEvent(new CustomEvent<Reward>("a12:reward", { detail: reward }));
}
