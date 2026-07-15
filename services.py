import hashlib
import secrets
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
from models import (
    Survey, RaterToken, ConsentRecord, Response, Competency, 
    AggregatedResult, CompetencyBankVersion, AuditLog
)
from config import SMALL_N_THRESHOLD


class SurveyService:
    @staticmethod
    def create_survey(db: Session, name: str, open_at: datetime, close_at: datetime) -> Survey:
        survey = Survey(name=name, open_at=open_at, close_at=close_at, status="draft")
        db.add(survey)
        db.commit()
        db.refresh(survey)
        return survey

    @staticmethod
    def get_survey(db: Session, survey_id: str) -> Survey:
        return db.query(Survey).filter(Survey.survey_id == survey_id).first()


class TokenService:
    @staticmethod
    def generate_token() -> tuple[str, str]:
        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        return raw_token, token_hash

    @staticmethod
    def create_rater_token(db: Session, survey_id: str) -> RaterToken:
        raw_token, token_hash = TokenService.generate_token()
        token = RaterToken(
            survey_id=survey_id,
            token_hash=token_hash,
            expires_at=datetime.utcnow() + timedelta(days=7),
            status="active"
        )
        db.add(token)
        db.commit()
        db.refresh(token)
        return token

    @staticmethod
    def verify_token(db: Session, token_hash: str) -> RaterToken:
        token = db.query(RaterToken).filter(RaterToken.token_hash == token_hash).first()
        if token and token.expires_at > datetime.utcnow() and token.status == "active":
            return token
        return None


class ConsentService:
    @staticmethod
    def record_consent(db: Session, token_id: str, accepted: bool) -> ConsentRecord:
        consent = ConsentRecord(
            token_id=token_id,
            accepted=accepted,
            accepted_at=datetime.utcnow() if accepted else None,
            status="accepted" if accepted else "declined"
        )
        db.add(consent)
        db.commit()
        db.refresh(consent)
        return consent

    @staticmethod
    def get_consent(db: Session, token_id: str) -> ConsentRecord:
        return db.query(ConsentRecord).filter(ConsentRecord.token_id == token_id).first()


class ResponseService:
    @staticmethod
    def capture_response(db: Session, token_id: str, survey_id: str, competency_id: str, 
                        likert_score: int = None, open_text: str = None) -> Response:
        response = Response(
            token_id=token_id,
            survey_id=survey_id,
            competency_id=competency_id,
            likert_score=likert_score,
            open_text=open_text
        )
        db.add(response)
        db.commit()
        db.refresh(response)
        return response

    @staticmethod
    def get_responses_by_token(db: Session, token_id: str) -> list[Response]:
        return db.query(Response).filter(Response.token_id == token_id).all()


class AggregationService:
    @staticmethod
    def aggregate_by_competency(db: Session, survey_id: str, competency_id: str) -> AggregatedResult:
        responses = db.query(Response).filter(
            Response.survey_id == survey_id,
            Response.competency_id == competency_id,
            Response.likert_score.isnot(None)
        ).all()

        n_responses = len(responses)
        avg_score = sum(r.likert_score for r in responses) / n_responses if n_responses > 0 else 0.0
        suppressed = n_responses < SMALL_N_THRESHOLD

        aggregate = AggregatedResult(
            survey_id=survey_id,
            competency_id=competency_id,
            avg_score=avg_score,
            n_responses=n_responses,
            suppressed=suppressed
        )
        db.add(aggregate)
        db.commit()
        db.refresh(aggregate)
        return aggregate


class CompetencyService:
    @staticmethod
    def create_competency_bank(db: Session) -> CompetencyBankVersion:
        bank = CompetencyBankVersion(version_label="v1")
        db.add(bank)
        db.commit()
        db.refresh(bank)
        return bank

    @staticmethod
    def add_competency(db: Session, bank_id: str, name: str, dimension: str) -> Competency:
        competency = Competency(
            competency_bank_version_id=bank_id,
            name=name,
            dimension=dimension,
            is_active=True
        )
        db.add(competency)
        db.commit()
        db.refresh(competency)
        return competency

    @staticmethod
    def get_competencies_by_bank(db: Session, bank_id: str) -> list[Competency]:
        return db.query(Competency).filter(Competency.competency_bank_version_id == bank_id).all()


class AuditService:
    @staticmethod
    def log_action(db: Session, survey_id: str, user_role: str, action: str, resource_type: str) -> AuditLog:
        log = AuditLog(
            survey_id=survey_id,
            user_role=user_role,
            action=action,
            resource_type=resource_type
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log
