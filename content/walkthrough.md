# SN-Memer Lab: End-to-End Walkthrough (From RTX 3080 QLoRA to Live Multimodal ServiceNow Memes)

## Why We Built This (The Premise)

Most people treat LLM fine-tuning like a black box or a database update ("upload company docs, click Tune, pray"). We wanted to do two things at once without burning money:

1. **Actually learn modern fine-tuning mechanics hands-on** (tokenization, completion-only loss masking, LoRA rank, overfitting curves, GGUF quantization, and local OpenAI-compatible serving) on a regular gaming GPU (**RTX 3080, 10 GB VRAM**) for **\$0**.
2. **Ship something real inside ServiceNow (`perelandra.service-now.com`)**: a custom ServiceNow-savvy AI that gives technically accurate ServiceNow answers, writes valid Fluent/Now SDK TypeScript, and roasts bad ServiceNow habits with IT memes.

Instead of choosing between "local toy" and "cloud black box", we ran a **"Why Not Both?"** experiment: build **one** clean dataset, prove every mechanic locally on the RTX 3080 (**Act I**), graduate that exact dataset to Google Cloud Vertex AI (**Act II**), and ship a **live multimodal Incident Meme Creator** inside ServiceNow that roasts real Incidents with custom-generated cartoon meme images (**Act III**).

---

## End-to-End System Architecture

```mermaid
flowchart LR
    DS["Shared 3-Slice Dataset\n(164 Train / 16 Val / 10 Unseen)"] --> A1["Act I: RTX 3080 QLoRA\nQwen2.5-Coder-3B ($0)"]
    A1 --> OL["GGUF Q8_0 (3.3 GB)\nLocal Ollama: sn-memer"]

    DS -->|"convert_to_vertex.py"| A2["Act II: Vertex AI SFT\ngemini-3.5-flash (~$1.30)"]
    A2 --> VEP["Serverless Tuned Endpoint\nlocations/us/endpoints/YOUR_ENDPOINT_ID"]

    SN["ServiceNow Incident\n(Generate Incident Meme / Skill Kit)"] -->|"Connection Alias (No Hardcoded Keys)"| CR["Cloud Run Gateway\nPOST /v1/incident-meme ($0 free tier)"]
    CR -->|"1. Roast + Captions + Scene\n(thinkingLevel: MINIMAL)"| VEP
    CR -->|"2. Cartoon Meme Art"| IMG["Vertex AI\ngemini-2.5-flash-image"]
    IMG -->|"3. Pillow 768px JPEG (~120 KB)"| CR
    CR -->|"4. GlideSysAttachment + Work Notes"| SN
```

---

## Total Cost and Time Summary

| Stage | Where It Ran | Wall Time | Local GPU Load | Actual Cost |
| :--- | :--- | :---: | :---: | :---: |
| **Act I: Local QLoRA + GGUF + Ollama** | Local Windows RTX 3080 (10 GB) | 8.4 min train | 100% CUDA (2.63 GB VRAM) | **\$0.00** |
| **Act II: Vertex AI Gemini 3.5 Flash SFT** | Google Cloud (`sn-memer-lab-2026`) | 48.4 min | **0%** | **~\$1.30 USD** |
| **Act III: Cloud Run Multimodal Gateway** | Google Cloud Run (`scale-to-zero`) | 1 min deploy | **0%** | **\$0.00** (free tier) |
| **Act III: Multimodal Image Gen (`gemini-2.5-flash-image`)** | Google Cloud (`us-central1`) | ~10s / meme | **0%** | **<\$0.05 / meme** |
| **Total Lab Spend** | | | | **~\$1.35 USD** |

---

## Before Act I: Hardware Audit and Native Windows Gotchas

We skipped WSL2 (avoiding Windows feature installs and reboots) and ran native Windows directly on the fast `C:` Intel RAID 0 SSD (364 GB free), ignoring the slow `D:` HDD completely.

| Component | Verified Version |
| :--- | :--- |
| **GPU** | NVIDIA GeForce RTX 3080, 10.00 GB VRAM, Driver 560.94 (CUDA 12.6, native BF16) |
| **Python / Training** | Python `3.11.18` (via `uv`), PyTorch `2.14.1+cu126`, `transformers 5.27.0`, `peft 0.22.0`, `trl 1.19.0`, `bitsandbytes 0.50.2` |
| **Serving & Screenshots** | Ollama `0.40.21`, Playwright `1.65.3` + Chromium |
| **Cloud & ServiceNow** | GCP `sn-memer-lab-2026` (`YOUR_PROJECT_NUMBER`), `perelandra.service-now.com` (`Brazil` release) |

> [!TIP]
> **Four real Windows environment bugs we hit and fixed before training:**
> 1. **Windows Root CAs breaking CLI tools:** Local root certificates failed SSL verification in `uv`, Playwright, `gcloud`, and `huggingface_hub`. Fixed cleanly using `UV_SYSTEM_CERTS=true`, `NODE_OPTIONS="--use-system-ca"`, exporting `Cert:\LocalMachine\Root` + `Cert:\CurrentUser\Root` to `gcloud config set core/custom_ca_certs_file`, and calling `truststore.inject_into_ssl()` in Python.
> 2. **`pip-system-certs` + `truststore` crash:** Having both installed triggered an `SSLContext` `RecursionError`. Uninstalling `pip-system-certs` fixed Hugging Face Hub downloads immediately.
> 3. **`gcloud` without admin UAC:** The `winget` EXE installer timed out waiting on UAC elevation, so we switched to Google's official user-space portable zip (`google-cloud-cli-windows-x86_64.zip`).
> 4. **`transformers 5.27` on Windows:** `transformers` tried to auto-load Linux-only `liger-kernels` (requiring `triton`). Passing `use_kernels=False` in `from_pretrained(...)` bypassed it cleanly.

---

## Designing the Shared 3-Slice Dataset (Why Pure Meme Q&A Breaks Coding Agents)

If you fine-tune a small model *only* on snarky Q&A, it suffers catastrophic forgetting: it starts leaking jokes into JSON tool calls and breaks TypeScript syntax. To prevent that, we built **one** 3-slice dataset in [build_dataset.py](scripts/build_dataset.py) and auto-converted it into Vertex AI format via [convert_to_vertex.py](scripts/convert_to_vertex.py):

| Slice | Train | Val | Rule Enforced in Every Example |
| :--- | :---: | :---: | :--- |
| **1. ServiceNow Q&A + Memes** | 106 | 8 | Accurate ServiceNow reflexes (`GlideAggregate`, `current.update()` loops, ACL `.None` vs `.*`, CSDM, IRE, Domain Separation, Clone Preservers) + sharp IT meme punchlines |
| **2. Fluent / Now SDK TypeScript** | 30 | 4 | 100% clean `@servicenow/sdk/core` and `@servicenow/glide` code blocks; memes live strictly *outside* the code |
| **3. Build Agent Tool Calling** | 28 | 4 | Strict `<tool_call>` JSON turns with zero chatter inside arguments, plus accurate post-tool diagnosis turns |
| **Total** | **164** | **16** | Plus **10 completely unseen held-out benchmark prompts** (`data/benchmark.json`) used across all models |

---

## Act I: The Local Forge on RTX 3080 (\$0)

### Training Configuration (`scripts/train_qlora.py`)
- **Base Model:** `Qwen/Qwen2.5-Coder-3B-Instruct` loaded in 4-bit NF4 double quantization with native Ampere **BF16** compute.
- **LoRA Adapters:** `r=16`, `lora_alpha=32`, `lora_dropout=0.05` across all 7 linear layers (`q/k/v/o/gate/up/down_proj`) = **29,933,568 trainable params out of 3.12B (0.96%)**.
- **Prompt Masking:** Split each row into `prompt` (`[system, user]`) and `completion` (`[assistant]`) with `completion_only_loss=True` so the model only learns from assistant outputs, never memorizing the system prompt.
- **Memory & Speed:** `batch_size=1`, `gradient_accumulation_steps=8` (effective batch = 8), `max_length=1024`, `paged_adamw_8bit`, cosine LR `2e-4`. Finished 4 epochs (84 steps) in **507.4s (8.4 min)** using only **2.63 GB / 10.00 GB VRAM**.

### Real Validation Loss Curve (Catching Overfitting Live)

| Step | Epoch | Held-Out Val Loss | Val Token Accuracy | What Happened |
| :---: | :---: | :---: | :---: | :--- |
| 0 | 0.00 | `2.622` | `56.3%` | Untuned base model |
| 10 | 0.49 | `2.140` | `57.7%` | Meme tone and response brevity locking in |
| 20 | 0.98 | `1.778` | `65.1%` | `@servicenow/sdk/core` Fluent imports learned |
| 30 | 1.44 | `1.625` | `67.4%` | Solid generalization across all 3 slices |
| 40 | 1.93 | `1.549` | `68.4%` | Approaching optimal checkpoint |
| **60** | **2.88** | **`1.522`** | **`68.7%`** | **Best generalization sweet spot (~3 epochs)** |
| 70 to 84 | 3.3 to 4.0 | `1.553 -> 1.579` | `68.2%` | Textbook slight overfitting as train loss kept dropping |

### Verbatim Before vs. After Proof (Unseen Prompts)
- **Domain Separation (`qa_2`):**
  - *Before (Untuned 3B):* `"Good idea, but with a twist! ... import { now } from '@now-js/sdk'; await now.domains.update(...)"` (completely wrong advice + hallucinated SDK)
  - *After (3080 QLoRA):* `"Bad idea. Domain Separation is designed for multi-tenant SaaS providers... Domain Separation: 'Let's pretend our 200-person company has 200 different companies inside it.'"`
- **Unseen Fluent Table (`fluent_1`):**
  - *Before (Untuned 3B):* Hallucinated `import { Table } from '@now/sdk'`, `new Table(...)`, `referenceTo`, `defaultValue` (**0/3 valid**).
  - *After (3080 QLoRA):* Valid `import '@servicenow/sdk/global'`, `import { Table, ReferenceColumn, ChoiceColumn, BooleanColumn } from '@servicenow/sdk/core'`, exact `referenceTable`, `choices`, `default: false`, with the meme strictly outside the code block (**3/3 valid**).
- **Where the 3B fell short:**
  1. **Epoch-4 overfit glitch:** On `tool_1`, the 3B model appended a stray Russian token (`официальн`) after the JSON.
  2. **Tokenizer special-token trap:** Qwen2.5 marks `<tool_call>` and `</tool_call>` as special tokens, so `skip_special_tokens=True` silently stripped them during local decode.
  3. **Deep domain reasoning ceiling:** On `qa_4` (CSDM Business Application vs Application Service), the 3B model learned the meme tone but still gave wrong CSDM advice.

### Exporting and Serving Locally via Ollama
Merged the LoRA adapter back into BF16 safetensors (`outputs/merged_model/`), converted to a `3.3 GB` `Q8_0` GGUF (`outputs/sn-memer-q8_0.gguf`) via `llama.cpp`'s `convert_hf_to_gguf.py`, registered `sn-memer` in Ollama, and hit `POST http://127.0.0.1:11434/v1/chat/completions` (**HTTP 200 in 3.69s**):
> *"Deploying at 4:55 PM on Friday: 'I'm sorry, Dave. I can't do that.'"*

![1. Act I Overview and Real Loss Curve: Val loss dropped 39.8%, bottoming at Step 60 (1.522) before slight Epoch 4 overfitting](screenshots/01_overview_and_loss_curve.png)

![2. Before vs After ServiceNow QA (qa_2): Flipped Domain Separation advice from "Good idea!" to "Bad idea." with a crisp meme](screenshots/02_before_after_servicenow_qa.png)

![3. Before vs After Unseen Fluent Table (fluent_1): 0% hallucinated @now/sdk -> 100% valid @servicenow/sdk/core](screenshots/03_before_after_fluent_table.png)

![4. Before vs After Unseen Fluent Property, Role, and ACL (fluent_2): Valid Now.ID keys and meme strictly outside code](screenshots/04_before_after_fluent_acl.png)

![5. Before vs After Tool Calling (tool_2): Broken SQL AND -> valid ServiceNow ^ encoded query syntax](screenshots/05_before_after_tool_calling.png)

![6. Live Ollama OpenAI-Compatible API: Serving sn-memer (3.3 GB Q8_0 GGUF) at localhost:11434 in 3.69s](screenshots/06_live_ollama_openai_api.png)

---

## Act II: Cloud Graduation on Google Cloud Vertex AI (~\$1.30 USD, 0% Local GPU)

### Provisioning and Managed LoRA Run
1. Created isolated GCP project **`sn-memer-lab-2026`** (`YOUR_PROJECT_NUMBER`), enabled `aiplatform.googleapis.com` and `storage.googleapis.com`, and uploaded the exact same 164 train / 16 val JSONL rows to `gs://sn-memer-lab-2026-data/sn-memer-lab/v1/`.
2. **Base model probe:** `gemini-3.8-flash` SFT returned `400: Base model gemini-3.8-flash is not supported` in `us-central1` (and `global` does not run tuning jobs). Launched on **`gemini-3.5-flash`** (newest open Gemini 3 Flash SFT model), `ADAPTER_SIZE_FOUR`, 3 epochs, `learning_rate_multiplier=2.0` (19 steps).
3. **Actual Billing & Runtime:** `43,473` dataset tokens/epoch x 3 epochs = **`130,419` billable training tokens (~\$1.30 USD)**, completed in `2905.6s` (**48.4 min**) at **0% local GPU load**.
4. **Live Serverless Endpoint:** `projects/YOUR_PROJECT_NUMBER/locations/us/endpoints/YOUR_ENDPOINT_ID` (`\$0` idle cost).

> [!IMPORTANT]
> **Three Vertex AI gotchas we hit and solved live:**
> 1. **Region mismatch (`us-central1` vs `us`):** Tuning ran in `us-central1`, but Vertex AI deployed the serverless endpoint in multi-region **`locations/us`**. Calling `us-central1` threw `404 NOT_FOUND`.
> 2. **US REP Hostname:** Raw HTTPS calls to `aiplatform.googleapis.com` and `us-aiplatform.googleapis.com` failed (`404`/`400`). The required raw REST host for `locations/us` is **`https://aiplatform.us.rep.googleapis.com/v1beta1/...`**.
> 3. **`thinkingLevel: "MINIMAL"` is mandatory for tuned Gemini 3.5 Flash:** Without it, hidden thinking tokens consumed `maxOutputTokens` (truncating `tool_3` to 0 characters) and overrode our tuned voice. Setting `thinkingConfig: {"thinkingLevel": "MINIMAL"}` cut latency 2x to 3x and locked in our fine-tuned persona.

### Three-Way Empirical Comparison (Same 10 Unseen Prompts)

| Benchmark Area | 1. Untuned Qwen 3B | 2. Local RTX 3080 QLoRA 3B (\$0) | 3. Vertex AI Tuned `gemini-3.5-flash` (~\$1.30) |
| :--- | :--- | :--- | :--- |
| **Deep CSDM Reasoning (`qa_4`)** | Thought CSDM meant "Change, Service, and Deployment Management" and CI meant "Continuous Integration" | Learned meme tone, still wrongly advised logging outages against `cmdb_ci_business_app` | **10/10:** Nailed Design Tier vs Manage Technical Services Tier + SAP Prod meme (`3.29s`) |
| **Build Agent Tool Calling (`tool_1`, `tool_2`)** | Broken SQL `AND` syntax, stripped tags | Learned `^` syntax, leaked stray Russian token on `tool_1` | **100% spotless:** Exact `<tool_call>` JSON, zero chatter, exact `active=true^type=emergency` (`1.36s`) |
| **Domain Separation (`qa_2`)** | Said "Good idea!" + hallucinated SDK | Flipped to "Bad idea." + meme | **Sharpest:** *"Buying a 100-car freight train to move a single couch"* + ACLs/Data Filtration/COE policies |
| **Unseen Fluent Syntax (`fluent_1..3`)** | 0/3 | **3/3** `@servicenow/sdk/global` + `@servicenow/sdk/core` | **2/3** `@servicenow/sdk/core` (`ADAPTER_SIZE_FOUR` with only 30 Fluent rows still let `@nowsdk/core` leak on `fluent_3`; combine with Fluent Docs RAG or 150+ Fluent examples for production) |

![7. Act II Vertex AI Summary: Serverless tuned endpoint live in locations/us, 0% local GPU load](screenshots/07_act2_vertex_summary.png)

![8. Live GCP Console: Vertex AI sn-memer-servicenow-fluent-v1 Training & Validation Loss Curve + Predeployed Endpoint](screenshots/23_live_square_gcp_vertex_loss_curve.png)

![9. 3-Way Complex Fluent Business Rule (fluent_3): Takeaway on gentle ADAPTER_SIZE_FOUR vs RAG docs](screenshots/08_act2_3way_fluent_business_rule.png)

![10. 3-Way Deep CSDM Reasoning (qa_4): Untuned 3B failed completely; Local 3B missed CSDM; Vertex AI nailed Design vs Ops + meme](screenshots/09_act2_3way_csdm_reasoning.png)

![11. 3-Way Strict Tool Calling (tool_1): Local 3B leaked a stray Russian token; Vertex AI emitted 100% clean JSON](screenshots/10_act2_3way_tool_calling.png)

---

## Act III: Live Multimodal `Incident Meme Creator` (LIVE ON `INC0019825`)

> [!NOTE]
> **Why a Custom Skill / Tool instead of Build Agent BYOK?**
> ServiceNow's OOB Build Agent BYOK switch is for billing and data-privacy contracts on **standard** Google/AWS/Azure models (with `sys_generative_ai_model_config` `maint`-locked to `LLM_Proxy_OEM`), not for repointing Build Agent to a custom fine-tuned endpoint URL. To run your own fine-tuned model inside ServiceNow, wire it into a **custom Skill Kit Script Tool, Flow, or UI Action** via a Connection Alias.

### Step-by-Step Build
1. **Zero-Secret ServiceNow Connection Alias:** Stored our Cloud Run gateway URL and Bearer key in `http_connection` (`SN-Memer Vertex AI BYOK Gateway`) + `api_key_credentials` (`SN-Memer BYOK Gateway Token`) on `bfcf2fee43023110fce343852db8f2a5` so zero secrets live in scripts.
2. **Multimodal Cloud Run Endpoint (`POST /v1/incident-meme`, revision `00003-5xk`):**
   - **Step 1 (Text + Meme Spec):** Calls our fine-tuned Vertex AI **`sn-memer`** endpoint (`YOUR_ENDPOINT_ID`, `thinkingLevel: MINIMAL`) with the Incident's `number`, `priority`, `category`, `short_description`, and `description` -> returns strict JSON (`roast`, `top_text`, `bottom_text`, `scene`).
   - **Step 2 (Image Generation):** Calls Vertex AI **`gemini-2.5-flash-image`** (`us-central1`) to illustrate the cartoon IT meme with bold Impact top/bottom captions.
   - **Step 3 (ServiceNow-Safe Compression):** Resizes and compresses via Pillow to a crisp 768px JPEG (~120 KB) so `GlideSysAttachment` never hits ServiceNow string/memory payload limits.
3. **ServiceNow Components Created on `perelandra.service-now.com`:**
   - **Global Script Include (`global.SNMemerIncidentTool`, `32eb64793bc153102366099ea3e45a3e`):** Pulls the endpoint URL and Bearer token via `sn_cc.ConnectionInfoProvider`, calls `/v1/incident-meme`, attaches the JPEG via `GlideSysAttachment().write(inc, fileName, contentType, GlideStringUtil.base64DecodeAsBytes(...))`, and posts the roast + inline `[code]<img src="sys_attachment.do?sys_id=..." />[/code]` to `work_notes`.
   - **AI Skill Kit Custom Skill (`Incident Meme Creator`, `32f464f93b0153102366099ea3e45a99`):** Created in `/now/now-assist-skillkit` with `SNMemerIncidentTool` added as a Script Tool.
     - **[Placeholder: AI Skill Kit `Incident Meme Creator` Editor Screenshot]**
   - **Incident Form Button (`Generate Incident Meme`, `fbeb64793bc153102366099ea3e45a45`):** One-click `sys_ui_action` on `incident` that invokes `SNMemerIncidentTool` and reloads the form with the attached meme and inline Work Notes roast.

### End-to-End Live Result on Brand-New Incident **`INC0019825`**
- Created fresh P1 Incident INC0019825 (*"Junior dev pushed Friday 4:55 PM Global Update Set with current.update() in before Business Rule"*).
- Clicked **`Generate Incident Meme`** -> Cloud Run logged **`POST 200 /v1/incident-meme`** (`173.64 KiB`, `16.66s`) -> attached `INC0019825_sn_memer.jpg` -> rendered the live Work Note + cartoon meme inline on the Incident.

![12. LIVE ON INC0019825 (Header + Banner): Generate Incident Meme button, attachment paperclip, and live SN-Memer confirmation banner](screenshots/25_live_square_inc0019825_header_banner.png)

![13. LIVE ON INC0019825 (Work Notes): Fine-tuned SN-Memer roast + freshly generated flaming hamster-wheel cartoon meme rendered inline](screenshots/22_live_square_inc0019825_hamster_meme.png)

![14. LIVE ON INC0019825 (Earlier Run): First live roast + server-rack fire cartoon meme inline in Work Notes](screenshots/19_sn_incident_inc0019825_live_meme.png)

![15. LIVE GCP Cloud Run Logs: sn-memer-byok-gateway showing real ServiceNow POST 200 /v1/incident-meme calls](screenshots/24_live_square_gcp_cloudrun_live_logs.png)

![16. Generated Multimodal Meme Sample 1 (gemini-2.5-flash-image): FRIDAY 4:55 PM UPDATE SET / THIS IS FINE](screenshots/20_meme_friday_update_set.png)

![17. Generated Multimodal Meme Sample 2 (Cloud Run /v1/incident-meme): BEFORE BUSINESS RULE CALLS CURRENT.UPDATE() / CPU FANS IN PROD GO BRRR](screenshots/21_meme_current_update_brrr.jpg)

---

## Act IV: Closing the Loop with the Craft Sharing Protocol

The fixes from this lab are now packaged as human-approved Crafts with ServiceNow's open-source [Craft Sharing Protocol](https://craftsharingprotocol.org/) (CSP, v0.19), in a public GitHub-backed store, [open-weights-memer-crafts](https://github.com/leojacinto/open-weights-memer-crafts). Three Crafts were published from Windows (the 3-slice dataset, the Vertex AI tuned endpoint settings, the zero-secret attachment tool). A fourth was captured and published from a Mac with Claude Code: the Transform Map "Coalesce empty fields" trap, which SN-Memer v1 answered with a confident "Yes!". The four Crafts added 9 rows to the training data (173 in total), and a short delta QLoRA run on the RTX 3080 turned that answer into "No. Do NOT check it". The same data re-tuned on Vertex AI (about $1.38) now serves the live gateway. The two-machine walkthrough is on the [ServiceCraft page](https://perelandra.service-now.com/x_snc_lf_csp_servicecraft.do).

---

