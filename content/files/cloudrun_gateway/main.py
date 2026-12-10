"""
SN-Memer Cloud Run Gateway (sn-memer-lab-2026, scale-to-zero).

Endpoints:
  GET  /health              -> liveness check
  POST /v1/incident-meme    -> Multimodal pipeline:
                               1) Calls our fine-tuned Vertex AI `sn-memer` LoRA model
                                  (gemini-3.5-flash endpoint YOUR_ENDPOINT_ID) to roast
                                  the ServiceNow Incident and draft top/bottom meme captions.
                               2) Calls Vertex AI `gemini-2.5-flash-image` (us-central1) to
                                  generate a custom meme image for that Incident.
                               3) Compresses to crisp 768px JPEG (~90-160 KB) so ServiceNow
                                  GlideSysAttachment.writeBase64 attaches it cleanly & fast.
  POST /{full_path:path}    -> Raw Vertex AI generateContent proxy to tuned sn-memer endpoint.
"""
import base64
import io
import json
import os
import re

import google.auth
from google.auth.transport.requests import Request as GoogleAuthRequest
import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from PIL import Image

TUNED_ENDPOINT_URL = os.getenv(
    "TUNED_ENDPOINT_URL",
    "https://aiplatform.us.rep.googleapis.com/v1beta1/"
    "projects/YOUR_PROJECT_NUMBER/locations/us/endpoints/YOUR_ENDPOINT_ID:generateContent",
)
IMAGE_MODEL_URL = os.getenv(
    "IMAGE_MODEL_URL",
    "https://us-central1-aiplatform.googleapis.com/v1/"
    "projects/sn-memer-lab-2026/locations/us-central1/publishers/google/models/gemini-2.5-flash-image:generateContent",
)
GATEWAY_API_KEY = os.getenv("GATEWAY_API_KEY", "")

SYSTEM_PROMPT = (
    "You are SN-Memer, a battle-hardened ServiceNow architect and developer. "
    "Give technically accurate ServiceNow troubleshooting answers with sharp ServiceNow/IT meme wise-cracks."
)

app = FastAPI(title="SN-Memer Multimodal ServiceNow Gateway")
_creds = None


def get_gcp_bearer() -> str:
    global _creds
    if _creds is None:
        _creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    if not _creds.valid:
        _creds.refresh(GoogleAuthRequest())
    return _creds.token


def verify_caller(authorization: str | None, x_goog_api_key: str | None, x_api_key: str | None):
    if not GATEWAY_API_KEY:
        return
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif authorization:
        token = authorization.strip()
    elif x_goog_api_key:
        token = x_goog_api_key.strip()
    elif x_api_key:
        token = x_api_key.strip()
    if token != GATEWAY_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid gateway API key")


def compress_image_to_jpeg_b64(raw_bytes: bytes, max_dim: int = 768, quality: int = 84) -> str:
    im = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality, optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def extract_json_object(text: str) -> dict:
    cleaned = text.strip()
    m = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    return {}


@app.get("/health")
async def health():
    return {"status": "ok", "text_model": TUNED_ENDPOINT_URL, "image_model": IMAGE_MODEL_URL}


@app.post("/v1/incident-meme")
async def incident_meme(
    request: Request,
    authorization: str | None = Header(default=None),
    x_goog_api_key: str | None = Header(default=None, alias="x-goog-api-key"),
    x_api_key: str | None = Header(default=None, alias="x-api-key"),
):
    verify_caller(authorization, x_goog_api_key, x_api_key)
    req = await request.json()
    inc_number = str(req.get("number") or "INC0000001")
    short_desc = str(req.get("short_description") or "Production ServiceNow issue")
    desc = str(req.get("description") or "")
    priority = str(req.get("priority") or "2")
    category = str(req.get("category") or "ITSM")

    gcp_token = get_gcp_bearer()
    headers = {
        "Authorization": f"Bearer {gcp_token}",
        "Content-Type": "application/json",
    }

    # Step 1: Call our fine-tuned Vertex AI SN-Memer model for the roast + meme spec
    prompt = (
        f"ServiceNow Incident {inc_number} (Priority: {priority}, Category: {category})\n"
        f"Short Description: {short_desc}\n"
        f"Description: {desc}\n\n"
        "Respond ONLY with valid JSON (no markdown fences) having exactly these 4 keys:\n"
        '- "roast": 2-4 crisp sentences giving the technically accurate ServiceNow fix plus a sharp ServiceNow/IT meme wise-crack.\n'
        '- "top_text": Short punchy ALL-CAPS top meme caption (max 7 words).\n'
        '- "bottom_text": Short punchy ALL-CAPS bottom meme punchline (max 7 words).\n'
        '- "scene": 1 sentence describing a funny cartoon IT/server-room meme illustration matching this incident.'
    )

    text_payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.45,
            "maxOutputTokens": 700,
            "thinkingConfig": {"thinkingLevel": "MINIMAL"},
        },
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        t_resp = await client.post(TUNED_ENDPOINT_URL, headers=headers, json=text_payload)
        if t_resp.status_code != 200:
            return JSONResponse(status_code=502, content={"error": "Tuned SN-Memer call failed", "details": t_resp.text})
        t_json = t_resp.json()
        raw_text = t_json["candidates"][0]["content"]["parts"][0]["text"]
        parsed = extract_json_object(raw_text)

        roast = parsed.get("roast") or raw_text.strip()
        top_text = (parsed.get("top_text") or f"{inc_number}: PROD ON FIRE").upper()[:60]
        bottom_text = (parsed.get("bottom_text") or "THIS IS FINE").upper()[:60]
        scene = parsed.get("scene") or "A calm IT admin dog sipping coffee inside a burning enterprise server room."

        # Step 2: Call Vertex AI gemini-2.5-flash-image to generate the real meme artwork
        img_prompt = (
            f"Create a hilarious, crisp cartoon IT internet meme illustration: {scene} "
            f'Put bold classic white Impact meme text with thick black outline at the top reading "{top_text}" '
            f'and at the bottom reading "{bottom_text}". Clean square composition, vibrant colors, legible text.'
        )
        img_payload = {
            "contents": [{"role": "user", "parts": [{"text": img_prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
        }
        i_resp = await client.post(IMAGE_MODEL_URL, headers=headers, json=img_payload)
        image_b64 = ""
        image_mime = "image/jpeg"
        image_bytes_len = 0
        if i_resp.status_code == 200:
            i_json = i_resp.json()
            for part in i_json.get("candidates", [{}])[0].get("content", {}).get("parts", []):
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    raw_img = base64.b64decode(inline["data"])
                    image_b64 = compress_image_to_jpeg_b64(raw_img)
                    image_bytes_len = len(base64.b64decode(image_b64))
                    break

    safe_inc = re.sub(r"[^A-Za-z0-9_-]", "_", inc_number)
    return {
        "incident": inc_number,
        "text_model": "sn-memer (Vertex AI tuned gemini-3.5-flash)",
        "image_model": "gemini-2.5-flash-image",
        "roast": roast,
        "top_text": top_text,
        "bottom_text": bottom_text,
        "scene": scene,
        "file_name": f"{safe_inc}_sn_memer.jpg",
        "content_type": image_mime,
        "image_size_bytes": image_bytes_len,
        "image_base64": image_b64,
    }


@app.post("/{full_path:path}")
async def proxy_vertex(
    full_path: str,
    request: Request,
    authorization: str | None = Header(default=None),
    x_goog_api_key: str | None = Header(default=None, alias="x-goog-api-key"),
    x_api_key: str | None = Header(default=None, alias="x-api-key"),
):
    verify_caller(authorization, x_goog_api_key, x_api_key)
    body = await request.json()
    gen_cfg = body.setdefault("generationConfig", {})
    gen_cfg.setdefault("thinkingConfig", {"thinkingLevel": "MINIMAL"})
    target_url = TUNED_ENDPOINT_URL
    if "streamGenerateContent" in full_path:
        target_url = TUNED_ENDPOINT_URL.replace(":generateContent", ":streamGenerateContent")
    gcp_token = get_gcp_bearer()
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(
            target_url,
            headers={"Authorization": f"Bearer {gcp_token}", "Content-Type": "application/json"},
            json=body,
        )
    try:
        content = resp.json()
    except Exception:
        content = {"raw": resp.text}
    return JSONResponse(status_code=resp.status_code, content=content)
