# MODEL_CARD.md — Group G27, training type A1

Fields marked _fill in_ come from your Colab training run (`notebooks/finetune_qlora.ipynb`).

## Adapter
| Item | Value |
| --- | --- |
| Download link (Hugging Face or Google Drive) | _fill in_ (must be openable by the TA) |
| Base model | Qwen/Qwen3-4B-Instruct-2507 (from harness/config.yaml) |
| Method | QLoRA SFT (4-bit NF4 base, LoRA adapters) |
| Adapter hash (from the run manifest `adapter_hash`) | _fill in: copy `adapter_hash` from any `results/G27_M0+A1_dev_s13.json`_ |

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
| Learning rate (SFT) | 2e-4, cosine schedule, 3% warm-up |
| Batch | 1 per device × 8 gradient accumulation |
| DPO beta and learning rate (A2) | n/a |
| Max sequence length | 2048 |
| Precision | fp16, gradient checkpointing, loss on completion only |
| Seed | 13 |

## Cost
| Item | Value |
| --- | --- |
| GPU (e.g. Colab T4 16 GB) | _fill in_ |
| Training time (wall clock) | _fill in (printed by the notebook)_ |
| GPU-hours | _fill in_ |

## Training curves
![SFT training loss](sft_loss.png)

_Save `sft_loss.png` from the notebook next to this file._

## Results on the practice set (mean of 3 seeds)
| Version | Score | Accuracy | Citation F1 |
| --- | --- | --- | --- |
| M0+A0 | _from `python -m harness.summarize --group G27 --split dev`_ | | |
| M0+A1 | | | |

## Known failure cases
_At least 3 wrong turns of the trained model (M0+A1 or M2+A1), with the error code. Take them from
`ERRORS.csv`, e.g. `M0+A1, 13, DEV-T4-00xx, 4, E2, ..., cited the right section but gave the wrong amendment year`._

1. _fill in_
2. _fill in_
3. _fill in_
