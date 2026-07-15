# ERD — Conversational 360° Leadership Feedback

## Objetivo
Este ERD modela la separación entre identidad y contenido de respuesta, siguiendo la regla de negocio central del proyecto: las respuestas deben quedar vinculadas a un token efímero y no a una identidad real.

## Principios de diseño
- No existe una relación directa entre una respuesta y una persona real.
- El acceso del rater se entrega mediante un token temporal.
- El consentimiento se registra por sesión/token.
- Las respuestas crudas se conservan solo por el periodo indicado y luego se eliminan.
- Los resultados agregados se mantienen de forma anónima.

## Diagrama ER
```mermaid
erDiagram
    SURVEY ||--o{ RATER_TOKEN : issues
    SURVEY ||--o{ RESPONSE : collects
    SURVEY ||--o{ AGGREGATED_RESULT : produces
    SURVEY ||--o{ COMPETENCY_BANK_VERSION : uses
    COMPETENCY_BANK_VERSION ||--o{ COMPETENCY : contains
    RATER_TOKEN ||--o{ CONSENT_RECORD : records
    RATER_TOKEN ||--o{ RESPONSE : authorizes
    RESPONSE }o--|| COMPETENCY : answers
    AUDIT_LOG }o--|| SURVEY : tracks

    SURVEY {
        uuid survey_id PK
        string name
        datetime open_at
        datetime close_at
        string status
    }

    RATER_TOKEN {
        uuid token_id PK
        uuid survey_id FK
        string token_hash
        datetime issued_at
        datetime expires_at
        datetime submitted_at
        string status
    }

    CONSENT_RECORD {
        uuid consent_id PK
        uuid token_id FK
        string consent_version
        boolean accepted
        datetime accepted_at
        string scope
    }

    COMPETENCY_BANK_VERSION {
        uuid competency_bank_version_id PK
        string version_label
        datetime effective_from
        datetime effective_to
    }

    COMPETENCY {
        uuid competency_id PK
        uuid competency_bank_version_id FK
        string name
        string dimension
        boolean is_active
    }

    RESPONSE {
        uuid response_id PK
        uuid token_id FK
        uuid survey_id FK
        uuid competency_id FK
        int likert_score
        text open_text
        datetime created_at
    }

    AGGREGATED_RESULT {
        uuid result_id PK
        uuid survey_id FK
        uuid competency_id FK
        string cohort_id
        decimal avg_score
        int n_responses
        boolean suppressed
        datetime computed_at
    }

    AUDIT_LOG {
        uuid log_id PK
        uuid survey_id FK
        string user_role
        string action
        string resource_type
        datetime timestamp
    }
```

## Notas de implementación
- El campo `token_id` en `Response` nunca debe apuntar a una identidad personal.
- `RaterToken` es el único vínculo de acceso y debe invalidarse al completar la sesión.
- Los reportes agregados deben construirse solo a partir de `AggregatedResult` y no de respuestas individuales.
- La tabla `AuditLog` debe registrar acciones administrativas sin exponer contenido del rater.
