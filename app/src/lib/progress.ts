import "server-only";
import type { StepId } from "./curriculum";
import type { Topic } from "./content";
import { getProgress, type ProgressRow } from "./db";

export type TopicProgress = {
  rows: Map<string, ProgressRow>;
  done: Record<StepId, boolean>;
  doneCount: number;
};

export function topicProgress(topic: Topic): TopicProgress {
  const rows = getProgress(topic.slug);
  const quiz = rows.get("quiz");
  const done: Record<StepId, boolean> = {
    explain: rows.has("explain"),
    quiz: quiz?.score != null && quiz.score >= topic.quizPassScore,
    lab: topic.flags.every((f) => rows.has(`flag:${f.id}`)),
    defense: rows.has("defense"),
  };
  return { rows, done, doneCount: Object.values(done).filter(Boolean).length };
}
