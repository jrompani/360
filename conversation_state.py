"""
ConversationState: Modelo de estado para el motor conversacional
Mantiene estado persistente durante y entre sesiones
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid


class ConversationPhase(str, Enum):
    INIT = "init"  # Inicio, aceptar consentimiento
    COMPETENCY = "competency"  # En medio de preguntar sobre competencias
    REVIEW = "review"  # Revisión de respuestas
    COMPLETED = "completed"  # Finalizada
    ESCALATION = "escalation"  # Escalada por SafetyGuard


class CompetencyResponse(BaseModel):
    """Una respuesta sobre una competencia específica"""

    competency_id: str
    competency_name: str
    likert_score: Optional[int] = None
    open_text: Optional[str] = None
    answered_at: Optional[datetime] = None
    safety_flag: bool = False  # Si hubo violación de SafetyGuard
    safety_message: Optional[str] = None


class ConversationState(BaseModel):
    """
    Estado completo de una conversación/sesión de feedback.
    Persiste en la BD y permite retomar sesiones.
    """

    conversation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    token_id: str  # Referencia al rater
    survey_id: str
    competency_bank_version_id: str

    # Fase actual del flujo
    phase: ConversationPhase = ConversationPhase.INIT

    # Competencias a evaluar (orden randomizado)
    competencies_queue: List[str] = []  # IDs de competencias pendientes
    competency_responses: List[CompetencyResponse] = []  # Respuestas acumuladas

    # Índice de competencia actual
    current_competency_index: int = 0

    # Historia de mensajes en esta sesión
    messages: List[Dict[str, Any]] = []

    # Banderas de seguridad
    safety_violations: List[Dict[str, Any]] = []  # Historial de violaciones
    is_escalated: bool = False  # Si se escaló a RR.HH.
    escalation_reason: Optional[str] = None

    # Metadatos de sesión
    started_at: datetime = Field(default_factory=datetime.utcnow)
    last_activity_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None

    # Para retomar sesiones al día siguiente
    session_resume_count: int = 0  # Cuántas veces se reanudó

    class Config:
        use_enum_values = True

    def get_current_competency_id(self) -> Optional[str]:
        """Retorna la competencia actual a evaluar"""
        if self.current_competency_index < len(self.competencies_queue):
            return self.competencies_queue[self.current_competency_index]
        return None

    def get_current_competency_response(self) -> Optional[CompetencyResponse]:
        """Retorna la respuesta de la competencia actual"""
        if self.current_competency_index < len(self.competency_responses):
            return self.competency_responses[self.current_competency_index]
        return None

    def has_answered_all_competencies(self) -> bool:
        """Chequea si todas las competencias fueron respondidas"""
        return len(self.competency_responses) == len(self.competencies_queue)

    def get_competency_by_id(self, competency_id: str) -> Optional[CompetencyResponse]:
        """Busca respuesta de una competencia por ID"""
        return next(
            (r for r in self.competency_responses if r.competency_id == competency_id),
            None,
        )

    def add_safety_violation(
        self, violation_type: str, risk_level: str, message: str, raw_input: str
    ):
        """Registra una violación de SafetyGuard"""
        self.safety_violations.append(
            {
                "violation_type": violation_type,
                "risk_level": risk_level,
                "message": message,
                "raw_input": raw_input,
                "detected_at": datetime.utcnow().isoformat(),
            }
        )
        if risk_level in ["HIGH", "CRITICAL"]:
            self.is_escalated = True
            self.escalation_reason = message
