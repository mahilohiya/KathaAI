"use client";

import { useState } from "react";
import { ApiError, getQuiz, submitQuiz } from "../lib/api";
import { scriptFont } from "../lib/script";
import type { Language, QuizView } from "../lib/types";

/** Optional comprehension quiz, generated after the story ends. */
export function Quiz({ storyId, language }: { storyId: string; language: Language }) {
  const [quiz, setQuiz] = useState<QuizView | null>(null);
  const [answers, setAnswers] = useState<(number | null)[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const font = scriptFont(language);

  async function start() {
    setLoading(true);
    setError("");
    try {
      const q = await getQuiz(storyId);
      setQuiz(q);
      setAnswers(q.submitted_answers ?? q.questions.map(() => null));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not make the quiz.");
    } finally {
      setLoading(false);
    }
  }

  async function submit() {
    if (!quiz || answers.some((a) => a === null)) return;
    setLoading(true);
    setError("");
    try {
      setQuiz(await submitQuiz(storyId, answers as number[]));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not check the answers.");
    } finally {
      setLoading(false);
    }
  }

  if (!quiz) {
    return (
      <div className="rounded-2xl bg-[#f4f8f1] p-5">
        <p className="font-semibold text-[#1f4d3a]">Quick quiz: how well did you follow the story?</p>
        {error ? <p role="alert" className="mt-2 text-sm text-[#9b2c2c]">{error}</p> : null}
        <button
          type="button"
          onClick={start}
          disabled={loading}
          className="mt-3 rounded-full bg-[#1f4d3a] px-5 py-2 text-sm text-white disabled:opacity-60"
        >
          {loading ? "Making questions…" : error ? "Try again" : "Start quiz"}
        </button>
      </div>
    );
  }

  const done = quiz.answered && quiz.correct_answers;

  return (
    <div className="rounded-2xl bg-[#f4f8f1] p-5">
      <p className="font-semibold text-[#1f4d3a]">
        {done ? `You got ${quiz.score} of ${quiz.questions.length} right!` : "Quiz time"}
      </p>
      <ol className="mt-4 grid gap-5">
        {quiz.questions.map((q, qi) => (
          <li key={qi}>
            <p lang={language} className={`text-lg text-[#3f2a20] ${font}`}>
              {qi + 1}. {q.question}
            </p>
            <div className="mt-2 grid gap-2">
              {q.options.map((option, oi) => {
                const chosen = answers[qi] === oi;
                const correct = done && quiz.correct_answers![qi] === oi;
                const wrong = done && chosen && !correct;
                return (
                  <button
                    type="button"
                    key={oi}
                    disabled={!!done || loading}
                    aria-pressed={chosen}
                    onClick={() => setAnswers((prev) => prev.map((a, i) => (i === qi ? oi : a)))}
                    className={`rounded-xl border px-4 py-2 text-left ${font} ${
                      correct
                        ? "border-[#1f4d3a] bg-[#dcefd9]"
                        : wrong
                          ? "border-[#9b2c2c] bg-[#fdecea]"
                          : chosen
                            ? "border-[#c45c26] bg-[#fbf0e4]"
                            : "border-[#e2c8ad] bg-white"
                    }`}
                  >
                    <span lang={language}>{option}</span>
                    {correct ? " ✓" : wrong ? " ✗" : ""}
                  </button>
                );
              })}
            </div>
          </li>
        ))}
      </ol>
      {error ? <p role="alert" className="mt-3 text-sm text-[#9b2c2c]">{error}</p> : null}
      {!done ? (
        <button
          type="button"
          onClick={submit}
          disabled={loading || answers.some((a) => a === null)}
          className="mt-4 rounded-full bg-[#1f4d3a] px-5 py-2 text-sm text-white disabled:opacity-50"
        >
          {loading ? "Checking…" : "Check answers"}
        </button>
      ) : null}
    </div>
  );
}
