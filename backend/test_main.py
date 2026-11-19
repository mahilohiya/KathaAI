import asyncio
import json

from fastapi.testclient import TestClient

from backend.main import app
from backend.gemini import GeminiError, _is_hindi_text, generate_story_json
from backend.models import GenerateRequest
from backend.prompts import continuation_prompt, opening_prompt


client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_generate_story(monkeypatch):
    from backend import main

    async def fake_generate(prompt):
        return {
            "title": "मीना की यात्रा",
            "text": "मीना जंगल में गई।",
            "choices": [
                {"id": "choice-1", "text": "पक्षी को देखें"},
                {"id": "choice-2", "text": "नदी के पास जाएं"},
            ],
        }

    monkeypatch.setattr(main, "generate_story_json", fake_generate)
    response = client.post(
        "/api/stories/generate",
        json={
            "language": "hi",
            "age_group": "6-8",
            "theme": "जंगल",
            "character": "मीना",
            "interests": "जानवर",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["language"] == "hi"
    assert len(body["node"]["choices"]) == 2
    assert "used_fallback" not in body


def test_unknown_story_returns_404():
    response = client.get("/api/stories/not-a-story")
    assert response.status_code == 404


def test_english_preferences_request_hindi_story_content():
    payload = GenerateRequest(
        age_group="6-8",
        theme="Ocean",
        character="Maya",
        interests="dolphins and friendship",
    )
    prompt = opening_prompt(payload)
    assert "Hindi Devanagari" in prompt
    assert "Maya" in prompt
    assert "Ocean" in prompt


def test_hindi_output_validation_rejects_english_words():
    assert _is_hindi_text("एक प्यारी कहानी")
    assert not _is_hindi_text("A lovely story")
    assert not _is_hindi_text("एक lovely कहानी")


def test_continuation_prompt_choice_schema_matches_scene_type():
    prompt_args = {
        "title": "समुद्र का रहस्य",
        "age_group": "6-8",
        "theme": "Ocean",
        "character": "Maya",
        "history": ["माया समुद्र किनारे पहुँची।"],
        "choice_text": "रहस्यमयी रास्ता देखें",
        "scene_index": 2,
    }

    next_scene = continuation_prompt(**prompt_args, is_final=False)
    final_scene = continuation_prompt(**prompt_args, is_final=True)

    assert next_scene.count('"id": "choice-') == 2
    assert '"choices": []' not in next_scene
    assert '"choices": []' in final_scene


def test_generate_story_returns_error_instead_of_offline_content(monkeypatch):
    from backend import main

    async def fail_generation(prompt):
        raise GeminiError("Gemini rate limit or free-tier quota reached (HTTP 429).")

    monkeypatch.setattr(main, "generate_story_json", fail_generation)
    response = client.post(
        "/api/stories/generate",
        json={
            "language": "hi",
            "age_group": "6-8",
            "theme": "School",
            "character": "Golu",
        },
    )
    assert response.status_code == 502
    assert "HTTP 429" in response.json()["detail"]


def test_story_continuation_returns_error_without_changing_scene(monkeypatch):
    from backend import main

    async def generate_once(prompt):
        return {
            "title": "मीना की यात्रा",
            "text": "मीना जंगल में गई।",
            "choices": [
                {"id": "choice-1", "text": "पक्षी को देखें"},
                {"id": "choice-2", "text": "नदी के पास जाएं"},
            ],
        }

    monkeypatch.setattr(main, "generate_story_json", generate_once)
    opening = client.post(
        "/api/stories/generate",
        json={
            "language": "hi",
            "age_group": "6-8",
            "theme": "जंगल",
            "character": "मीना",
        },
    )
    assert opening.status_code == 200
    story = opening.json()

    async def fail_continuation(prompt):
        raise GeminiError("Gemini API request timed out")

    monkeypatch.setattr(main, "generate_story_json", fail_continuation)
    continuation = client.post(
        f"/api/stories/{story['id']}/choose",
        json={"choice_id": story["node"]["choices"][0]["id"]},
    )

    assert continuation.status_code == 502
    assert "timed out" in continuation.json()["detail"]
    unchanged_story = client.get(f"/api/stories/{story['id']}").json()
    assert unchanged_story["scene_index"] == 1


def test_gemini_retries_transient_server_errors(monkeypatch):
    from backend import gemini

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(gemini.asyncio, "sleep", _no_wait)
    response_text = json.dumps(
        {
            "title": "मीना की यात्रा",
            "text": "मीना जंगल में गई।",
            "choices": [
                {"id": "choice-1", "text": "पक्षी को देखें"},
                {"id": "choice-2", "text": "नदी के पास जाएं"},
            ],
        },
        ensure_ascii=False,
    )

    # Track how many times `post` is called
    call_count = [0]

    class FakeInnerClient:
        """The object returned by `async with httpx.AsyncClient(...)`."""

        async def post(self, *_args, **_kwargs):
            import httpx

            call_count[0] += 1
            if call_count[0] == 1:
                return httpx.Response(503)
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {"content": {"parts": [{"text": response_text}]}}
                    ]
                },
            )

    class FakeAsyncClient:
        """Mimics httpx.AsyncClient used as `async with httpx.AsyncClient(...) as c`."""

        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return FakeInnerClient()

        async def __aexit__(self, *_):
            return None

    monkeypatch.setattr(gemini.httpx, "AsyncClient", FakeAsyncClient)
    result = asyncio.run(generate_story_json("prompt"))

    # First attempt returns 503, second succeeds — total = 2
    assert call_count[0] == 2
    assert result["title"] == "मीना की यात्रा"


async def _no_wait(_):
    return None
