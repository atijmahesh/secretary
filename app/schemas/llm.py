from pydantic import BaseModel, Field


class MorningLLMOutput(BaseModel):
    top_priorities: list[str] = Field(default_factory=list)
    warning: str


class NightReviewLLMOutput(BaseModel):
    review_text: str
    behavior_note: str
    carryover_recommendation: str
