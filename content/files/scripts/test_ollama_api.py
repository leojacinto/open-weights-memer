"""
Verifies the freshly exported `sn-memer` model live through Ollama's
OpenAI-compatible `/v1/chat/completions` endpoint and saves outputs/ollama_smoke.json.
"""
import json
import time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs" / "ollama_smoke.json"

PROMPT = (
    "Explain why I should never push a Global Update Set to Production at 4:55 PM on a Friday, "
    "and show me a clean 10-line ServiceNow Fluent Property definition for `x_snc_deploy.freeze_fridays` (boolean true)."
)


def main():
    t0 = time.time()
    resp = httpx.post(
        "http://127.0.0.1:11434/v1/chat/completions",
        json={
            "model": "sn-memer",
            "temperature": 0.35,
            "messages": [
                {"role": "user", "content": PROMPT},
            ],
        },
        timeout=120.0,
    )
    resp.raise_for_status()
    data = resp.json()
    dt = round(time.time() - t0, 2)
    reply = data["choices"][0]["message"]["content"]
    result = {
        "model": "sn-memer",
        "endpoint": "http://127.0.0.1:11434/v1/chat/completions",
        "status_code": resp.status_code,
        "latency_s": dt,
        "prompt": PROMPT,
        "response": reply,
    }
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"HTTP {resp.status_code} in {dt}s -> saved {OUT}")
    print("\n--- sn-memer (Ollama) reply ---\n")
    print(reply)


if __name__ == "__main__":
    main()
