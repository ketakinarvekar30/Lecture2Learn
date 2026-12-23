from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FlashcardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question: str
    answer: str
    topic: str
    difficulty: str
    explanation: str | None


class QuizAnswerSelection(BaseModel):
    question_id: int
    selected_option: Literal["A", "B", "C", "D"] | None


class QuizSubmission(BaseModel):
    answers: list[QuizAnswerSelection]


class PreferencesUpdate(BaseModel):
    explanation_style: str | None = Field(default=None, min_length=1, max_length=100)
    preferred_language: str | None = Field(default=None, min_length=1, max_length=80)
    learning_goal: str | None = Field(default=None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def require_a_preference(self):
        if (
            self.explanation_style is None
            and self.preferred_language is None
            and self.learning_goal is None
        ):
            raise ValueError("Provide a learning preference or goal.")
        if (
            self.explanation_style is not None
            and not self.explanation_style.strip()
        ) or (
            self.preferred_language is not None
            and not self.preferred_language.strip()
        ) or (
            self.learning_goal is not None
            and not self.learning_goal.strip()
        ):
            raise ValueError("Learning preferences and goals cannot be blank.")
        return self


class RevisionTaskUpdate(BaseModel):
    completed: bool
