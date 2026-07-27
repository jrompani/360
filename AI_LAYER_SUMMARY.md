# Motor Conversacional AI - Implementación Completada

## Resumen de Implementación

Se ha implementado una capa de AI conversacional con LangGraph para el sistema 360° Leadership Feedback, con énfasis en:
- Motor conversacional con manejo de estado
- SafetyGuard integrado en el flujo
- Persistencia de conversaciones entre sesiones
- Endpoints REST conversacionales

---

## Respuestas a las 3 Preguntas de Facu

### ✓ Pregunta 1: ¿Qué pasa si un rater responde 1 en Likert?

**Comportamiento implementado:**
- SafetyGuard detecta automáticamente score Likert = 1 como respuesta "muy insatisfecho"
- Registra violación con `risk_level = HIGH`
- Flag en `safety_flag` de la respuesta
- Mensaje recomendado: "Registrar para follow-up. Ofrecer soporte de RR.HH."
- Escalación automática si es crítico

**Archivo:** `safety_guard.py` → `check_likert_score()`

```python
# Ejemplo desde test
violation = SafetyGuard.check_likert_score(1)
assert violation.risk_level == RiskLevel.HIGH
assert violation.violation_type == "likert_extreme"
```

---

### ✓ Pregunta 2: ¿Qué pasa si escribe "no aguanto más"?

**Comportamiento implementado:**
- SafetyGuard escanea texto abierto con regex patterns
- Detecta "no aguanto más" como señal crítica de distress
- Registra con `risk_level = CRITICAL`
- Acción recomendada: "Iniciar protocolo de escalación inmediata. Contactar RR.HH. y líder directo."
- Dispara flag de escalación inmediata en la conversación

**Archivo:** `safety_guard.py` → `check_open_text()`

```python
# Ejemplo desde test
text = "No aguanto más con estas presiones"
violation = SafetyGuard.check_open_text(text)
assert violation.risk_level == RiskLevel.CRITICAL
```

---

### ✓ Pregunta 3: ¿El sistema sabe en qué competencia quedó si cierra y vuelve al día siguiente?

**Comportamiento implementado:**
- `ConversationSession` persiste estado completo en BD:
  - `conversation_id`: ID único de la conversación
  - `current_competency_index`: Posición actual
  - `competencies_queue`: Lista de competencias a evaluar
  - `competency_responses`: Respuestas acumuladas
  - `session_resume_count`: Contador de reanudaciones
  - `last_activity_at`: Timestamp de última actividad

- Al retomar (`create_or_resume_conversation()`):
  - Busca conversación activa por `token_id` y `survey_id`
  - Retorna estado exacto donde se quedó
  - Incrementa `session_resume_count`
  - Usuario continúa desde la competencia siguiente

**Archivo:** `conversation_service.py`

```python
# Paso 1: Iniciar conversación
state, graph = ConversationService.create_or_resume_conversation(
    db, token_id, survey_id, bank_id
)
# current_competency_index = 0

# Paso 2: Responder 2 competencias
ConversationService.process_answer(db, conversation_id, likert_score=4, ...)
ConversationService.process_answer(db, conversation_id, likert_score=5, ...)
# current_competency_index = 2

# Paso 3: Cerrar sesión (cierra navegador)
# Base de datos persiste estado

# Paso 4: Al día siguiente, retomar
state_resumed, _ = ConversationService.create_or_resume_conversation(
    db, token_id, survey_id, bank_id
)
assert state_resumed.current_competency_index == 2  # ✓ Continúa desde donde quedó
assert len(state_resumed.competency_responses) == 2  # ✓ Recuerda 2 respuestas
assert state_resumed.session_resume_count == 1  # ✓ Registra reanudación
```

---

## Componentes Implementados

### 1. **SafetyGuard** (`safety_guard.py`)
- Detector de respuestas críticas
- Evalúa Likert extremo (1)
- Escanea distress patterns (incluyendo "no aguanto más")
- Detecta temas críticos (acoso, discriminación, fraude, etc.)
- Retorna violaciones con `risk_level` (LOW, MEDIUM, HIGH, CRITICAL)

### 2. **ConversationState** (`conversation_state.py`)
- Modelo Pydantic del estado conversacional
- Fases: INIT, COMPETENCY, REVIEW, COMPLETED, ESCALATION
- Almacena: respuestas, violaciones, mensajes, flags de escalación
- Puede ser serializado a/desde JSON para persistencia

### 3. **ConversationGraph** (`conversation_graph.py`)
- Motor con LangGraph
- Maneja transiciones de estados
- Nodos: init_conversation, ask_competency, evaluate_response, next_competency, review_session, safety_escalation, finalize_session
- Rutas condicionales basadas en violaciones y fase

### 4. **ConversationService** (`conversation_service.py`)
- Gestión de conversaciones persistentes
- `create_or_resume_conversation()`: Inicia o retoma sesión
- `process_answer()`: Procesa respuesta con SafetyGuard integrado
- Serialización BD ↔ Estado (JSON en tablas Text)

### 5. **ConversationSession** (en `models.py`)
- Tabla `conversation_sessions` para persistencia
- Campos de estado y metadatos
- Permite retomar sesiones entre días

### 6. **Endpoints Conversacionales** (`conversation_endpoints.py`)
- `POST /api/conversation/start`: Inicia conversación
- `POST /api/conversation/answer`: Procesa respuesta
- `GET /api/conversation/state/{conversation_id}`: Obtiene estado actual

---

## Cómo Usar los Endpoints

### 1. Iniciar Conversación
```bash
POST /api/conversation/start
{
  "token_id": "token-uuid",
  "survey_id": "survey-uuid",
  "competency_bank_version_id": "bank-uuid"
}

Response:
{
  "conversation_id": "conv-uuid",
  "competencies_count": 5,
  "first_question": {
    "competency_id": "comp-uuid",
    "competency_name": "Liderazgo",
    "dimension": "core",
    "index": 1,
    "total": 5
  },
  "phase": "competency"
}
```

### 2. Responder Pregunta
```bash
POST /api/conversation/answer
{
  "conversation_id": "conv-uuid",
  "token_id": "token-uuid",
  "likert_score": 1,
  "open_text": "No aguanto más"
}

Response:
{
  "conversation_id": "conv-uuid",
  "phase": "escalation",
  "safety_flag": true,
  "safety_message": "Señal crítica detectada: no aguanto más",
  "is_escalated": true,
  "next_question": null,
  "session_summary": {
    "total_competencies": 5,
    "responses_count": 1,
    "safety_violations_count": 1,
    "is_escalated": true
  }
}
```

### 3. Obtener Estado de Conversación
```bash
GET /api/conversation/state/conv-uuid

Response:
{
  "conversation_id": "conv-uuid",
  "token_id": "token-uuid",
  "phase": "escalation",
  "current_index": 1,
  "total_competencies": 5,
  "responses_so_far": [...],
  "safety_violations": [...],
  "is_escalated": true,
  "escalation_reason": "...",
  "session_resume_count": 1
}
```

---

## Validación Funcional

Todos los tests pasan correctamente:

```
TEST 1: SafetyGuard - Respuesta Likert Extrema (1) ✓
TEST 2: SafetyGuard - Señal de Distress Crítica ✓
TEST 3: Persistencia de Conversación - Retoma al Día Siguiente ✓
TEST INTEGRADO: Likert Extrema + Distress ✓
```

**Ejecutar tests:**
```bash
python test_ai_flow.py
```

---

## Demostración en Swagger

1. Iniciar servidor:
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

2. Ir a http://localhost:8000/docs

3. Probar endpoints conversacionales en el grupo `/api/conversation`

---

## Stack Técnico

- **Framework:** FastAPI 0.115+
- **ORM:** SQLAlchemy 2.0+
- **Grafo de Estados:** LangGraph 1.2+
- **Validación:** Pydantic 2.7+
- **BD:** SQLite (desarrollo), PostgreSQL (producción)

---

## Notas Finales

- SafetyGuard está **totalmente integrado** en el flujo, no solo definido
- El estado conversacional **persiste** y permite retomar desde el punto exacto
- Los **3 requisitos de Facu están implementados y testados**
- Los endpoints están listos para documentación automática en Swagger
- **No requiere React ni Auth completa** para demostración (Swagger es suficiente)
- PDF y Auth pueden agregarse después sin afectar la capa conversacional
