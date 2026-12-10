"""
Act II — Cloud Graduation: Launch Supervised Fine-Tuning (LoRA) on Google Cloud Vertex AI
using the EXACT SAME 3-slice ServiceNow + Fluent + Tool-Calling dataset built in Act I.
"""
import argparse
import json
import os
import time
from pathlib import Path

import truststore

truststore.inject_into_ssl()

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "outputs"

ADAPTER_ENUM = {
    1: "ADAPTER_SIZE_ONE",
    2: "ADAPTER_SIZE_TWO",
    4: "ADAPTER_SIZE_FOUR",
    8: "ADAPTER_SIZE_EIGHT",
    16: "ADAPTER_SIZE_SIXTEEN",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default=os.getenv("GCP_PROJECT"))
    parser.add_argument("--region", default=os.getenv("GCP_REGION", "us-central1"))
    parser.add_argument("--bucket", default=os.getenv("GCS_BUCKET"))
    parser.add_argument("--base-model", default="gemini-3.8-flash")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--adapter-size", type=int, default=4, choices=[1, 2, 4, 8, 16])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    train_file = DATA_DIR / "vertex_train.jsonl"
    val_file = DATA_DIR / "vertex_val.jsonl"
    if not train_file.exists() or not val_file.exists():
        raise SystemExit("Missing data/vertex_train.jsonl or data/vertex_val.jsonl — run scripts/build_dataset.py first.")

    train_lines = sum(1 for _ in train_file.open("r", encoding="utf-8"))
    val_lines = sum(1 for _ in val_file.open("r", encoding="utf-8"))
    est_tokens = int(train_file.stat().st_size / 4)
    est_train_tokens = est_tokens * args.epochs

    print("=== Act II: Vertex AI Gemini SFT Flight Check ===")
    print(f"Train / Val:         {train_lines} / {val_lines} rows")
    print(f"Base model:          {args.base_model}")
    print(f"Epochs / Adapter:    {args.epochs} epochs / {ADAPTER_ENUM[args.adapter_size]}")
    print(f"Est. training tok:   ~{est_train_tokens:,} (~${(est_train_tokens / 1_000_000) * 10:.2f} USD @ $10/1M)")

    if args.dry_run:
        return

    if not args.project or not args.bucket:
        raise SystemExit("Please pass --project and --bucket (or set GCP_PROJECT & GCS_BUCKET).")

    from google.cloud import storage
    from google import genai
    from google.genai import types

    t0 = time.time()
    gcs = storage.Client(project=args.project)
    bucket = gcs.bucket(args.bucket)
    prefix = "sn-memer-lab/v1"
    for local_path in (train_file, val_file):
        blob = bucket.blob(f"{prefix}/{local_path.name}")
        blob.upload_from_filename(str(local_path))
        print(f"Uploaded -> gs://{args.bucket}/{prefix}/{local_path.name}")

    client = genai.Client(vertexai=True, project=args.project, location=args.region)
    job = client.tunings.tune(
        base_model=args.base_model,
        training_dataset=types.TuningDataset(
            gcs_uri=f"gs://{args.bucket}/{prefix}/vertex_train.jsonl"
        ),
        config=types.CreateTuningJobConfig(
            validation_dataset=types.TuningValidationDataset(
                gcs_uri=f"gs://{args.bucket}/{prefix}/vertex_val.jsonl"
            ),
            tuned_model_display_name="sn-memer-servicenow-fluent-v1",
            epoch_count=args.epochs,
            adapter_size=ADAPTER_ENUM[args.adapter_size],
        ),
    )
    print(f"Launched Vertex AI Tuning Job: {job.name}", flush=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    job_info_path = OUT_DIR / "vertex_job.json"

    def save_state(j):
        info = {
            "job_name": j.name,
            "project": args.project,
            "region": args.region,
            "bucket": args.bucket,
            "base_model": args.base_model,
            "epochs": args.epochs,
            "adapter_size": ADAPTER_ENUM[args.adapter_size],
            "state": str(j.state),
            "elapsed_seconds": round(time.time() - t0, 1),
            "tuned_model_name": getattr(getattr(j, "tuned_model", None), "model", None),
            "tuned_model_endpoint": getattr(getattr(j, "tuned_model", None), "endpoint", None),
            "error": str(getattr(j, "error", None)) if getattr(j, "error", None) else None,
        }
        job_info_path.write_text(json.dumps(info, indent=2), encoding="utf-8")
        return info

    save_state(job)
    while not job.has_ended:
        time.sleep(30)
        job = client.tunings.get(name=job.name)
        info = save_state(job)
        print(f"  [{info['elapsed_seconds']}s] state={info['state']}", flush=True)

    final = save_state(job)
    print("=== Vertex AI Tuning Job Complete ===")
    print(json.dumps(final, indent=2))
    if final["error"]:
        raise SystemExit(f"Tuning job failed: {final['error']}")


if __name__ == "__main__":
    main()
