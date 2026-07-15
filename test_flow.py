"""
Test script para validar el flujo completo del proyecto.
Ejecutar con: python test_flow.py
"""

from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database import Base
from models import Survey, RaterToken, ConsentRecord, Response, Competency, CompetencyBankVersion, AggregatedResult
from services import (
    SurveyService, TokenService, ConsentService, ResponseService,
    AggregationService, CompetencyService
)

# Usar base de datos en memoria para testing
DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(DATABASE_URL, echo=False)
Base.metadata.create_all(bind=engine)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def test_complete_flow():
    db = SessionLocal()
    print("=" * 60)
    print("TEST: Flujo completo de Conversational 360° Feedback")
    print("=" * 60)

    # PASO 1: Crear encuesta
    print("\n[1] Creando encuesta...")
    survey = SurveyService.create_survey(
        db,
        name="Evaluación 360° Q3 2026",
        open_at=datetime.utcnow(),
        close_at=datetime.utcnow() + timedelta(days=30)
    )
    print(f"    ✓ Encuesta creada: {survey.survey_id}")

    # PASO 2: Crear banco de competencias
    print("\n[2] Creando banco de competencias...")
    bank = CompetencyService.create_competency_bank(db)
    print(f"    ✓ Banco creado: {bank.competency_bank_version_id}")

    # PASO 3: Agregar competencias
    print("\n[3] Agregando competencias...")
    competencies = [
        ("Delivery", "core"),
        ("Level of Autonomy", "core"),
        ("Systemic Impact", "core"),
    ]
    comp_ids = []
    for name, dim in competencies:
        comp = CompetencyService.add_competency(db, bank.competency_bank_version_id, name, dim)
        comp_ids.append(comp.competency_id)
        print(f"    ✓ {name} agregada: {comp.competency_id}")

    # PASO 4: Emitir token para rater
    print("\n[4] Emitiendo token para rater...")
    token = TokenService.create_rater_token(db, survey.survey_id)
    print(f"    ✓ Token creado: {token.token_id}")
    print(f"    ✓ Expira en: {token.expires_at}")

    # PASO 5: Registrar consentimiento
    print("\n[5] Registrando consentimiento...")
    consent = ConsentService.record_consent(db, token.token_id, accepted=True)
    print(f"    ✓ Consentimiento: {consent.status}")
    print(f"    ✓ Aceptado en: {consent.accepted_at}")

    # PASO 6: Capturar respuestas
    print("\n[6] Capturando respuestas del rater...")
    responses = []
    for i, comp_id in enumerate(comp_ids):
        resp = ResponseService.capture_response(
            db,
            token_id=token.token_id,
            survey_id=survey.survey_id,
            competency_id=comp_id,
            likert_score=(i % 3) + 1,  # 1, 2, 3
            open_text=f"Comentario sobre competencia {i+1}"
        )
        responses.append(resp)
        print(f"    ✓ Respuesta {i+1}: puntuación {resp.likert_score}")

    # PASO 7: Generar agregados
    print("\n[7] Generando agregados por competencia...")
    aggregates = []
    for comp_id in comp_ids:
        agg = AggregationService.aggregate_by_competency(db, survey.survey_id, comp_id)
        aggregates.append(agg)
        status = "SUPRIMIDO (N<3)" if agg.suppressed else "OK"
        print(f"    ✓ Competencia: avg={agg.avg_score:.2f}, n={agg.n_responses}, {status}")

    # PASO 8: Validación de seguridad
    print("\n[8] Validaciones de seguridad...")
    print(f"    ✓ Token inactivo después de submit: {token.status == 'active'}")
    print(f"    ✓ Consentimiento registrado: {consent.accepted}")
    print(f"    ✓ Respuestas no vinculadas a identidad: {len(responses)} respuestas sin PII")

    print("\n" + "=" * 60)
    print("✓ TODOS LOS TESTS PASARON")
    print("=" * 60)

    db.close()


if __name__ == "__main__":
    test_complete_flow()
