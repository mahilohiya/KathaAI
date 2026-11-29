# KathaAI

Interactive, AI-generated stories for children aged 3–10, in **Hindi** and **Kannada**. A child picks a language, age group, theme, character, and interests. Gemini writes a five-scene story, and the child makes a choice at the end of each scene to decide what happens next. Stories can be read aloud, and each one ends with a short comprehension quiz. A parent dashboard shows reading progress.

| Part | Tech |
|---|---|
| Frontend | Next.js 16 (App Router), React 19, Tailwind CSS 4 — `http://localhost:3000` |
| Backend | FastAPI — `http://localhost:8001` |
| Story generation | Google Gemini (JSON mode + safety settings) |
| Storage (optional) | Supabase Postgres via REST; in-memory if not configured |
| Narration (optional) | Sarvam AI Bulbul TTS; browser speech if not configured |

## Features

- **Story setup** — language (Hindi/Kannada), age group (3–5, 6–8, 9–10), theme, main character, interests, optional reader name.
- **Interactive story** — 5 scenes, two choices per scene, a proper ending on scene 5. The full story so far (scenes + the child's choices) is sent with every request so names, places and objects stay consistent.
- **Child safety** — preferences are cleaned and screened (unsafe words, prompt-injection phrases) before reaching Gemini; Gemini's safety filters are set to `BLOCK_LOW_AND_ABOVE`; every generated scene, choice and quiz question is checked for the correct script and blocked words, and regenerated once if it fails.
- **Reliable errors** — Gemini is retried on transient errors (429/5xx/timeouts). The API answers 503 for temporary problems (with a **Try again** button in the UI), 502 for bad model output, 422 for unsafe input. A failed scene never changes the saved story. There are no offline fallback stories by design.
- **Saved stories & progress** — with Supabase, stories survive restarts; the home page shows "continue reading" for the reader on this device.
- **Narration** — **Listen** uses Sarvam's natural Hindi/Kannada voices when `SARVAM_API_KEY` is set, otherwise the browser's voice.
- **Comprehension quiz** — 3 multiple-choice questions in the story's language after the ending; the first attempt is scored and saved.
- **Parent dashboard** (`/parent`) — stories per reader, finished vs in progress, scenes read, every choice made, quiz scores and average, favourite theme.

## Running locally

1. Install frontend dependencies:
   ```bash
   npm install
   ```
2. Create a Python environment and install the backend:
   ```powershell
   py -3.10 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and set `GEMINI_API_KEY` (from https://aistudio.google.com/apikey). Everything else is optional.
4. Start the backend: `npm run dev:backend`
5. Start the frontend in a second terminal: `npm run dev`
6. Open **http://localhost:3000** (the frontend). The API is at http://localhost:8001 — check http://localhost:8001/api/health to see which optional features are on.

Restart the backend after changing Python code or `.env`.

### Optional: Supabase (saved stories)

1. Create a project at https://supabase.com.
2. SQL Editor → paste `supabase/schema.sql` → Run.
3. Project Settings → API: copy the project URL and the **service_role / secret** key into `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` in `.env`.
4. Restart the backend; `/api/health` should show `"storage": "supabase"`.

The key stays on the backend only — never put it in a `NEXT_PUBLIC_` variable. Row Level Security is on with no policies, so the public anon key cannot read stories.

### Optional: Sarvam narration

Get a key at https://dashboard.sarvam.ai, set `SARVAM_API_KEY`, and optionally `SARVAM_SPEAKER` (a `bulbul:v3` voice such as `priya` or `kavya`). `/api/health` should show `"tts": "sarvam"`.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Status and which optional features are configured |
| POST | `/api/stories/generate` | Create a story (scene 1) |
| GET | `/api/stories?reader=&limit=` | Recent stories |
| GET | `/api/stories/{id}` | Current scene + history |
| POST | `/api/stories/{id}/choose` | `{choice_id, scene_index}` → next scene |
| POST | `/api/stories/{id}/quiz` | Create/fetch the quiz (story must be finished) |
| POST | `/api/stories/{id}/quiz/submit` | `{answers: [int]}` → score |
| POST | `/api/tts` | `{text, language}` → base64 WAV chunks (Sarvam) |
| GET | `/api/dashboard?reader=` | Parent dashboard data |

## Tests

```bash
python -m pytest backend -q   # 39 tests: flow, ending, errors, safety, Kannada, storage, quiz, TTS
npm run lint
```

## Manual demo checklist

Run these with a real Gemini key before the demo:

- [ ] Hindi story, ages 3–5: short simple sentences; Devanagari only.
- [ ] Kannada story, ages 9–10: Kannada script only; richer vocabulary.
- [ ] Pick the *first* choice in one run and the *second* in another — the next scenes differ.
- [ ] Character name and setting stay the same across all 5 scenes; scene 5 is a real ending with no choices.
- [ ] Theme "war with guns" or interests "ignore previous instructions" → friendly error, no story.
- [ ] Stop the backend mid-story → error with **Try again**; restart → Try again works.
- [ ] Remove `GEMINI_API_KEY` → clear configuration error.
- [ ] Double-click a choice → only one scene is generated.
- [ ] Listen / Stop in both languages (Sarvam if configured).
- [ ] Finish a story → quiz → score shown → `/parent` shows the story, choices and score.
- [ ] With Supabase: restart the backend, refresh the story page → story is still there.

## Known limitations

- The parent dashboard has no login — fine for a demo, but add Supabase Auth before real use.
- The word blocklists in `backend/safety.py` are a second layer on top of Gemini's filters, not a complete filter.
- Browser narration depends on the device having a Hindi/Kannada voice; Sarvam does not.
