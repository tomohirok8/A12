"use server";

import { createHash } from "node:crypto";
import { revalidatePath } from "next/cache";
import { getQuiz, getTopic } from "./content";
import { markDone, resetProgress, saveQuizScore } from "./db";

async function requireTopic(slug: string) {
  const topic = await getTopic(slug);
  if (!topic) throw new Error(`テーマが見つかりません: ${slug}`);
  return topic;
}

function refresh(slug: string) {
  revalidatePath("/");
  revalidatePath(`/topics/${slug}`, "layout");
}

export async function completeExplain(slug: string): Promise<void> {
  await requireTopic(slug);
  markDone(slug, "explain");
  refresh(slug);
}

export type QuizResult = {
  score: number;
  passed: boolean;
  results: { id: string; correct: boolean; answer: number; explanation: string }[];
};

/** 採点はサーバー側で行う(正解をブラウザに渡さないため) */
export async function gradeQuiz(slug: string, answers: Record<string, number>): Promise<QuizResult> {
  const topic = await requireTopic(slug);
  const questions = await getQuiz(topic);
  const results = questions.map((q) => ({
    id: q.id,
    correct: answers[q.id] === q.answer,
    answer: q.answer,
    explanation: q.explanation,
  }));
  const score = results.filter((r) => r.correct).length / questions.length;
  saveQuizScore(slug, score);
  refresh(slug);
  return { score, passed: score >= topic.quizPassScore, results };
}

export type FlagResult = { ok: boolean; message: string };

export async function submitFlag(slug: string, input: string): Promise<FlagResult> {
  const topic = await requireTopic(slug);
  const hash = createHash("sha256").update(input.trim()).digest("hex");
  const flag = topic.flags.find((f) => f.sha256 === hash);
  if (!flag) {
    return { ok: false, message: "フラグが違います。A12{...} の形の文字列をそのまま貼り付けてください。" };
  }
  markDone(slug, `flag:${flag.id}`);
  refresh(slug);
  return { ok: true, message: `正解!「${flag.label}」をクリアしました。` };
}

export async function completeDefense(slug: string): Promise<void> {
  await requireTopic(slug);
  markDone(slug, "defense");
  refresh(slug);
}

export async function resetTopic(slug: string): Promise<void> {
  await requireTopic(slug);
  resetProgress(slug);
  refresh(slug);
}
