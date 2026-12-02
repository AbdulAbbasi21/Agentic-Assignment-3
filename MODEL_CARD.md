# MODEL_CARD.md — Group G27, training type A1

Status at the deadline (2 Dec 2026, 23:59): A1 training was still running, so no adapter is evaluated. Training notebook: `notebooks/finetune_qlora.ipynb`.

## Adapter
| Item | Value |
| --- | --- |
| Download link (Hugging Face or Google Drive) | **Not available at the deadline**: the second training run (Kaggle, version 1 of notebook8d39ea964d) was still running. The first run was lost at step 417/464 (see below). |
| Base model | Qwen/Qwen3-4B-Instruct-2507 (from harness/config.yaml) |
| Method | QLoRA SFT (4-bit NF4 base, LoRA adapters) |
| Adapter hash (from the run manifest `adapter_hash`) | none yet (no A1 run finished) |

## Training data
| Item | Value |
| --- | --- |
| Source | `python -m harness.build_sft_data` on the train split (`harness/data/train.jsonl`), in the chatbot's exact prompt format |
| Number of SFT examples | 1851 (limit 2000) |
| Leakage check passed (paste the output line) | `OK: no overlap with evaluation questions.` |
| A2 only: number of preference pairs | n/a (A1) |
| A2 only: how the rejected answers were made | n/a (A1) |

## Settings (must match harness/config.yaml)
| Setting | Value |
| --- | --- |
| Epochs | 2 |
| LoRA r / alpha / dropout | 16 / 32 / 0.05 |
| Learning rate (SFT) | 2e-4, cosine schedule, 3% warm-up (given as `warmup_steps=14` = 3% of 464 steps, because this TRL version ignores `warmup_ratio`) |
| Batch | 1 per device × 8 gradient accumulation |
| DPO beta and learning rate (A2) | n/a |
| Max sequence length | 2048 |
| Precision | fp16, gradient checkpointing, loss on completion only; trainable LoRA tensors cast to float32 (needed by the fp16 grad scaler with current transformers/PEFT; no setting changed) |
| Seed | 13 |

## Cost
| Item | Value |
| --- | --- |
| GPU (e.g. Colab T4 16 GB) | Run 1: Colab Tesla T4 16 GB (lost). Run 2: Kaggle Tesla T4 16 GB (one GPU), still running at the deadline |
| Training time (wall clock) | Run 1: 3 h 25 min for 417 of 464 steps (about 30 s/step), then the runtime disconnected. Run 2: over 6 h 50 min at the deadline, not finished |
| GPU-hours | about 10.3 T4-hours spent so far (3.4 + 6.9), no finished adapter |

## Training curves
Run 1 (Colab, lost at step 417) logged this training loss:

| Step | 10 | 20 | 50 | 100 | 150 | 200 | 250 | 300 | 350 | 410 |
|---|---|---|---|---|---|---|---|---|---|---|
| Loss | 1.187 | 0.461 | 0.231 | 0.237 | 0.212 | 0.178 | 0.178 | 0.171 | 0.113 | 0.135 |

The loss curve of the finished run will be added when run 2 completes.

## Results on the practice set (mean of 3 seeds)
| Version | Score | Accuracy | Citation F1 |
| --- | --- | --- | --- |
| M0+A0 | not run before the deadline | | |
| M0+A1 | not run (no adapter) | | |

## Known failure cases
Not available: no A1 run finished before the deadline.
