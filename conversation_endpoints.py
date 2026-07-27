"""
Endpoints conversacionales para el flujo de feedback 360
Implementa: /conversation/start, /conversation/answer, /conversation/state
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from services import TokenService, ConsentService
from conversation_service import ConversationService
from conversation_schemas import (
    ConversationStartRequest,
    ConversationStartResponse,
    ConversationAnswerRequest,
    ConversationAnswerResponse,
    ConversationStateResponse,
)
from conversation_graph import ConversationGraph
from models import Competency

router = APIRouter(prefix="/api/conversation", tags=["conversation"])


@router.post("/start", response_model=ConversationStartResponse)
def start_conversation(
    req: ConversationStartRequest, db: Session = Depends(get_db)
):
    """
    Inicia una sesión conversacional para un rater.
    Valida token y consentimiento.
    """
    # Validar token
    token = db.query(TokenService.__bases__[0]).filter_by(
        token_id=req.token_id
    ).first()
    if not token or token.status != "active":
        raise HTTPException(status_code=401, detail="Token inválido o expirado")

    # Validar consentimiento
    consent = ConsentService.get_consent(db, req.token_id)
    if not consent or not consent.accepted:
        raise HTTPException(status_code=403, detail="Consentimiento requerido")

    # Crear o retomar conversación
    state, graph = ConversationService.create_or_resume_conversation(
        db,
        req.token_id,
        req.survey_id,
        req.competency_bank_version_id,
    )

    # Obtener primera pregunta
    first_question = graph.get_next_question(state)

    return ConversationStartResponse(
        conversation_id=state.conversation_id,
        token_id=state.token_id,
        survey_id=state.survey_id,
        phase=state.phase,
        competencies_count=len(state.competencies_queue),
        first_question=first_question,
        messages=state.messages,
    )


@router.post("/answer", response_model=ConversationAnswerResponse)
def answer_question(
    req: ConversationAnswerRequest, db: Session = Depends(get_db)
):
    """
    Procesa una respuesta a una pregunta conversacional.
    Integra SafetyGuard para detectar respuestas críticas.
    """
    # Cargar conversación
    state = ConversationService.load_state(db, req.conversation_id)
    if not state:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")

    # Validar token
    if state.token_id != req.token_id:
        raise HTTPException(status_code=403, detail="Token no coincide")

    # Procesar respuesta (SafetyGuard integrado)
    try:
        updated_state, violation = ConversationService.process_answer(
            db,
            req.conversation_id,
            req.likert_score,
            req.open_text,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Preparar siguiente pregunta si no está finalizada
    next_question = None
    if updated_state.phase == "competency":
        graph = ConversationGraph(db)
        next_question = graph.get_next_question(updated_state)

    # Preparar resumen de sesión si está en review
    session_summary = None
    if updated_state.phase in ["review", "escalation", "completed"]:
        session_summary = {
            "total_competencies": len(updated_state.competencies_queue),
            "responses_count": len(updated_state.competency_responses),
            "safety_violations_count": len(updated_state.safety_violations),
            "is_escalated": updated_state.is_escalated,
        }

    return ConversationAnswerResponse(
        conversation_id=updated_state.conversation_id,
        phase=updated_state.phase,
        safety_flag=violation is not None,
        safety_message=violation["message"] if violation else None,
        is_escalated=updated_state.is_escalated,
        next_question=next_question,
        session_summary=session_summary,
    )


@router.get("/state/{conversation_id}", response_model=ConversationStateResponse)
def get_conversation_state(
    conversation_id: str, db: Session = Depends(get_db)
):
    """
    Retorna el estado actual completo de una conversación.
    Permite retomar sesiones al día siguiente.
    """
    state = ConversationService.load_state(db, conversation_id)
    if not state:
        raise HTTPException(status_code=404, detail="Conversación no encontrada")

    # Serializar respuestas
    responses_list = []
    for resp in state.competency_responses:
        competency = db.query(Competency).filter_by(
            competency_id=resp.competency_id
        ).first()
        responses_list.append(
            {
                "competency_id": resp.competency_id,
                "competency_name": resp.competency_name,
                "likert_score": resp.likert_score,
                "open_text": resp.open_text[:100] if resp.open_text else None,
                "answered_at": resp.answered_at.isoformat() if resp.answered_at else None,
                "safety_flag": resp.safety_flag,
            }
        )

    return ConversationStateResponse(
        conversation_id=state.conversation_id,
        token_id=state.token_id,
        survey_id=state.survey_id,
        phase=state.phase,
        current_index=state.current_competency_index,
        total_competencies=len(state.competencies_queue),
        responses_so_far=responses_list,
        safety_violations=state.safety_violations,
        is_escalated=state.is_escalated,
        escalation_reason=state.escalation_reason,
        last_activity_at=state.last_activity_at,
        session_resume_count=state.session_resume_count,
    )
