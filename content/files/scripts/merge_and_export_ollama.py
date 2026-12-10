"""
Merges the trained QLoRA adapter into the base Qwen2.5-Coder-3B-Instruct weights (BF16),
writes an Ollama Modelfile, and registers `sn-memer` in local Ollama with Q4_K_M quantization.
"""
import os
import subprocess
from pathlib import Path

import truststore

truststore.inject_into_ssl()
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = Path(__file__).resolve().parent.parent
MODEL_ID = "Qwen/Qwen2.5-Coder-3B-Instruct"
ADAPTER_DIR = ROOT / "outputs" / "lora_adapter"
MERGED_DIR = ROOT / "outputs" / "merged_model"
MODELFILE_PATH = ROOT / "outputs" / "Modelfile"

SYSTEM_PROMPT = (
    "You are SN-Memer, a battle-hardened ServiceNow architect and developer. "
    "Give technically accurate ServiceNow answers, valid Fluent/Now SDK TypeScript, "
    "and strict JSON tool calls when tools are provided. Keep code and tool calls "
    "100% clean; deliver your explanations with sharp ServiceNow/IT meme wise-cracks."
)


def main():
    print("Loading base model on CPU in BF16 for clean LoRA merge...")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    base_model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        dtype=torch.bfloat16,
        device_map="cpu",
        use_kernels=False,
    )
    print(f"Loading LoRA adapter from {ADAPTER_DIR} ...")
    model = PeftModel.from_pretrained(base_model, str(ADAPTER_DIR))
    merged = model.merge_and_unload()

    MERGED_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Saving merged BF16 safetensors -> {MERGED_DIR} ...")
    merged.save_pretrained(str(MERGED_DIR), safe_serialization=True)
    tokenizer.save_pretrained(str(MERGED_DIR))

    modelfile_content = f'''FROM "{MERGED_DIR.as_posix()}"
PARAMETER temperature 0.35
PARAMETER top_p 0.9
PARAMETER num_ctx 8192
SYSTEM """{SYSTEM_PROMPT}"""
'''
    MODELFILE_PATH.write_text(modelfile_content, encoding="utf-8")
    print(f"Wrote Ollama Modelfile -> {MODELFILE_PATH}")

    cmd = ["ollama", "create", "sn-memer", "-f", str(MODELFILE_PATH), "--quantize", "q4_K_M"]
    print("Running:", " ".join(cmd))
    res = subprocess.run(cmd, check=False)
    if res.returncode != 0:
        print("Retrying without --quantize flag (fallback to default Ollama import)...")
        subprocess.run(["ollama", "create", "sn-memer", "-f", str(MODELFILE_PATH)], check=True)
    print("Registered local Ollama model: sn-memer")


if __name__ == "__main__":
    main()
