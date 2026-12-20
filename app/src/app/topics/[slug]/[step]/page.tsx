import Link from "next/link";
import { notFound } from "next/navigation";
import { ActionButton } from "@/components/ActionButton";
import { FlagForm } from "@/components/FlagForm";
import { Mdx } from "@/components/Mdx";
import { Quiz } from "@/components/Quiz";
import { completeDefense, completeExplain } from "@/lib/actions";
import { getMdx, getQuiz, getTopic } from "@/lib/content";
import { isStepId, steps } from "@/lib/curriculum";
import { topicProgress } from "@/lib/progress";
import { XP } from "@/lib/rpg";

export default async function StepPage({ params }: { params: Promise<{ slug: string; step: string }> }) {
  const { slug, step } = await params;
  const topic = await getTopic(slug);
  if (!topic || !isStepId(step)) notFound();
  const p = topicProgress(topic);
  const index = steps.findIndex((s) => s.id === step);
  const prev = steps[index - 1];
  const next = steps[index + 1];

  let body: React.ReactNode;
  switch (step) {
    case "explain":
      body = (
        <>
          <Mdx source={await getMdx(topic, "explain")} />
          <ActionButton action={completeExplain.bind(null, slug)} done={p.done.explain} doneLabel="解説を読みました">
            読み終わった(+{XP.explain} EXP)
          </ActionButton>
        </>
      );
      break;
    case "quiz": {
      const questions = (await getQuiz(topic)).map(({ id, question, choices }) => ({ id, question, choices }));
      const best = p.rows.get("quiz")?.score;
      body = (
        <>
          <p>
            全 {questions.length} 問。正答率 {Math.round(topic.quizPassScore * 100)}% 以上で合格です。
            {best != null && ` これまでの最高点: ${Math.round(best * 100)}%`}
          </p>
          <Quiz slug={slug} questions={questions} passScore={topic.quizPassScore} boss={`${topic.title}の番人`} />
        </>
      );
      break;
    }
    case "lab":
      body = (
        <>
          <p className="muted">フラグ(宝箱)を1つ取るごとに +{XP.flag} EXP。</p>
          <Mdx source={await getMdx(topic, "lab")} />
          <FlagForm
            slug={slug}
            flags={topic.flags.map((f) => ({ label: f.label, captured: p.rows.has(`flag:${f.id}`) }))}
          />
        </>
      );
      break;
    case "defense":
      body = (
        <>
          <Mdx source={await getMdx(topic, "defense")} />
          <ActionButton
            action={completeDefense.bind(null, slug)}
            done={p.done.defense}
            doneLabel="防御を完了しました"
            confirmMessage="check_defense.py がすべて ✓ になったことを確認しましたか?"
          >
            防御チェックに合格した(+{XP.defense} EXP)
          </ActionButton>
        </>
      );
      break;
  }

  return (
    <article>
      {body}
      <nav className="pager">
        {prev ? <Link href={`/topics/${slug}/${prev.id}`}>← {prev.rpg}({prev.label})</Link> : <span />}
        {next ? (
          <Link href={`/topics/${slug}/${next.id}`}>{next.rpg}({next.label}) →</Link>
        ) : (
          <Link href={`/topics/${slug}`}>まとめへ →</Link>
        )}
      </nav>
    </article>
  );
}
