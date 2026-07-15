"""
Script de ejemplo para usar la API de Conversational 360° Feedback.
Ejecutar después de que el servidor esté activo: python example_usage.py
"""

import requests
from datetime import datetime, timedelta
import json

BASE_URL = "http://localhost:8000/api"


def print_response(title, response):
    print(f"\n{title}")
    print(f"Status: {response.status_code}")
    if response.ok:
        print(f"Response:\n{json.dumps(response.json(), indent=2, default=str)}")
    else:
        print(f"Error: {response.text}")


def main():
    print("=" * 60)
    print("Ejemplo de uso de API: Conversational 360° Feedback")
    print("=" * 60)

    # 1. Crear encuesta
    print("\n[1] Creando encuesta...")
    survey_data = {
        "name": "Evaluación 360° - Q3 2026",
        "open_at": datetime.utcnow().isoformat(),
        "close_at": (datetime.utcnow() + timedelta(days=30)).isoformat()
    }
    survey_response = requests.post(f"{BASE_URL}/surveys", json=survey_data)
    print_response("POST /surveys", survey_response)
    survey_id = survey_response.json()["survey_id"]

    # 2. Crear banco de competencias
    print("\n[2] Creando banco de competencias...")
    bank_response = requests.post(f"{BASE_URL}/competency-banks")
    print_response("POST /competency-banks", bank_response)
    bank_id = bank_response.json()["competency_bank_version_id"]

    # 3. Agregar competencias
    print("\n[3] Agregando competencias...")
    competencies = [
        {"name": "Delivery", "dimension": "core"},
        {"name": "Level of Autonomy", "dimension": "core"},
        {"name": "Customer Orientation", "dimension": "core"},
    ]
    comp_ids = []
    for comp in competencies:
        comp_response = requests.post(
            f"{BASE_URL}/competencies",
            json=comp,
            params={"bank_id": bank_id}
        )
        print_response(f"POST /competencies - {comp['name']}", comp_response)
        comp_ids.append(comp_response.json()["competency_id"])

    # 4. Emitir token para rater
    print("\n[4] Emitiendo token para rater...")
    token_data = {"survey_id": survey_id}
    token_response = requests.post(f"{BASE_URL}/tokens", json=token_data)
    print_response("POST /tokens", token_response)
    token_id = token_response.json()["token_id"]

    # 5. Registrar consentimiento
    print("\n[5] Registrando consentimiento...")
    consent_data = {"token_id": token_id, "accepted": True}
    consent_response = requests.post(f"{BASE_URL}/consent", json=consent_data)
    print_response("POST /consent", consent_response)

    # 6. Capturar respuestas
    print("\n[6] Capturando respuestas del rater...")
    for i, comp_id in enumerate(comp_ids):
        response_data = {
            "token_id": token_id,
            "survey_id": survey_id,
            "competency_id": comp_id,
            "likert_score": (i % 3) + 1,
            "open_text": f"Comentario sobre competencia {i+1}"
        }
        response_resp = requests.post(f"{BASE_URL}/responses", json=response_data)
        print_response(f"POST /responses - Competencia {i+1}", response_resp)

    # 7. Obtener respuestas del rater
    print("\n[7] Obteniendo respuestas del rater...")
    responses_get = requests.get(f"{BASE_URL}/responses/{token_id}")
    print_response(f"GET /responses/{token_id}", responses_get)

    # 8. Generar agregados
    print("\n[8] Generando agregados...")
    for i, comp_id in enumerate(comp_ids):
        agg_response = requests.post(f"{BASE_URL}/aggregates/{survey_id}/{comp_id}")
        print_response(f"POST /aggregates - Competencia {i+1}", agg_response)

    # 9. Obtener todos los agregados
    print("\n[9] Obteniendo todos los agregados...")
    aggregates_get = requests.get(f"{BASE_URL}/aggregates/{survey_id}")
    print_response(f"GET /aggregates/{survey_id}", aggregates_get)

    # 10. Health check
    print("\n[10] Health check...")
    health_response = requests.get(f"{BASE_URL.replace('/api', '')}/health")
    print_response("GET /health", health_response)

    print("\n" + "=" * 60)
    print("✓ Ejemplo completado")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except requests.exceptions.ConnectionError:
        print("\nError: No se puede conectar a http://localhost:8000")
        print("Asegúrate de que el servidor esté corriendo: python main.py")
