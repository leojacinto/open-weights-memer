"""
Verifies that our least-privilege GCP Service Account key (outputs/sn-byok-sa-key.json)
can mint an OAuth2 Bearer token and invoke the tuned Vertex AI Gemini 3.5 Flash endpoint
via the EXACT raw HTTPS REST JSON payload that ServiceNow will send.
"""
import json
import time
from pathlib import Path

import truststore

truststore.inject_into_ssl()

import httpx
from google.oauth2 import service_account
from google.auth.transport.requests import Request

ROOT = Path(__file__).resolve().parent.parent
KEY_PATH = ROOT / "outputs" / "sn-byok-sa-key.json"
REST_URL = (
    "https://aiplatform.us.rep.googleapis.com/v1beta1/"
    "projects/YOUR_PROJECT_NUMBER/locations/us/endpoints/YOUR_ENDPOINT_ID:generateContent"
)

SYSTEM_PROMPT = (
    "You are SN-Memer, a battle-hardened ServiceNow architect and developer. "
    "Give technically accurate ServiceNow answers, valid Fluent/Now SDK TypeScript, "
    "and strict JSON tool calls when tools are provided. Keep code and tool calls "
    "100% clean; deliver your explanations with sharp ServiceNow/IT meme wise-cracks."
)


def main():
    creds = service_account.Credentials.from_service_account_file(
        str(KEY_PATH),
        scopes=["https://www.googleapis.com/auth/cloud-platform"],
    )
    creds.refresh(Request())
    print(f"Minted OAuth2 access token for: {creds.service_account_email}")

    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": "Confirm you are live as a ServiceNow BYOK endpoint on Vertex AI and drop a quick ServiceNow meme about Update Sets."
                    }
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.35,
            "maxOutputTokens": 512,
            "thinkingConfig": {"thinkingLevel": "MINIMAL"},
        },
    }

    t0 = time.time()
    resp = httpx.post(
        REST_URL,
        headers={
            "Authorization": f"Bearer {creds.token}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=60.0,
    )
    dt = round(time.time() - t0, 2)
    print(f"HTTP {resp.status_code} in {dt}s")
    if resp.status_code >= 400:
        print("Error body:", resp.text)
    resp.raise_for_status()
    data = resp.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    print("\n--- Tuned Vertex AI SA REST Response ---\n")
    print(text)

    out = ROOT / "outputs" / "vertex_sa_smoke.json"
    out.write_text(
        json.dumps(
            {
                "service_account": creds.service_account_email,
                "rest_url": REST_URL,
                "status_code": resp.status_code,
                "latency_s": dt,
                "response": text,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"\nSaved -> {out}")


if __name__ == "__main__":
    main()
