"""
Act II Evaluator — Runs the EXACT SAME 10-prompt held-out benchmark (data/benchmark.json)
against your Google Cloud Vertex AI tuned Gemini endpoint so we can put
Local RTX 3080 3B vs. Cloud Vertex AI Tuned Gemini side-by-side in EXPERIMENT_LOG.md!

Usage:
  .venv\\Scripts\\python.exe scripts\\eval_vertex.py ^
      --project YOUR_GCP_PROJECT ^
      --region us-central1 ^
      --endpoint projects/123456/locations/us-central1/endpoints/987654 ^
      --out outputs\\eval_vertex.json
"""
import argparse
import json
import os
import time
from pathlib import Path

import truststore

truststore.inject_into_ssl()

from eval_model import score_response

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default=os.getenv("GCP_PROJECT"), required=False)
    parser.add_argument("--region", default=os.getenv("GCP_REGION", "us-central1"))
    parser.add_argument("--endpoint", required=True, help="Tuned Gemini model/endpoint resource name from Vertex AI")
    parser.add_argument("--out", default=str(ROOT / "outputs" / "eval_vertex.json"))
    args = parser.parse_args()

    from google import genai
    from google.genai import types

    bench = json.loads((ROOT / "data" / "benchmark.json").read_text(encoding="utf-8"))
    system_prompt = bench["system_prompt"]

    client = genai.Client(vertexai=True, project=args.project, location=args.region)
    results = []
    for i, item in enumerate(bench["prompts"], 1):
        t0 = time.time()
        resp = client.models.generate_content(
            model=args.endpoint,
            contents=item["prompt"],
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.35,
                max_output_tokens=2048,
                thinking_config=types.ThinkingConfig(thinking_level="MINIMAL"),
            ),
        )
        dt = time.time() - t0
        reply = (resp.text or "").strip()
        checks = score_response(item, reply)
        print(f"[{i}/{len(bench['prompts'])}] {item['id']} ({item['category']}) -> {dt:.1f}s | {checks}")
        results.append({
            "id": item["id"],
            "category": item["category"],
            "prompt": item["prompt"],
            "response": reply,
            "latency_s": round(dt, 2),
            "checks": checks,
        })

    out_path = Path(args.out)
    out_path.write_text(
        json.dumps({"mode": "vertex_gemini", "model_id": args.endpoint, "results": results}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Saved Vertex AI evaluation results -> {out_path}")


if __name__ == "__main__":
    main()
