"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { ApiError, generateStory } from "../lib/api";
import { saveReader, savedReader, scriptFont } from "../lib/script";
import { LANGUAGE_LABELS, type AgeGroup, type Language } from "../lib/types";

const THEMES = ["Friendship", "Jungle", "Festivals", "Animals", "School", "Ocean", "Space"];
const CHARACTERS = ["Golu", "Meena", "Chintu", "Rani", "Ara"];
const LANGUAGES: Language[] = ["hi", "kn", "ta"];

export function StorySetup() {
  const router = useRouter();
  const [language, setLanguage] = useState<Language>("hi");
  const [ageGroup, setAgeGroup] = useState<AgeGroup>("6-8");
  const [theme, setTheme] = useState("Jungle");
  const [character, setCharacter] = useState("Golu");
  const [interests, setInterests] = useState("animals and friendship");
  const [readerName, setReaderName] = useState("");
  const [error, setError] = useState("");
  const [canRetry, setCanRetry] = useState(false);
  const [loading, setLoading] = useState(false);

  // Remember who is reading on this device (shown on the parent dashboard).
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- read once from localStorage after mount
    setReaderName(savedReader());
  }, []);

  function validate(): string | null {
    if (!theme.trim()) return "Pick or type a theme.";
    if (!character.trim()) return "Give the story a main character.";
    if (theme.length > 80 || character.length > 80) return "Theme and character must be under 80 characters.";
    if (interests.length > 300) return "Interests must be under 300 characters.";
    return null;
  }

  async function onSubmit(event?: FormEvent) {
    event?.preventDefault();
    const problem = validate();
    if (problem) {
      setError(problem);
      setCanRetry(false);
      return;
    }
    setError("");
    setLoading(true);
    saveReader(readerName.trim());
    try {
      const story = await generateStory({
        language,
        age_group: ageGroup,
        theme: theme.trim(),
        character: character.trim(),
        interests: interests.trim(),
        reader_name: readerName.trim(),
      });
      router.push(`/story/${story.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create the story.");
      setCanRetry(err instanceof ApiError && err.retryable);
      setLoading(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="grid gap-6">
      <fieldset className="grid gap-2">
        <legend className="mb-2 text-sm font-semibold tracking-wide text-[#6b3a2a]">Story language</legend>
        <div className="flex flex-wrap gap-3">
          {LANGUAGES.map((code) => (
            <button
              type="button"
              key={code}
              aria-pressed={language === code}
              onClick={() => setLanguage(code)}
              className={`rounded-full px-4 py-2 text-sm font-medium ${
                language === code ? "bg-[#c45c26] text-white" : "bg-[#f4e6d4] text-[#4b2e22]"
              }`}
            >
              {LANGUAGE_LABELS[code].english}{" "}
              <span lang={code} className={scriptFont(code)}>
                ({LANGUAGE_LABELS[code].native})
              </span>
            </button>
          ))}
        </div>
      </fieldset>

      <label className="grid gap-2">
        <span className="text-sm font-semibold text-[#6b3a2a]">Age group</span>
        <select
          value={ageGroup}
          onChange={(event) => setAgeGroup(event.target.value as AgeGroup)}
          className="rounded-2xl border border-[#e2c8ad] bg-white px-4 py-3"
        >
          <option value="3-5">3–5 years</option>
          <option value="6-8">6–8 years</option>
          <option value="9-10">9–10 years</option>
        </select>
      </label>

      <fieldset className="grid gap-2">
        <legend className="mb-2 text-sm font-semibold text-[#6b3a2a]">Theme</legend>
        <div className="flex flex-wrap gap-2">
          {THEMES.map((item) => (
            <button
              type="button"
              key={item}
              aria-pressed={theme === item}
              onClick={() => setTheme(item)}
              className={`rounded-full px-4 py-2 text-sm ${
                theme === item ? "bg-[#1f4d3a] text-white" : "bg-[#f4e6d4] text-[#4b2e22]"
              }`}
            >
              {item}
            </button>
          ))}
        </div>
        <input
          value={theme}
          maxLength={80}
          onChange={(e) => setTheme(e.target.value)}
          placeholder="Or type your own theme…"
          aria-label="Custom theme"
          className="rounded-2xl border border-[#e2c8ad] bg-white px-4 py-3 text-sm"
        />
      </fieldset>

      <label className="grid gap-2">
        <span className="text-sm font-semibold text-[#6b3a2a]">Main character</span>
        <input
          value={character}
          maxLength={80}
          onChange={(event) => setCharacter(event.target.value)}
          list="characters"
          className="rounded-2xl border border-[#e2c8ad] bg-white px-4 py-3"
        />
        <datalist id="characters">
          {CHARACTERS.map((name) => (
            <option key={name} value={name} />
          ))}
        </datalist>
      </label>

      <label className="grid gap-2">
        <span className="text-sm font-semibold text-[#6b3a2a]">Interests</span>
        <input
          value={interests}
          maxLength={300}
          onChange={(event) => setInterests(event.target.value)}
          className="rounded-2xl border border-[#e2c8ad] bg-white px-4 py-3"
        />
      </label>

      <label className="grid gap-2">
        <span className="text-sm font-semibold text-[#6b3a2a]">
          Reader&apos;s name <span className="font-normal text-[#8a6a52]">(optional, for the parent dashboard)</span>
        </span>
        <input
          value={readerName}
          maxLength={40}
          onChange={(event) => setReaderName(event.target.value)}
          placeholder="e.g. Aarav"
          className="rounded-2xl border border-[#e2c8ad] bg-white px-4 py-3"
        />
      </label>

      {error ? (
        <div role="alert" className="rounded-2xl bg-[#fdecea] px-4 py-3 text-sm text-[#9b2c2c]">
          <p>{error}</p>
          {canRetry ? (
            <button type="button" onClick={() => onSubmit()} className="mt-2 font-semibold underline">
              Try again
            </button>
          ) : null}
        </div>
      ) : null}

      <button
        type="submit"
        disabled={loading}
        className="rounded-full bg-[#c45c26] px-6 py-3 text-base font-semibold text-white disabled:opacity-60"
      >
        {loading ? "Creating your story… (this can take a few seconds)" : "Create story"}
      </button>
    </form>
  );
}
