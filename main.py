from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from database import engine, get_db, Base
from models import (
    Survey, RaterToken, ConsentRecord, Response, Competency,
    AggregatedResult, CompetencyBankVersion, ConversationSession
)
from schemas import (
    SurveyCreate, SurveyResponse, RaterTokenCreate, RaterTokenResponse,
    ConsentRecordCreate, ConsentRecordResponse, ResponseCreate, ResponseResponse,
    CompetencyCreate, CompetencyResponse, AggregatedResultResponse
)
from services import (
    SurveyService, TokenService, ConsentService, ResponseService,
    AggregationService, CompetencyService, AuditService
)
from conversation_endpoints import router as conversation_router
from datetime import datetime, timedelta

# Crear tablas
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Conversational 360° Leadership Feedback",
    description="Backend API para el sistema de feedback 360 conversacional",
    version="0.1.0"
)

# Registrar routers
app.include_router(conversation_router)


# ==================== SURVEY ENDPOINTS ====================

@app.post("/api/surveys", response_model=SurveyResponse)
def create_survey(survey: SurveyCreate, db: Session = Depends(get_db)):
    """Crear una nueva encuesta."""
    new_survey = SurveyService.create_survey(
        db, survey.name, survey.open_at, survey.close_at
    )
    AuditService.log_action(db, new_survey.survey_id, "admin", "create", "survey")
    return new_survey


@app.get("/api/surveys/{survey_id}", response_model=SurveyResponse)
def get_survey(survey_id: str, db: Session = Depends(get_db)):
    """Obtener detalles de una encuesta."""
    survey = SurveyService.get_survey(db, survey_id)
    if not survey:
        raise HTTPException(status_code=404, detail="Encuesta no encontrada")
    return survey


# ==================== TOKEN ENDPOINTS ====================

@app.post("/api/tokens", response_model=RaterTokenResponse)
def create_rater_token(req: RaterTokenCreate, db: Session = Depends(get_db)):
    """Emitir un token efímero para un rater."""
    survey = SurveyService.get_survey(db, req.survey_id)
    if not survey:
        raise HTTPException(status_code=404, detail="Encuesta no encontrada")
    
    token = TokenService.create_rater_token(db, req.survey_id)
    AuditService.log_action(db, req.survey_id, "admin", "create", "rater_token")
    return token


# ==================== CONSENT ENDPOINTS ====================

@app.post("/api/consent", response_model=ConsentRecordResponse)
def record_consent(consent: ConsentRecordCreate, db: Session = Depends(get_db)):
    """Registrar consentimiento del rater."""
    token = db.query(RaterToken).filter(RaterToken.token_id == consent.token_id).first()
    if not token:
        raise HTTPException(status_code=404, detail="Token no encontrado")
    
    consent_record = ConsentService.record_consent(db, consent.token_id, consent.accepted)
    AuditService.log_action(db, token.survey_id, "rater", "consent", "consent_record")
    return consent_record


@app.get("/api/consent/{token_id}", response_model=ConsentRecordResponse)
def get_consent(token_id: str, db: Session = Depends(get_db)):
    """Obtener registro de consentimiento."""
    consent = ConsentService.get_consent(db, token_id)
    if not consent:
        raise HTTPException(status_code=404, detail="Consentimiento no encontrado")
    return consent


# ==================== RESPONSE ENDPOINTS ====================

@app.post("/api/responses", response_model=ResponseResponse)
def capture_response(resp: ResponseCreate, db: Session = Depends(get_db)):
    """Guardar respuesta de rater."""
    token = TokenService.verify_token(db, resp.token_id)
    if not token:
        raise HTTPException(status_code=401, detail="Token inválido o expirado")
    
    consent = ConsentService.get_consent(db, resp.token_id)
    if not consent or not consent.accepted:
        raise HTTPException(status_code=403, detail="Consentimiento requerido")
    
    response = ResponseService.capture_response(
        db, resp.token_id, resp.survey_id, resp.competency_id,
        resp.likert_score, resp.open_text
    )
    AuditService.log_action(db, resp.survey_id, "rater", "create", "response")
    return response


@app.get("/api/responses/{token_id}")
def get_responses(token_id: str, db: Session = Depends(get_db)):
    """Obtener todas las respuestas de un rater."""
    responses = ResponseService.get_responses_by_token(db, token_id)
    return [ResponseResponse.model_validate(r) for r in responses]


# ==================== COMPETENCY ENDPOINTS ====================

@app.post("/api/competency-banks")
def create_competency_bank(db: Session = Depends(get_db)):
    """Crear un nuevo banco de competencias."""
    bank = CompetencyService.create_competency_bank(db)
    return {"competency_bank_version_id": bank.competency_bank_version_id}


@app.post("/api/competencies", response_model=CompetencyResponse)
def add_competency(competency: CompetencyCreate, bank_id: str, db: Session = Depends(get_db)):
    """Agregar competencia al banco."""
    comp = CompetencyService.add_competency(db, bank_id, competency.name, competency.dimension)
    return comp


@app.get("/api/competencies/{bank_id}")
def get_competencies(bank_id: str, db: Session = Depends(get_db)):
    """Obtener competencias de un banco."""
    competencies = CompetencyService.get_competencies_by_bank(db, bank_id)
    return [CompetencyResponse.model_validate(c) for c in competencies]


# ==================== AGGREGATION ENDPOINTS ====================

@app.post("/api/aggregates/{survey_id}/{competency_id}", response_model=AggregatedResultResponse)
def aggregate_competency(survey_id: str, competency_id: str, db: Session = Depends(get_db)):
    """Generar agregado para una competencia en una encuesta."""
    aggregate = AggregationService.aggregate_by_competency(db, survey_id, competency_id)
    AuditService.log_action(db, survey_id, "admin", "compute", "aggregated_result")
    return aggregate


@app.get("/api/aggregates/{survey_id}")
def get_aggregates(survey_id: str, db: Session = Depends(get_db)):
    """Obtener todos los agregados de una encuesta."""
    aggregates = db.query(AggregatedResult).filter(AggregatedResult.survey_id == survey_id).all()
    return [AggregatedResultResponse.model_validate(a) for a in aggregates]


# ==================== HEALTH CHECK ====================

@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "timestamp": datetime.utcnow()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
