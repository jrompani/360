# Seed Test Data — Instrucciones rápidas

Este documento explica cómo usar `scripts/seed_test_data.py` para generar datos de prueba y recorrer el flujo conversacional de la API.

**Requisitos**
- Backend corriendo en `http://localhost:8000` (por defecto). Ejecutá `python main.py` o `uvicorn main:app --reload --port 8000`.
- Virtualenv activado (recomendado).
- Python 3.10+ y paquete `requests` instalado.

**Archivos relevantes**
- `scripts/seed_test_data.py` — script que crea survey, banco de competencias, competencias, token, registra consentimiento, inicia conversación, responde preguntas y pide agregado.
- `postman_collection.json` — colección Postman para probar endpoints manualmente.

**Instalación / Preparación**
PowerShell (Windows):

```powershell
cd C:\Users\JuanCruz\Downloads\PLURALIT\360
.\.venv\Scripts\Activate.ps1
pip install requests
```

Bash (Linux / macOS):

```bash
cd ~/Downloads/PLURALIT/360
source .venv/bin/activate
pip install requests
```

**Ejecución básica**
Ejecutar el script usando la URL base por defecto:

```powershell
python scripts\seed_test_data.py --base-url http://localhost:8000
```

Si ya tenés una `survey_id` creada y querés usarla en vez de crear una nueva:

```powershell
python scripts\seed_test_data.py --base-url http://localhost:8000 --survey-id cff27e66-cb99-4d73-920e-78dc81eb7f3b
```

Salida esperada: el script imprimirá los IDs creados (survey_id, bank_id, competency_id(s), token_id, conversation_id) y el estado final de la conversación en formato JSON.

**Qué hace el script (resumen de funciones)**
- `create_survey(name)`: Llama `POST /api/surveys` para crear una nueva encuesta y devuelve su id.
- `list_surveys()`: Llama `GET /api/surveys` para listar encuestas (diagnóstico).
- `create_bank()`: Llama `POST /api/competency-banks` para crear un banco de competencias y devuelve `bank_id`.
- `add_competency(bank_id, name, dimension)`: Llama `POST /api/competencies?bank_id=...` para agregar una competencia al banco.
- `create_token(survey_id)`: Llama `POST /api/tokens` para generar un token de rater asociado a la encuesta.
- `create_consent(token_id)`: Llama `POST /api/consent` para registrar que el rater aceptó el consentimiento.
- `start_conversation(token_id, survey_id, bank_id)`: Llama `POST /api/conversation/start` y devuelve `conversation_id`.
- `answer_conversation(conversation_id, token_id, likert, open_text)`: Llama `POST /api/conversation/answer` para enviar una respuesta (likert 1–3 y texto opcional).
- `get_state(conversation_id)`: Llama `GET /api/conversation/state/{conversation_id}` para obtener estado final y flags de seguridad.
- `aggregate_competency(survey_id, competency_id)`: Llama `POST /api/aggregates/{survey_id}/{competency_id}` para calcular/forzar agregado (puede no estar implementado en todos los entornos).

El `main()` orquesta la llamada a estas funciones en este orden:
1. Healthcheck a `GET /health` (verifica backend disponible).
2. Crea encuesta (si no se pasa `--survey-id`).
3. Crea banco de competencias.
4. Agrega 3 competencias de ejemplo: `Delivery`, `People Development`, `Strategic Thinking`.
5. Crea token para la encuesta.
6. Registra consentimiento para el token.
7. Inicia la conversación y responde 3 preguntas simuladas (likert 1,2,3).
8. Consulta estado final y, opcionalmente, solicita agregado para la primera competencia.

**Cómo usar los IDs resultantes**
- Abrí la UI frontend en `http://localhost:3000/`. En la vista `Rater` pegá `token_id` y `survey_id` (y `bank_id` si es necesario) para reproducir la sesión.
- Importá `postman_collection.json` en Postman y configurá la variable `baseUrl` a `http://localhost:8000`. Podés usar los IDs generados para probar las requests en orden.

**Parámetros útiles del script**
- `--base-url`: URL base de la API (default `http://localhost:8000`).
- `--survey-id`: usar encuesta existente en lugar de crear una nueva.
- `--skip-create-survey`: (no implementado en versión actual) — en el script se usan flags mínimas.

**Ejemplo de flujo manual (Postman o curl)**
1. Crear encuesta: `POST /api/surveys` → copiar `survey_id`.
2. Crear banco: `POST /api/competency-banks` → copiar `bank_id`.
3. Agregar competencias: `POST /api/competencies?bank_id={bank_id}`.
4. Crear token: `POST /api/tokens {"survey_id":"{survey_id}"}` → copiar `token_id`.
5. Crear consentimiento: `POST /api/consent {"token_id":"{token_id}","accepted":true}`.
6. Start conversation: `POST /api/conversation/start` con `token_id`, `survey_id`, `competency_bank_version_id`.
7. Answer conversation: `POST /api/conversation/answer` repetidamente hasta terminar.
8. Get state: `GET /api/conversation/state/{conversation_id}`.

**Salida de ejemplo**
El script imprimirá algo como:

```
Created survey: 6b3e519a-fce5-4bfa-afa9-c97dceca3c19
Created competency bank: ffe77295-7ae6-48ee-ace8-357bbd06f055
Added competency 'Delivery': 132d55a4-4ec6-4deb-b764-06b598a8aa75
Created token: 379465cb-6878-4a1e-8424-d1a2cb7a0f6c
Started conversation: 92090b72-3ce4-4308-b824-46c3cf9cec11
Final conversation state: { ... }
```

**Problemas comunes & soluciones rápidas**
- Health check falla: asegurate de que el backend esté corriendo y que `baseUrl` apunte a la máquina correcta.
- `404 Encuesta no encontrada`: usá el `survey_id` que devolvió `Create Survey` o pasa `--survey-id` al script.
- `401 Unauthorized` en `Start Conversation` o `Answer`: verificá que el `token_id` creado y el `survey_id` coincidan y que el consentimiento esté registrado.


---
