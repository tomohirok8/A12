import Link from "next/link";
import { notFound } from "next/navigation";
import { getTopic } from "@/lib/content";
import { steps } from "@/lib/curriculum";
import { getPlayer } from "@/lib/rpg";
import { StepTabs } from "./StepTabs";

export const dynamic = "force-dynamic";

export default async function TopicLayout({
  params,
  children,
}: {
  params: Promise<{ slug: string }>;
  children: React.ReactNode;
}) {
  const { slug } = await params;
  const topic = await getTopic(slug);
  if (!topic) notFound();
  const me = (await getPlayer()).topics.find((t) => t.topic.slug === slug)!;
  const p = me.progress;

  return (
    <>
      <p className="breadcrumb">
        <Link href="/">ワールドマップ</Link> / ステージ {topic.number}
      </p>
      <h1>{topic.title}</h1>
      {topic.owasp && <p className="muted">OWASP Top 10: {topic.owasp}</p>}
      <StepTabs
        slug={slug}
        steps={steps.map((s) => ({ ...s, done: p.done[s.id] }))}
        ura={topic.ura ? { locked: me.ura === "sealed" || me.ura === "locked", done: me.ura === "cleared" } : null}
      />
      {children}
    </>
  );
}
