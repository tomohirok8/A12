"use client";

import { useState, useTransition } from "react";
import { gradeQuiz, type QuizResult } from "@/lib/actions";
import type { PublicQuizQuestion } from "@/lib/content";

export function Quiz({
  slug,
  questions,
  passScore,
}: {
  slug: string;
  questions: PublicQuizQuestion[];
  passScore: number;
}) {
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<QuizResult | null>(null);
  const [pending, startTransition] = useTransition();
  const allAnswered = questions.every((q) => answers[q.id] !== undefined);

  const submit = () =>
    startTransition(async () => {
      setResult(await gradeQuiz(slug, answers));
    });

  const retry = () => {
    setAnswers({});
    setResult(null);
    window.scrollTo({ top: 0 });
  };

  return (
    <div className="quiz">
      {result && (
        <div className={`quiz-summary ${result.passed ? "ok" : "ng"}`}>
          {questions.length} 問中 {result.results.filter((r) => r.correct).length} 問正解(
          {Math.round(result.score * 100)}%)—{" "}
          {result.passed ? "合格です!次は演習ラボに進みましょう。" : `合格ライン ${Math.round(passScore * 100)}% に届きませんでした。解説を読み直して再挑戦しましょう。`}
        </div>
      )}
      <ol>
        {questions.map((q) => {
          const r = result?.results.find((x) => x.id === q.id);
          return (
            <li key={q.id} className="quiz-question">
              <p className="quiz-text">{q.question}</p>
              <div className="choices">
                {q.choices.map((choice, i) => {
                  const state = r ? (i === r.answer ? "correct" : answers[q.id] === i ? "wrong" : "") : "";
                  return (
                    <label key={i} className={`choice ${state}`}>
                      <input
                        type="radio"
                        name={q.id}
                        checked={answers[q.id] === i}
                        disabled={!!result}
                        onChange={() => setAnswers((a) => ({ ...a, [q.id]: i }))}
                      />
                      {choice}
                    </label>
                  );
                })}
              </div>
              {r && (
                <p className={`explanation ${r.correct ? "ok" : "ng"}`}>
                  {r.correct ? "✓ 正解" : "✗ 不正解"}: {r.explanation}
                </p>
              )}
            </li>
          );
        })}
      </ol>
      {result ? (
        <button className="button secondary" onClick={retry}>
          もう一度解く
        </button>
      ) : (
        <button className="button" onClick={submit} disabled={!allAnswered || pending}>
          {pending ? "採点中…" : allAnswered ? "採点する" : "すべての問題に答えてください"}
        </button>
      )}
    </div>
  );
}
