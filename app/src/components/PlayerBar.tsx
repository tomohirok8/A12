import Link from "next/link";
import { getPlayer } from "@/lib/rpg";

/** 画面上部のプレイヤー表示(レベル・称号・経験値バー) */
export async function PlayerBar() {
  const p = await getPlayer();
  const span = p.nextLevelXp ? p.nextLevelXp - p.levelFloorXp : 1;
  const ratio = p.nextLevelXp ? (p.xp - p.levelFloorXp) / span : 1;
  return (
    <Link href="/status" className="player-bar" title="ステータスを見る">
      <span className="player-level">Lv {p.level}</span>
      <span className="player-title">{p.title}</span>
      <span className="xp-bar" aria-hidden>
        <span className="xp-fill" style={{ width: `${Math.round(ratio * 100)}%` }} />
      </span>
      <span className="player-xp">{p.nextLevelXp ? `${p.xp} / ${p.nextLevelXp} EXP` : `${p.xp} EXP(最大レベル)`}</span>
    </Link>
  );
}
