import Link from "next/link";
import { Stars } from "@/components/Stars";
import { UraBadge } from "@/components/UraBadge";
import { curriculum, steps } from "@/lib/curriculum";
import { getPlayer } from "@/lib/rpg";

export const dynamic = "force-dynamic";

// マップ上の各ステージに添える地形アイコン(雰囲気づけ)。
const TERRAIN = ["🌲", "🏯", "🗻", "🏜️", "🌊", "🏰", "🕳️", "🌋", "🌉", "🗼", "⛩️", "🏕️"];

export default async function Home() {
  const player = await getPlayer();
  const cleared = player.topics.filter((t) => t.cleared).length;

  // 「次に挑むステージ」= カリキュラム順で最初の未クリア本編。
  const available = curriculum.filter((item) => item.slug && player.topics.some((t) => t.topic.slug === item.slug));
  const nextItem =
    available.find((item) => {
      const t = player.topics.find((x) => x.topic.slug === item.slug);
      return t && !t.cleared;
    }) ?? available[0];
  const nextSlug = nextItem?.slug;
  const allCleared = cleared > 0 && cleared === available.length;
  const started = player.topics.some((t) => t.progress.doneCount > 0);

  return (
    <>
      {/* ===== タイトル画面 ===== */}
      <section className="title-screen">
        <div className="starfield" aria-hidden>
          {Array.from({ length: 40 }).map((_, i) => (
            <span key={i} className="star" style={starStyle(i)} />
          ))}
        </div>

        <div className="title-inner">
          <p className="title-pre">A12</p>
          <h1 className="game-title">
            ハッキング
            <br />
            クエスト
          </h1>
          <p className="title-sub">〜 攻撃を知り、組織を守る 〜</p>

          <div className="battle-scene" aria-hidden>
            <span className="sprite hero step">🧝</span>
            <span className="sprite spark">⚔️</span>
            <span className="sprite foe bob">👾</span>
          </div>

          <nav className="cmd-window start-menu" aria-label="メニュー">
            <Link href={nextSlug ? `/topics/${nextSlug}` : "/status"} className="cmd-item primary">
              <span className="cursor">▶</span>
              {allCleared ? "ぼうけんをふりかえる" : started ? "ぼうけんのつづき" : "ぼうけんをはじめる"}
            </Link>
            <Link href="/status" className="cmd-item">
              <span className="cursor">▶</span>
              つよさをみる
            </Link>
            <a href="#worldmap" className="cmd-item">
              <span className="cursor">▶</span>
              ワールドマップ
            </a>
          </nav>
          <p className="blink-hint">
            ▼ すすむ
          </p>
        </div>
      </section>

      {/* ===== けんじゃのことば ===== */}
      <section className="cmd-window scroll-window sage">
        <p className="speaker">
          <span className="sprite sage-icon bob">🧙</span> けんじゃ
        </p>
        <p className="typewriter">
          ようこそ、みならいホワイトハッカーよ。各ステージは「修行(解説)→ 試練(クイズ)→ 実戦(演習ラボ)→ 守護(防御)」の
          4つの道のりじゃ。クリアするたびに経験値を得てレベルが上がり、本編をクリアしたステージでは、レベルが足りると
          <strong> 裏ステージ</strong>の封印が解ける。実戦ではわざと脆弱に作ったアプリを Docker で手元(localhost)に
          呼び出して攻め、守護でそれを自ら修復して守るのじゃ。
        </p>
      </section>

      {/* ===== ワールドマップ ===== */}
      <h2 id="worldmap" className="map-heading">
        ワールドマップ
        <span className="map-progress">
          本編クリア {cleared} / {available.length}
        </span>
      </h2>

      <ol className="worldmap cmd-window">
        {curriculum.map((item, i) => {
          const terrain = TERRAIN[i % TERRAIN.length];
          const t = item.slug ? player.topics.find((x) => x.topic.slug === item.slug) : undefined;
          if (!t) {
            return (
              <li key={item.number} className="map-stage disabled">
                <span className="map-terrain">{terrain}</span>
                <span className="num">{String(item.number).padStart(2, "0")}</span>
                <span className="title">{item.title}</span>
                <span className="status">準備中</span>
              </li>
            );
          }
          const { topic, progress: p } = t;
          const underLevel = player.level < topic.recommendedLevel;
          const here = topic.slug === nextSlug && !allCleared;
          return (
            <li key={item.number} className={`map-stage ${t.cleared ? "cleared" : ""} ${here ? "here" : ""}`}>
              <span className="map-terrain">
                {terrain}
                {here && <span className="party-marker" aria-hidden>🧝</span>}
              </span>
              <span className="num">{String(item.number).padStart(2, "0")}</span>
              <div className="stage-main">
                <Link href={`/topics/${topic.slug}`} className="title">
                  {t.cleared ? "🏳️ " : here ? "⚔️ " : ""}
                  {topic.title}
                </Link>
                <div className="stage-meta">
                  <span className={underLevel ? "rec under" : "rec"}>推奨 Lv {topic.recommendedLevel}</span>
                  <span className="muted">スキル: {topic.skill}</span>
                  <Stars value={t.stars} />
                  {t.ura === "open" || t.ura === "cleared" ? (
                    <Link href={`/topics/${topic.slug}/ura`}>
                      <UraBadge state={t.ura} />
                    </Link>
                  ) : (
                    <UraBadge state={t.ura} requiredLevel={topic.ura?.requiredLevel} />
                  )}
                </div>
              </div>
              <span className="steps-mini">
                {steps.map((s) => (
                  <span key={s.id} className={p.done[s.id] ? "dot done" : "dot"} title={`${s.rpg}(${s.label})`} />
                ))}
              </span>
              <span className="status">{t.cleared ? "✓ クリア" : `${p.doneCount}/${steps.length}`}</span>
            </li>
          );
        })}
      </ol>
    </>
  );
}

// 星の位置・大きさ・またたきのタイミングを決める(擬似乱数で散らす)。
function starStyle(i: number): React.CSSProperties {
  const rnd = (n: number) => {
    const x = Math.sin(i * 12.9898 + n * 78.233) * 43758.5453;
    return x - Math.floor(x);
  };
  const size = 1 + Math.round(rnd(3) * 2);
  return {
    left: `${(rnd(1) * 100).toFixed(2)}%`,
    top: `${(rnd(2) * 100).toFixed(2)}%`,
    width: `${size}px`,
    height: `${size}px`,
    animationDelay: `${(rnd(4) * 3).toFixed(2)}s`,
    animationDuration: `${(1.5 + rnd(5) * 2).toFixed(2)}s`,
  };
}
