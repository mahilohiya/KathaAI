import asyncio
import os
import uuid
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env")

from backend.gemini import GeminiError, generate_quiz_json, generate_story_json  # noqa: E402
from backend.models import (  # noqa: E402
    ChoiceRequest,
    DashboardStats,
    GenerateRequest,
    PastScene,
    QuizSubmitRequest,
    QuizView,
    StoryNode,
    StorySummary,
    StoryView,
    TTSRequest,
    TTSResponse,
)
from backend.prompts import continuation_prompt, opening_prompt, quiz_prompt  # noqa: E402
from backend.safety import UnsafeInputError, check_preference, clean_preference  # noqa: E402
from backend.store import StoreError, StoryStore, now_iso, store_from_env  # noqa: E402
from backend.tts import TTSError, synthesize, tts_configured  # noqa: E402

MAX_SCENES = 5
store: StoryStore = store_from_env()
_locks: dict[str, asyncio.Lock] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    _locks.clear()


app = FastAPI(title="KathaAI API", version="2.0.0", lifespan=lifespan)

_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    *[o.strip() for o in os.getenv("FRONTEND_ORIGINS", "").split(",") if o.strip()],
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


# ---------- helpers ----------

def _lock(story_id: str) -> asyncio.Lock:
    return _locks.setdefault(story_id, asyncio.Lock())


def _gemini_http_error(exc: GeminiError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=str(exc))


async def _load(story_id: str) -> dict:
    try:
        story = await store.get(story_id)
    except StoreError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    return story


async def _save(story: dict, *, create: bool = False) -> None:
    try:
        if create:
            await store.create(story)
        else:
            await store.update(story)
    except StoreError as exc:
        raise HTTPException(status_code=503, detail=f"{exc} Please try again.") from exc


def _view(story: dict) -> StoryView:
    scenes = story["scenes"]
    current = scenes[-1]
    quiz = story.get("quiz")
    return StoryView(
        id=story["id"],
        title=story["title"],
        language=story["language"],
        age_group=story["age_group"],
        theme=story["theme"],
        character=story["character"],
        reader_name=story.get("reader_name", ""),
        scene_index=story["scene_index"],
        max_scenes=MAX_SCENES,
        node=StoryNode(
            id=f"scene-{current['scene_index']}",
            text=current["text"],
            language=story["language"],
            is_ending=story["is_complete"],
            choices=current["choices"],
        ),
        history=[
            PastScene(scene_index=s["scene_index"], text=s["text"], chosen_text=s.get("chosen_text"))
            for s in scenes[:-1]
        ],
        is_complete=story["is_complete"],
        has_quiz=bool(quiz),
        quiz_score=story.get("quiz_score"),
        quiz_total=len(quiz["questions"]) if quiz else None,
    )


def _summary(story: dict) -> StorySummary:
    quiz = story.get("quiz")
    return StorySummary(
        id=story["id"],
        title=story["title"],
        language=story["language"],
        age_group=story["age_group"],
        theme=story["theme"],
        character=story["character"],
        reader_name=story.get("reader_name") or "",
        scene_index=story["scene_index"],
        max_scenes=MAX_SCENES,
        is_complete=story["is_complete"],
        choices_made=[s["chosen_text"] for s in story["scenes"] if s.get("chosen_text")],
        quiz_score=story.get("quiz_score"),
        quiz_total=len(quiz["questions"]) if quiz else None,
        created_at=story["created_at"],
        updated_at=story["updated_at"],
    )


def _quiz_view(story: dict) -> QuizView:
    quiz = story["quiz"]
    answered = story.get("quiz_answers") is not None
    return QuizView(
        story_id=story["id"],
        language=story["language"],
        questions=[{"question": q["question"], "options": q["options"]} for q in quiz["questions"]],
        answered=answered,
        score=story.get("quiz_score"),
        correct_answers=[q["answer_index"] for q in quiz["questions"]] if answered else None,
        submitted_answers=story.get("quiz_answers"),
    )


# ---------- routes ----------

@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "storage": store.kind,
        "tts": "sarvam" if bool(os.getenv("SARVAM_API_KEY", "").strip()) else "google",
        "languages": ["hi", "kn", "ta"],
        "max_scenes": MAX_SCENES,
    }


@app.post("/api/stories/generate", response_model=StoryView)
async def generate_story(payload: GenerateRequest):
    cleaned = payload.model_copy(
        update={
            "theme": clean_preference(payload.theme, max_length=80),
            "character": clean_preference(payload.character, max_length=80),
            "interests": clean_preference(payload.interests, max_length=300),
            "reader_name": clean_preference(payload.reader_name, max_length=40),
        }
    )
    if not cleaned.theme or not cleaned.character:
        raise HTTPException(status_code=422, detail="Please give the story a theme and a main character.")
    try:
        check_preference(cleaned.theme, "theme")
        check_preference(cleaned.character, "character")
        check_preference(cleaned.interests, "interests")
    except UnsafeInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        data = await generate_story_json(opening_prompt(cleaned, MAX_SCENES), language=cleaned.language)
        if len(data["choices"]) < 2:
            raise GeminiError("Gemini did not return two choices. Please try again.")
    except GeminiError as exc:
        raise _gemini_http_error(exc) from exc

    timestamp = now_iso()
    story = {
        "id": str(uuid.uuid4()),
        "title": data["title"],
        "language": cleaned.language,
        "age_group": cleaned.age_group,
        "theme": cleaned.theme,
        "character": cleaned.character,
        "interests": cleaned.interests,
        "reader_name": cleaned.reader_name,
        "scene_index": 1,
        "is_complete": False,
        "scenes": [
            {"scene_index": 1, "text": data["text"], "choices": data["choices"],
             "chosen_choice_id": None, "chosen_text": None}
        ],
        "quiz": None,
        "quiz_answers": None,
        "quiz_score": None,
        "created_at": timestamp,
        "updated_at": timestamp,
    }
    await _save(story, create=True)
    return _view(story)


@app.get("/api/stories", response_model=list[StorySummary])
async def list_stories(
    reader: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=10, ge=1, le=50),
):
    try:
        stories = await store.list(reader_name=reader or None, limit=limit)
    except StoreError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return [_summary(s) for s in stories]


@app.get("/api/stories/{story_id}", response_model=StoryView)
async def get_story(story_id: str):
    return _view(await _load(story_id))


@app.post("/api/stories/{story_id}/choose", response_model=StoryView)
async def choose_story_path(story_id: str, payload: ChoiceRequest):
    async with _lock(story_id):
        story = await _load(story_id)
        if story["is_complete"]:
            raise HTTPException(status_code=400, detail="Story is already complete")
        if payload.scene_index is not None and payload.scene_index != story["scene_index"]:
            raise HTTPException(status_code=409, detail="This choice was already made. Showing the latest scene.")

        current = story["scenes"][-1]
        choice = next((c for c in current["choices"] if c["id"] == payload.choice_id), None)
        if choice is None:
            raise HTTPException(status_code=400, detail="Invalid choice")

        scene_index = story["scene_index"] + 1
        is_final = scene_index >= MAX_SCENES
        past_choices = [s["chosen_text"] for s in story["scenes"][:-1]] + [choice["text"]]
        try:
            data = await generate_story_json(
                continuation_prompt(
                    title=story["title"],
                    age_group=story["age_group"],
                    theme=story["theme"],
                    character=story["character"],
                    history=[s["text"] for s in story["scenes"]],
                    past_choices=past_choices,
                    choice_text=choice["text"],
                    scene_index=scene_index,
                    is_final=is_final,
                    language=story["language"],
                    max_scenes=MAX_SCENES,
                ),
                language=story["language"],
            )
            if is_final:
                data["choices"] = []
            elif len(data["choices"]) < 2:
                raise GeminiError("Gemini did not return two choices. Please try again.")
        except GeminiError as exc:
            raise _gemini_http_error(exc) from exc

        current["chosen_choice_id"] = choice["id"]
        current["chosen_text"] = choice["text"]
        story["scenes"].append(
            {"scene_index": scene_index, "text": data["text"], "choices": data["choices"],
             "chosen_choice_id": None, "chosen_text": None}
        )
        story["scene_index"] = scene_index
        story["is_complete"] = is_final
        story["updated_at"] = now_iso()
        await _save(story)
        return _view(story)


@app.post("/api/stories/{story_id}/quiz", response_model=QuizView)
async def get_or_create_quiz(story_id: str):
    async with _lock(story_id):
        story = await _load(story_id)
        if not story["is_complete"]:
            raise HTTPException(status_code=400, detail="Finish the story before the quiz.")
        if not story.get("quiz"):
            try:
                story["quiz"] = await generate_quiz_json(
                    quiz_prompt(
                        title=story["title"],
                        age_group=story["age_group"],
                        language=story["language"],
                        scenes=[s["text"] for s in story["scenes"]],
                    ),
                    language=story["language"],
                )
            except GeminiError as exc:
                raise _gemini_http_error(exc) from exc
            story["updated_at"] = now_iso()
            await _save(story)
        return _quiz_view(story)


@app.post("/api/stories/{story_id}/quiz/submit", response_model=QuizView)
async def submit_quiz(story_id: str, payload: QuizSubmitRequest):
    async with _lock(story_id):
        story = await _load(story_id)
        quiz = story.get("quiz")
        if not quiz:
            raise HTTPException(status_code=400, detail="This story has no quiz yet.")
        if story.get("quiz_answers") is not None:
            return _quiz_view(story)  # already answered: keep the first attempt
        questions = quiz["questions"]
        if len(payload.answers) != len(questions):
            raise HTTPException(status_code=422, detail="Please answer every question.")
        story["quiz_answers"] = payload.answers
        story["quiz_score"] = sum(
            1 for q, a in zip(questions, payload.answers) if q["answer_index"] == a
        )
        story["updated_at"] = now_iso()
        await _save(story)
        return _quiz_view(story)


@app.delete("/api/stories/{story_id}")
async def delete_story(story_id: str):
    async with _lock(story_id):
        await _load(story_id)
        deleted = await store.delete(story_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Story not found")
        _locks.pop(story_id, None)
        return {"status": "ok", "deleted_id": story_id}


@app.post("/api/tts", response_model=TTSResponse)
async def text_to_speech(payload: TTSRequest):
    try:
        audios, mime_type = await synthesize(payload.text, payload.language)
        return TTSResponse(audios=audios, mime_type=mime_type)
    except TTSError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc


@app.get("/api/dashboard", response_model=DashboardStats)
async def dashboard(reader: str | None = Query(default=None, max_length=40)):
    try:
        everyone = await store.list(limit=200)
    except StoreError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    readers = sorted({s.get("reader_name") for s in everyone if s.get("reader_name")})
    stories = [s for s in everyone if not reader or (s.get("reader_name") or "").lower() == reader.lower()]

    quizzed = [s for s in stories if s.get("quiz_score") is not None and s.get("quiz")]
    avg = (
        round(100 * sum(s["quiz_score"] / len(s["quiz"]["questions"]) for s in quizzed) / len(quizzed))
        if quizzed else None
    )
    themes = Counter(s["theme"] for s in stories)
    return DashboardStats(
        reader_name=reader,
        total_stories=len(stories),
        completed_stories=sum(1 for s in stories if s["is_complete"]),
        scenes_read=sum(s["scene_index"] for s in stories),
        quizzes_taken=len(quizzed),
        average_quiz_percent=avg,
        by_language=dict(Counter(s["language"] for s in stories)),
        favourite_theme=themes.most_common(1)[0][0] if themes else None,
        readers=readers,
        stories=[_summary(s) for s in stories[:50]],
    )
