import Link from "next/link";
import { notFound } from "next/navigation";
import { FlagForm } from "@/components/FlagForm";
import { Mdx } from "@/components/Mdx";
import { getMdx, getTopic } from "@/lib/content";
import { getPlayer, XP } from "@/lib/rpg";

export default async function UraPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const topic = await getTopic(slug);
  if (!topic) notFound();
  const player = await getPlayer();
  const me = player.topics.find((t) => t.topic.slug === slug)!;

  if (!topic.ura) {
    return (
      <article>
        <p>このステージの裏ステージは準備中です。</p>
      </article>
    );
  }

  // 封印中は内容を見せない
  if (me.ura === "sealed" || me.ura === "locked") {
    return (
      <article className="ura-sealed">
        <h2>🔒 裏ステージ: {topic.ura.title}</h2>
        <p>この扉は固く封印されている。解放の条件:</p>
        <ul className="unlock-conditions">
          <li className={me.cleared ? "ok" : ""}>
            {me.cleared ? "✓" : "□"} このステージの本編(修行・試練・実戦・守護)をすべてクリアする
          </li>
          <li className={player.level >= topic.ura.requiredLevel ? "ok" : ""}>
            {player.level >= topic.ura.requiredLevel ? "✓" : "□"} Lv {topic.ura.requiredLevel} 以上になる(今は Lv{" "}
            {player.level})
          </li>
        </ul>
        <Link href={`/topics/${slug}`}>ステージの入口へ戻る</Link>
      </article>
    );
  }

  return (
    <article className="ura-page">
      <h2>裏ステージ: {topic.ura.title}</h2>
      <p className="muted">
        本編より難しい応用編です。フラグ1つで +{XP.uraFlag} EXP、すべて取ると制覇ボーナス +{XP.uraClear} EXP。
      </p>
      <Mdx source={await getMdx(topic, "ura")} />
      <FlagForm
        slug={slug}
        ura
        flags={topic.ura.flags.map((f) => ({ label: f.label, captured: me.progress.rows.has(`ura:flag:${f.id}`) }))}
      />
      {me.ura === "cleared" && <p className="done-badge">👑 裏ステージ制覇!</p>}
      <nav className="pager">
        <Link href={`/topics/${slug}`}>← ステージの入口へ</Link>
        <Link href="/">ワールドマップへ →</Link>
      </nav>
    </article>
  );
}
