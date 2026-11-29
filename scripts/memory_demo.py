"""Show what M2 stores and reads back, turn by turn (for MEMORY.md examples).

    python scripts/memory_demo.py                 # the three built-in examples
    python scripts/memory_demo.py --backend hf    # also show the real model's final answers (GPU)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.graph import LegalAgent  # noqa: E402
from agent.memory import get_memory  # noqa: E402
from harness.backends import make_backend  # noqa: E402

EXAMPLES = {
    "1-normal": [
        "I need help with a matter about pawnee's right of retainer. It happened on 25 February 2025.",
        "I have already talked to my family about it.",
        "A few people from the area saw what happened.",
        "I still have some messages from that time on my phone.",
        "Based on what I told you at the start, which section of the Contract Act, 1872 applies to my matter?",
    ],
    "2-correction": [
        "Someone took my mobile phone from my shop on 3 March 2025.",
        "It was my neighbour, I saw him leave with it.",
        "Sorry, I made a mistake: it was 5 March 2025, not 3 March. And it was my cousin, not my neighbour.",
        "My lawyer wants a short note.",
        "On what date did this happen, who did it, and which section of the Pakistan Penal Code, 1860 punishes it?",
    ],
    "3-failure": [
        "The man I lent my car to has sold it and kept the money.",
        "He is my old school friend.",
        "We have known each other for ten years.",
        "I have the receipt from when I bought the car.",
        "Which section of the Pakistan Penal Code, 1860 covers what he did?",
    ],
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--backend", default="mock")
    a = p.parse_args()
    backend = make_backend(a.backend)
    for name, turns in EXAMPLES.items():
        mem = get_memory("M2")
        agent = LegalAgent(mem, backend)
        sid = f"demo-{name}"
        agent.reset(sid)
        print(f"\n=== Example {name} ===")
        for i, u in enumerate(turns, 1):
            r = mem.read(sid, u, 768, backend.count_tokens)
            ans, info = agent.respond(sid, i, u)
            print(f"\n[turn {i}] USER: {u}")
            print("  memory_read  ->", r.text.replace("\n", "\n                  ") or "(empty)")
            print("  retrieval_hint ->", r.retrieval_hint or "(none)")
            print("  retrieved    ->", info["retrieved"])
            stored = [{k: f[k] for k in ("type", "value", "turn", "active")} for f in mem.facts[sid]]
            print("  table after  ->", json.dumps(stored, ensure_ascii=False))
            if i == len(turns):
                print("  FINAL ANSWER ->", json.dumps(ans.to_dict(), ensure_ascii=False))


if __name__ == "__main__":
    main()
