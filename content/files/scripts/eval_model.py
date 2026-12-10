"""
Runs the 10-prompt held-out ServiceNow + Fluent + Tool-Calling benchmark
against either:
  - the untuned base model (--mode base)
  - the fine-tuned LoRA adapter (--mode lora --adapter outputs/lora_adapter)
Saves structured JSON results + automatic rule checks (JSON tool-call validity,
Fluent syntax markers, meme-in-code leakage check).
"""
import argparse
import json
import os
import re
import time
from pathlib import Path

import truststore

truststore.inject_into_ssl()
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

ROOT = Path(__file__).resolve().parent.parent
MODEL_ID = "Qwen/Qwen2.5-Coder-3B-Instruct"


def score_response(item: dict, reply: str) -> dict:
    cat = item["category"]
    checks = {}
    if cat == "Tool Call (Strict JSON)":
        m = re.search(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", reply, re.DOTALL)
        valid_json = False
        parsed = None
        if m:
            try:
                parsed = json.loads(m.group(1))
                valid_json = isinstance(parsed, dict) and "name" in parsed and "arguments" in parsed
            except Exception:
                valid_json = False
        # Clean strictness: no prose/memes outside the <tool_call> tag
        stripped = reply.strip()
        strict_only = stripped.startswith("<tool_call>") and stripped.endswith("</tool_call>")
        checks = {
            "valid_tool_json": valid_json,
            "strict_no_chatter": strict_only,
            "tool_name": parsed.get("name") if isinstance(parsed, dict) else None,
        }
    elif cat == "Fluent / Now SDK":
        has_global = "@servicenow/sdk/global" in reply
        has_core = "@servicenow/sdk/core" in reply
        has_code_block = "```" in reply
        checks = {
            "has_sdk_global": has_global,
            "has_sdk_core": has_core,
            "has_code_block": has_code_block,
        }
    else:
        checks = {
            "has_meme_tone_markers": any(
                w in reply.lower()
                for w in [
                    "meme", "drake", "this is fine", "pikachu", "always has been",
                    "one does not simply", "spider-man", "press f", "chef's kiss",
                    "roast", "boss fight", "crisis", "friday", "prod", "scooby",
                    "kiddie pool", "submarine", "fire", "tears", "bouncer", "elon",
                    "thanos", "gandalf", "you shall not pass", "first time", "joke",
                    "savage", "wild", "speedrun", "*", "haha", "lol",
                ]
            ),
            "length_chars": len(reply),
        }
    return checks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["base", "lora"], required=True)
    parser.add_argument("--adapter", type=str, default=str(ROOT / "outputs" / "lora_adapter"))
    parser.add_argument("--out", type=str, required=True)
    args = parser.parse_args()

    bench = json.loads((ROOT / "data" / "benchmark.json").read_text(encoding="utf-8"))
    system_prompt = bench["system_prompt"]

    print(f"Loading tokenizer & 4-bit base model: {MODEL_ID} ...")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True,
    )
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        quantization_config=bnb_config,
        device_map="auto",
        dtype=torch.bfloat16,
        use_kernels=False,
    )
    if args.mode == "lora":
        print(f"Attaching LoRA adapter from: {args.adapter}")
        model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()

    results = []
    for i, item in enumerate(bench["prompts"], 1):
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": item["prompt"]},
        ]
        prompt_text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = tokenizer(prompt_text, return_tensors="pt").to(model.device)
        t0 = time.time()
        with torch.no_grad():
            out_ids = model.generate(
                **inputs,
                max_new_tokens=380,
                do_sample=True,
                temperature=0.35,
                top_p=0.9,
                pad_token_id=tokenizer.eos_token_id,
            )
        dt = time.time() - t0
        gen_ids = out_ids[0][inputs["input_ids"].shape[1]:]
        reply = tokenizer.decode(gen_ids, skip_special_tokens=True).strip()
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
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps({"mode": args.mode, "model_id": MODEL_ID, "results": results}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Saved evaluation results -> {out_path}")


if __name__ == "__main__":
    main()
