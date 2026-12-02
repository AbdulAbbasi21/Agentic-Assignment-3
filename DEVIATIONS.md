# DEVIATIONS.md — Group G27

We made **no changes** to `harness/config.yaml` or any file in `harness/`. Every result we submit was
produced with the pinned model, retriever, prompt cap, memory budget and training budget, with
`--backend hf`, and has not been edited.

Because of GPU problems, **our experiments are incomplete**. Everything below is a deviation from the
plan in the assignment, listed honestly.

| Date | What | Why | Which results it affects |
| --- | --- | --- | --- |
| 2026-12-02 | Secret test run with **seed 13 only** (not 13, 42, 2026) | Not enough GPU time before the deadline (secret test = 931 turns per run, about 2.5 h per run on a T4) | `results/G27_M0+A0_test_s13.*` |
| 2026-12-02 | Only **Version 1 (M0+A0)** finished on the secret test. **M2+A0 was interrupted** after about 55 of 931 turns; no result file is submitted for it | Kaggle job stopped before finishing | Secret-test results for V2, V3, V4 are missing |
| 2026-12-02 | **A1 adapter not finished at the deadline.** First QLoRA run (Colab T4) reached step 417 of 464 (1.8 of 2 epochs, loss 1.19 to 0.13) and was lost when the Colab runtime disconnected; the notebook saved no checkpoints. Second run (Kaggle T4, started 14:50, now with checkpoints every 50 steps) was still training at the deadline | Colab disconnect; Kaggle GPU queue; Kaggle T4 slower (about 45 s per step) | V3 (M0+A1) and V4 (M2+A1) have no results |
| 2026-12-02 | Training-notebook fixes (no setting changed): LoRA weights cast to float32 for the fp16 grad scaler; `warmup_ratio=0.03` given as `warmup_steps=14` (this TRL version ignores `warmup_ratio`); `dtype=` instead of the deprecated `torch_dtype=`; checkpoints every 50 steps; training pinned to one GPU on Kaggle | Newer library versions crashed with "_amp_foreach_non_finite_check_and_unscale_cuda not implemented for BFloat16" | A1 training only |
| 2026-11-29 | `.github/workflows/regression.yml`: default `GROUP`/`MEMORY` set to `G27`/`M2` | so the automatic test runs our memory without repository variables | CI only |
| 2026-11-29 | Memory experiment planned under group id `G27EXP` with `QA_M2_VARIANT=nohint` | keeps experiment files separate from the main versions | Not run on the real model before the deadline |

We will add the missing runs (A1 secret-test and practice runs, M2+A0 secret test) as soon as
training finishes, if the TA allows a late addition.
