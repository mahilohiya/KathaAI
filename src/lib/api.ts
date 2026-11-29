import type {
  DashboardStats,
  GeneratePayload,
  Health,
  Language,
  QuizView,
  StorySummary,
  StoryView,
} from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001";

/** An error from the KathaAI API, with its HTTP status (0 = backend unreachable). */
export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
    this.name = "ApiError";
  }
  /** Temporary problems the child can simply retry. */
  get retryable() {
    return this.status === 0 || this.status === 502 || this.status === 503 || this.status === 504;
  }
}

const GET_ATTEMPTS = 3;

/**
 * The backend already retries Gemini, so POSTs are not retried here (a retry
 * would wait up to three more Gemini rounds and could create duplicate
 * stories). Only GETs are retried, and only when the backend is unreachable.
 */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const attempts = !init?.method || init.method === "GET" ? GET_ATTEMPTS : 1;
  const lastError = new ApiError("Could not reach the KathaAI server. Is the backend running on port 8001?", 0);

  for (let attempt = 0; attempt < attempts; attempt++) {
    if (attempt > 0) await new Promise((r) => setTimeout(r, 1000 * attempt));

    let response: Response;
    try {
      response = await fetch(`${API_URL}${path}`, {
        ...init,
        headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
      });
    } catch {
      continue; // network failure: keep lastError, retry GETs
    }

    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new ApiError(detailMessage(body.detail) ?? `Request failed (HTTP ${response.status})`, response.status);
    }
    return response.json() as Promise<T>;
  }
  throw lastError;
}

/** FastAPI returns a string detail, or a list of validation errors for 422. */
function detailMessage(detail: unknown): string | undefined {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0] as { loc?: unknown[]; msg?: string };
    const field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : undefined;
    return field ? `${String(field).replace("_", " ")}: ${first.msg}` : first.msg;
  }
  return undefined;
}

const post = (body?: unknown): RequestInit => ({
  method: "POST",
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const getHealth = () => request<Health>("/api/health");

export const generateStory = (payload: GeneratePayload) =>
  request<StoryView>("/api/stories/generate", post(payload));

export const getStory = (storyId: string) =>
  request<StoryView>(`/api/stories/${encodeURIComponent(storyId)}`);

export const deleteStory = (storyId: string) =>
  request<{ status: string; deleted_id: string }>(
    `/api/stories/${encodeURIComponent(storyId)}`,
    { method: "DELETE" },
  );

export const choosePath = (storyId: string, choiceId: string, sceneIndex: number) =>
  request<StoryView>(
    `/api/stories/${encodeURIComponent(storyId)}/choose`,
    post({ choice_id: choiceId, scene_index: sceneIndex }),
  );

export function listStories(reader?: string, limit = 10) {
  const params = new URLSearchParams({ limit: String(limit) });
  if (reader) params.set("reader", reader);
  return request<StorySummary[]>(`/api/stories?${params}`);
}

export const getQuiz = (storyId: string) =>
  request<QuizView>(`/api/stories/${encodeURIComponent(storyId)}/quiz`, post());

export const submitQuiz = (storyId: string, answers: number[]) =>
  request<QuizView>(`/api/stories/${encodeURIComponent(storyId)}/quiz/submit`, post({ answers }));

export const synthesizeSpeech = (text: string, language: Language) =>
  request<{ audios: string[]; mime_type: string }>("/api/tts", post({ text, language }));

export function getDashboard(reader?: string) {
  const params = reader ? `?${new URLSearchParams({ reader })}` : "";
  return request<DashboardStats>(`/api/dashboard${params}`);
}
