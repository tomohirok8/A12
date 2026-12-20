import Link from "next/link";
import { curriculum, steps } from "@/lib/curriculum";
import { listTopics } from "@/lib/content";
import { topicProgress } from "@/lib/progress";

export const dynamic = "force-dynamic";

export default async function Home() {
  const topics = await listTopics();

  return (
    <>
      <section className="hero">
        <h1>攻撃を知り、組織を守る</h1>
        <p>
          1つのテーマを「解説 → クイズ → 演習ラボ → 防御」の順に学びます。演習ラボはわざと脆弱に作ったアプリを Docker
          で手元(localhost)に起動して攻撃し、最後に自分で修正して攻撃を防ぎます。
        </p>
      </section>

      <h2>カリキュラム</h2>
      <ol className="curriculum">
        {curriculum.map((item) => {
          const topic = item.slug ? topics.find((t) => t.slug === item.slug) : undefined;
          if (!topic) {
            return (
              <li key={item.number} className="curriculum-item disabled">
                <span className="num">{item.number}</span>
                <span className="title">{item.title}</span>
                <span className="status">準備中</span>
              </li>
            );
          }
          const p = topicProgress(topic);
          return (
            <li key={item.number} className="curriculum-item">
              <span className="num">{item.number}</span>
              <Link href={`/topics/${topic.slug}`} className="title">
                {topic.title}
              </Link>
              <span className="steps-mini">
                {steps.map((s) => (
                  <span key={s.id} className={p.done[s.id] ? "dot done" : "dot"} title={s.label} />
                ))}
              </span>
              <span className="status">
                {p.doneCount === steps.length ? "✓ 修了" : `${p.doneCount}/${steps.length}`}
              </span>
            </li>
          );
        })}
      </ol>
    </>
  );
}
