#!/usr/bin/env python3
"""Seed test data and exercise conversation endpoints.

Usage:
  python scripts/seed_test_data.py --base-url http://localhost:8000

Ensure backend is running and `requests` is installed: pip install requests
"""
import argparse
import json
import sys
import time

import requests


def _try_extract(resp_json, keys):
    for k in keys:
        if k in resp_json:
            return resp_json[k]
    # try nested
    for v in resp_json.values():
        if isinstance(v, dict):
            for k in keys:
                if k in v:
                    return v[k]
    return None


class Seeder:
    def __init__(self, base_url):
        self.base = base_url.rstrip("/")

    def create_survey(self, name="Evaluación 360 Q3"):
        url = f"{self.base}/api/surveys"
        body = {"name": name, "open_at": "2026-08-04T00:00:00", "close_at": "2026-09-04T00:00:00"}
        r = requests.post(url, json=body)
        r.raise_for_status()
        data = r.json()
        survey_id = _try_extract(data, ["survey_id", "id", "uuid"]) or data
        print("Created survey:", survey_id)
        return survey_id

    def list_surveys(self):
        url = f"{self.base}/api/surveys"
        r = requests.get(url)
        r.raise_for_status()
        return r.json()

    def create_bank(self):
        url = f"{self.base}/api/competency-banks"
        r = requests.post(url)
        r.raise_for_status()
        data = r.json()
        bank_id = _try_extract(data, ["competency_bank_version_id", "id", "bank_id"]) or data
        print("Created competency bank:", bank_id)
        return bank_id

    def add_competency(self, bank_id, name, dimension="core"):
        url = f"{self.base}/api/competencies"
        params = {"bank_id": bank_id}
        body = {"name": name, "dimension": dimension}
        r = requests.post(url, params=params, json=body)
        r.raise_for_status()
        data = r.json()
        comp_id = _try_extract(data, ["competency_id", "id"]) or data
        print(f"Added competency '{name}':", comp_id)
        return comp_id

    def create_token(self, survey_id):
        url = f"{self.base}/api/tokens"
        r = requests.post(url, json={"survey_id": survey_id})
        r.raise_for_status()
        data = r.json()
        token_id = _try_extract(data, ["token_id", "id", "token"]) or data
        print("Created token:", token_id)
        return token_id

    def create_consent(self, token_id):
        url = f"{self.base}/api/consent"
        r = requests.post(url, json={"token_id": token_id, "accepted": True})
        r.raise_for_status()
        print("Consent recorded for token", token_id)
        return r.json()

    def start_conversation(self, token_id, survey_id, bank_id=None):
        url = f"{self.base}/api/conversation/start"
        body = {"token_id": token_id, "survey_id": survey_id, "competency_bank_version_id": bank_id}
        r = requests.post(url, json=body)
        r.raise_for_status()
        data = r.json()
        conv_id = _try_extract(data, ["conversation_id", "id"]) or data
        print("Started conversation:", conv_id)
        return conv_id, data

    def answer_conversation(self, conversation_id, token_id, likert, open_text=None):
        url = f"{self.base}/api/conversation/answer"
        body = {"conversation_id": conversation_id, "token_id": token_id, "likert_score": likert, "open_text": open_text}
        r = requests.post(url, json=body)
        r.raise_for_status()
        data = r.json()
        print(f"Answered conversation {conversation_id}: likert={likert}")
        return data

    def get_state(self, conversation_id):
        url = f"{self.base}/api/conversation/state/{conversation_id}"
        r = requests.get(url)
        r.raise_for_status()
        return r.json()

    def aggregate_competency(self, survey_id, competency_id):
        url = f"{self.base}/api/aggregates/{survey_id}/{competency_id}"
        r = requests.post(url)
        r.raise_for_status()
        return r.json()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", default="http://localhost:8000")
    p.add_argument("--skip-create-survey", action="store_true")
    p.add_argument("--survey-id", default=None)
    args = p.parse_args()

    s = Seeder(args.base_url)

    # ensure health
    try:
        h = requests.get(f"{args.base_url}/health")
        h.raise_for_status()
        print('Health OK:', h.json())
    except Exception as e:
        print('Health check failed:', e)
        sys.exit(1)

    # create or use survey
    if args.survey_id:
        survey_id = args.survey_id
    elif args.skip_create_survey:
        print('Skipping survey creation but no survey_id provided.')
        sys.exit(1)
    else:
        survey_id = s.create_survey()

    bank_id = s.create_bank()

    # add example competencies
    comps = []
    for name in ["Delivery", "People Development", "Strategic Thinking"]:
        comp_id = s.add_competency(bank_id, name)
        comps.append(comp_id)

    token_id = s.create_token(survey_id)
    s.create_consent(token_id)

    conv_id, conv_payload = s.start_conversation(token_id, survey_id, bank_id)

    # simulate answering three questions with varying likert values
    for i, comp in enumerate(comps):
        likert = [1, 2, 3][i % 3]
        text = f"Prueba automática respuesta {i+1} para {comp}"
        res = s.answer_conversation(conv_id, token_id, likert, open_text=text)
        time.sleep(0.3)

    state = s.get_state(conv_id)
    print('Final conversation state:')
    print(json.dumps(state, indent=2, ensure_ascii=False))

    # aggregate first competency
    try:
        agg = s.aggregate_competency(survey_id, comps[0])
        print('Aggregate result for', comps[0], json.dumps(agg, indent=2, ensure_ascii=False))
    except Exception as e:
        print('Aggregation failed (maybe endpoint not implemented):', e)


if __name__ == '__main__':
    main()
