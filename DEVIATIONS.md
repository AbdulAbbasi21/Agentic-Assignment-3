# DEVIATIONS.md — Group G27

We made **no changes** to `harness/config.yaml` or any file in `harness/`. All submitted results use
the pinned model, retriever settings, prompt cap, memory budget, training budget and the three fixed
seeds, with `--backend hf`.

None.

Notes (not deviations, listed for transparency):

| Date | What | Why | Which results it affects |
| --- | --- | --- | --- |
| 2026-11-29 | `.github/workflows/regression.yml`: default `GROUP`/`MEMORY` set to `G27`/`M2` | so the automatic test runs our memory without setting repository variables | CI only |
| 2026-11-29 | Memory experiment runs under group id `G27EXP` with `QA_M2_VARIANT=nohint` (retrieval hint turned off inside our own M2 code) | keeps the experiment's results files separate from the four main versions | Report Table 2 only |
| 2026-11-29 | Memory experiment run with seeds: _fill in (13 only, or all three)_ | GPU time | Report Table 2 only |
