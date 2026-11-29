"""Runtime citation monitor (Step 4, item 2) — Group G27 policy: DROP.

The agent calls check() in the cite_check node, after generation and before memory_write.
`allowed_ids` holds every document id the bot saw this turn (retrieved + memory).

Policy
  1. A citation is *ungrounded* when it was not among the documents the bot saw this turn
     (retrieved chunks or ids held in memory), or when it does not exist in the corpus.
  2. Ungrounded citations are DROPPED from the answer and recorded in the trace.
  3. If every citation was dropped and the bot did not abstain, the answer text is kept
     but the turn is marked action="dropped_all" so it shows up in the dashboard and in
     error labelling (usually E1 or E5). We do not force an abstention, because that would
     turn a possibly-correct answer into an E7.
Grounded citations are never changed, so the check cannot lower citation recall.
"""
from __future__ import annotations

from dataclasses import replace


def _base(doc_id: str) -> str:
    return doc_id.split("@")[0].split("#")[0].strip()


def check(answer, allowed_ids: set[str], corpus) -> tuple[object, dict]:
    allowed_base = {_base(a) for a in allowed_ids}
    kept, ungrounded, unknown = [], [], []
    for c in answer.citations:
        b = _base(c)
        exists = corpus.exists(c) or corpus.exists(b)
        if not exists:
            unknown.append(c)
            ungrounded.append(c)
        elif c in allowed_ids or b in allowed_base:
            kept.append(c)
        else:
            ungrounded.append(c)
    if not ungrounded:
        action = "none"
    elif kept or answer.abstain:
        action = "dropped"
    else:
        action = "dropped_all"
    new = replace(answer, citations=kept) if ungrounded else answer
    flags = {
        "ungrounded": ungrounded,
        "n_ungrounded": len(ungrounded),
        "not_in_corpus": unknown,
        "kept": kept,
        "action": action,
    }
    return new, flags
