import pytest
from pydantic import ValidationError
from types import SimpleNamespace

from conversation_endpoints import start_conversation
from conversation_schemas import ConversationStartRequest, ConversationAnswerRequest
from conversation_graph import ConversationGraph
from conversation_state import ConversationState, ConversationPhase
from models import RaterToken


class FakeQuery:
    def __init__(self, result):
        self.result = result

    def filter_by(self, **kwargs):
        return self

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return self.result


class FakeDB:
    def __init__(self, token_result=None):
        self.token_result = token_result
        self.last_model = None

    def query(self, model):
        self.last_model = model
        return FakeQuery(self.token_result)


def test_conversation_answer_request_accepts_likert_3():
    req = ConversationAnswerRequest(
        conversation_id="conv-1",
        token_id="token-1",
        likert_score=3,
    )
    assert req.likert_score == 3


def test_conversation_answer_request_rejects_likert_4():
    with pytest.raises(ValidationError):
        ConversationAnswerRequest(
            conversation_id="conv-1",
            token_id="token-1",
            likert_score=4,
        )


def test_start_conversation_queries_rater_token_model(monkeypatch):
    db = FakeDB(token_result=SimpleNamespace(status="active"))

    monkeypatch.setattr(
        "conversation_endpoints.ConsentService.get_consent",
        lambda db, token_id: SimpleNamespace(accepted=True),
    )
    monkeypatch.setattr(
        "conversation_endpoints.ConversationService.create_or_resume_conversation",
        lambda db, token_id, survey_id, competency_bank_version_id: (
            SimpleNamespace(
                conversation_id="conv-1",
                token_id=token_id,
                survey_id=survey_id,
                phase="init",
                competencies_queue=["c1"],
                messages=[],
            ),
            SimpleNamespace(get_next_question=lambda state: {"id": "q1", "text": "Pregunta"}),
        ),
    )

    start_conversation(
        ConversationStartRequest(
            token_id="token-1",
            survey_id="survey-1",
            competency_bank_version_id="bank-1",
        ),
        db,
    )

    assert db.last_model is RaterToken


def test_conversation_graph_advances_to_review_after_last_answer():
    class FakeCompetency:
        def __init__(self):
            self.competency_id = "c1"
            self.name = "Liderazgo"
            self.dimension = "Core"

    class FakeQuery:
        def __init__(self, result):
            self.result = result

        def filter(self, *args, **kwargs):
            return self

        def first(self):
            return self.result

    class FakeDBForGraph:
        def query(self, model):
            return FakeQuery(FakeCompetency())

    state = ConversationState(
        token_id="token-1",
        survey_id="survey-1",
        competency_bank_version_id="bank-1",
        phase=ConversationPhase.COMPETENCY,
        competencies_queue=["c1"],
        current_competency_index=0,
        messages=[],
    )

    graph = ConversationGraph(FakeDBForGraph())
    updated_state = graph.process_response(state, likert_score=3, open_text="Muy bien")

    assert updated_state.current_competency_index == 1
    assert updated_state.phase == ConversationPhase.REVIEW
