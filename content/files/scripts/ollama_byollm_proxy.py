"""
Minimal authenticated OpenAI-compatible proxy in front of local Ollama (`sn-memer`)
so ServiceNow (via MID Server or Cloudflare Quick Tunnel) can authenticate with a Bearer API key.

Run:
  set BYOLLM_API_KEY=change-me-super-secret
  .venv\Scripts\python.exe -m uvicorn scripts.ollama_byollm_proxy:app --host 127.0.0.1 --port 8080
"""
import os
import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse

OLLAMA_BASE = os.getenv("OLLAMA_BASE", "http://127.0.0.1:11434")
EXPECTED_KEY = os.getenv("BYOLLM_API_KEY", "dev-sn-memer-key")

app = FastAPI(title="SN-Memer BYOLLM OpenAI-Compatible Proxy")


def check_auth(authorization: str | None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    if token != EXPECTED_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")


@app.get("/health")
async def health():
    return {"status": "ok", "backend": OLLAMA_BASE}


@app.post("/v1/chat/completions")
async def chat_completions(request: Request, authorization: str | None = Header(default=None)):
    check_auth(authorization)
    payload = await request.json()
    payload.setdefault("model", "sn-memer")
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(f"{OLLAMA_BASE}/v1/chat/completions", json=payload)
        return JSONResponse(status_code=resp.status_code, content=resp.json())
