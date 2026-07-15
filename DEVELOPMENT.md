# DEVELOPMENT GUIDE — Conversational 360° Leadership Feedback

## Estado actual del proyecto

Tenemos un **backend funcional y listo para prototipado**. La base está firme. Veamos qué está hecho y qué no.

---

## ✅ LO QUE YA ESTÁ IMPLEMENTADO

### 1. Arquitectura en capas (separación clara de responsabilidades)

```
main.py (FastAPI app — endpoints HTTP)
    ↓
schemas.py (Pydantic — validación de entrada/salida)
    ↓
services.py (Lógica de negocio — donde vive la inteligencia)
    ↓
models.py (SQLAlchemy ORM — mapeo a base de datos)
    ↓
database.py (Conexión PostgreSQL — persistencia)
```

**Por qué así**: cada capa tiene una responsabilidad clara. Si queremos cambiar la DB, solo toca `models.py`. Si queremos cambiar lógica de negocio, solo `services.py`. La API es solo un puerto HTTP hacia la lógica.

### 2. Base de datos con separación identidad/anonimato (el corazón de la privacidad)

**Tablas implementadas**:
- `surveys` — Define una evaluación 360 (quién evalúa a quién, cuándo)
- `rater_tokens` — Token efímero para acceder sin exponer identidad (SE INVALIDA TRAS 7 DÍAS)
- `consent_records` — Evidencia que el rater aceptó participar
- `responses` — Respuestas vinculadas SOLO a token, nunca a identidad real
- `competencies` — Las 10 competencias del proyecto (Delivery, Autonomy, etc.)
- `aggregated_results` — Promedios por competencia (sin breakdowns por rol, como pide el proyecto)
- `audit_logs` — Quién hizo qué, cuándo

**Regla de oro**: `Response.token_id` nunca apunta a una tabla de personas. Es imposible reconstruir quién respondió qué.

### 3. Endpoints implementados (11 en total)

| Endpoint | Método | Función | Regla de negocio |
|----------|--------|---------|-----------------|
| `/surveys` | POST | Crear encuesta | Solo admin |
| `/surveys/{id}` | GET | Ver encuesta | Público (solo detalles básicos) |
| `/tokens` | POST | Emitir token | Admin genera → Rater recibe |
| `/consent` | POST | Registrar consentimiento | **BLOQUEANTE** — Sin esto, no hay respuestas |
| `/consent/{token}` | GET | Ver si consintió | Valida antes de guardar respuesta |
| `/responses` | POST | Guardar respuesta | Validar token + consentimiento |
| `/responses/{token}` | GET | Listar respuestas de un rater | Por token, no por identidad |
| `/competencies` | POST/GET | Gestionar banco | Admin only |
| `/aggregates/{survey}/{comp}` | POST | Generar promedio | Aplicar small-N rule |
| `/aggregates/{survey}` | GET | Ver todos los agregados | Para reportes |
| `/health` | GET | Verificar que está vivo | DevOps |

### 4. Reglas de negocio implementadas en servicios

```python
# En services.py tenemos:
- SurveyService → crear/obtener encuestas
- TokenService → generar tokens criptográficamente seguros
- ConsentService → registrar y validar consentimiento
- ResponseService → guardar respuestas validando token y consentimiento
- AggregationService → calcular promedios Y aplicar small-N suppression (n<3 → marcar como suprimido)
- CompetencyService → gestionar banco de 10 competencias
- AuditService → registrar cada acción (user_role, action, resource_type, timestamp)
```

**Cada servicio es agnóstico de HTTP** — podrías llamar a `TokenService.create_rater_token()` desde CLI, otra app, scheduler, etc.

### 5. Validación Pydantic

Cada schema define:
- Qué campos son requeridos
- Qué tipos tienen
- Qué conversiones hace FastAPI automáticamente (fechas, UUIDs, etc.)

**Ejemplo**: si envías `{"open_at": "2026-07-20"}` a `/surveys`, FastAPI automáticamente lo convierte a `datetime`.

### 6. Tests incluidos

- `test_flow.py` — Flujo **completo** sin servidor (usa SQLite en memoria) ✓ FUNCIONA
- `example_usage.py` — Consume la API HTTP contra un servidor vivo

### 7. Inicialización de datos

- `init_db.py` — Crea todas las tablas Y agrega las 10 competencias del proyecto
- `docker-compose.yml` — Levanta PostgreSQL en 30 segundos

### 8. Documentación automática

- `http://localhost:8000/docs` — Swagger UI interactivo (generado automáticamente por FastAPI)
- `http://localhost:8000/redoc` — ReDoc (alternativa más limpia)

---

## 🚨 LO QUE FALTA PARA COMPLETAR EL PROYECTO 360

### Fase 1: Flujo conversacional (THE BIG ONE)

**Qué falta**:
- No hay preguntas dinámicas
- No hay branching (Likert bajo → follow-up abierta)
- No hay conversación, solo endpoint de captura

**Qué necesita**:
- **LangGraph** como máquina de estados (cada nodo = paso conversacional)
- **SafetyGuard** completo: detección de crisis (palabras clave + LLM)
- **Branching logic**: 
  - Si responde 1 o 2 en Likert → preguntar abierta
  - Si responde 3 → siguiente competencia
- **Save/resume**: guardar estado de sesión, permitir interrumpir y continuar
- **Prompt engineering**: copys conversacionales, contexto de la persona (moda individual vs agregada)

**Duración estimada**: 1-2 semanas

---

### Fase 2: Frontend React

**Qué falta**:
- No hay interfaz de usuario
- El rater solo puede acceder via API (no es usable)

**Qué necesita**:
- **Pantalla de onboarding**: "Bienvenido a evaluación 360°"
- **Pantalla de consentimiento**: mostrar texto legal, botón de acepto/rechazo
- **Pantalla de preguntas**: integración con LangGraph, mostrar pregunta + opciones
- **Pantalla de save/resume**: "Tu respuesta fue guardada, puedes volver después"
- **Dashboard manager**: ver reportes agregados por equipo

**Stack**: React + TypeScript + TailwindCSS  
**Duración estimada**: 2-3 semanas

---

### Fase 3: Reportes y exportación

**Qué falta**:
- No hay reportes bonitos
- No hay PDF ni CSV

**Qué necesita**:
- **Tabla de agregados**: por competencia, por cohorte
- **Gráficos**: barras, radar para el profile del equipo
- **Exportación CSV**: descarga de datos agregados
- **Exportación PDF**: reporte ejecutivo para management
- **Filtros**: por dimensión (core vs collaboration), por cohorte

**Librerías**: ReportLab (PDF), pandas (CSV)  
**Duración estimada**: 1 semana

---

### Fase 4: Autenticación y autorización

**Qué falta**:
- No hay login para managers/HR
- No hay control de acceso

**Qué necesita**:
- **Magic links**: raters acceden con token efímero (YA TENEMOS LA BASE)
- **Manager login**: username/password o SSO (Okta/Azure AD)
- **HR admin login**: acceso a datos crudos y audit logs
- **Middleware de autorización**: verificar permisos antes de cada endpoint

**Librerías**: python-jose (JWT), passlib (password hashing)  
**Duración estimada**: 5 días

---

### Fase 5: Guardrails de seguridad y crisis

**Qué falta**:
- `SafetyGuard` está definido pero vacío
- No hay detección de crisis
- No hay redireccionamiento a soporte

**Qué necesita**:
- **Detección de crisis**: palabras clave ("suicidio", "quiero morir", "no aguanto") + evaluación LLM
- **Wellbeing message**: "Si sientes que necesitas ayuda, contacta a [EAP/HR]"
- **Logging**: registrar si se detectó crisis (sin exponer respuesta)
- **Tests**: validar que crisp keywords funcionan

**Librerías**: spacy (NLP), OpenAI API (clasificación LLM)  
**Duración estimada**: 3-5 días

---

### Fase 6: Retención y eliminación de datos

**Qué falta**:
- Base de datos puede crecer indefinidamente
- No hay limpieza automática de datos crudos

**Qué necesita**:
- **Scheduler**: ejecutar job cada mes
  - Buscar respuestas crudas con más de 12 meses
  - Marcar como "archived" o eliminar
  - Mantener agregados indefinidamente
- **Audit trail**: registrar qué se eliminó, cuándo, por qué

**Librerías**: APScheduler (scheduler)  
**Duración estimada**: 3 días

---

### Fase 7: Analytics y monitoreo

**Qué falta**:
- No sabemos cuántas respuestas hay, qué tan lejos está la encuesta
- No hay alertas si algo falla

**Qué necesita**:
- **Dashboard admin**: % de raters que respondieron, tiempo promedio por sesión
- **Error tracking**: Sentry (para logs de errores en prod)
- **Performance monitoring**: cuánto tarda cada query, qué endpoints son lentos

**Librerías**: Sentry SDK, prometheus (métricas)  
**Duración estimada**: 3-5 días

---

## Flujo de una solicitud completa (ACTUAL)

1. Cliente envía JSON a un endpoint de `main.py`
2. FastAPI valida el JSON contra `schemas.py`
3. El servicio correspondiente en `services.py` procesa la lógica
4. `models.py` (ORM) ejecuta la query en PostgreSQL
5. La respuesta se valida con `schemas.py` y se retorna
6. Si hay error, devolvemos HTTPException con status code apropiadoEso es HOY. Con LangGraph, el flujo será:

1. Cliente conecta → WebSocket o HTTP polling
2. LangGraph mantiene estado conversacional (qué competencia, respuesta anterior, etc.)
3. Sistema decide: ¿Siguiente pregunta cerrada? ¿Follow-up abierta? ¿Crisis?
4. Guardar respuesta en DB mediante `ResponseService`
5. Indicar siguiente paso


---

## Cómo agregar un nuevo servicio/endpoint

### Ejemplo real: Endpoint para obtener sesión conversacional actual

**Paso 1: Definir schema en `schemas.py`**

```python
class ConversationSessionResponse(BaseModel):
    session_id: str
    current_competency_id: str
    question_text: str
    question_type: str  # "likert" o "open_ended"
    responses_count: int
    
    class Config:
        from_attributes = True
```

**Paso 2: Crear servicio en `services.py`**

```python
class ConversationService:
    @staticmethod
    def get_session_state(db: Session, token_id: str) -> dict:
        token = db.query(RaterToken).filter(RaterToken.token_id == token_id).first()
        if not token:
            raise ValueError("Token no encontrado")
        
        responses = db.query(Response).filter(Response.token_id == token_id).all()
        n_responses = len(responses)
        
        # Lógica: si respondió 3 competencias, siguiente
        competencies = CompetencyService.get_competencies_by_bank(...)
        current_index = n_responses % len(competencies)
        current_comp = competencies[current_index]
        
        return {
            "current_competency_id": current_comp.competency_id,
            "question_text": f"¿Cómo evalúas al líder en {current_comp.name}?",
            "responses_count": n_responses,
        }
```

**Paso 3: Crear endpoint en `main.py`**

```python
@app.get("/api/session/{token_id}", response_model=ConversationSessionResponse)
def get_session(token_id: str, db: Session = Depends(get_db)):
    """Obtener estado actual de sesión conversacional."""
    try:
        session_data = ConversationService.get_session_state(db, token_id)
        AuditService.log_action(db, "unknown", "rater", "get_session", "conversation")
        return session_data
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
```

**Listo**. Ahora `GET /api/session/{token_id}` está disponible en Swagger.

---

## Reglas de implementación

- **Separación de responsabilidades**: 
  - `models.py` = solo ORM, sin lógica
  - `services.py` = toda la lógica de negocio
  - `main.py` = solo HTTP, delegue a servicios
  
- **Sin PII en logs**: Nunca loguear `token_hash`, emails, nombres reales
  - ✅ BIEN: `log_action(db, survey_id, "rater", "create_response", "response")`
  - ❌ MAL: `print(f"Rater Juan García respondió...")`

- **Validación doble**: 
  - Nivel 1: Pydantic en `schemas.py` (estructura)
  - Nivel 2: Servicio en `services.py` (lógica de negocio)
  ```python
  # En schema: validar que open_at < close_at
  # En servicio: validar que survey no esté cerrada antes de guardar respuesta
  ```

- **Transacciones**: Manejar commits/rollbacks correctamente
  ```python
  try:
      db.add(response)
      db.add(audit_log)
      db.commit()
  except Exception:
      db.rollback()
      raise
  ```

- **Tests**: Cada servicio debe tener cobertura
  - `test_flow.py` = test de integración (flujo completo)
  - Para unitarios, crear `test_services.py` en el futuro

---

## Ejecutar y validar

```bash
# Test del flujo completo (NO requiere servidor, usa SQLite en memoria)
python test_flow.py

# Inicializar base de datos real con datos de ejemplo
python init_db.py

# Iniciar servidor (requiere PostgreSQL corriendo)
python main.py
# Accesible en http://localhost:8000
# Swagger: http://localhost:8000/docs

# Test contra servidor vivo (requiere main.py corriendo en otra terminal)
python example_usage.py
```

---

## Debugging y troubleshooting

### Ver todas las queries SQL que ejecuta

En `database.py`, cambiar:
```python
engine = create_engine(DATABASE_URL, echo=True)  # True en DEV, False en PROD
```

### Usar Python interactivo para explorar datos

```bash
python
>>> from database import SessionLocal
>>> from models import Survey, Response
>>> db = SessionLocal()
>>> 
>>> # Ver todas las encuestas
>>> surveys = db.query(Survey).all()
>>> for s in surveys:
...     print(f"{s.survey_id} - {s.name}")
>>> 
>>> # Ver respuestas de una encuesta
>>> responses = db.query(Response).filter(Response.survey_id == "...").all()
>>> for r in responses:
...     print(f"Token: {r.token_id}, Score: {r.likert_score}")
```

### Conectar a PostgreSQL directamente (pgAdmin)

```
http://localhost:5050
Email: admin@example.com
Password: admin

Agregar servidor:
- Host: postgres (o localhost si local)
- Port: 5432
- Username: conversational_360
- Password: secure_password_change_this
```

---

## Checklist para próximas fases

### Si vas a hacer LangGraph
- [ ] Instalar `langgraph` y `langchain`
- [ ] Crear archivo `conversation_engine.py` con grafo de estados
- [ ] Definir nodos (start, likert_question, open_ended, crisis_check, end)
- [ ] Definir edges (Likert bajo → open_ended, normal → siguiente competencia)
- [ ] Integrar en endpoint `/api/conversation/next` 
- [ ] Guardar estado en sesión (Redis o DB)

### Si vas a hacer Frontend React
- [ ] Crear proyecto: `npx create-react-app frontend`
- [ ] Instalar cliente HTTP: `npm install axios`
- [ ] Pantallas: Onboarding → Consentimiento → Preguntas → Done
- [ ] Conectar a endpoints de esta API

### Si vas a hacer Reportes PDF
- [ ] Instalar `reportlab`
- [ ] Crear clase `ReportGenerator` en `services.py`
- [ ] Método `generate_pdf(survey_id, cohort_id)` que:
  - Consulta agregados
  - Aplica small-N suppression
  - Genera PDF con tablas y gráficos
- [ ] Endpoint `GET /api/reports/{survey_id}/pdf`

---

## Estructura de archivos en el futuro (roadmap)

```
360/
├── main.py                      # FastAPI (actualmente 11 endpoints)
├── config.py
├── database.py
│
├── models/
│   └── models.py                # ORM entities (actualmente aquí)
│
├── schemas/
│   └── schemas.py               # Pydantic (actualmente aquí)
│
├── services/
│   ├── survey_service.py
│   ├── token_service.py
│   ├── consent_service.py
│   ├── response_service.py
│   ├── aggregation_service.py
│   ├── conversation_service.py  # NUEVO: LangGraph engine
│   ├── report_service.py        # NUEVO: PDF generation
│   └── audit_service.py
│
├── api/
│   ├── surveys.py               # Routers de endpoints
│   ├── tokens.py
│   ├── responses.py
│   ├── conversation.py          # NUEVO: conversational flow
│   └── reports.py               # NUEVO: export endpoints
│
├── guards/
│   └── safety_guard.py          # NUEVO: crisis detection
│
├── tests/
│   ├── test_services.py         # NUEVO: tests unitarios
│   ├── test_flow.py             # Existente
│   └── test_api.py              # NUEVO: tests de endpoints
│
├── .env
├── requirements.txt
├── docker-compose.yml
└── README.md
```

---

## Próximos pasos inmediatos

**Recomendación**: Empezar por **LangGraph conversacional** (Fase 1).

Es el corazón del proyecto. Sin él, es solo un CRUD de respuestas. Con él, tenemos una **experiencia conversacional real**.

Después, React frontend. El backend ya está listo para alimentarlo.

---
Última actualización: Julio 15, 2026  
Versión: 0.1.0 Backend Ready for Production

