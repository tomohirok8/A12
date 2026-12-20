import Link from "next/link";
import { Stars } from "@/components/Stars";
import { UraBadge } from "@/components/UraBadge";
import { curriculum, steps } from "@/lib/curriculum";
import { getPlayer } from "@/lib/rpg";

export const dynamic = "force-dynamic";

export default async function Home() {
  const player = await getPlayer();
  const cleared = player.topics.filter((t) => t.cleared).length;

  return (
    <>
      <section className="hero">
        <h1>攻撃を知り、組織を守る</h1>
        <p>
          各ステージは「修行(解説)→ 試練(クイズ)→ 実戦(演習ラボ)→ 守護(防御)」の4つ。クリアするたびに経験値を得てレベルが上がり、
          本編をクリアしたステージでは、レベルが足りると<strong>裏ステージ</strong>の封印が解けて、より難しい課題に挑戦できます。
          実戦ではわざと脆弱に作ったアプリを Docker で手元(localhost)に起動して攻撃し、守護で自分で修正して攻撃を防ぎます。
        </p>
      </section>

      <h2>
        ワールドマップ <span className="muted">本編クリア {cleared} / {curriculum.length}</span>
      </h2>
      <ol className="curriculum">
        {curriculum.map((item) => {
          const t = item.slug ? player.topics.find((x) => x.topic.slug === item.slug) : undefined;
          if (!t) {
            return (
              <li key={item.number} className="curriculum-item disabled">
                <span className="num">{item.number}</span>
                <span className="title">{item.title}</span>
                <span className="status">準備中</span>
              </li>
            );
          }
          const { topic, progress: p } = t;
          const underLevel = player.level < topic.recommendedLevel;
          return (
            <li key={item.number} className={`curriculum-item ${t.cleared ? "cleared" : ""}`}>
              <span className="num">{item.number}</span>
              <div className="stage-main">
                <Link href={`/topics/${topic.slug}`} className="title">
                  {topic.title}
                </Link>
                <div className="stage-meta">
                  <span className={underLevel ? "rec under" : "rec"}>推奨 Lv {topic.recommendedLevel}</span>
                  <span className="muted">スキル: {topic.skill}</span>
                  <Stars value={t.stars} />
                </div>
                <div className="stage-meta">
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
