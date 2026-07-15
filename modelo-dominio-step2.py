from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional
from uuid import uuid4


class QuestionType(str, Enum):
    LIKERT_3 = "likert_3"
    OPEN_ENDED = "open_ended"


class ConsentStatus(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"


class SessionState(str, Enum):
    DRAFT = "draft"
    AWAITING_CONSENT = "awaiting_consent"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass
class Survey:
    survey_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = "Conversational 360 Feedback"
    open_at: datetime = field(default_factory=datetime.utcnow)
    close_at: datetime = field(default_factory=lambda: datetime.utcnow() + timedelta(days=30))
    status: str = "draft"


@dataclass
class RaterToken:
    token_id: str = field(default_factory=lambda: str(uuid4()))
    survey_id: str = ""
    token_hash: str = ""
    issued_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: datetime = field(default_factory=lambda: datetime.utcnow() + timedelta(days=7))
    submitted_at: Optional[datetime] = None
    status: str = "active"


@dataclass
class ConsentRecord:
    consent_id: str = field(default_factory=lambda: str(uuid4()))
    token_id: str = ""
    consent_version: str = "v1"
    accepted: bool = False
    accepted_at: Optional[datetime] = None
    scope: str = "development_and_aggregated_analysis"
    status: ConsentStatus = ConsentStatus.PENDING


@dataclass
class Competency:
    competency_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    dimension: str = "core"
    is_active: bool = True


@dataclass
class CompetencyBankVersion:
    competency_bank_version_id: str = field(default_factory=lambda: str(uuid4()))
    version_label: str = "v1"
    competencies: list[Competency] = field(default_factory=list)


@dataclass
class Response:
    response_id: str = field(default_factory=lambda: str(uuid4()))
    token_id: str = ""
    survey_id: str = ""
    competency_id: str = ""
    likert_score: Optional[int] = None
    open_text: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AggregatedResult:
    result_id: str = field(default_factory=lambda: str(uuid4()))
    survey_id: str = ""
    competency_id: str = ""
    cohort_id: str = ""
    avg_score: float = 0.0
    n_responses: int = 0
    suppressed: bool = False
    computed_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AuditLog:
    log_id: str = field(default_factory=lambda: str(uuid4()))
    survey_id: str = ""
    user_role: str = "admin"
    action: str = "created"
    resource_type: str = "survey"
    timestamp: datetime = field(default_factory=datetime.utcnow)


class ConsentService:
    def record_consent(self, consent: ConsentRecord) -> ConsentRecord:
        if consent.accepted:
            consent.status = ConsentStatus.ACCEPTED
            consent.accepted_at = datetime.utcnow()
        else:
            consent.status = ConsentStatus.DECLINED
        return consent


class ResponseCollectionService:
    def capture_response(self, token_id: str, survey_id: str, competency_id: str, likert_score: Optional[int], open_text: Optional[str]) -> Response:
        return Response(
            token_id=token_id,
            survey_id=survey_id,
            competency_id=competency_id,
            likert_score=likert_score,
            open_text=open_text,
        )


class AggregationService:
    def apply_small_n_rule(self, metric: AggregatedResult, threshold: int = 3) -> AggregatedResult:
        if metric.n_responses < threshold:
            metric.suppressed = True
        return metric


class SafetyGuard:
    def detect_crisis(self, text: str) -> bool:
        lowered = text.lower()
        crisis_markers = ["suicidio", "quiero morir", "no puedo seguir", "me siento en peligro"]
        return any(marker in lowered for marker in crisis_markers)


if __name__ == "__main__":
    survey = Survey()
    token = RaterToken(survey_id=survey.survey_id)
    consent = ConsentService().record_consent(ConsentRecord(token_id=token.token_id, accepted=True))
    response = ResponseCollectionService().capture_response(
        token_id=token.token_id,
        survey_id=survey.survey_id,
        competency_id="competency-001",
        likert_score=2,
        open_text="El líder muestra buena claridad en la comunicación.",
    )
    aggregate = AggregationService().apply_small_n_rule(
        AggregatedResult(survey_id=survey.survey_id, competency_id=response.competency_id, n_responses=2)
    )
    print({
        "survey_id": survey.survey_id,
        "token_id": token.token_id,
        "consent_status": consent.status.value,
        "response_id": response.response_id,
        "suppressed": aggregate.suppressed,
    })
