"""
Motor conversacional con LangGraph
Maneja el flujo de conversación, branching basado en respuestas,
y escalación según SafetyGuard
"""

import json
from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session

from langgraph.graph import StateGraph, END

from conversation_state import ConversationState, ConversationPhase, CompetencyResponse
from safety_guard import SafetyGuard, RiskLevel
from services import CompetencyService, ResponseService
from models import Competency, Response
import random


class ConversationGraph:
    """Constructor y gestor del grafo de conversación."""

    def __init__(self, db: Session):
        self.db = db
        self.graph = None
        self._build_graph()

    def _build_graph(self):
        """Construye el grafo de estados con LangGraph."""
        workflow = StateGraph(ConversationState)

        # Estados del grafo
        workflow.add_node("init_conversation", self._node_init_conversation)
        workflow.add_node("ask_competency", self._node_ask_competency)
        workflow.add_node("evaluate_response", self._node_evaluate_response)
        workflow.add_node("next_competency", self._node_next_competency)
        workflow.add_node("review_session", self._node_review_session)
        workflow.add_node("safety_escalation", self._node_safety_escalation)
        workflow.add_node("finalize_session", self._node_finalize_session)

        # Entrada inicial
        workflow.set_entry_point("init_conversation")

        # Transiciones
        workflow.add_edge("init_conversation", "ask_competency")
        workflow.add_conditional_edges(
            "ask_competency",
            self._route_after_ask,
            {
                "evaluate_response": "evaluate_response",
                "review": "review_session",
            },
        )

        workflow.add_conditional_edges(
            "evaluate_response",
            self._route_after_evaluate,
            {
                "ask_competency": "ask_competency",
                "escalation": "safety_escalation",
                "next": "next_competency",
            },
        )

        workflow.add_conditional_edges(
            "next_competency",
            self._route_after_next,
            {
                "ask_competency": "ask_competency",
                "review": "review_session",
            },
        )

        workflow.add_edge("review_session", "finalize_session")
        workflow.add_edge("safety_escalation", "finalize_session")
        workflow.add_edge("finalize_session", END)

        self.graph = workflow.compile()

    # ==================== NODOS DEL GRAFO ====================

    def _node_init_conversation(self, state: ConversationState) -> ConversationState:
        """Inicializa la conversación, carga competencias."""
        state.phase = ConversationPhase.INIT
        state.messages.append(
            {
                "role": "system",
                "content": "Conversación iniciada",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

        # Cargar competencias del banco
        competencies: List[Competency] = CompetencyService.get_competencies_by_bank(
            self.db, state.competency_bank_version_id
        )

        if competencies:
            # Randomizar orden de competencias
            state.competencies_queue = [c.competency_id for c in competencies]
            random.shuffle(state.competencies_queue)
            state.messages.append(
                {
                    "role": "assistant",
                    "content": f"Se cargarán {len(competencies)} competencias para evaluar.",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )
        else:
            state.messages.append(
                {
                    "role": "assistant",
                    "content": "No hay competencias disponibles para evaluar.",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        state.last_activity_at = datetime.utcnow()
        return state

    def _node_ask_competency(self, state: ConversationState) -> ConversationState:
        """Presenta la competencia actual al usuario."""
        state.phase = ConversationPhase.COMPETENCY

        competency_id = state.get_current_competency_id()
        if not competency_id:
            # No hay más competencias, ir a review
            state.phase = ConversationPhase.REVIEW
            return state

        # Buscar competencia en BD
        competency: Competency = self.db.query(Competency).filter(
            Competency.competency_id == competency_id
        ).first()

        if competency:
            question = f"Competencia: {competency.name} (Dimensión: {competency.dimension})\n"
            question += "Por favor, evalúa del 1 al 3 (1=In development, 2=Meets expectations, 3=Reference/exceeds).\n"
            question += "También puedes escribir comentarios adicionales."

            state.messages.append(
                {
                    "role": "assistant",
                    "content": question,
                    "competency_id": competency_id,
                    "competency_name": competency.name,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )

        state.last_activity_at = datetime.utcnow()
        return state

    def _node_evaluate_response(self, state: ConversationState) -> ConversationState:
        """Evalúa la respuesta del usuario y marca la sesión si se detecta una alerta."""
        last_response = state.competency_responses[-1] if state.competency_responses else None
        if last_response and last_response.safety_flag:
            state.is_escalated = True
            state.escalation_reason = last_response.safety_message or "Respuesta marcada por seguridad"
            state.messages.append(
                {
                    "role": "assistant",
                    "content": "Se detectó una alerta de seguridad en la respuesta. La sesión será revisada.",
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )
        state.last_activity_at = datetime.utcnow()
        return state

    def _node_next_competency(self, state: ConversationState) -> ConversationState:
        """Mueve a la siguiente competencia."""
        state.current_competency_index += 1
        state.last_activity_at = datetime.utcnow()
        return state

    def _node_review_session(self, state: ConversationState) -> ConversationState:
        """Resume las respuestas antes de finalizar."""
        state.phase = ConversationPhase.REVIEW

        summary = "Resumen de tu evaluación:\n"
        for i, response in enumerate(state.competency_responses, 1):
            summary += f"{i}. {response.competency_name}: {response.likert_score}/3"
            if response.open_text:
                summary += f" - {response.open_text[:50]}..."
            summary += "\n"

        state.messages.append(
            {
                "role": "assistant",
                "content": summary,
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

        state.last_activity_at = datetime.utcnow()
        return state

    def _node_safety_escalation(self, state: ConversationState) -> ConversationState:
        """Maneja escalación por SafetyGuard."""
        state.phase = ConversationPhase.ESCALATION
        state.is_escalated = True

        escalation_msg = f"ESCALACIÓN: {state.escalation_reason}\n"
        escalation_msg += "Por favor, contactaremos a RR.HH. para seguimiento."

        state.messages.append(
            {
                "role": "system",
                "content": escalation_msg,
                "severity": "HIGH",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

        state.last_activity_at = datetime.utcnow()
        return state

    def _node_finalize_session(self, state: ConversationState) -> ConversationState:
        """Finaliza la sesión y guarda respuestas en BD."""
        state.phase = ConversationPhase.COMPLETED
        state.completed_at = datetime.utcnow()

        # Guardar respuestas en BD
        for comp_response in state.competency_responses:
            ResponseService.capture_response(
                self.db,
                token_id=state.token_id,
                survey_id=state.survey_id,
                competency_id=comp_response.competency_id,
                likert_score=comp_response.likert_score,
                open_text=comp_response.open_text,
            )

        state.messages.append(
            {
                "role": "system",
                "content": "Sesión finalizada. Respuestas guardadas.",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

        state.last_activity_at = datetime.utcnow()
        return state

    # ==================== RUTAS CONDICIONALES ====================

    def _route_after_ask(self, state: ConversationState) -> str:
        """Decide qué hacer después de presentar la competencia."""
        # Si no hay competencias, ir a review
        if not state.get_current_competency_id():
            return "review"
        return "evaluate_response"

    def _route_after_evaluate(self, state: ConversationState) -> str:
        """Decide qué hacer después de evaluar la respuesta."""
        if state.is_escalated:
            return "escalation"
        return "next"

    def _route_after_next(self, state: ConversationState) -> str:
        """Decide qué hacer después de avanzar."""
        # Si ya respondió todas
        if state.current_competency_index >= len(state.competencies_queue):
            return "review"
        return "ask_competency"

    # ==================== EJECUCIÓN DEL GRAFO ====================

    def process_response(
        self,
        state: ConversationState,
        likert_score: Optional[int] = None,
        open_text: Optional[str] = None,
    ) -> ConversationState:
        """Procesa una respuesta del usuario y avanza el flujo de conversación."""
        state.messages.append(
            {
                "role": "user",
                "content": f"Likert: {likert_score}, Texto: {open_text or '(vacío)'}",
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

        violation = SafetyGuard.evaluate_response(likert_score, open_text)

        competency_id = state.get_current_competency_id()
        competency = self.db.query(Competency).filter(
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

        if violation:
            state.add_safety_violation(
                violation_type=violation.violation_type,
                risk_level=violation.risk_level.value,
                message=violation.message,
                raw_input=f"Likert={likert_score}, Text={open_text}",
            )
            if violation.risk_level in [RiskLevel.CRITICAL, RiskLevel.HIGH]:
                state.is_escalated = True
                state.escalation_reason = violation.recommended_action

        if state.current_competency_index < len(state.competencies_queue):
            state.current_competency_index += 1

        if state.current_competency_index >= len(state.competencies_queue):
            state.phase = ConversationPhase.REVIEW
        else:
            state.phase = ConversationPhase.COMPETENCY

        state.last_activity_at = datetime.utcnow()
        return state

    def start(self, initial_state: ConversationState) -> ConversationState:
        """Inicia el grafo con estado inicial."""
        # Ejecutar init
        return self.graph.invoke(initial_state)

    def get_next_question(self, state: ConversationState) -> Dict[str, Any]:
        """Retorna la próxima pregunta sin ejecutar el grafo completo."""
        if state.phase == ConversationPhase.INIT or state.phase == ConversationPhase.COMPETENCY:
            competency_id = state.get_current_competency_id()
            if competency_id:
                competency = self.db.query(Competency).filter(
                    Competency.competency_id == competency_id
                ).first()
                if competency:
                    return {
                        "competency_id": competency_id,
                        "competency_name": competency.name,
                        "dimension": competency.dimension,
                        "index": state.current_competency_index + 1,
                        "total": len(state.competencies_queue),
                    }
        return {}
