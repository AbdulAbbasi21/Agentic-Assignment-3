"""Step 4 dashboard: compare the four versions on score, tokens, speed and wrong citations.

    python scripts/dashboard.py --group G27 --split dev
    python scripts/dashboard.py --group G27 --split test

Reads results/<group>_<config>_<split>_s<seed>.csv (never edits them) and writes
dashboard/<group>_<split>.png and dashboard/<group>_<split>.html. Error bars are the
standard deviation over the 3 seeds. Take the screenshot of the HTML or PNG.
"""
from __future__ import annotations

import argparse
import csv
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import json  # noqa: E402

ORDER = ["M0+A0", "M2+A0", "M0+A1", "M2+A1"]
NAMES = {"M0+A0": "V1 baseline", "M2+A0": "V2 memory", "M0+A1": "V3 training", "M2+A1": "V4 both"}


def load(group, split):
    runs = defaultdict(dict)
    for fp in sorted((ROOT / "results").glob(f"{group}_*_{split}_s*.csv")):
        rows = list(csv.DictReader(open(fp, encoding="utf-8")))
        if rows:
            man = json.loads(fp.with_suffix(".json").read_text())["summary"]   # scores written by the evaluator
            runs[rows[0]["config"]][int(rows[0]["seed"])] = (rows, man)
    return runs


def per_seed(pair):
    rows, s = pair
    n = len(rows)
    ung = sum(int(r["ungrounded_cites"] or 0) for r in rows) / n
    cp = [float(r["cite_precision"]) for r in rows if r["cite_precision"] not in ("", None)]
    wrong = 1 - (sum(cp) / len(cp)) if cp else 0.0
    lat = st.mean(int(r["latency_ms"]) for r in rows)
    return {"score": s["score"], "accuracy": s["accuracy"], "memory_recall": s["memory_recall"],
            "tokens_per_turn": st.mean(int(r["tokens_in"]) + int(r["tokens_out"]) for r in rows),
            "latency_ms": lat, "ungrounded_per_turn": ung, "wrong_cite_share": wrong}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--group", required=True)
    p.add_argument("--split", default="dev")
    a = p.parse_args()
    runs = load(a.group, a.split)
    if not runs:
        sys.exit(f"no results for {a.group} {a.split}")
    cfgs = [c for c in ORDER if c in runs] + [c for c in runs if c not in ORDER]
    stats = {}
    for c in cfgs:
        vals = [per_seed(r) for _, r in sorted(runs[c].items())]
        stats[c] = {k: (st.mean(v[k] for v in vals), st.pstdev([v[k] for v in vals]) if len(vals) > 1 else 0.0, len(vals))
                    for k in vals[0]}
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    panels = [("score", "Composite score (0-100)"), ("tokens_per_turn", "Tokens per turn"),
              ("latency_ms", "Latency per turn (ms)"), ("wrong_cite_share", "Share of wrong citations"),
              ("ungrounded_per_turn", "Ungrounded citations per turn"), ("memory_recall", "Memory recall")]
    fig, axes = plt.subplots(2, 3, figsize=(15, 8))
    colors = ["#8a8f98", "#2f6db5", "#d08a2e", "#2f9e6e"]
    labels = [NAMES.get(c, c) + f"\n{c}" for c in cfgs]
    for ax, (k, title) in zip(axes.flat, panels):
        m = [stats[c][k][0] for c in cfgs]
        e = [stats[c][k][1] for c in cfgs]
        ax.bar(range(len(cfgs)), m, yerr=e, capsize=4, color=colors[: len(cfgs)])
        ax.set_xticks(range(len(cfgs)), labels, fontsize=8)
        ax.set_title(title, fontsize=11)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_ylim(bottom=0)
        for i, v in enumerate(m):
            ax.text(i, v, f"{v:.3g}", ha="center", va="bottom", fontsize=8)
    seeds = {c: stats[c]["score"][2] for c in cfgs}
    fig.suptitle(f"QanoonArena {a.group} - {a.split} split - mean of seeds (error bar = std over seeds) - seeds per version: {seeds}",
                 fontsize=11)
    fig.tight_layout()
    out = ROOT / "dashboard"
    out.mkdir(exist_ok=True)
    png = out / f"{a.group}_{a.split}.png"
    fig.savefig(png, dpi=130)
    keys = ["score", "accuracy", "memory_recall", "tokens_per_turn", "latency_ms", "wrong_cite_share", "ungrounded_per_turn"]
    rows = "".join("<tr><td>" + NAMES.get(c, c) + f" ({c})</td>" +
                   "".join(f"<td>{stats[c][k][0]:.3f} &plusmn; {stats[c][k][1]:.3f}</td>" for k in keys) + "</tr>" for c in cfgs)
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{a.group} dashboard</title>
<style>body{{font-family:system-ui,sans-serif;margin:24px;color:#222}}table{{border-collapse:collapse;margin:16px 0}}
td,th{{border:1px solid #ccc;padding:6px 10px;font-size:13px;text-align:right}}td:first-child,th:first-child{{text-align:left}}</style></head>
<body><h2>QanoonArena {a.group} &mdash; {a.split} split</h2>
<p>Mean &plusmn; std over seeds. Scores from the evaluator's run manifests; costs and citations from results/ CSVs.</p>
<table><tr><th>Version</th>{''.join(f'<th>{k}</th>' for k in keys)}</tr>{rows}</table>
<img src="{png.name}" style="max-width:100%"></body></html>"""
    (out / f"{a.group}_{a.split}.html").write_text(html, encoding="utf-8")
    print("wrote", png, "and", out / f"{a.group}_{a.split}.html")


if __name__ == "__main__":
    main()
