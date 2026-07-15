from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class SurveyCreate(BaseModel):
    name: str
    open_at: datetime
    close_at: datetime


class SurveyResponse(BaseModel):
    survey_id: str
    name: str
    open_at: datetime
    close_at: datetime
    status: str

    class Config:
        from_attributes = True


class RaterTokenCreate(BaseModel):
    survey_id: str


class RaterTokenResponse(BaseModel):
    token_id: str
    token_hash: str
    expires_at: datetime
    status: str

    class Config:
        from_attributes = True


class ConsentRecordCreate(BaseModel):
    token_id: str
    accepted: bool


class ConsentRecordResponse(BaseModel):
    consent_id: str
    token_id: str
    accepted: bool
    accepted_at: Optional[datetime]
    status: str

    class Config:
        from_attributes = True


class CompetencyCreate(BaseModel):
    name: str
    dimension: str


class CompetencyResponse(BaseModel):
    competency_id: str
    name: str
    dimension: str
    is_active: bool

    class Config:
        from_attributes = True


class ResponseCreate(BaseModel):
    token_id: str
    survey_id: str
    competency_id: str
    likert_score: Optional[int] = None
    open_text: Optional[str] = None


class ResponseResponse(BaseModel):
    response_id: str
    token_id: str
    competency_id: str
    likert_score: Optional[int]
    open_text: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class AggregatedResultResponse(BaseModel):
    result_id: str
    survey_id: str
    competency_id: str
    avg_score: float
    n_responses: int
    suppressed: bool

    class Config:
        from_attributes = True
