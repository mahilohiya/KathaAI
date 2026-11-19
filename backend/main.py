import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.gemini import GeminiError, generate_story_json
from backend.models import ChoiceRequest, GenerateRequest, StoryNode, StoryView
from backend.prompts import continuation_prompt, opening_prompt


load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env")

MAX_SCENES = 5
stories: dict[str, dict] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    stories.clear()


app = FastAPI(title="KathaAI API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8001",
        "http://127.0.0.1:8001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {"status": "ok", "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip())}


@app.post("/api/stories/generate", response_model=StoryView)
async def generate_story(payload: GenerateRequest):
    story_id = str(uuid.uuid4())
    try:
        data = await generate_story_json(opening_prompt(payload))
        if len(data["choices"]) < 2:
            raise GeminiError("Gemini did not return two choices")
    except GeminiError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    node = StoryNode(
        id="scene-1",
        text=data["text"],
        choices=data["choices"],
    )
    stories[story_id] = {
        "id": story_id,
        "title": data["title"],
        "language": "hi",
        "age_group": payload.age_group,
        "theme": payload.theme,
        "character": payload.character,
        "scene_index": 1,
        "node": node,
        "history": [data["text"]],
        "is_complete": False,
    }
    return StoryView(**stories[story_id])


@app.get("/api/stories/{story_id}", response_model=StoryView)
async def get_story(story_id: str):
    story = stories.get(story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    return StoryView(**story)


@app.post("/api/stories/{story_id}/choose", response_model=StoryView)
async def choose_story_path(story_id: str, payload: ChoiceRequest):
    story = stories.get(story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    if story["is_complete"]:
        raise HTTPException(status_code=400, detail="Story is already complete")

    choice = next(
        (item for item in story["node"].choices if item.id == payload.choice_id),
        None,
    )
    if choice is None:
        raise HTTPException(status_code=400, detail="Invalid choice")

    scene_index = story["scene_index"] + 1
    is_final = scene_index >= MAX_SCENES
    try:
        data = await generate_story_json(
            continuation_prompt(
                title=story["title"],
                age_group=story["age_group"],
                theme=story["theme"],
                character=story["character"],
                history=story["history"],
                choice_text=choice.text,
                scene_index=scene_index,
                is_final=is_final,
            )
        )
        if is_final:
            data["choices"] = []
        elif len(data["choices"]) < 2:
            raise GeminiError("Gemini did not return two choices")
    except GeminiError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    node = StoryNode(
        id=f"scene-{scene_index}",
        text=data["text"],
        choices=data["choices"],
        is_ending=is_final,
    )
    story["scene_index"] = scene_index
    story["node"] = node
    story["history"].append(data["text"])
    story["is_complete"] = is_final
    return StoryView(**story)
