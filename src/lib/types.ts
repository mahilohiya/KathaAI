export type Language = "hi" | "kn" | "ta";
export type AgeGroup = "3-5" | "6-8" | "9-10";

export const LANGUAGE_LABELS: Record<Language, { english: string; native: string }> = {
  hi: { english: "Hindi", native: "हिन्दी" },
  kn: { english: "Kannada", native: "ಕನ್ನಡ" },
  ta: { english: "Tamil", native: "தமிழ்" },
};

export type Choice = {
  id: string;
  text: string;
};

export type StoryNode = {
  id: string;
  text: string;
  language: Language;
  is_ending: boolean;
  choices: Choice[];
};

export type PastScene = {
  scene_index: number;
  text: string;
  chosen_text: string | null;
};

export type StoryView = {
  id: string;
  title: string;
  language: Language;
  age_group: AgeGroup;
  theme: string;
  character: string;
  reader_name: string;
  scene_index: number;
  max_scenes: number;
  node: StoryNode;
  history: PastScene[];
  is_complete: boolean;
  has_quiz: boolean;
  quiz_score: number | null;
  quiz_total: number | null;
};

export type StorySummary = {
  id: string;
  title: string;
  language: Language;
  age_group: AgeGroup;
  theme: string;
  character: string;
  reader_name: string;
  scene_index: number;
  max_scenes: number;
  is_complete: boolean;
  choices_made: string[];
  quiz_score: number | null;
  quiz_total: number | null;
  created_at: string;
  updated_at: string;
};

export type GeneratePayload = {
  language: Language;
  age_group: AgeGroup;
  theme: string;
  character: string;
  interests: string;
  reader_name: string;
};

export type QuizView = {
  story_id: string;
  language: Language;
  questions: { question: string; options: string[] }[];
  answered: boolean;
  score: number | null;
  correct_answers: number[] | null;
  submitted_answers: number[] | null;
};

export type Health = {
  status: string;
  gemini_configured: boolean;
  storage: "memory" | "supabase";
  tts: "sarvam" | "google" | "browser";
  languages: Language[];
  max_scenes: number;
};

export type DashboardStats = {
  reader_name: string | null;
  total_stories: number;
  completed_stories: number;
  scenes_read: number;
  quizzes_taken: number;
  average_quiz_percent: number | null;
  by_language: Record<string, number>;
  favourite_theme: string | null;
  readers: string[];
  stories: StorySummary[];
};
