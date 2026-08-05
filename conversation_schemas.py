"""
Schemas para endpoints conversacionales
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class ConversationStartRequest(BaseModel):
    """Inicia una conversación de feedback"""

    token_id: str
    survey_id: str
    competency_bank_version_id: str


class ConversationStartResponse(BaseModel):
    """Respuesta al iniciar conversación"""

    conversation_id: str
    token_id: str
    survey_id: str
    phase: str
    competencies_count: int
    first_question: Dict[str, Any]
    messages: List[Dict[str, Any]]


class ConversationAnswerRequest(BaseModel):
    """Envía una respuesta a una pregunta"""

    conversation_id: str
    token_id: str
    likert_score: Optional[int] = Field(None, ge=1, le=3)
    open_text: Optional[str] = None


class ConversationAnswerResponse(BaseModel):
    """Respuesta después de procesar una respuesta"""

    conversation_id: str
    phase: str
    safety_flag: bool
    safety_message: Optional[str] = None
    is_escalated: bool
    next_question: Optional[Dict[str, Any]] = None
    session_summary: Optional[Dict[str, Any]] = None


class ConversationStateResponse(BaseModel):
    """Retorna el estado actual de la conversación"""

    conversation_id: str
    token_id: str
    survey_id: str
    phase: str
    current_index: int
    total_competencies: int
    responses_so_far: List[Dict[str, Any]]
    safety_violations: List[Dict[str, Any]]
    is_escalated: bool
    escalation_reason: Optional[str] = None
    last_activity_at: datetime
    session_resume_count: int
