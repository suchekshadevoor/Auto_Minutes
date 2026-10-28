from pydantic import BaseModel, Field
from typing import Optional, Literal


class Decision(BaseModel):
    text: str = Field(description="The decision that was made")
    confidence: float = Field(ge=0, le=1, description="Confidence score between 0 and 1")
    source_snippet: str = Field(description="The exact transcript text this was extracted from")
    verified: bool = Field(default=False, description="Set by the backend, not the LLM: whether the snippet was found in the transcript")


class ActionItem(BaseModel):
    task: str = Field(description="The task to be done")
    owner: str = Field(default="unassigned", description="Person responsible for the task")
    deadline: Optional[str] = Field(default=None, description="Deadline if mentioned, else null")
    priority: Literal["high", "medium", "low"] = Field(default="medium")
    confidence: float = Field(ge=0, le=1, description="Confidence score between 0 and 1")
    source_snippet: str = Field(description="The exact transcript text this was extracted from")
    verified: bool = Field(default=False, description="Set by the backend, not the LLM: whether the snippet was found in the transcript")


class MeetingRecord(BaseModel):
    summary: str = Field(description="A concise summary of the meeting")
    participants: list[str] = Field(default_factory=list, description="Names of people who spoke")
    decisions: list[Decision] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list, description="Unresolved questions raised in the meeting")
    risks: list[str] = Field(default_factory=list, description="Risks or concerns mentioned")