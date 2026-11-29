"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { deleteStory, getDashboard } from "../lib/api";
import { scriptFont } from "../lib/script";
import { LANGUAGE_LABELS, type DashboardStats, type Language } from "../lib/types";

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-2xl bg-white/90 p-4">
      <p className="text-xs uppercase tracking-[0.15em] text-[#8a6a52]">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-[#4b2e22]">{value}</p>
    </div>
  );
}

export function ParentDashboard() {
  const [reader, setReader] = useState("");
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState("");
  const [deletingId, setDeletingId] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getDashboard(reader || undefined)
      .then((s) => {
        if (cancelled) return;
        setStats(s);
        setError("");
      })
      .catch((err: unknown) => !cancelled && setError(err instanceof Error ? err.message : "Could not load the dashboard."));
    return () => {
      cancelled = true;
    };
  }, [reader]);

  async function handleDelete(id: string, title: string) {
    if (!window.confirm(`Are you sure you want to delete "${title}"?`)) {
      return;
    }
    setDeletingId(id);
    setError("");
    try {
      await deleteStory(id);
      const updated = await getDashboard(reader || undefined);
      setStats(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete the story.");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="grid gap-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm uppercase tracking-[0.25em] text-[#c45c26]">KathaAI</p>
          <h1 className="mt-2 font-[family-name:var(--font-display)] text-4xl text-[#4b2e22]">Parent dashboard</h1>
          <p className="mt-2 text-[#6b3a2a]">What your child read, the choices they made, and how they did on the quizzes.</p>
        </div>
        <Link href="/" className="rounded-full bg-[#c45c26] px-5 py-2 text-white">
          New story
        </Link>
      </header>

      {stats && stats.readers.length > 0 ? (
        <label className="grid max-w-xs gap-2">
          <span className="text-sm font-semibold text-[#6b3a2a]">Reader</span>
          <select
            value={reader}
            onChange={(e) => setReader(e.target.value)}
            className="rounded-2xl border border-[#e2c8ad] bg-white px-4 py-3"
          >
            <option value="">All readers</option>
            {stats.readers.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
      ) : null}

      {error ? <p role="alert" className="text-[#9b2c2c]">{error}</p> : null}
      {!stats && !error ? <p className="text-[#6b3a2a]">Loading…</p> : null}

      {stats ? (
        <>
          <section className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <Stat label="Stories" value={stats.total_stories} />
            <Stat label="Finished" value={stats.completed_stories} />
            <Stat label="Scenes read" value={stats.scenes_read} />
            <Stat label="Quizzes" value={stats.quizzes_taken} />
            <Stat label="Quiz average" value={stats.average_quiz_percent === null ? "—" : `${stats.average_quiz_percent}%`} />
            <Stat label="Favourite theme" value={stats.favourite_theme ?? "—"} />
          </section>

          {Object.keys(stats.by_language).length ? (
            <p className="text-sm text-[#6b3a2a]">
              Languages:{" "}
              {Object.entries(stats.by_language)
                .map(([code, n]) => `${LANGUAGE_LABELS[code as Language]?.english ?? code} ${n}`)
                .join(" · ")}
            </p>
          ) : null}

          <section className="grid gap-3">
            <h2 className="text-lg font-semibold text-[#4b2e22]">Stories</h2>
            {stats.stories.length === 0 ? (
              <p className="text-[#6b3a2a]">No stories yet.</p>
            ) : (
              stats.stories.map((s) => (
                <article key={s.id} className="rounded-2xl bg-[#fffaf3] p-5 shadow-sm">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <Link
                      href={`/story/${s.id}`}
                      lang={s.language}
                      className={`text-xl text-[#4b2e22] hover:underline ${scriptFont(s.language)}`}
                    >
                      {s.title}
                    </Link>
                    <div className="flex items-center gap-3">
                      <span className="text-xs text-[#8a6a52]">{new Date(s.updated_at).toLocaleString()}</span>
                      <button
                        type="button"
                        onClick={() => handleDelete(s.id, s.title)}
                        disabled={deletingId === s.id}
                        className="rounded-full border border-[#e2c8ad] px-3 py-1 text-xs font-medium text-[#9b2c2c] hover:bg-[#fff0ed] disabled:opacity-50 transition-colors"
                        title="Delete this story"
                      >
                        {deletingId === s.id ? "Deleting…" : "Delete"}
                      </button>
                    </div>
                  </div>
                  <p className="mt-1 text-sm text-[#8a6a52]">
                    {s.reader_name || "Unnamed reader"} · {LANGUAGE_LABELS[s.language].english} · ages {s.age_group} ·{" "}
                    {s.theme} · {s.character}
                  </p>
                  <p className="mt-2 text-sm">
                    <span className={s.is_complete ? "text-[#1f4d3a]" : "text-[#c45c26]"}>
                      {s.is_complete ? "Finished" : `In progress (scene ${s.scene_index} of ${s.max_scenes})`}
                    </span>
                    {s.quiz_score !== null && s.quiz_total ? (
                      <span className="ml-3 text-[#4b2e22]">
                        Quiz: {s.quiz_score}/{s.quiz_total}
                      </span>
                    ) : null}
                  </p>
                  {s.choices_made.length ? (
                    <ol className="mt-3 list-decimal pl-5 text-sm text-[#6b3a2a]">
                      {s.choices_made.map((c, i) => (
                        <li key={i} lang={s.language} className={scriptFont(s.language)}>
                          {c}
                        </li>
                      ))}
                    </ol>
                  ) : null}
                </article>
              ))
            )}
          </section>
        </>
      ) : null}
    </div>
  );
}
