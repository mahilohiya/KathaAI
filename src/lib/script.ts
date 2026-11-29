import type { Language } from "./types";

/** Tailwind classes for text written in a story language. */
export function scriptFont(language: Language) {
  return language === "kn"
    ? "font-[family-name:var(--font-kannada)]"
    : "font-[family-name:var(--font-hindi)]";
}

export const READER_KEY = "kathaai.reader";

export function savedReader(): string {
  try {
    return localStorage.getItem(READER_KEY) ?? "";
  } catch {
    return "";
  }
}

export function saveReader(name: string) {
  try {
    if (name) localStorage.setItem(READER_KEY, name);
    else localStorage.removeItem(READER_KEY);
  } catch {
    // storage unavailable (private mode): the name is still sent with the story
  }
}
