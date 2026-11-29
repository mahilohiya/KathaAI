"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError, choosePath, getHealth, getStory } from "../lib/api";
import { narrate, stopSpeaking } from "../lib/narration";
import { scriptFont } from "../lib/script";
import { LANGUAGE_LABELS, type StoryView } from "../lib/types";
import { Quiz } from "./Quiz";

const ENDING_MESSAGE = {
  hi: "समाप्त — कहानी पूरी हुई!",
  kn: "ಮುಗಿಯಿತು — ಕಥೆ ಪೂರ್ಣವಾಯಿತು!",
  ta: "முடிந்தது — கதை நிறைவடைந்தது!",
};

export function StoryReader({ storyId }: { storyId: string }) {
  const [story, setStory] = useState<StoryView | null>(null);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState<{ message: string; retryChoiceId?: string } | null>(null);
  const [loading, setLoading] = useState(false);
  const [activeChoiceId, setActiveChoiceId] = useState<string | null>(null);
  const [backendTts, setBackendTts] = useState(true);
  const [ttsType, setTtsType] = useState<"sarvam" | "google" | "browser">("google");
  const [speaking, setSpeaking] = useState(false);
  const [showHistory, setShowHistory] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getStory(storyId)
      .then((s) => !cancelled && setStory(s))
      .catch((err: unknown) => {
        if (cancelled) return;
        setLoadError(
          err instanceof ApiError && err.status === 404
            ? "We couldn't find this story. It may have been created before the server restarted."
            : err instanceof Error
              ? err.message
              : "Story not found",
        );
      });
    getHealth()
      .then((h) => {
        if (!cancelled) {
          setBackendTts(h.tts === "sarvam" || h.tts === "google");
          setTtsType(h.tts);
        }
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
      stopSpeaking();
    };
  }, [storyId]);

  async function onChoose(choiceId: string) {
    if (!story || loading) return;
    setLoading(true);
    setActiveChoiceId(choiceId);
    setError(null);
    stopSpeaking();
    setSpeaking(false);
    try {
      setStory(await choosePath(story.id, choiceId, story.scene_index));
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        // Already moved on (double click or another tab): show the latest scene.
        setStory(await getStory(story.id).catch(() => story));
      } else {
        setError({
          message: err instanceof Error ? err.message : "Choice failed",
          retryChoiceId: err instanceof ApiError && err.retryable ? choiceId : undefined,
        });
      }
    } finally {
      setLoading(false);
      setActiveChoiceId(null);
    }
  }

  async function onListen() {
    if (!story) return;
    if (speaking) {
      stopSpeaking();
      setSpeaking(false);
      return;
    }
    setSpeaking(true);
    try {
      await narrate(story.node.text, story.language, backendTts);
    } finally {
      setSpeaking(false);
    }
  }

  if (loadError && !story) {
    return (
      <div className="rounded-3xl bg-white/90 p-8 shadow-sm">
        <p className="text-[#9b2c2c]">{loadError}</p>
        <Link href="/" className="mt-4 inline-block text-[#c45c26] underline">
          Start a new story
        </Link>
      </div>
    );
  }

  if (!story) {
    return (
      <div className="animate-pulse rounded-[2rem] bg-[#fffaf3] p-8" aria-busy="true">
        <div className="h-4 w-24 rounded bg-[#ead9c4]" />
        <div className="mt-4 h-8 w-2/3 rounded bg-[#ead9c4]" />
        <div className="mt-8 h-24 rounded bg-[#f4e6d4]" />
        <p className="sr-only">Loading your story…</p>
      </div>
    );
  }

  const font = scriptFont(story.language);
  const progress = Math.round((story.scene_index / story.max_scenes) * 100);

  return (
    <article className="rounded-[2rem] bg-[#fffaf3] p-8 shadow-[0_20px_50px_rgba(91,48,22,0.08)]">
      <div className="flex items-center justify-between gap-4">
        <p className="text-sm uppercase tracking-[0.2em] text-[#c45c26]">
          Scene {story.scene_index} of {story.max_scenes}
        </p>
        <Link href="/" className="text-sm text-[#8a6a52] underline">
          New story
        </Link>
      </div>
      <div
        className="mt-3 h-2 overflow-hidden rounded-full bg-[#f1e2cf]"
        role="progressbar"
        aria-valuenow={story.scene_index}
        aria-valuemin={1}
        aria-valuemax={story.max_scenes}
      >
        <div className="h-full rounded-full bg-[#1f4d3a] transition-all" style={{ width: `${progress}%` }} />
      </div>

      <h1 lang={story.language} className={`mt-5 text-3xl text-[#4b2e22] ${font}`}>
        {story.title}
      </h1>
      <p className="mt-2 text-sm text-[#8a6a52]">
        {story.character} · {story.theme} · ages {story.age_group} · {LANGUAGE_LABELS[story.language].english}
        {story.reader_name ? ` · read by ${story.reader_name}` : ""}
      </p>

      {story.history.length > 0 ? (
        <div className="mt-6">
          <button
            type="button"
            onClick={() => setShowHistory((v) => !v)}
            aria-expanded={showHistory}
            className="text-sm font-semibold text-[#6b3a2a] underline"
          >
            {showHistory ? "Hide" : "Show"} the story so far ({story.history.length} scene
            {story.history.length > 1 ? "s" : ""})
          </button>
          {showHistory ? (
            <ol className="mt-3 grid gap-3 border-l-2 border-[#ead9c4] pl-4">
              {story.history.map((scene) => (
                <li key={scene.scene_index} lang={story.language} className={`text-base leading-relaxed text-[#6b3a2a] ${font}`}>
                  {scene.text}
                  {scene.chosen_text ? (
                    <span className="mt-1 block text-sm text-[#1f4d3a]">→ {scene.chosen_text}</span>
                  ) : null}
                </li>
              ))}
            </ol>
          ) : null}
        </div>
      ) : null}

      <p
        lang={story.language}
        className={`mt-8 text-2xl leading-relaxed text-[#3f2a20] transition-opacity ${font} ${loading ? "opacity-50" : ""}`}
      >
        {story.node.text}
      </p>

      <div className="mt-6 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={onListen}
          className="rounded-full bg-[#1f4d3a] px-5 py-2 text-sm text-white"
        >
          {speaking ? "■ Stop" : "▶ Listen"}
        </button>
        <span className="text-xs text-[#8a6a52]">
          {ttsType === "sarvam"
            ? "Voice: Sarvam AI"
            : ttsType === "google"
              ? "Voice: KathaAI Narration"
              : "Voice: your browser"}
        </span>
      </div>

      {error ? (
        <div role="alert" className="mt-6 rounded-2xl bg-[#fdecea] px-4 py-3 text-sm text-[#9b2c2c]">
          <p>{error.message}</p>
          {error.retryChoiceId ? (
            <button
              type="button"
              onClick={() => onChoose(error.retryChoiceId!)}
              className="mt-2 font-semibold underline"
            >
              Try again
            </button>
          ) : null}
        </div>
      ) : null}

      {story.is_complete ? (
        <div className="mt-8 grid gap-4">
          <p lang={story.language} className={`text-xl text-[#1f4d3a] ${font}`}>
            {ENDING_MESSAGE[story.language]}
          </p>
          <Quiz storyId={story.id} language={story.language} />
          <div className="flex flex-wrap gap-4">
            <Link href="/" className="rounded-full bg-[#c45c26] px-5 py-2 text-white">
              Create another story
            </Link>
            <Link href="/parent" className="rounded-full bg-[#ead9c4] px-5 py-2 text-[#4b2e22]">
              Parent dashboard
            </Link>
          </div>
        </div>
      ) : (
        <div className="mt-8 grid gap-3">
          <p className="text-sm font-semibold text-[#6b3a2a]" aria-live="polite">
            {loading ? "Writing the next scene…" : "What happens next?"}
          </p>
          {story.node.choices.map((choice) => (
            <button
              key={choice.id}
              type="button"
              disabled={loading}
              onClick={() => onChoose(choice.id)}
              className={`rounded-2xl border px-5 py-4 text-left text-lg transition-all ${font} ${
                activeChoiceId === choice.id
                  ? "animate-pulse border-[#c45c26] bg-[#fbf0e4] text-[#c45c26] shadow-sm"
                  : "border-[#e2c8ad] bg-white text-[#4b2e22] hover:border-[#c45c26] disabled:opacity-50"
              }`}
            >
              <span lang={story.language}>{choice.text}</span>
              {activeChoiceId === choice.id && <span className="ml-2 text-sm">⏳</span>}
            </button>
          ))}
        </div>
      )}
    </article>
  );
}
