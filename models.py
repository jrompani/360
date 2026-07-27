from datetime import datetime, timedelta
from sqlalchemy import Column, String, DateTime, Integer, Float, Boolean, ForeignKey, Text, Enum
from sqlalchemy.orm import relationship
from database import Base
import enum
import uuid


class SurveyStatus(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    CLOSED = "closed"


class TokenStatus(str, enum.Enum):
    ACTIVE = "active"
    SUBMITTED = "submitted"
    EXPIRED = "expired"


class ConsentStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"


class Survey(Base):
    __tablename__ = "surveys"

    survey_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    open_at = Column(DateTime, default=datetime.utcnow)
    close_at = Column(DateTime, default=lambda: datetime.utcnow() + timedelta(days=30))
    status = Column(String, default="draft")
    created_at = Column(DateTime, default=datetime.utcnow)

    rater_tokens = relationship("RaterToken", back_populates="survey")
    responses = relationship("Response", back_populates="survey")
    aggregated_results = relationship("AggregatedResult", back_populates="survey")
    audit_logs = relationship("AuditLog", back_populates="survey")


class RaterToken(Base):
    __tablename__ = "rater_tokens"

    token_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    survey_id = Column(String, ForeignKey("surveys.survey_id"), nullable=False)
    token_hash = Column(String, nullable=False, unique=True)
    issued_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, default=lambda: datetime.utcnow() + timedelta(days=7))
    submitted_at = Column(DateTime, nullable=True)
    status = Column(String, default="active")

    survey = relationship("Survey", back_populates="rater_tokens")
    consent_record = relationship("ConsentRecord", uselist=False, back_populates="rater_token")
    responses = relationship("Response", back_populates="rater_token")


class ConsentRecord(Base):
    __tablename__ = "consent_records"

    consent_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    token_id = Column(String, ForeignKey("rater_tokens.token_id"), nullable=False, unique=True)
    consent_version = Column(String, default="v1")
    accepted = Column(Boolean, default=False)
    accepted_at = Column(DateTime, nullable=True)
    scope = Column(String, default="development_and_aggregated_analysis")
    status = Column(String, default="pending")

    rater_token = relationship("RaterToken", back_populates="consent_record")


class Competency(Base):
    __tablename__ = "competencies"

    competency_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    competency_bank_version_id = Column(String, ForeignKey("competency_bank_versions.competency_bank_version_id"))
    name = Column(String, nullable=False)
    dimension = Column(String, default="core")
    is_active = Column(Boolean, default=True)

    competency_bank_version = relationship("CompetencyBankVersion", back_populates="competencies")
    responses = relationship("Response", back_populates="competency")
    aggregated_results = relationship("AggregatedResult", back_populates="competency")


class CompetencyBankVersion(Base):
    __tablename__ = "competency_bank_versions"

    competency_bank_version_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    version_label = Column(String, default="v1")
    created_at = Column(DateTime, default=datetime.utcnow)

    competencies = relationship("Competency", back_populates="competency_bank_version")


class Response(Base):
    __tablename__ = "responses"

    response_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    token_id = Column(String, ForeignKey("rater_tokens.token_id"), nullable=False)
    survey_id = Column(String, ForeignKey("surveys.survey_id"), nullable=False)
    competency_id = Column(String, ForeignKey("competencies.competency_id"), nullable=False)
    likert_score = Column(Integer, nullable=True)
    open_text = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    rater_token = relationship("RaterToken", back_populates="responses")
    survey = relationship("Survey", back_populates="responses")
    competency = relationship("Competency", back_populates="responses")


class AggregatedResult(Base):
    __tablename__ = "aggregated_results"

    result_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    survey_id = Column(String, ForeignKey("surveys.survey_id"), nullable=False)
    competency_id = Column(String, ForeignKey("competencies.competency_id"), nullable=False)
    cohort_id = Column(String, nullable=True)
    avg_score = Column(Float, default=0.0)
    n_responses = Column(Integer, default=0)
    suppressed = Column(Boolean, default=False)
    computed_at = Column(DateTime, default=datetime.utcnow)

    survey = relationship("Survey", back_populates="aggregated_results")
    competency = relationship("Competency", back_populates="aggregated_results")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    log_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    survey_id = Column(String, ForeignKey("surveys.survey_id"), nullable=False)
    user_role = Column(String, default="admin")
    action = Column(String, nullable=False)
    resource_type = Column(String, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

    survey = relationship("Survey", back_populates="audit_logs")


class ConversationSession(Base):
    """Sesión conversacional persistente entre y durante sesiones"""

    __tablename__ = "conversation_sessions"

    conversation_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    token_id = Column(String, ForeignKey("rater_tokens.token_id"), nullable=False)
    survey_id = Column(String, ForeignKey("surveys.survey_id"), nullable=False)
    competency_bank_version_id = Column(String, ForeignKey("competency_bank_versions.competency_bank_version_id"), nullable=False)
    
    # Estado actual
    phase = Column(String, default="init")  # init, competency, review, completed, escalation
    current_competency_index = Column(Integer, default=0)
    
    # Datos de sesión (JSON para flexibilidad)
    competencies_queue = Column(Text, nullable=True)  # JSON array de IDs
    responses_data = Column(Text, nullable=True)  # JSON array de respuestas
    messages = Column(Text, nullable=True)  # JSON array de mensajes
    
    # Seguridad
    safety_violations = Column(Text, nullable=True)  # JSON array
    is_escalated = Column(Boolean, default=False)
    escalation_reason = Column(Text, nullable=True)
    
    # Metadatos
    started_at = Column(DateTime, default=datetime.utcnow)
    last_activity_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
    session_resume_count = Column(Integer, default=0)
    
    # Relaciones
    rater_token = relationship("RaterToken")
    survey = relationship("Survey")
