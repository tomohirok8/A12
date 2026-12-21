"use server";

import { createHash } from "node:crypto";
import { revalidatePath } from "next/cache";
import { getQuiz, getTopic, type FlagDef } from "./content";
import { markDone, resetAllProgress, resetProgress, saveQuizScore } from "./db";
import { diffReward, getPlayer, type Reward } from "./rpg";

async function requireTopic(slug: string) {
  const topic = await getTopic(slug);
  if (!topic) throw new Error(`テーマが見つかりません: ${slug}`);
  return topic;
}

function refresh() {
  // 画面上部のレベル表示はすべてのページにあるので、全体を再描画する
  revalidatePath("/", "layout");
}

/** 進捗を変える処理 fn の前後でプレイヤーの状態を比べ、獲得した経験値などを返す */
async function withReward(fn: () => void): Promise<Reward> {
  const before = await getPlayer();
  fn();
  const after = await getPlayer();
  refresh();
  return diffReward(before, after);
}

export async function completeExplain(slug: string): Promise<Reward> {
  await requireTopic(slug);
  return withReward(() => markDone(slug, "explain"));
}

export type QuizResult = {
  score: number;
  passed: boolean;
  results: { id: string; correct: boolean; answer: number; explanation: string }[];
  reward: Reward;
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
  const reward = await withReward(() => saveQuizScore(slug, score));
  return { score, passed: score >= topic.quizPassScore, results, reward };
}

export type FlagResult = { ok: boolean; message: string; reward?: Reward };

function findFlag(flags: FlagDef[], input: string): FlagDef | undefined {
  const hash = createHash("sha256").update(input.trim()).digest("hex");
  return flags.find((f) => f.sha256 === hash);
}

const WRONG_FLAG = "フラグが違います。A12{...} の形の文字列をそのまま貼り付けてください。";

export async function submitFlag(slug: string, input: string): Promise<FlagResult> {
  const topic = await requireTopic(slug);
  const flag = findFlag(topic.flags, input);
  if (!flag) return { ok: false, message: WRONG_FLAG };
  const reward = await withReward(() => markDone(slug, `flag:${flag.id}`));
  return { ok: true, message: `正解!「${flag.label}」をクリアしました。`, reward };
}

export async function submitUraFlag(slug: string, input: string): Promise<FlagResult> {
  const topic = await requireTopic(slug);
  if (!topic.ura) return { ok: false, message: "このテーマには裏ステージがありません。" };
  // 解放条件はサーバー側でも確かめる
  const me = (await getPlayer()).topics.find((t) => t.topic.slug === slug)!;
  if (me.ura === "sealed" || me.ura === "locked") {
    return { ok: false, message: "裏ステージはまだ封印されています。" };
  }
  const flag = findFlag(topic.ura.flags, input);
  if (!flag) return { ok: false, message: WRONG_FLAG };
  const reward = await withReward(() => markDone(slug, `ura:flag:${flag.id}`));
  return { ok: true, message: `正解!「${flag.label}」を突破しました。`, reward };
}

export async function completeDefense(slug: string): Promise<Reward> {
  await requireTopic(slug);
  return withReward(() => markDone(slug, "defense"));
}

export async function resetTopic(slug: string): Promise<void> {
  await requireTopic(slug);
  resetProgress(slug);
  refresh();
}

/** セーブデータ(全テーマの進捗)を完全に消す。レベルは 1 に戻る。 */
export async function resetAll(): Promise<void> {
  resetAllProgress();
  refresh();
}
