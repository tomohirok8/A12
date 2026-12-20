import Link from "next/link";
import { notFound } from "next/navigation";
import { getTopic } from "@/lib/content";
import { steps } from "@/lib/curriculum";
import { topicProgress } from "@/lib/progress";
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
  const p = topicProgress(topic);

  return (
    <>
      <p className="breadcrumb">
        <Link href="/">カリキュラム</Link> / テーマ {topic.number}
      </p>
      <h1>{topic.title}</h1>
      {topic.owasp && <p className="muted">OWASP Top 10: {topic.owasp}</p>}
      <StepTabs slug={slug} steps={steps.map((s) => ({ ...s, done: p.done[s.id] }))} />
      {children}
    </>
  );
}
