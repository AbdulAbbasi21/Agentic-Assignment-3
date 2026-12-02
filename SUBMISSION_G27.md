# G27 — how to finish Assignment 3 (deadline extended: Wed 2 Dec, 11:59 PM)

## 0. Push the code (5 min, one person)
Copy the files from `G27_A3_code.zip` into your repo folder (keep the folder structure, overwrite
when asked), then:
```bash
git add -A
git status          # .env must NOT be listed
git commit -m "A3: M2 fact memory, citation monitor, dashboard, Colab runbook, docs"
git push
```
Make sure the repo is shared with the TA (Settings → Collaborators).

## 1. GPU jobs — use Kaggle (2× T4, 30 free GPU-h/week each), split between the three of us
Secret test = 371 conversations / 931 turns per run (~1.8 h per run per GPU). 12 test runs + 12 practice
runs + training is ~30 GPU-hours, so all three of us must run jobs. `secret_test_questions.jsonl` is in the
repo root.

Kaggle: New Notebook → File → Import Notebook → `notebooks/run_experiments_G27.ipynb` (or `finetune_qlora.ipynb`);
Accelerator **GPU T4 x2**, Internet **On**; set `JOB`; **Save Version → Save & Run All**. It runs in the
background (max 12 h). Download the Output zip when it finishes.

| Who | Tonight (Mon) | Tue |
|---|---|---|
| Person A | `finetune_qlora.ipynb` (A1) → make the Output a Kaggle dataset + push to Hugging Face | `A1_dev` |
| Person B | `A0_test` (~5.5 h on 2 GPUs) | `A1_test` (needs the adapter) |
| Person C | `A0_dev` (~1.5 h) then `EXP` | help with `A1_test` if B's quota runs out |

If a job dies or hits the 12 h limit, run the same JOB again with the earlier Output added as input
(or on Colab with the same Drive folder): finished runs are skipped.

## 2. Collect and build (one person, CPU is fine)
Everyone shares their `MyDrive/qanoonarena_G27/results` and `traces` (or zips them). Put all files
into one Drive folder, set `JOB = "FINAL"`, run the notebook. It produces:
- the 2×2 table (`report/table_2x2_dev.tex`) and effects
- `dashboard/G27_dev.png` + `.html` → the dashboard screenshot
- `submission/G27_traces.jsonl.gz` → the trace bundle
- `ERRORS_suggested.csv` → 60 suggested labels

## 3. Hand work (do not skip — viva and honesty rules)
1. **ERRORS.csv**: open `ERRORS_suggested.csv`, check each row against its trace, fix the code and
   write your own note, then save as `ERRORS.csv` (same columns). 60 rows.
2. **MODEL_CARD.md**: adapter link, hash, GPU, training time, `sft_loss.png`, 3 failure cases.
3. **MEMORY.md**: paste the real model's final answers for the 3 examples
   (`python scripts/memory_demo.py --backend hf` on Colab).
4. **Report**:
   ```bash
   python scripts/build_report.py --group G27 --gpu "Colab T4 16 GB" --train-time "<time>" --gpu-hours <h> \
       --adapter-link <link> --adapter-hash <hash> --members "Abdul Hadi, Muhammad Adeel, Dayan Mustafa" \
       --contrib "Abdul Hadi: ..." "Muhammad Adeel: ..." "Dayan Mustafa: ..."
   cd report && pdflatex section.tex && pdflatex section.tex
   ```
   Then replace the remaining red TODOs (effects sentence, analysis, two traces). Use Overleaf if you
   don't have LaTeX: upload `report/section.tex`.
5. Commit and push `results/`, `submission/`, `dashboard/`, `report/`, `ERRORS.csv`, `MODEL_CARD.md`, `MEMORY.md`.

## 4. Submit on Classroom (group leader only)
- GitHub repo link (TA has access)
- `report/section.pdf` + `report/section.tex`
- `results/` folder (zip) and `submission/G27_traces.jsonl.gz` (incl. secret-test runs)
- `MEMORY.md`, `MODEL_CARD.md` (with adapter link), `ERRORS.csv`, `DEVIATIONS.md`
- dashboard screenshot (`dashboard/G27_dev.png`)

## Never
- submit mock-backend results (the evaluator marks them `MOCK BACKEND - not valid`)
- edit anything in `results/` by hand
- train on dev/smoke/secret/contributed questions
- commit `.env`
