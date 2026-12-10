"""
Converts our canonical ChatML/OpenAI-style JSONL dataset (used for local 3080 QLoRA)
into Google Cloud Vertex AI Supervised Fine-Tuning (Gemini) JSONL format.

Input format (data/train.jsonl, data/val.jsonl):
  {"messages": [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]}

Vertex AI Gemini SFT format (data/vertex_train.jsonl, data/vertex_val.jsonl):
  {
    "systemInstruction": {"role": "system", "parts": [{"text": "..."}]},
    "contents": [
      {"role": "user", "parts": [{"text": "..."}]},
      {"role": "model", "parts": [{"text": "..."}]}
    ]
  }
"""
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def convert_file(src: Path, dst: Path) -> int:
    count = 0
    with src.open("r", encoding="utf-8") as fin, dst.open("w", encoding="utf-8") as fout:
        for line in fin:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            msgs = row["messages"]
            system_text = None
            contents = []
            for m in msgs:
                role = m["role"]
                text = m["content"]
                if role == "system":
                    system_text = text
                elif role == "user":
                    contents.append({"role": "user", "parts": [{"text": text}]})
                elif role == "assistant":
                    contents.append({"role": "model", "parts": [{"text": text}]})
            vertex_row = {}
            if system_text:
                vertex_row["systemInstruction"] = {
                    "role": "system",
                    "parts": [{"text": system_text}],
                }
            vertex_row["contents"] = contents
            fout.write(json.dumps(vertex_row, ensure_ascii=False) + "\n")
            count += 1
    return count


if __name__ == "__main__":
    for split in ("train", "val"):
        src = DATA_DIR / f"{split}.jsonl"
        dst = DATA_DIR / f"vertex_{split}.jsonl"
        if src.exists():
            n = convert_file(src, dst)
            print(f"Converted {n} examples: {src.name} -> {dst.name}")
        else:
            print(f"Skipped missing {src}")
