"""
ConversationService: Servicio para gestionar sesiones conversacionales
Maneja persistencia, retoma de sesiones, y coordinación con el grafo
"""

import json
from datetime import datetime
from typing import Optional, Tuple
from sqlalchemy.orm import Session

from models import ConversationSession, Competency
from conversation_state import ConversationState, CompetencyResponse
from conversation_graph import ConversationGraph
from safety_guard import SafetyGuard


class ConversationService:
    """Gestor de conversaciones persistentes."""

    @staticmethod
    def create_or_resume_conversation(
        db: Session,
        token_id: str,
        survey_id: str,
        competency_bank_version_id: str,
    ) -> Tuple[ConversationState, ConversationGraph]:
        """
        Crea una nueva conversación o retoma una existente.
        Retorna el estado y el grafo inicializado.
        """
        # Buscar conversación activa para este token
        existing = db.query(ConversationSession).filter(
            ConversationSession.token_id == token_id,
            ConversationSession.survey_id == survey_id,
            ConversationSession.phase != "completed",
        ).first()

        if existing and existing.phase != "completed":
            # Retomar conversación existente
            state = ConversationService._db_to_state(existing)
            state.session_resume_count += 1
            graph = ConversationGraph(db)
            return state, graph

        # Crear nueva conversación
        state = ConversationState(
            token_id=token_id,
            survey_id=survey_id,
            competency_bank_version_id=competency_bank_version_id,
        )

        # Cargar competencias
        competencies = db.query(Competency).filter(
            Competency.competency_bank_version_id == competency_bank_version_id
        ).all()
        
        state.competencies_queue = [c.competency_id for c in competencies]
        # Randomizar orden
        import random
        random.shuffle(state.competencies_queue)

        # Guardar en BD
        db_session = ConversationSession(
            conversation_id=state.conversation_id,
            token_id=token_id,
            survey_id=survey_id,
            competency_bank_version_id=competency_bank_version_id,
            phase="init",
            competencies_queue=json.dumps(state.competencies_queue),
            responses_data=json.dumps([]),
            messages=json.dumps([]),
            safety_violations=json.dumps([]),
        )
        db.add(db_session)
        db.commit()

        graph = ConversationGraph(db)
        return state, graph

    @staticmethod
    def process_answer(
        db: Session,
        conversation_id: str,
        likert_score: Optional[int],
        open_text: Optional[str],
    ) -> Tuple[ConversationState, Optional[dict]]:
        """
        Procesa una respuesta del usuario.
        Retorna el estado actualizado y violación de SafetyGuard si existe.
        """
        # Cargar estado
        state = ConversationService.load_state(db, conversation_id)
        if not state:
            raise ValueError(f"Conversación {conversation_id} no encontrada")

        # Validar input
        if likert_score is None and not open_text:
            raise ValueError("Debe proporcionar likert_score u open_text")

        # Grafo
        graph = ConversationGraph(db)

        # Procesar respuesta (SafetyGuard integrado)
        violation = SafetyGuard.evaluate_response_with_history(
            likert_score=likert_score,
            open_text=open_text,
            previous_scores=[r.likert_score for r in state.competency_responses if r.likert_score]
        )

        # Actualizar estado con respuesta
        competency_id = state.get_current_competency_id()
        if competency_id:
            competency = db.query(Competency).filter(
                Competency.competency_id == competency_id
            ).first()

            comp_response = CompetencyResponse(
                competency_id=competency_id,
                competency_name=competency.name if competency else "Unknown",
                likert_score=likert_score,
                open_text=open_text,
                answered_at=datetime.utcnow(),
                safety_flag=violation is not None,
                safety_message=violation.message if violation else None,
            )

            state.competency_responses.append(comp_response)

            # Registrar violación si existe
            if violation:
                state.add_safety_violation(
                    violation_type=violation.violation_type,
                    risk_level=violation.risk_level.value,
                    message=violation.message,
                    raw_input=f"Likert={likert_score}, Text={open_text}",
                )

        # Avanzar al siguiente (lógica de transición)
        # Solo avanzar si el índice actual es válido
        if state.current_competency_index < len(state.competencies_queue):
            state.current_competency_index += 1
        state.last_activity_at = datetime.utcnow()

        # Determinar próxima fase
        if state.current_competency_index >= len(state.competencies_queue):
            state.phase = "review"
            if state.is_escalated:
                state.phase = "escalation"

        # Guardar
        ConversationService._save_state(db, state)

        violation_dict = None
        if violation:
            violation_dict = {
                "risk_level": violation.risk_level.value,
                "violation_type": violation.violation_type,
                "message": violation.message,
                "recommended_action": violation.recommended_action,
            }

        return state, violation_dict

    @staticmethod
    def load_state(db: Session, conversation_id: str) -> Optional[ConversationState]:
        """Carga el estado de una conversación desde BD."""
        db_session = db.query(ConversationSession).filter(
            ConversationSession.conversation_id == conversation_id
        ).first()

        if not db_session:
            return None

        return ConversationService._db_to_state(db_session)

    @staticmethod
    def _db_to_state(db_session: ConversationSession) -> ConversationState:
        """Convierte un registro de BD a ConversationState."""
        responses = []
        if db_session.responses_data:
            responses_data = json.loads(db_session.responses_data)
            for r in responses_data:
                responses.append(CompetencyResponse(**r))

        messages = []
        if db_session.messages:
            messages = json.loads(db_session.messages)

        competencies_queue = []
        if db_session.competencies_queue:
            competencies_queue = json.loads(db_session.competencies_queue)

        safety_violations = []
        if db_session.safety_violations:
            safety_violations = json.loads(db_session.safety_violations)

        state = ConversationState(
            conversation_id=db_session.conversation_id,
            token_id=db_session.token_id,
            survey_id=db_session.survey_id,
            competency_bank_version_id=db_session.competency_bank_version_id,
            phase=db_session.phase,
            current_competency_index=db_session.current_competency_index,
            competencies_queue=competencies_queue,
            competency_responses=responses,
            messages=messages,
            safety_violations=safety_violations,
            is_escalated=db_session.is_escalated,
            escalation_reason=db_session.escalation_reason,
            started_at=db_session.started_at,
            last_activity_at=db_session.last_activity_at,
            completed_at=db_session.completed_at,
            session_resume_count=db_session.session_resume_count,
        )
        return state

    @staticmethod
    def _save_state(db: Session, state):
        """Persiste el estado en BD."""
        # Convertir diccionario a ConversationState si es necesario
        if isinstance(state, dict):
            state = ConversationState(**state)
        
        db_session = db.query(ConversationSession).filter(
            ConversationSession.conversation_id == state.conversation_id
        ).first()

        if not db_session:
            raise ValueError(f"Conversación {state.conversation_id} no encontrada")

        # Serializar datos
        db_session.phase = state.phase
        db_session.current_competency_index = state.current_competency_index
        db_session.competencies_queue = json.dumps(state.competencies_queue)
        
        # Convertir responses a diccionarios y serializar datetime
        responses_dicts = []
        for r in state.competency_responses:
            r_dict = r.dict()
            if r_dict.get('answered_at'):
                r_dict['answered_at'] = r_dict['answered_at'].isoformat()
            responses_dicts.append(r_dict)
        
        db_session.responses_data = json.dumps(responses_dicts)
        db_session.messages = json.dumps(state.messages)
        db_session.safety_violations = json.dumps(state.safety_violations)
        db_session.is_escalated = state.is_escalated
        db_session.escalation_reason = state.escalation_reason
        db_session.last_activity_at = datetime.utcnow()

        if state.completed_at:
            db_session.completed_at = state.completed_at

        db.commit()
