# Backend Conversational 360° Leadership Feedback

## Estructura del proyecto

```
360/
├── main.py                        # Aplicación FastAPI principal
├── config.py                      # Configuración del proyecto
├── database.py                    # Conexión y sesión de base de datos
├── models.py                      # Modelos SQLAlchemy
├── schemas.py                     # Schemas Pydantic para validación
├── services.py                    # Lógica de negocio y servicios
├── test_flow.py                   # Test del flujo completo
├── requirements.txt               # Dependencias Python
├── .env.example                   # Plantilla de variables de entorno
├── diseno-clases-360.md          # Diseño de clases (referencia)
├── erd-identity-separation.md    # Diagrama ER y separación de identidad
└── modelo-dominio-step2.py       # Modelo de dominio inicial
```

## Paso 1: Configuración del entorno

### Requisitos previos
- Python 3.9+
- PostgreSQL 12+

### Instalación
```bash
# Clonar o navegar al directorio del proyecto
cd /path/to/360

# Crear entorno virtual
python -m venv venv

# Activar entorno virtual
# En Windows:
venv\Scripts\activate
# En macOS/Linux:
source venv/bin/activate

# Instalar dependencias
pip install -r requirements.txt
```

### Configurar base de datos
```bash
# Crear archivo .env basado en .env.example
cp .env.example .env

# Editar .env con los detalles de tu PostgreSQL
# DATABASE_URL=postgresql://user:password@localhost:5432/conversational_360
```

## Paso 2: Iniciar el backend

```bash
# Opción A: Con uvicorn directamente
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Opción B: Con python
python main.py
```

El servidor estará disponible en: http://localhost:8000

Documentación interactiva: http://localhost:8000/docs

## Paso 3: Probar el flujo completo

```bash
python test_flow.py
```

Esto ejecutará un test de todo el flujo:
1. Crear encuesta
2. Crear banco de competencias
3. Agregar competencias
4. Emitir token para rater
5. Registrar consentimiento
6. Capturar respuestas
7. Generar agregados
8. Validar reglas de seguridad

## Endpoints principales

### Encuestas
- `POST /api/surveys` — Crear nueva encuesta
- `GET /api/surveys/{survey_id}` — Obtener detalles de encuesta

### Tokens
- `POST /api/tokens` — Emitir token efímero para rater

### Consentimiento
- `POST /api/consent` — Registrar consentimiento
- `GET /api/consent/{token_id}` — Obtener registro de consentimiento

### Respuestas
- `POST /api/responses` — Guardar respuesta de rater
- `GET /api/responses/{token_id}` — Obtener respuestas de un rater

### Competencias
- `POST /api/competency-banks` — Crear banco de competencias
- `POST /api/competencies` — Agregar competencia
- `GET /api/competencies/{bank_id}` — Obtener competencias

### Agregación
- `POST /api/aggregates/{survey_id}/{competency_id}` — Generar agregado
- `GET /api/aggregates/{survey_id}` — Obtener todos los agregados

## Arquitectura

### Flujo de seguridad y anonimato

1. **Emisión de token**: El admin emite un `RaterToken` efímero sin PII
2. **Consentimiento**: El rater debe aceptar antes de continuar
3. **Captura de respuesta**: La respuesta se vincula al token, no a identidad
4. **Validación**: Cada respuesta requiere token válido y consentimiento
5. **Anonimización**: Los agregados se calculan sin re-vinculación a identidades
6. **Retención**: Las respuestas crudas se eliminan tras 12 meses

### Reglas de negocio implementadas

- **Consentimiento bloqueante**: Sin aceptación no hay acceso a preguntas
- **Small-N suppression**: Agregados con < 3 respuestas se marcan como suprimidos
- **Sin PII en respuestas**: `response.token_id` nunca apunta a identidad real
- **Tokens efímeros**: Expiración automática tras 7 días
- **Audit logging**: Todas las acciones se registran por rol y timestamp

## Próximos pasos

1. **Flujo conversacional**: Implementar LangGraph para diálogo dinámico
2. **Frontend React**: Interfaz de rater y manager
3. **Reportes avanzados**: PDFs con gráficos y análisis
4. **Integración de crisis**: Detección y redireccionamiento automático

---
Versión: 0.1.0 | Fecha: Julio 2026
