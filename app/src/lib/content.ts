import "server-only";
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

/** リポジトリ直下の content/topics */
const TOPICS_DIR = path.join(process.cwd(), "..", "content", "topics");

export type FlagDef = { id: string; label: string; sha256: string };

export type Topic = {
  slug: string;
  number: number;
  title: string;
  summary: string;
  owasp?: string;
  lab: { url: string; service: string; dir: string };
  flags: FlagDef[];
  quizPassScore: number;
  dir: string;
};

export type QuizQuestion = {
  id: string;
  question: string;
  choices: string[];
  answer: number;
  explanation: string;
};

/** クライアントに渡すクイズ(正解と解説は含めない) */
export type PublicQuizQuestion = Pick<QuizQuestion, "id" | "question" | "choices">;

export async function listTopics(): Promise<Topic[]> {
  const dirs = await readdir(TOPICS_DIR, { withFileTypes: true });
  const topics = await Promise.all(
    dirs
      .filter((d) => d.isDirectory())
      .map(async (d) => {
        const json = await readFile(path.join(TOPICS_DIR, d.name, "topic.json"), "utf8");
        return { ...(JSON.parse(json) as Omit<Topic, "dir">), dir: d.name };
      }),
  );
  return topics.sort((a, b) => a.number - b.number);
}

export async function getTopic(slug: string): Promise<Topic | undefined> {
  return (await listTopics()).find((t) => t.slug === slug);
}

export async function getMdx(topic: Topic, name: "explain" | "lab" | "defense"): Promise<string> {
  return readFile(path.join(TOPICS_DIR, topic.dir, `${name}.mdx`), "utf8");
}

export async function getQuiz(topic: Topic): Promise<QuizQuestion[]> {
  const json = await readFile(path.join(TOPICS_DIR, topic.dir, "quiz.json"), "utf8");
  return (JSON.parse(json) as { questions: QuizQuestion[] }).questions;
}
