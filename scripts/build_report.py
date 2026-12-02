"""Fill report/section_G27.tex.in with numbers from results/ and write report/section.tex.

    python scripts/build_report.py --group G27 \
        --gpu "Colab T4 16 GB" --train-time "1 h 50 min" --gpu-hours 1.8 \
        --adapter-link https://huggingface.co/<user>/qanoonarena-G27-A1 --adapter-hash <hash> \
        --members "Abdul Hadi, Muhammad Adeel, Dayan Mustafa"
    cd report && pdflatex section.tex && pdflatex section.tex

Every number comes from the evaluator's files (results/*.csv, *.json) or ERRORS.csv; missing
pieces stay as red TODO marks so nothing is invented.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import statistics as st
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORDER = ["M0+A0", "M2+A0", "M0+A1", "M2+A1"]
TODO = r"\todo{}"


def tex(s: str) -> str:
    return s.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_").replace("#", r"\#")


def summarize(group, split):
    out = subprocess.run([sys.executable, "-m", "harness.summarize", "--group", group, "--split", split, "--latex"],
                         cwd=ROOT, capture_output=True, text=True)
    rows, eff = {}, {}
    for line in out.stdout.splitlines():
        m = re.match(r"^(M\d\+A\d) & (.*)\\\\$", line.strip())
        if m:
            rows[m.group(1)] = line.strip()
        m = re.match(r"^%(memory effect|training effect|interaction)[^:]*:\s*(.*)$", line.strip())
        if m:
            eff[m.group(1)] = m.group(2).replace(" points, 95% CI", "").strip()
    return rows, eff


def manifests(group, split, config):
    out = []
    for fp in sorted((ROOT / "results").glob(f"{group}_{config}_{split}_s*.json")):
        out.append(json.loads(fp.read_text())["summary"] | {"seed": json.loads(fp.read_text())["seed"]})
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--group", default="G27")
    p.add_argument("--split", default="dev")
    p.add_argument("--gpu", default=None)
    p.add_argument("--train-time", default=None)
    p.add_argument("--gpu-hours", default=None)
    p.add_argument("--adapter-link", default=None)
    p.add_argument("--adapter-hash", default=None)
    p.add_argument("--n-sft", default="1851")
    p.add_argument("--members", default=None)
    p.add_argument("--contrib", nargs="*", default=None, help='e.g. "Abdul Hadi: built M2 memory and ran V2/V4"')
    a = p.parse_args()

    rows, eff = summarize(a.group, a.split)
    main_rows = "\n".join(rows.get(c, f"{c} & {TODO} & & & & & \\\\") for c in ORDER)

    # memory ablation: default M2 vs. the experiment variant (group <G>EXP)
    abl, seeds_used = [], set()
    for label, grp in [("M2 default (fact table + retrieval hint)", a.group),
                       ("M2 without retrieval hint (QA\\_M2\\_VARIANT=nohint)", a.group + "EXP")]:
        ms = manifests(grp, a.split, "M2+A0")
        if label.startswith("M2 without"):
            seeds_used = {m["seed"] for m in ms}
        if ms:
            abl.append((label, ms))
    abl_rows = []
    for label, ms in abl:
        if label.startswith("M2 default") and seeds_used:
            ms = [m for m in ms if m["seed"] in seeds_used] or ms
        abl_rows.append(f"{label} & {st.mean(m['score'] for m in ms):.2f} & "
                        f"{st.mean(m['memory_recall'] for m in ms):.3f} & {st.mean(m['tokens_per_turn'] for m in ms):.0f} \\\\")
    if not abl_rows:
        abl_rows = [f"{TODO} & & & \\\\"]

    cost_rows = []
    for c in ORDER:
        ms = manifests(a.group, a.split, c)
        gh = "0" if c.endswith("A0") else (a.gpu_hours or TODO)
        if ms:
            cost_rows.append(f"{c} & {st.mean(m['latency_p50_ms'] for m in ms):.0f} & "
                             f"{st.mean(m['latency_p95_ms'] for m in ms):.0f} & {gh} \\\\")
        else:
            cost_rows.append(f"{c} & {TODO} & & {gh} \\\\")

    err_rows = []
    ef = ROOT / "ERRORS.csv"
    if ef.exists():
        rs = [r for r in csv.DictReader(open(ef, encoding="utf-8")) if r.get("code")]
        for c in ORDER:
            cnt = Counter(r["code"] for r in rs if r["config"] == c)
            if cnt:
                err_rows.append(c + " & " + " & ".join(str(cnt.get(f"E{i}", 0)) for i in range(1, 9)) + " \\\\")
    if not err_rows:
        err_rows = [f"M0+A0 & {TODO} & & & & & & & \\\\", "M2+A1 & & & & & & & & \\\\"]

    dev = ROOT / "DEVIATIONS.md"
    devtxt = "none"
    if dev.exists() and "| None" not in dev.read_text() and "None." not in dev.read_text():
        devtxt = r"see \texttt{DEVIATIONS.md}"

    contrib = "\n".join(f"\\item {tex(c)}" for c in a.contrib) if a.contrib else \
        "\\item \\todo{Member 1: what they built, ran and wrote.}\n\\item \\todo{Member 2}\n\\item \\todo{Member 3}"

    fill = {
        "@@MEMBERS@@": tex(a.members) if a.members else r"\todo{member names}",
        "@@N_SFT@@": a.n_sft,
        "@@GPU@@": tex(a.gpu) if a.gpu else r"\todo{GPU}",
        "@@TRAIN_TIME@@": tex(a.train_time) if a.train_time else r"\todo{time}",
        "@@GPU_HOURS@@": a.gpu_hours or r"\todo{}",
        "@@ADAPTER_LINK@@": a.adapter_link or "TODO-adapter-link",
        "@@ADAPTER_HASH@@": tex(a.adapter_hash) if a.adapter_hash else r"\todo{hash}",
        "@@MAIN_ROWS@@": main_rows,
        "@@MEM_EFF@@": tex(eff.get("memory effect", r"\todo{run all four versions}")).replace(r"\textbackslash", ""),
        "@@TRN_EFF@@": tex(eff.get("training effect", r"\todo{}")).replace(r"\textbackslash", ""),
        "@@INTER@@": tex(eff.get("interaction", r"\todo{}")).replace(r"\textbackslash", ""),
        "@@ABL_SEEDS@@": ", ".join(map(str, sorted(seeds_used))) or "--",
        "@@ABL_ROWS@@": "\n".join(abl_rows),
        "@@COST_ROWS@@": "\n".join(cost_rows),
        "@@ERR_ROWS@@": "\n".join(err_rows),
        "@@DEVIATIONS@@": devtxt,
        "@@CONTRIB@@": contrib,
    }
    t = (ROOT / "report" / "section_G27.tex.in").read_text(encoding="utf-8")
    for k, v in fill.items():
        t = t.replace(k, v)
    # effects contain \todo when missing; tex() escaped its underscore-free text fine
    t = t.replace(r"\\todo", r"\todo")
    (ROOT / "report" / "section.tex").write_text(t, encoding="utf-8")
    left = t.count(r"\todo{")
    print(f"wrote report/section.tex ({left - 1} TODO marks left to fill by hand)")


if __name__ == "__main__":
    main()
