import Link from "next/link";
import { notFound } from "next/navigation";
import { ActionButton } from "@/components/ActionButton";
import { resetTopic } from "@/lib/actions";
import { getTopic } from "@/lib/content";
import { steps } from "@/lib/curriculum";
import { Stars } from "@/components/Stars";
import { UraBadge } from "@/components/UraBadge";
import { getPlayer, maxTopicXp } from "@/lib/rpg";

const descriptions = {
  explain: "脆弱性の仕組みと、なぜ起きるのかを読みます。",
  quiz: "理解度を確認します。",
  lab: "わざと脆弱なアプリを手元で攻撃し、フラグを取ります。",
  defense: "同じアプリを修正し、攻撃が通らなくなることを確かめます。",
} as const;

export default async function TopicOverview({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const topic = await getTopic(slug);
  if (!topic) notFound();
  const player = await getPlayer();
  const me = player.topics.find((t) => t.topic.slug === slug)!;
  const p = me.progress;
  const max = maxTopicXp(topic);
  const next = steps.find((s) => !p.done[s.id]);

  return (
    <>
      <p className="lead">{topic.summary}</p>
      <div className="stage-info">
        <span className={player.level < topic.recommendedLevel ? "rec under" : "rec"}>推奨 Lv {topic.recommendedLevel}</span>
        <span>
          スキル「{topic.skill}」 <Stars value={me.stars} />
        </span>
        <span className="muted">
          獲得 EXP {me.xp} / {max.main + max.ura}
        </span>
      </div>
      {player.level < topic.recommendedLevel && (
        <p className="muted">
          今のレベル(Lv {player.level})は推奨レベルより低めですが、挑戦はできます。手前のステージから進めるとスムーズです。
        </p>
      )}
      <ol className="overview-steps">
        {steps.map((s) => (
          <li key={s.id} className={p.done[s.id] ? "done" : ""}>
            <Link href={`/topics/${slug}/${s.id}`}>
              {s.rpg}({s.label})
            </Link>
            <span className="muted"> — {descriptions[s.id]}</span>
            {p.done[s.id] && <span className="done-mark"> ✓</span>}
          </li>
        ))}
      </ol>
      {next ? (
        <Link className="button" href={`/topics/${slug}/${next.id}`}>
          {p.doneCount === 0 ? "はじめる" : `続きから(${next.label})`}
        </Link>
      ) : (
        <p className="done-badge">🎉 ステージクリア!</p>
      )}
      {topic.ura && (
        <section className={`ura-card ${me.ura}`}>
          <h2>裏ステージ: {topic.ura.title}</h2>
          <UraBadge state={me.ura} requiredLevel={topic.ura.requiredLevel} />
          {me.ura === "sealed" && <p>このステージの本編(4つすべて)をクリアすると姿を現します。</p>}
          {me.ura === "locked" && (
            <p>
              本編はクリア済みです。あと少し!Lv {topic.ura.requiredLevel} になると封印が解けます(今は Lv {player.level})。
              ほかのステージで経験値を集めましょう。
            </p>
          )}
          {(me.ura === "open" || me.ura === "cleared") && (
            <>
              <p>{topic.ura.summary}</p>
              <Link className="button ura-button" href={`/topics/${slug}/ura`}>
                {me.ura === "cleared" ? "裏ステージを見る" : "裏ステージに挑む"}
              </Link>
            </>
          )}
        </section>
      )}
      {p.rows.size > 0 && (
        <div className="reset">
          <ActionButton
            className="link-button"
            action={resetTopic.bind(null, slug)}
            confirmMessage="このテーマの進捗をすべて消去します。よろしいですか?"
          >
            進捗をリセット
          </ActionButton>
        </div>
      )}
    </>
  );
}
