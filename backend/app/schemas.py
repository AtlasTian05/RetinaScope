from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class FeedbackInput(StrictModel):
    analysis_id: str
    correct: bool
    flagged: bool = False
    confidence: int | None = Field(default=None, ge=1, le=5)
    comment: str = Field(default="", max_length=2000)


class ConversationInput(StrictModel):
    case_id: str | None = None
    analysis_id: str | None = None

    @model_validator(mode="after")
    def scope(self):
        if self.analysis_id and not self.case_id:
            raise ValueError("analysis_id requires case_id")
        return self


class ConsultInput(StrictModel):
    request_id: str = Field(min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    question: str = Field(min_length=1, max_length=4000)
    symptoms: str = Field(default="", max_length=2000)
    history: str = Field(default="", max_length=2000)
    findings: str = Field(default="", max_length=2000)
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["", "男", "女", "其他"] = ""
    cloud_consent: bool = False


class SearchInput(StrictModel):
    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=4, ge=1, le=8)
