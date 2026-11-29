"""Story persistence.

Without Supabase settings, stories live in memory (lost on restart). With
SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY set, they are saved to the
`stories` table (see supabase/schema.sql) through Supabase's REST API.

A story record is a plain dict:
  id, title, language, age_group, theme, character, interests, reader_name,
  scene_index, is_complete, created_at, updated_at,
  scenes: [{scene_index, text, choices: [{id, text}], chosen_choice_id, chosen_text}],
  quiz: {questions: [{question, options, answer_index}]} | None,
  quiz_answers: [int] | None, quiz_score: int | None
"""

import copy
import os
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Protocol

import httpx


class StoreError(RuntimeError):
    """Saving or loading a story failed."""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def is_valid_id(story_id: str) -> bool:
    try:
        uuid.UUID(story_id)
        return True
    except ValueError:
        return False


class StoryStore(Protocol):
    kind: str

    async def create(self, story: dict) -> None: ...
    async def get(self, story_id: str) -> dict | None: ...
    async def update(self, story: dict) -> None: ...
    async def delete(self, story_id: str) -> bool: ...
    async def list(self, *, reader_name: str | None = None, limit: int = 20) -> list[dict]: ...


class MemoryStore:
    kind = "memory"

    def __init__(self, max_stories: int = 500):
        self._stories: OrderedDict[str, dict] = OrderedDict()
        self._max = max_stories

    async def create(self, story: dict) -> None:
        self._stories[story["id"]] = copy.deepcopy(story)
        while len(self._stories) > self._max:
            self._stories.popitem(last=False)

    async def get(self, story_id: str) -> dict | None:
        story = self._stories.get(story_id)
        return copy.deepcopy(story) if story else None

    async def update(self, story: dict) -> None:
        self._stories[story["id"]] = copy.deepcopy(story)
        self._stories.move_to_end(story["id"])

    async def delete(self, story_id: str) -> bool:
        if story_id in self._stories:
            del self._stories[story_id]
            return True
        return False

    async def list(self, *, reader_name: str | None = None, limit: int = 20) -> list[dict]:
        items = sorted(self._stories.values(), key=lambda s: s["updated_at"], reverse=True)
        if reader_name:
            items = [s for s in items if s.get("reader_name", "").lower() == reader_name.lower()]
        return copy.deepcopy(items[:limit])

    def clear(self) -> None:
        self._stories.clear()


_COLUMNS = (
    "id", "title", "language", "age_group", "theme", "character", "interests",
    "reader_name", "scene_index", "is_complete", "scenes", "quiz",
    "quiz_answers", "quiz_score", "created_at", "updated_at",
)


class SupabaseStore:
    kind = "supabase"

    def __init__(self, url: str, key: str, table: str = "stories"):
        self._endpoint = f"{url.rstrip('/')}/rest/v1/{table}"
        self._headers = {"apikey": key, "Content-Type": "application/json"}
        # Legacy service_role keys are JWTs and also go in Authorization.
        # New-style secret keys (sb_secret_...) only go in the apikey header.
        if key.startswith("eyJ"):
            self._headers["Authorization"] = f"Bearer {key}"

    async def _request(self, method: str, *, prefer: str | None = None, **kwargs) -> httpx.Response:
        headers = {**self._headers, **({"Prefer": prefer} if prefer else {})}
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.request(method, self._endpoint, headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            raise StoreError("Could not reach the story database.") from exc
        if response.status_code >= 400:
            raise StoreError(f"Story database returned HTTP {response.status_code}.")
        return response

    @staticmethod
    def _row(story: dict) -> dict:
        return {key: story.get(key) for key in _COLUMNS}

    async def create(self, story: dict) -> None:
        await self._request("POST", json=self._row(story), prefer="return=minimal")

    async def get(self, story_id: str) -> dict | None:
        if not is_valid_id(story_id):
            return None
        response = await self._request("GET", params={"id": f"eq.{story_id}", "select": "*"})
        rows = response.json()
        return rows[0] if rows else None

    async def update(self, story: dict) -> None:
        row = self._row(story)
        row.pop("id")
        row.pop("created_at")
        await self._request(
            "PATCH",
            params={"id": f"eq.{story['id']}"},
            json=row,
            prefer="return=minimal",
        )

    async def delete(self, story_id: str) -> bool:
        if not is_valid_id(story_id):
            return False
        response = await self._request(
            "DELETE",
            params={"id": f"eq.{story_id}"},
            prefer="return=representation",
        )
        rows = response.json()
        return bool(rows)

    async def list(self, *, reader_name: str | None = None, limit: int = 20) -> list[dict]:
        params = {"select": "*", "order": "updated_at.desc", "limit": str(limit)}
        if reader_name:
            params["reader_name"] = f"ilike.{reader_name.replace('*', '').replace('%', '')}"
        response = await self._request("GET", params=params)
        return response.json()


def store_from_env() -> StoryStore:
    url = os.getenv("SUPABASE_URL", "").strip()
    key = (os.getenv("SUPABASE_SERVICE_ROLE_KEY", "") or os.getenv("SUPABASE_SECRET_KEY", "")).strip()
    if url and key:
        return SupabaseStore(url, key)
    return MemoryStore()
