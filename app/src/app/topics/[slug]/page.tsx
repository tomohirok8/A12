import Link from "next/link";
import { notFound } from "next/navigation";
import { ActionButton } from "@/components/ActionButton";
import { resetTopic } from "@/lib/actions";
import { getTopic } from "@/lib/content";
import { steps } from "@/lib/curriculum";
import { topicProgress } from "@/lib/progress";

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
  const p = topicProgress(topic);
  const next = steps.find((s) => !p.done[s.id]);

  return (
    <>
      <p className="lead">{topic.summary}</p>
      <ol className="overview-steps">
        {steps.map((s) => (
          <li key={s.id} className={p.done[s.id] ? "done" : ""}>
            <Link href={`/topics/${slug}/${s.id}`}>{s.label}</Link>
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
        <p className="done-badge">🎉 このテーマを修了しました!</p>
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
