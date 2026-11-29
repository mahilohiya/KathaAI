from typing import Literal

from pydantic import BaseModel, Field

from backend.languages import LanguageCode

AgeGroup = Literal["3-5", "6-8", "9-10"]


class GenerateRequest(BaseModel):
    language: LanguageCode = "hi"
    age_group: AgeGroup
    theme: str = Field(min_length=1, max_length=80)
    character: str = Field(min_length=1, max_length=80)
    interests: str = Field(max_length=300, default="")
    # Optional: lets a parent see one child's progress on the dashboard.
    reader_name: str = Field(max_length=40, default="")


class ChoiceRequest(BaseModel):
    choice_id: str = Field(min_length=1, max_length=100)
    # Scene the child was looking at when they chose. If it no longer matches
    # (double click, stale tab) the request is rejected instead of skipping ahead.
    scene_index: int | None = None


class Choice(BaseModel):
    id: str
    text: str


class StoryNode(BaseModel):
    id: str
    text: str
    language: LanguageCode = "hi"
    is_ending: bool = False
    choices: list[Choice] = []


class PastScene(BaseModel):
    scene_index: int
    text: str
    chosen_text: str | None = None


class StoryView(BaseModel):
    id: str
    title: str
    language: LanguageCode = "hi"
    age_group: AgeGroup
    theme: str
    character: str
    reader_name: str = ""
    scene_index: int
    max_scenes: int
    node: StoryNode
    history: list[PastScene] = []
    is_complete: bool = False
    has_quiz: bool = False
    quiz_score: int | None = None
    quiz_total: int | None = None


class StorySummary(BaseModel):
    id: str
    title: str
    language: LanguageCode
    age_group: AgeGroup
    theme: str
    character: str
    reader_name: str
    scene_index: int
    max_scenes: int
    is_complete: bool
    choices_made: list[str]
    quiz_score: int | None = None
    quiz_total: int | None = None
    created_at: str
    updated_at: str


class QuizQuestionView(BaseModel):
    question: str
    options: list[str]


class QuizView(BaseModel):
    story_id: str
    language: LanguageCode
    questions: list[QuizQuestionView]
    answered: bool = False
    score: int | None = None
    correct_answers: list[int] | None = None
    submitted_answers: list[int] | None = None


class QuizSubmitRequest(BaseModel):
    answers: list[int] = Field(min_length=1, max_length=10)


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    language: LanguageCode = "hi"


class TTSResponse(BaseModel):
    audios: list[str]  # base64-encoded WAV chunks, play in order
    mime_type: str = "audio/wav"


class DashboardStats(BaseModel):
    reader_name: str | None
    total_stories: int
    completed_stories: int
    scenes_read: int
    quizzes_taken: int
    average_quiz_percent: int | None
    by_language: dict[str, int]
    favourite_theme: str | None
    readers: list[str]
    stories: list[StorySummary]
