"""
Act I — Local RTX 3080 QLoRA Fine-Tuning Script (4-bit NF4 + BF16 + Completion-Only Loss).
Trains Qwen2.5-Coder-3B-Instruct on our 3-slice ServiceNow + Fluent + Tool-Calling dataset,
logs train/eval loss curves, saves outputs/lora_adapter, and plots outputs/loss_curve.png.
"""
import json
import os
import time
from pathlib import Path

import truststore

truststore.inject_into_ssl()
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch
from datasets import Dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from trl import SFTConfig, SFTTrainer

ROOT = Path(__file__).resolve().parent.parent
MODEL_ID = "Qwen/Qwen2.5-Coder-3B-Instruct"
OUT_DIR = ROOT / "outputs"
ADAPTER_DIR = OUT_DIR / "lora_adapter"


def load_prompt_completion_dataset(path: Path) -> Dataset:
    """Split each 3-message conversation into prompt=[sys, user] + completion=[assistant]
    so TRL computes loss strictly on assistant tokens (completion_only_loss=True)."""
    prompts, completions = [], []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            msgs = json.loads(line)["messages"]
            prompts.append(msgs[:-1])
            completions.append([msgs[-1]])
    return Dataset.from_dict({"prompt": prompts, "completion": completions})


def plot_loss_curve(log_history: list, out_png: Path):
    train_steps, train_loss = [], []
    eval_steps, eval_loss = [], []
    for entry in log_history:
        step = entry.get("step", 0)
        if "loss" in entry and "eval_loss" not in entry:
            train_steps.append(step)
            train_loss.append(entry["loss"])
        if "eval_loss" in entry:
            eval_steps.append(step)
            eval_loss.append(entry["eval_loss"])

    plt.figure(figsize=(9, 4.8), dpi=150)
    plt.style.use("dark_background")
    if train_steps:
        plt.plot(train_steps, train_loss, label="Train Loss", color="#38bdf8", linewidth=2.2, marker="o", markersize=3)
    if eval_steps:
        plt.plot(eval_steps, eval_loss, label="Validation Loss (Held-out 3-Slice)", color="#f97316", linewidth=2.5, marker="s", markersize=5)
    plt.title("SN-Memer QLoRA Training on RTX 3080 (Qwen2.5-Coder-3B-Instruct, BF16, r=16)", fontsize=12, pad=12)
    plt.xlabel("Optimizer Step")
    plt.ylabel("Cross-Entropy Loss (Completion-Only)")
    plt.grid(alpha=0.2, linestyle="--")
    plt.legend(frameon=True)
    plt.tight_layout()
    plt.savefig(out_png)
    plt.close()
    print(f"Saved loss curve chart -> {out_png}")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    train_ds = load_prompt_completion_dataset(ROOT / "data" / "train.jsonl")
    val_ds = load_prompt_completion_dataset(ROOT / "data" / "val.jsonl")
    print(f"Loaded datasets -> Train: {len(train_ds)}, Val: {len(val_ds)}")

    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True,
    )

    print(f"Loading 4-bit base model: {MODEL_ID} ...")
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        quantization_config=bnb_config,
        device_map="auto",
        dtype=torch.bfloat16,
        use_kernels=False,
    )
    model.config.use_cache = False

    peft_config = LoraConfig(
        r=16,
        lora_alpha=32,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=[
            "q_proj", "k_proj", "v_proj", "o_proj",
            "gate_proj", "up_proj", "down_proj",
        ],
    )

    sft_config = SFTConfig(
        output_dir=str(OUT_DIR / "checkpoints"),
        num_train_epochs=4,
        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=8,
        learning_rate=2e-4,
        lr_scheduler_type="cosine",
        warmup_steps=8,
        max_length=1024,
        bf16=True,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        optim="paged_adamw_8bit",
        completion_only_loss=True,
        logging_steps=2,
        logging_first_step=True,
        eval_strategy="steps",
        eval_steps=10,
        eval_on_start=True,
        save_strategy="no",
        report_to="none",
        seed=42,
    )

    trainer = SFTTrainer(
        model=model,
        args=sft_config,
        train_dataset=train_ds,
        eval_dataset=val_ds,
        processing_class=tokenizer,
        peft_config=peft_config,
    )

    trainable, total = trainer.model.get_nb_trainable_parameters()
    print(f"Trainable LoRA params: {trainable:,} / {total:,} ({100 * trainable / total:.2f}%)")

    print("Starting QLoRA training on RTX 3080...")
    trainer.train()

    elapsed = time.time() - t0
    peak_vram_gb = torch.cuda.max_memory_allocated() / (1024 ** 3)
    print(f"Training finished in {elapsed:.1f}s | Peak allocated VRAM: {peak_vram_gb:.2f} GB")

    ADAPTER_DIR.mkdir(parents=True, exist_ok=True)
    trainer.model.save_pretrained(str(ADAPTER_DIR))
    tokenizer.save_pretrained(str(ADAPTER_DIR))
    print(f"Saved LoRA adapter -> {ADAPTER_DIR}")

    history = {
        "model_id": MODEL_ID,
        "train_examples": len(train_ds),
        "val_examples": len(val_ds),
        "trainable_params": trainable,
        "total_params": total,
        "elapsed_seconds": round(elapsed, 1),
        "peak_vram_gb": round(peak_vram_gb, 2),
        "log_history": trainer.state.log_history,
    }
    (OUT_DIR / "training_history.json").write_text(
        json.dumps(history, indent=2), encoding="utf-8"
    )
    plot_loss_curve(trainer.state.log_history, OUT_DIR / "loss_curve.png")


if __name__ == "__main__":
    main()
