"""Step 4 helper: propose an error code (E1-E8) for wrong turns, to speed up labelling.

    python scripts/suggest_errors.py --group G27 --split dev --n 60

Writes ERRORS_suggested.csv. THESE ARE SUGGESTIONS ONLY. Open each row's trace, check the
code yourself, fix it where the rule is wrong, write your own note, and only then copy the
row into ERRORS.csv. The rules look only at the results files and the gold data:

  E8  reply was not valid JSON (parse_ok = 0)
  E6  should have abstained but answered
  E7  abstained but should have answered
  E3  memory-dependent turn, and the gold document was never retrieved this turn
  E1  gold document was not among the retrieved documents
  E5  gold document was retrieved but the answer cited something else / an ungrounded id
  E2  T4: right document cited but the amendment year is wrong
  E4  memory-dependent turn where the gold document WAS found but the answer is still wrong
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def gold_index(split):
    fp = ROOT / "harness" / "data" / f"{split}.jsonl"
    idx = {}
    if fp.exists():
        for line in open(fp, encoding="utf-8"):
            s = json.loads(line)
            for i, t in enumerate(s["turns"], 1):
                if t.get("gold"):
                    idx[(s["session_id"], i)] = (s["type"], t["gold"])
    return idx


def suggest(r, p, typ, g):
    ans = p["answer"]
    base = lambda x: x.split("@")[0]
    gold = {base(c) for c in g["citations"]}
    retrieved = {base(x) for x in p.get("retrieved", [])} | {base(x) for x in p.get("allowed_ids", [])}
    cited = {base(c) for c in ans["citations"]}
    if r["parse_ok"] == "0":
        return "E8", "", "reply was not valid JSON"
    if g["abstain"] and not ans["abstain"]:
        return "E6", ("E5" if cited else ""), "answered a question the corpus cannot answer"
    if not g["abstain"] and ans["abstain"]:
        return "E7", ("E1" if not gold & retrieved else ""), "said not sure although the answer is in the corpus"
    mem = g.get("memory_dependent")
    if not gold & retrieved:
        return ("E3", "E1", f"needed turn(s) {g.get('depends_on_turns')}; {sorted(gold)} never retrieved") if mem else \
               ("E1", "", f"{sorted(gold)} not in retrieved docs")
    if typ == "T4" and gold & cited:
        return "E2", "", "right section cited but amendment year/law wrong"
    if not gold & cited or int(r["ungrounded_cites"] or 0):
        return "E5", ("E4" if mem else ""), f"cited {sorted(cited) or 'nothing'} instead of {sorted(gold)}"
    if mem:
        return "E4", "", "document found but used the wrong earlier fact"
    return "E5", "", "cited right document but answer content wrong"


def main():
    pa = argparse.ArgumentParser()
    pa.add_argument("--group", required=True)
    pa.add_argument("--split", default="dev")
    pa.add_argument("--n", type=int, default=60)
    pa.add_argument("--seed", type=int, default=13)
    a = pa.parse_args()
    gold = gold_index(a.split)
    cands, seen = [], set()
    for fp in sorted((ROOT / "results").glob(f"{a.group}_*_{a.split}_s*.csv")):
        preds = {(q["session_id"], q["turn"]): q for q in map(json.loads, open(str(fp)[:-4] + ".pred.jsonl", encoding="utf-8"))}
        for r in csv.DictReader(open(fp, encoding="utf-8")):
            if r["correct"] == "1" and r["abstain_expected"] == r["abstained"]:
                continue
            key = (r["session_id"], int(r["turn"]))
            if key not in gold or key not in preds or (r["config"],) + key in seen:
                continue
            seen.add((r["config"],) + key)   # one row per version and turn (not one per seed)
            typ, g = gold[key]
            code, sec, note = suggest(r, preds[key], typ, g)
            cands.append({"config": r["config"], "seed": r["seed"], "session_id": r["session_id"], "turn": r["turn"],
                          "code": code, "secondary_code": sec, "note": "SUGGESTED - verify in trace: " + note})
    # spread the sample over versions and error codes
    rng = random.Random(a.seed)
    rng.shuffle(cands)
    by = {}
    for c in cands:
        by.setdefault((c["config"], c["code"]), []).append(c)
    picked = []
    while len(picked) < a.n and any(by.values()):
        for k in sorted(by):
            if by[k] and len(picked) < a.n:
                picked.append(by[k].pop())
    out = ROOT / "ERRORS_suggested.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["config", "seed", "session_id", "turn", "code", "secondary_code", "note"])
        w.writeheader()
        w.writerows(sorted(picked, key=lambda c: (c["config"], c["code"], c["session_id"])))
    from collections import Counter
    print(f"{len(cands)} wrong turns found; wrote {len(picked)} suggestions to {out}")
    print("codes:", dict(Counter(c["code"] for c in picked)), "versions:", dict(Counter(c["config"] for c in picked)))


if __name__ == "__main__":
    main()
