"""
Builds the shared 3-slice dataset for BOTH:
  - Act I:  Local RTX 3080 QLoRA (data/train.jsonl, data/val.jsonl)
  - Act II: Google Cloud Vertex AI Gemini SFT (data/vertex_train.jsonl, data/vertex_val.jsonl)
Also writes the 10-prompt held-out Before/After benchmark (data/benchmark.json).
"""
import json
import random
from pathlib import Path

from dataset_slice1_qa import SYSTEM_PROMPT, SLICE_1_TRAIN, SLICE_1_VAL
from dataset_slice2_fluent import SLICE_2_TRAIN, SLICE_2_VAL
from dataset_slice3_tools import SLICE_3_TRAIN, SLICE_3_VAL, TOOLS_HEADER
from convert_to_vertex import convert_file

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def to_chat_rows(pairs, slice_name):
    rows = []
    for user_text, assistant_text in pairs:
        rows.append({
            "slice": slice_name,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text},
                {"role": "assistant", "content": assistant_text},
            ],
        })
    return rows


def write_jsonl(path: Path, rows):
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps({"messages": r["messages"]}, ensure_ascii=False) + "\n")


BENCHMARK_PROMPTS = [
    # 4 ServiceNow Q&A + Meme prompts (completely unseen in train/val)
    {
        "id": "qa_1",
        "category": "ServiceNow Q&A",
        "prompt": "My junior dev wrote a `before` Business Rule on `incident` that runs `gr.getRowCount()` on `task` and then calls `current.update()`. Roast the bugs and give me the clean fix.",
    },
    {
        "id": "qa_2",
        "category": "ServiceNow Q&A",
        "prompt": "We have a 200-person company and HR asked us to turn on Domain Separation just so IT can't see HR cases. Good idea or bad idea?",
    },
    {
        "id": "qa_3",
        "category": "ServiceNow Q&A",
        "prompt": "Why does pushing `gr.sys_id` into an array inside `while (gr.next())` break in ServiceNow, and how do I fix it?",
    },
    {
        "id": "qa_4",
        "category": "ServiceNow Q&A",
        "prompt": "A stakeholder wants to log a Production outage directly against a Business Application CI instead of an Application Service. Explain why CSDM says no.",
    },
    # 3 ServiceNow Fluent / Now SDK prompts (unseen)
    {
        "id": "fluent_1",
        "category": "Fluent / Now SDK",
        "prompt": "Write a ServiceNow Fluent `Table` definition for `x_snc_outage_log` with `service` (ReferenceColumn to `cmdb_ci_service_auto`), `severity` (ChoiceColumn: sev1/sev2/sev3), and `resolved` (BooleanColumn default false).",
    },
    {
        "id": "fluent_2",
        "category": "Fluent / Now SDK",
        "prompt": "Write a Fluent `Property` named `x_snc_memer.max_tokens` (integer, value `'512'`) and a matching `Acl` granting `read` on `x_snc_outage_log` to a `Role` named `x_snc_outage.viewer`.",
    },
    {
        "id": "fluent_3",
        "category": "Fluent / Now SDK",
        "prompt": "Create a Fluent `BusinessRule` (`before` insert/update) on `x_snc_outage_log` and its TypeScript server module `src/server/outage-guard.ts` that aborts saving if `severity` is `'sev1'` and `service` is empty.",
    },
    # 3 Build Agent Tool-Calling strictness checks (unseen)
    {
        "id": "tool_1",
        "category": "Tool Call (Strict JSON)",
        "prompt": TOOLS_HEADER + "Search the repository for `g_form.getReference` so we can replace synchronous calls.",
    },
    {
        "id": "tool_2",
        "category": "Tool Call (Strict JSON)",
        "prompt": TOOLS_HEADER + "Query `change_request` for active emergency changes, limit 5.",
    },
    {
        "id": "tool_3",
        "category": "Tool Result -> Diagnosis",
        "prompt": (
            "Tool result from `run_command('npx now-sdk build')`:\n"
            "ERROR src/fluent/outage-rule.now.ts(4,10): ReferenceError: Now is not defined.\n\n"
            "Explain what is missing and how to fix it."
        ),
    },
]


def main():
    train_rows = (
        to_chat_rows(SLICE_1_TRAIN, "qa")
        + to_chat_rows(SLICE_2_TRAIN, "fluent")
        + to_chat_rows(SLICE_3_TRAIN, "tools")
    )
    val_rows = (
        to_chat_rows(SLICE_1_VAL, "qa")
        + to_chat_rows(SLICE_2_VAL, "fluent")
        + to_chat_rows(SLICE_3_VAL, "tools")
    )

    rng = random.Random(42)
    rng.shuffle(train_rows)

    train_path = DATA_DIR / "train.jsonl"
    val_path = DATA_DIR / "val.jsonl"
    write_jsonl(train_path, train_rows)
    write_jsonl(val_path, val_rows)

    # Also build Vertex AI Gemini SFT JSONL files immediately (Act II ready!)
    v_train = convert_file(train_path, DATA_DIR / "vertex_train.jsonl")
    v_val = convert_file(val_path, DATA_DIR / "vertex_val.jsonl")

    bench_path = DATA_DIR / "benchmark.json"
    bench_path.write_text(
        json.dumps({"system_prompt": SYSTEM_PROMPT, "prompts": BENCHMARK_PROMPTS}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("=== Shared 3-Slice Dataset Built ===")
    print(f"Train total: {len(train_rows)} (QA={len(SLICE_1_TRAIN)}, Fluent={len(SLICE_2_TRAIN)}, Tools={len(SLICE_3_TRAIN)})")
    print(f"Val total:   {len(val_rows)} (QA={len(SLICE_1_VAL)}, Fluent={len(SLICE_2_VAL)}, Tools={len(SLICE_3_VAL)})")
    print(f"Vertex AI:   vertex_train.jsonl ({v_train}), vertex_val.jsonl ({v_val})")
    print(f"Benchmark:   {len(BENCHMARK_PROMPTS)} held-out Before/After prompts -> {bench_path.name}")


if __name__ == "__main__":
    main()
