"use client";

import { useState, useTransition } from "react";
import { gradeQuiz, type QuizResult } from "@/lib/actions";
import type { PublicQuizQuestion } from "@/lib/content";
import { emitReward } from "./reward";

export function Quiz({
  slug,
  questions,
  passScore,
  boss,
}: {
  slug: string;
  questions: PublicQuizQuestion[];
  passScore: number;
  /** 試練の相手の名前 */
  boss: string;
}) {
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<QuizResult | null>(null);
  const [pending, startTransition] = useTransition();
  const allAnswered = questions.every((q) => answers[q.id] !== undefined);

  const submit = () =>
    startTransition(async () => {
      const r = await gradeQuiz(slug, answers);
      setResult(r);
      emitReward(r.reward);
    });

  const retry = () => {
    setAnswers({});
    setResult(null);
    window.scrollTo({ top: 0 });
  };

  // 1問正解するごとに番人へダメージ。合格ラインに届けば撃破
  const correct = result?.results.filter((r) => r.correct).length ?? 0;
  const hp = result ? (result.passed ? 0 : Math.max(5, Math.round((1 - correct / questions.length) * 100))) : 100;

  return (
    <div className="quiz">
      <div className={`boss ${result ? (result.passed ? "defeated" : "survived") : ""}`}>
        <div className="boss-name">
          <span className="boss-icon" aria-hidden>
            {result?.passed ? "💥" : "👾"}
          </span>
          {boss}
          {result && (
            <span className="boss-damage">
              {result.passed ? " を倒した!" : ` に ${correct} 回の攻撃が命中…まだ倒れない`}
            </span>
          )}
        </div>
        <div className="hp-bar" title={`HP ${hp}%`}>
          <div className="hp-fill" style={{ width: `${hp}%` }} />
        </div>
        {!result && <p className="muted">1問正解するごとに攻撃が命中します。正答率 {Math.round(passScore * 100)}% 以上で撃破です。</p>}
      </div>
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
