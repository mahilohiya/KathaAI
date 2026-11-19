import type { GeneratePayload, StoryView } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001";

/** Status codes that are safe to retry (transient backend/gateway errors). */
const RETRYABLE_STATUSES = new Set([502, 503, 504]);
const MAX_ATTEMPTS = 3;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let lastError: Error = new Error("Request failed");

  for (let attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
    if (attempt > 0) {
      // Short fixed backoff: 1s, then 2s
      await new Promise((r) => setTimeout(r, 1000 * attempt));
    }

    let response: Response;
    try {
      response = await fetch(`${API_URL}${path}`, {
        ...init,
        headers: {
          "Content-Type": "application/json",
          ...(init?.headers ?? {}),
        },
      });
    } catch (networkErr) {
      // Network-level failure (backend not up yet, etc.) — retry
      lastError =
        networkErr instanceof Error
          ? networkErr
          : new Error("Network request failed");
      continue;
    }

    if (!response.ok) {
      if (RETRYABLE_STATUSES.has(response.status)) {
        // Transient server error — parse the message then retry
        const body = await response
          .json()
          .catch(() => ({ detail: "Service temporarily unavailable" }));
        lastError = new Error(body.detail ?? "Service temporarily unavailable");
        continue;
      }
      // Non-retryable error — surface immediately
      const body = await response
        .json()
        .catch(() => ({ detail: "Request failed" }));
      throw new Error(body.detail ?? "Request failed");
    }

    return response.json() as Promise<T>;
  }

  throw lastError;
}

export function generateStory(payload: GeneratePayload) {
  return request<StoryView>("/api/stories/generate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getStory(storyId: string) {
  return request<StoryView>(`/api/stories/${storyId}`);
}

export function choosePath(storyId: string, choiceId: string) {
  return request<StoryView>(`/api/stories/${storyId}/choose`, {
    method: "POST",
    body: JSON.stringify({ choice_id: choiceId }),
  });
}
