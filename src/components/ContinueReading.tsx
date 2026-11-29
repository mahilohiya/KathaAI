"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getHealth, listStories } from "../lib/api";
import { savedReader, scriptFont } from "../lib/script";
import type { StorySummary } from "../lib/types";

/** Recent stories for this device's reader, so a child can pick up where they left off. */
export function ContinueReading() {
  const [stories, setStories] = useState<StorySummary[] | null>(null);
  const [storage, setStorage] = useState<"memory" | "supabase" | null>(null);
  const [reader, setReader] = useState("");

  useEffect(() => {
    const name = savedReader();
    // eslint-disable-next-line react-hooks/set-state-in-effect -- read once from localStorage after mount
    setReader(name);
    listStories(name || undefined, 5).then(setStories).catch(() => setStories([]));
    getHealth().then((h) => setStorage(h.storage)).catch(() => undefined);
  }, []);

  if (!stories || stories.length === 0) {
    return storage === "memory" ? (
      <p className="mt-8 text-xs text-[#8a6a52]">
        Stories are kept in memory until the server restarts. Connect Supabase to save them.
      </p>
    ) : null;
  }

  return (
    <div className="mt-10">
      <h2 className="text-sm font-semibold uppercase tracking-[0.2em] text-[#c45c26]">
        {reader ? `${reader}'s stories` : "Recent stories"}
      </h2>
      <ul className="mt-3 grid gap-2">
        {stories.map((s) => (
          <li key={s.id}>
            <Link
              href={`/story/${s.id}`}
              className="flex items-center justify-between gap-3 rounded-2xl bg-white/80 px-4 py-3 hover:bg-white"
            >
              <span lang={s.language} className={`text-[#4b2e22] ${scriptFont(s.language)}`}>
                {s.title}
              </span>
              <span className="shrink-0 text-xs text-[#8a6a52]">
                {s.is_complete ? "Finished ✓" : `Continue · scene ${s.scene_index}/${s.max_scenes}`}
              </span>
            </Link>
          </li>
        ))}
      </ul>
      <Link href="/parent" className="mt-3 inline-block text-sm text-[#c45c26] underline">
        Parent dashboard →
      </Link>
    </div>
  );
}
