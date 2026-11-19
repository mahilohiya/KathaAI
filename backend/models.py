from typing import Literal
from pydantic import BaseModel, Field


AgeGroup = Literal["3-5", "6-8", "9-10"]


class GenerateRequest(BaseModel):
    language: Literal["hi"] = "hi"
    age_group: AgeGroup
    theme: str = Field(min_length=1, max_length=80)
    character: str = Field(min_length=1, max_length=80)
    interests: str = Field(max_length=300, default="")


class ChoiceRequest(BaseModel):
    choice_id: str = Field(min_length=1, max_length=100)


class Choice(BaseModel):
    id: str
    text: str


class StoryNode(BaseModel):
    id: str
    text: str
    language: Literal["hi"] = "hi"
    is_ending: bool = False
    choices: list[Choice] = []


class StoryView(BaseModel):
    id: str
    title: str
    language: Literal["hi"] = "hi"
    age_group: AgeGroup
    theme: str
    character: str
    scene_index: int
    node: StoryNode
    is_complete: bool = False
