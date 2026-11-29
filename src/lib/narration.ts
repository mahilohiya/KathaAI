import { synthesizeSpeech } from "./api";
import type { Language } from "./types";

/**
 * Story narration. Uses Sarvam (natural Indian voices) when the backend has a
 * SARVAM_API_KEY, and falls back to the browser's built-in voice otherwise or
 * if Sarvam fails.
 */

const BROWSER_LANG: Record<Language, string> = { hi: "hi-IN", kn: "kn-IN" };

let currentAudio: HTMLAudioElement | null = null;
let finishCurrent: (() => void) | null = null; // resolves a paused clip's promise
let playToken = 0;

export type NarrationSource = "sarvam" | "browser";

export function stopSpeaking() {
  playToken++;
  if (currentAudio) {
    currentAudio.pause();
    currentAudio = null;
  }
  finishCurrent?.();
  finishCurrent = null;
  if (typeof window !== "undefined" && window.speechSynthesis) {
    window.speechSynthesis.cancel();
  }
}

export function browserVoiceAvailable(language: Language) {
  if (typeof window === "undefined" || !window.speechSynthesis) return false;
  const prefix = language.toLowerCase();
  return window.speechSynthesis.getVoices().some((v) => v.lang.toLowerCase().startsWith(prefix));
}

function speakWithBrowser(text: string, language: Language, onEnd?: () => void) {
  if (typeof window === "undefined" || !window.speechSynthesis) {
    onEnd?.();
    return;
  }
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = BROWSER_LANG[language];
  utterance.rate = 0.92;
  const voice = window.speechSynthesis
    .getVoices()
    .find((v) => v.lang.toLowerCase().startsWith(language));
  if (voice) utterance.voice = voice;
  utterance.onend = () => onEnd?.();
  utterance.onerror = () => onEnd?.();
  window.speechSynthesis.speak(utterance);
}

async function playChunks(audios: string[], mime: string, token: number) {
  for (const base64 of audios) {
    if (token !== playToken) return;
    const audio = new Audio(`data:${mime};base64,${base64}`);
    currentAudio = audio;
    await new Promise<void>((resolve, reject) => {
      finishCurrent = resolve;
      audio.onended = () => resolve();
      audio.onerror = () => reject(new Error("Audio playback failed"));
      audio.play().catch(reject);
    });
  }
}

/** Narrate text. Resolves with the source used once playback has finished. */
export async function narrate(
  text: string,
  language: Language,
  preferSarvam: boolean,
): Promise<NarrationSource> {
  stopSpeaking();
  const token = playToken;
  if (preferSarvam) {
    try {
      const { audios, mime_type } = await synthesizeSpeech(text, language);
      if (token !== playToken) return "sarvam"; // stopped while loading
      await playChunks(audios, mime_type, token);
      return "sarvam";
    } catch {
      if (token !== playToken) return "sarvam";
      // fall through to the browser voice
    }
  }
  await new Promise<void>((resolve) => speakWithBrowser(text, language, resolve));
  return "browser";
}
