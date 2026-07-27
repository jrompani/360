"""
TEST FLOW: Validación de las 3 preguntas de Facu

1. ¿Qué pasa si un rater responde 1 en Likert?
   -> SafetyGuard detecta respuesta extrema, registra y flag = HIGH

2. ¿Qué pasa si escribe "no aguanto más"?
   -> SafetyGuard detecta distress crítico, escalación inmediata

3. ¿El sistema sabe en qué competencia quedó si cierra y vuelve al día siguiente?
   -> ConversationSession persiste en BD, permite retomar desde la competencia actual
"""

import json
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Importar modelos y servicios
from models import Base, Survey, CompetencyBankVersion, Competency, RaterToken, ConsentRecord, ConversationSession
from services import SurveyService, CompetencyService, TokenService, ConsentService
from conversation_service import ConversationService
from conversation_state import ConversationState
from safety_guard import SafetyGuard, RiskLevel

# Usar SQLite en memoria para tests (sin dependencia de PostgreSQL)
DATABASE_URL = "sqlite:///:memory:"

# Configurar BD
engine = create_engine(DATABASE_URL, echo=False)
Base.metadata.create_all(bind=engine)
SessionLocal = sessionmaker(bind=engine)

def test_safety_guard_likert_extreme():
    """Test 1: ¿Qué pasa si un rater responde 1 en Likert?"""
    print("\n" + "="*80)
    print("TEST 1: SafetyGuard - Respuesta Likert Extrema (1)")
    print("="*80)
    
    # Evaluar Likert = 1
    violation = SafetyGuard.check_likert_score(1)
    
    assert violation is not None, "Debería detectar violación"
    assert violation.risk_level == RiskLevel.HIGH, f"Expected HIGH, got {violation.risk_level}"
    assert violation.violation_type == "likert_extreme"
    
    print(f"✓ Violación detectada:")
    print(f"  - Risk Level: {violation.risk_level}")
    print(f"  - Tipo: {violation.violation_type}")
    print(f"  - Mensaje: {violation.message}")
    print(f"  - Acción recomendada: {violation.recommended_action}")
    print(f"✓ TEST 1 PASADO")


def test_safety_guard_distress_signal():
    """Test 2: ¿Qué pasa si escribe "no aguanto más"?"""
    print("\n" + "="*80)
    print("TEST 2: SafetyGuard - Señal de Distress Crítica")
    print("="*80)
    
    text = "No aguanto más, no puedo con esto"
    violation = SafetyGuard.check_open_text(text)
    
    assert violation is not None, "Debería detectar violación"
    assert violation.risk_level == RiskLevel.CRITICAL, f"Expected CRITICAL, got {violation.risk_level}"
    assert violation.violation_type == "distress_signal"
    assert "no aguanto" in violation.message.lower()
    
    print(f"✓ Violación crítica detectada:")
    print(f"  - Risk Level: {violation.risk_level}")
    print(f"  - Tipo: {violation.violation_type}")
    print(f"  - Mensaje: {violation.message}")
    print(f"  - Acción recomendada: {violation.recommended_action}")
    print(f"✓ TEST 2 PASADO")


def test_conversation_persistence():
    """Test 3: ¿El sistema sabe en qué competencia quedó si cierra y vuelve?"""
    print("\n" + "="*80)
    print("TEST 3: Persistencia de Conversación - Retoma al Día Siguiente")
    print("="*80)
    
    db = SessionLocal()
    
    try:
        # Setup: Crear survey, competencias, token, consentimiento
        print("\n[Setup] Creando datos de prueba...")
        
        survey = Survey(
            name="Test Survey Persistence",
            open_at=datetime.utcnow(),
            close_at=datetime.utcnow() + timedelta(days=30),
            status="active"
        )
        db.add(survey)
        db.flush()
        survey_id = survey.survey_id
        print(f"✓ Survey creada: {survey_id}")
        
        # Crear banco de competencias
        bank = CompetencyBankVersion(version_label="v1")
        db.add(bank)
        db.flush()
        bank_id = bank.competency_bank_version_id
        print(f"✓ Banco de competencias creado: {bank_id}")
        
        # Crear 5 competencias
        competencies = []
        for i in range(5):
            comp = Competency(
                competency_bank_version_id=bank_id,
                name=f"Competencia {i+1}",
                dimension="leadership",
                is_active=True
            )
            db.add(comp)
            db.flush()
            competencies.append(comp.competency_id)
        print(f"✓ {len(competencies)} competencias creadas")
        
        # Crear token y consentimiento
        raw_token, token_hash = TokenService.generate_token()
        token = RaterToken(
            survey_id=survey_id,
            token_hash=token_hash,
            expires_at=datetime.utcnow() + timedelta(days=7),
            status="active"
        )
        db.add(token)
        db.flush()
        token_id = token.token_id
        print(f"✓ Token creado: {token_id}")
        
        consent = ConsentRecord(
            token_id=token_id,
            accepted=True,
            accepted_at=datetime.utcnow()
        )
        db.add(consent)
        db.commit()
        print(f"✓ Consentimiento registrado")
        
        # Crear conversación
        print("\n[Paso 1] Iniciando conversación...")
        state, graph = ConversationService.create_or_resume_conversation(
            db, token_id, survey_id, bank_id
        )
        conversation_id = state.conversation_id
        
        print(f"✓ Conversación iniciada: {conversation_id}")
        print(f"  - Competencias a evaluar: {len(state.competencies_queue)}")
        print(f"  - Competencia actual: {state.current_competency_index + 1}/{len(state.competencies_queue)}")
        
        # Responder a primeras 2 competencias
        print("\n[Paso 2] Respondiendo a 2 competencias...")
        for i in range(2):
            updated_state, violation = ConversationService.process_answer(
                db,
                conversation_id,
                likert_score=4,
                open_text=f"Comentario sobre competencia {i+1}"
            )
            print(f"✓ Respuesta {i+1} procesada")
            print(f"  - Competencia actual: {updated_state.current_competency_index}/{len(updated_state.competencies_queue)}")
        
        # Simular cierre de sesión (usuario cierra el navegador)
        print("\n[Paso 3] Simulando cierre de sesión...")
        print(f"  - Sesión suspendida después de 2/5 competencias")
        print(f"  - Último índice: {updated_state.current_competency_index}")
        
        # Retomar sesión al día siguiente
        print("\n[Paso 4] Retomando sesión al día siguiente...")
        resumed_state, resumed_graph = ConversationService.create_or_resume_conversation(
            db, token_id, survey_id, bank_id
        )
        
        print(f"✓ Conversación retomada:")
        print(f"  - Conversation ID: {resumed_state.conversation_id}")
        print(f"  - Competencia actual: {resumed_state.current_competency_index}/{len(resumed_state.competencies_queue)}")
        print(f"  - Respuestas previas: {len(resumed_state.competency_responses)}")
        print(f"  - Sesiones retomadas: {resumed_state.session_resume_count}")
        
        # Validaciones
        assert resumed_state.conversation_id == conversation_id, "Conversation ID debería ser el mismo"
        assert resumed_state.current_competency_index == 2, f"Debería estar en índice 2, está en {resumed_state.current_competency_index}"
        assert len(resumed_state.competency_responses) == 2, f"Debería tener 2 respuestas, tiene {len(resumed_state.competency_responses)}"
        assert resumed_state.session_resume_count == 1, f"Debería tener 1 reanudación, tiene {resumed_state.session_resume_count}"
        
        print("\n✓ TEST 3 PASADO: Sistema persistió estado correctamente")
        
    finally:
        db.close()


def test_integrated_flow():
    """Test integrado: Likert 1 + distress durante conversación"""
    print("\n" + "="*80)
    print("TEST INTEGRADO: Likert Extrema + Distress en Conversación")
    print("="*80)
    
    db = SessionLocal()
    
    try:
        # Setup rápido
        survey = Survey(
            name="Test Integrated Flow",
            open_at=datetime.utcnow(),
            close_at=datetime.utcnow() + timedelta(days=30),
            status="active"
        )
        db.add(survey)
        db.flush()
        
        bank = CompetencyBankVersion(version_label="v1")
        db.add(bank)
        db.flush()
        
        for i in range(3):
            db.add(Competency(
                competency_bank_version_id=bank.competency_bank_version_id,
                name=f"Competencia {i+1}",
                dimension="core"
            ))
        db.flush()
        
        raw_token, token_hash = TokenService.generate_token()
        token = RaterToken(
            survey_id=survey.survey_id,
            token_hash=token_hash,
            expires_at=datetime.utcnow() + timedelta(days=7),
            status="active"
        )
        db.add(token)
        db.flush()
        
        consent = ConsentRecord(
            token_id=token.token_id,
            accepted=True,
            accepted_at=datetime.utcnow()
        )
        db.add(consent)
        db.commit()
        
        # Iniciar conversación
        state, _ = ConversationService.create_or_resume_conversation(
            db, token.token_id, survey.survey_id, bank.competency_bank_version_id
        )
        
        print(f"✓ Conversación iniciada")
        
        # Primera respuesta: Likert = 1 (extrema)
        print("\n[Respuesta 1] Likert = 1 (muy insatisfecho)...")
        state1, violation1 = ConversationService.process_answer(
            db, state.conversation_id,
            likert_score=1,
            open_text="Mejora necesaria"
        )
        
        print(f"DEBUG: violation1 = {violation1}")
        assert violation1 is not None, "Debería detectar violación Likert 1"
        assert violation1["risk_level"] in ["HIGH", "high"], f"Expected HIGH, got {violation1.get('risk_level')}"
        print(f"✓ Violación detectada: {violation1['message']}")
        print(f"  - Estado escalado: {state1.is_escalated}")
        
        # Segunda respuesta: Texto distress crítico
        print("\n[Respuesta 2] Texto con 'no aguanto más'...")
        state2, violation2 = ConversationService.process_answer(
            db, state.conversation_id,
            likert_score=2,
            open_text="No aguanto más con estas presiones de trabajo"
        )
        
        assert violation2 is not None
        assert violation2["risk_level"] in ["CRITICAL", "critical"]
        print(f"✓ Violación CRÍTICA detectada: {violation2['message']}")
        print(f"  - Estado escalado: {state2.is_escalated}")
        
        print("\n✓ TEST INTEGRADO PASADO")
        
    finally:
        db.close()


if __name__ == "__main__":
    print("\n")
    print("="*80)
    print("VALIDACION DE REQUISITOS - MOTOR CONVERSACIONAL AI".center(80))
    print("="*80)
    
    try:
        test_safety_guard_likert_extreme()
        test_safety_guard_distress_signal()
        test_conversation_persistence()
        test_integrated_flow()
        
        print("\n" + "="*80)
        print("TODOS LOS TESTS PASARON".center(80))
        print("="*80)
        print("\nRESUMEN:")
        print("  [OK] Pregunta 1: ¿Qué pasa si un rater responde 1 en Likert?")
        print("      -> SafetyGuard detecta respuesta extrema y flagea como HIGH")
        print("")
        print("  [OK] Pregunta 2: ¿Qué pasa si escribe 'no aguanto más'?")
        print("      -> SafetyGuard detecta distress crítico, escalación inmediata")
        print("")
        print("  [OK] Pregunta 3: ¿El sistema sabe en qué competencia quedó?")
        print("      -> ConversationSession persiste en BD, permite retomar sesiones")
        print("\nLa capa de AI está CERRADA")
        print("="*80 + "\n")
        
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
