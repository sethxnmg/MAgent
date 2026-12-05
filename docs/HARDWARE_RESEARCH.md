# Local Model Hardware Research — MAgent

**Research date:** 2026-12-05  
**Purpose:** Identify suitable device specifications for running a small local language model to support the MAgent verification framework.

## 1. Key Finding: Memory Is the Binding Constraint

Local LLM feasibility is governed almost entirely by **memory capacity** (whether the model loads) and **memory bandwidth** (how fast tokens generate), not raw compute. The working rule of thumb:

```
GB needed ≈ params(billions) × bytes-per-param × 1.2 + 2 GB overhead
```

At Q4 quantization (~0.6 GB per billion parameters):
- 3B model ≈ 2–4 GB
- 8B model ≈ 6–7 GB
- 14B model ≈ 10–11 GB
- 32B model ≈ 21 GB
- 70B model ≈ 44 GB

Plus ~2 GB runtime overhead and KV cache (grows with context length).

## 2. Hardware Tiers (Recommended Starting Points)

| Tier | System RAM / Unified Memory | Dedicated GPU VRAM | Realistic model class | Suitable for MAgent use |
|------|----------------------------|-------------------|----------------------|------------------------|
| Entry | 8 GB | None (or 8 GB GPU) | 1B–4B Q4 | Classification, rewriting, basic verification tasks |
| Standard | 16 GB | 8 GB | 7B–9B Q4 | General verification chat, hypothesis documentation |
| Mid | 32 GB | 12–16 GB | 14B–27B Q4 | Stronger reasoning, multi-document evidence review |
| Pro | 64 GB+ | 24 GB+ | 32B–70B Q4 | Complex agent workflows, large context |

### Specific GPU/CPU examples (2026)

| GPU | VRAM | Fits (Q4) | Notes |
|-----|------|-----------|-------|
| RTX 4060 / 5060 | 8 GB | Qwen3-8B (5.0 GB), Gemma 4 E4B | Entry-level GPU inference |
| RTX 4070 / 5070 | 12 GB | Qwen3-14B (9 GB) | Mid-range sweet spot |
| RTX 4090 / 5090 | 24 GB | Qwen3-32B (20 GB), Llama 3.3 70B (43 GB, tight) | Pro tier |
| Apple M6 Mac mini | 24 GB unified | 14B Q4 comfortably | Unified memory, 153–170 GB/s bandwidth |
| Apple M5 Max Studio | 36 GB unified | 32B Q4 | High bandwidth (307 GB/s) |

### CPU-only (no GPU)

- Small models (1B–4B) run on CPU with sufficient system RAM
- Speed is governed by system memory bandwidth (70–90 GB/s typical DDR5 vs ~1,000 GB/s on RTX 4090)
- Expect slower responses; keep models small (≤8B) and contexts short

## 3. Recommended Model Candidates for MAgent

| Model | Size (Q4) | Min RAM/VRAM | Use case |
|-------|-----------|-------------|----------|
| Qwen3 4B | ~2.5 GB | 6 GB RAM | Lightweight hypothesis documentation |
| Qwen3 8B | ~5 GB | 8 GB RAM / 8 GB VRAM | General verification tasks |
| Gemma 4 E4B | ~5.2 GB | 8 GB VRAM | Structured evidence/output tasks |
| Phi-4 Mini | ~2.5 GB | 6 GB RAM | Small-footprint inference |

## 4. Software Stack for Local Inference

| Tool | Role | Notes |
|------|------|-------|
| Ollama | Model runner + API | Simple `ollama run <model>`; REST API on localhost:11434 |
| LM Studio | GUI + local server | Good for non-technical operators |
| llama.cpp | Low-level inference | Maximum performance, CPU/GPU flexible |
| vLLM / TGI | Serving | For production API deployment |

## 5. Storage Requirements

- 50 GB free SSD minimum
- NVMe SSD recommended (room for 43 GB 70B file)
- Model files stored separately from application code

## 6. Integration with MAgent

A local model would serve as the reasoning backend behind the MAgent verification workflow:
- Task requests are submitted and reviewed through the web app; there is no task CLI.
- A model integration could generate candidate analysis, but none is implemented.
- Persistent hypothesis decisions use authenticated human review; the legacy `AuthorityGate` is in-memory only.
- `PrinciplesChecker` records explicit caller-supplied compliance assessments; it does not automatically review model output.
- Persistent SQLite workflow mutations append audit events; the legacy `AuditTrail` is process-local.

No model is bundled with MAgent, and this repository does not connect to a
local or hosted model. Model selection, downloading, training, and integration
remain out of scope until separately approved.

---

## 7. Current Status and Research Gates

The current runtime is the authenticated web task app and local
SQLite-backed hypothesis workflow. The model/device tables above are
preliminary sizing notes, not verified recommendations: no sources were
indexed for a specific purchase decision, and no model has been selected or
tested on target hardware.

### Model download

No model has been selected or downloaded. Before selecting one, confirm:

1. The specific model task and required quality (for example, summarization,
   classification, or open-ended assistance).
2. The target device's RAM/VRAM, operating system, budget, and acceptable latency.
3. Model license, privacy requirements, context length, runtime, and storage.
4. Current official model and runtime documentation, with sources and dates
   recorded in this file.

### Training

No training cycle has been run. The user has not supplied an approved dataset.
Do not download or use training material until dataset ownership, permission,
privacy, quality, and evaluation criteria are reviewed and approved. Training
configuration, results, and follow-up improvements remain future work.
