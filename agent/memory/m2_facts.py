"""M2: Structured fact memory (Group G27).

Each user message is scanned with deterministic rules (no extra model calls, so memory
adds no generation tokens) and the useful case facts are kept in a small typed table:

    {"type": "section", "value": "PPC-489F", "text": "section 489F of the Pakistan Penal Code, 1860",
     "turn": 1, "importance": 1.0, "active": True}

Fact types (schema), with their importance weight:
    section   a statute section the user named           1.00
    case      a court case the user named (title / no.)   0.95
    matter    what the problem is about (topic phrase)    0.90
    offence   offence / legal-issue keywords              0.85
    act       an Act the user named                       0.80
    date      a calendar date                             0.75
    amount    a sum of money                              0.65
    party     who the other person is (relation)          0.60
    event     the user's own description of what happened 0.55
    evidence  messages, receipts, witnesses               0.30

Write-time score (keep if >= KEEP_THRESHOLD):  importance x novelty
Read-time score  (Lecture 10 formula):
    score = W_REL * relevance(query, fact) + W_REC * recency + W_IMP * importance
    relevance = share of the fact's content words that appear in the query (0..1)
    recency   = DECAY ** (turns since the fact was stated)

Never stored: the bot's answers, retrieved documents, tool output, formatting requests
("keep it short", "give the citation"), small talk.

Corrections: a message with a correction cue ("sorry", "actually", "I meant", "not X but Y",
"correction", "wrong") replaces the active fact(s) of the same type; the old fact is kept
only for the trace with active=False and is never read back.
"""
from __future__ import annotations

import re

from .base import Memory, MemoryRead

# ------------------------------------------------------------------ settings
IMPORTANCE = {"section": 1.0, "case": 0.95, "matter": 0.9, "offence": 0.85, "act": 0.8,
              "date": 0.75, "amount": 0.65, "party": 0.6, "event": 0.55, "evidence": 0.3}
W_REL, W_REC, W_IMP = 0.45, 0.20, 0.35   # read-time weights (sum to 1)
DECAY = 0.9                              # recency decay per turn
KEEP_THRESHOLD = 0.25                    # write-time minimum score
MAX_FACTS = 40                           # table size cap per conversation (lowest score evicted)
HINT_TYPES = ("section", "act", "matter", "offence", "case")   # facts that steer retrieval

ACTS = [  # (pattern, short code, full name)
    (r"pakistan penal code|penal code|\bppc\b", "PPC", "Pakistan Penal Code, 1860"),
    (r"code of civil procedure|civil procedure code|\bcpc\b", "CPC", "Code of Civil Procedure, 1908"),
    (r"specific relief act|\bsra\b", "SRA", "Specific Relief Act, 1877"),
    (r"transfer of property act|\btpa\b", "TPA", "Transfer of Property Act, 1882"),
    (r"limitation act", "LA", "Limitation Act, 1908"),
    (r"arms act", "AA", "Arms Act, 1878"),
    (r"(?<!specific relief )contract act", "CA", "Contract Act, 1872"),
]
ACT_NAMES = {code: name for _, code, name in ACTS}
DOC_ID = re.compile(r"\b(PPC|CPC|CA|LA|SRA|TPA|AA)-(\d+[A-Z]{0,3})\b")
SECTION = re.compile(r"\b(?:section|sec\.?|s\.)\s*(\d+[A-Za-z]{0,3})((?:\s*(?:,|and|&|/)\s*\d+[A-Za-z]{0,3})*)",
                     re.I)
CASE_V = re.compile(r"([A-Z][\w.&'\- ]{2,80}?)\s+(?:v\.|vs\.?|versus)\s+([A-Z][\w.&'\- ]{2,80}?)(?=[,(?.]|\s+(?:decided|heard|in|on)\b|$)")
CASE_NO = re.compile(r"\b((?:Cr\.?\s*|Crl\.?\s*|Criminal\s+|Civil\s+|First\s+|J\.?M\.?\s*|I\.?\s*A\.?\s*)?"
                     r"(?:Appeal|Revision|Petition|Suit|Bail\s+Application|J\.?M\.?|I\.?\s*A\.?)"
                     r"\.?\s*(?:No\.?\s*)?\d+\s*(?:/|of)\s*\d{4})", re.I)
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
MONTH_NUM = {m: i for i, m in enumerate(MONTHS.split("|"), 1)}
DATE_DMY = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({MONTHS})\s*,?\s+(\d{{4}})\b", re.I)
DATE_MDY = re.compile(rf"\b({MONTHS})\s+(\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s+(\d{{4}})\b", re.I)
DATE_NUM = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b")
DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
AMOUNT = re.compile(r"\b(?:rs\.?|pkr|rupees)\s*([\d,]+(?:\.\d+)?)|\b([\d,]+(?:\.\d+)?)\s*(?:rupees|rs\b|pkr)", re.I)
MATTER = re.compile(r"\b(?:matter|case|issue|problem|question|dispute|complaint)\s+(?:about|of|regarding|"
                    r"concerning|related to|on|involving)\s+(.+?)(?:[.?!]|\s+it happened|\s+this happened|$)", re.I)
RELATIONS = (r"neighbou?r|brother-in-law|sister-in-law|father-in-law|mother-in-law|son-in-law|"
             r"daughter-in-law|brother|sister|cousin|uncle|aunt|father|mother|son|daughter|husband|wife|"
             r"landlord|tenant|employer|employee|former employee|business partner|partner|friend|colleague|"
             r"shopkeeper|customer|client|buyer|seller|bank|company|contractor|agent|guardian|manager|"
             r"driver|servant|relative|in-laws|ex-wife|ex-husband")
PARTY = re.compile(rf"\b(?:my|our|the|a|an|his|her)\s+((?:former\s+|ex-|old\s+|new\s+)?(?:{RELATIONS}))\b", re.I)
OFFENCES = ("took|taken|grabbed|lent|borrow|sold|kept|refus|entrust|swindl|beat|beaten|hit|injur|killed|threaten|forced|cheated|lied|lost|owe|unpaid|"
            "theft|stole|stolen|robbery|dacoity|snatch|cheat|cheating|fraud|forgery|forged|breach of trust|"
            "misappropriat|murder|qatl|hurt|assault|attack|kidnap|abduct|trespass|mischief|defamation|"
            "intimidat|threat|extortion|bribe|cheque|dishonour|bounced|harass|rape|arms|weapon|pistol|"
            "licen[cs]e|contract|agreement|breach|lease|rent|tenan|evict|mortgage|sale|gift|property|"
            "possession|injunction|specific performance|declaration|decree|execution|appeal|bail|"
            "limitation|time-barred|delay|compensation|damages|bailment|pledge|guarantee|indemnity|agency|"
            "partnership|minor|unsound|coercion|undue influence|misrepresentation|mistake|refund|deposit|"
            "loan|debt|wages|salary|inheritance|will|suit|plaint|summons")
OFFENCE_RE = re.compile(rf"\b({OFFENCES})\w*", re.I)
EVIDENCE = re.compile(r"\b(messages?|receipts?|witness(?:es)?|photos?|videos?|cctv|recordings?|screenshots?|"
                      r"documents?|papers?|fir|saw what happened|proof)\b", re.I)
CORRECTION = re.compile(r"\b(sorry|actually|correction|i meant|i mean|mistake in|wrong|not\s+\w+\s+but|"
                        r"let me correct|to correct|instead of|rather than|it was not|it wasn't)\b", re.I)
FILLER = re.compile(r"\b(keep (?:your|the) answer short|exact citation|for my file|moot court|plain language|"
                    r"thank|thanks|please answer|in simple words|for a presentation|for my notes|"
                    r"talked to my family|for my assignment)\b", re.I)
STOP = set("""a an the and or but if of to in on at for from by with about into over after before is are was were
be been being it its this that these those i me my we our you your he she him her they them their what which
who whom whose when where why how do does did done can could should would will shall may might must have has had
not no yes so than then there here as also just only very please tell based told start said earlier first
section act code law matter case under apply applies happened""".split())


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1}


def _act_in(text: str) -> list[str]:
    return [code for pat, code, _ in ACTS if re.search(pat, text, re.I)]


def _norm_date(text: str) -> list[tuple[str, str]]:
    out = []
    for m in DATE_DMY.finditer(text):
        d, mo, y = int(m.group(1)), MONTH_NUM[m.group(2).lower()], int(m.group(3))
        out.append((f"{y:04d}-{mo:02d}-{d:02d}", m.group(0)))
    for m in DATE_MDY.finditer(text):
        mo, d, y = MONTH_NUM[m.group(1).lower()], int(m.group(2)), int(m.group(3))
        out.append((f"{y:04d}-{mo:02d}-{d:02d}", m.group(0)))
    for m in DATE_NUM.finditer(text):
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            out.append((f"{y:04d}-{mo:02d}-{d:02d}", m.group(0)))
    for m in DATE_ISO.finditer(text):
        out.append((m.group(0), m.group(0)))
    seen, res = set(), []
    for v, raw in out:
        if v not in seen:
            seen.add(v)
            res.append((v, raw))
    return res


def extract_facts(msg: str) -> list[dict]:
    """Rule-based fact extraction from ONE user message. Returns candidate facts."""
    facts: list[dict] = []
    add = lambda t, v, txt=None: facts.append({"type": t, "value": v, "text": txt or v})

    acts = _act_in(msg)
    # sections: explicit ids, or "section N (of the X Act)"
    for m in DOC_ID.finditer(msg):
        did = f"{m.group(1)}-{m.group(2).upper()}"
        add("section", did, did)
    for m in SECTION.finditer(msg):
        nums = [m.group(1)] + re.findall(r"\d+[A-Za-z]{0,3}", m.group(2) or "")
        tail = msg[m.end(): m.end() + 80]
        act_here = _act_in(tail) or acts
        for n in nums:
            if act_here:
                did = f"{act_here[0]}-{n.upper()}"
                add("section", did, f"section {n} of the {ACT_NAMES[act_here[0]]}")
            else:
                add("section", f"s.{n.upper()}", f"section {n} (Act not named)")
    for code in acts:
        add("act", code, ACT_NAMES[code])
    for m in CASE_V.finditer(msg):
        left = re.sub(r"^(?:in|the case of|case of|reading|i'm reading|i am reading)\s+", "", m.group(1).strip(), flags=re.I)
        title = f"{left} v. {m.group(2).strip()}"
        if len(title) > 8:
            add("case", title)
    for m in CASE_NO.finditer(msg):
        add("case", re.sub(r"\s+", " ", m.group(1)).strip())
    for v, raw in _norm_date(msg):
        add("date", v, raw)
    for m in AMOUNT.finditer(msg):
        amt = (m.group(1) or m.group(2) or "").replace(",", "")
        if amt:
            add("amount", f"Rs. {amt}")
    for m in MATTER.finditer(msg):
        topic = m.group(1).strip(" ,;:")
        if 2 <= len(topic) <= 200:
            add("matter", topic)
    rels = sorted({m.group(1).lower() for m in PARTY.finditer(msg)})
    for r in rels:
        # keep a little context: "the other person involved is my neighbour"
        add("party", r)
    offs = sorted({m.group(1).lower() for m in OFFENCE_RE.finditer(msg)})
    if CORRECTION.search(msg):          # "sorry, my mistake" is not a legal issue
        offs = [o for o in offs if o not in ("mistake",)]
    if offs:
        add("offence", ", ".join(offs[:6]))
    ev = sorted({m.group(1).lower() for m in EVIDENCE.finditer(msg)})
    if ev:
        add("evidence", ", ".join(ev[:4]))
    # the user's own account of what happened (first-person narrative with legal content)
    if not FILLER.search(msg) and not CORRECTION.search(msg) and (offs or rels) and re.search(r"\b(i|my|me|we|our|someone|he|she|they)\b", msg, re.I) \
            and not re.search(r"\?\s*$", msg.strip()):
        sent = re.split(r"(?<=[.!?])\s+", msg.strip())[0]
        add("event", " ".join(sent.split()[:40]))
    # drop values the user explicitly negates ("my cousin, not my neighbour")
    low = msg.lower()
    def negated(f):
        for needle in {f["text"].lower(), f["value"].lower()}:
            i = low.find(needle)
            if i > 0 and re.search(r"\b(?:not|never|no longer|instead of|rather than)\s+(?:on\s+|in\s+|my\s+|the\s+|a\s+|an\s+|his\s+|her\s+)?$", low[max(0, i - 25):i]):
                return True
        return False
    facts = [f for f in facts if f["type"] in ("offence", "evidence", "event") or not negated(f)]
    # de-duplicate (type, value)
    seen, out = set(), []
    for f in facts:
        k = (f["type"], f["value"].lower())
        if k not in seen:
            seen.add(k)
            out.append(f)
    return out


class FactMemory(Memory):
    code = "M2"
    backend = None
    seed = 13

    def __init__(self, keep_threshold: float = KEEP_THRESHOLD, max_facts: int = MAX_FACTS,
                 weights: tuple[float, float, float] = (W_REL, W_REC, W_IMP), decay: float = DECAY,
                 include_last_turn: bool = True):
        # Step 5 memory experiment: QA_M2_VARIANT=small keeps at most 5 facts per conversation;
        # QA_M2_VARIANT=nohint turns off the retrieval hint. Default (unset) = the main M2.
        import os
        self.variant = os.environ.get("QA_M2_VARIANT", "").lower()
        if self.variant == "small":
            max_facts = 5
        self.facts: dict[str, list[dict]] = {}
        self.last_user: dict[str, str] = {}
        self.turn_now: dict[str, int] = {}
        self.keep_threshold, self.max_facts = keep_threshold, max_facts
        self.w_rel, self.w_rec, self.w_imp = weights
        self.decay = decay
        self.include_last_turn = include_last_turn

    # ------------------------------------------------------------------ helpers
    def reset(self, session_id):
        self.facts[session_id] = []
        self.last_user[session_id] = ""
        self.turn_now[session_id] = 0

    def active(self, session_id) -> list[dict]:
        return [f for f in self.facts.get(session_id, []) if f["active"]]

    def _score(self, f: dict, query_words: set[str], now: int) -> float:
        fw = _words(f["text"] + " " + f["value"])
        rel = len(fw & query_words) / len(fw) if fw else 0.0
        rec = self.decay ** max(0, now - f["turn"])
        return round(self.w_rel * rel + self.w_rec * rec + self.w_imp * f["importance"], 4)

    # ------------------------------------------------------------------ read
    def read(self, session_id, query, budget_tokens, count_tokens) -> MemoryRead:
        facts = self.active(session_id)
        now = self.turn_now.get(session_id, 0) + 1
        qw = _words(query)
        ranked = sorted(facts, key=lambda f: (-self._score(f, qw, now), f["turn"]))
        header = "Case facts the user gave earlier (type: value [turn]):"
        lines, used, items, doc_ids = [header], count_tokens(header) + 1, [], []
        last = self.last_user.get(session_id, "")
        tail = f"Previous user message: {last}" if (self.include_last_turn and last) else ""
        reserve = count_tokens(tail) + 1 if tail else 0
        for f in ranked:
            line = f"- {f['type']}: {f['text'] if f['type'] != 'section' else self._section_line(f)} [turn {f['turn']}]"
            t = count_tokens(line) + 1
            if used + t + reserve > budget_tokens:
                continue          # lower-scored facts are dropped first
            lines.append(line)
            used += t
            items.append({k: f[k] for k in ("type", "value", "turn")} | {"score": self._score(f, qw, now)})
            if f["type"] == "section" and DOC_ID.fullmatch(f["value"]):
                doc_ids.append(f["value"])
        if tail and used + reserve <= budget_tokens:
            lines.append(tail)
        text = "\n".join(lines) if len(lines) > 1 else ""
        hint_parts = []
        for f in sorted(facts, key=lambda f: -f["importance"]):
            if f["type"] in HINT_TYPES:
                hint_parts.append(self._hint(f))
        events = sorted((f for f in facts if f["type"] == "event"), key=lambda f: f["turn"])
        has_topic = any(f["type"] in ("matter", "section", "case") for f in facts)
        if events and not has_topic:      # fallback only: the story itself when no clean topic was given
            hint_parts.append(re.sub(r"\(corrected\)", "", " ".join(events[0]["text"].split()[:25])))
        hint = " ".join(dict.fromkeys(p for p in hint_parts if p))[:400]
        if self.variant == "nohint":
            hint = ""
        return MemoryRead(text=text, doc_ids=doc_ids, items=items, retrieval_hint=hint)

    @staticmethod
    def _section_line(f):
        return f"{f['value']} ({f['text']})" if f["value"] != f["text"] else f["value"]

    @staticmethod
    def _hint(f):
        if f["type"] == "section":
            m = DOC_ID.fullmatch(f["value"])
            if m:
                return f"{f['value']} section {m.group(2)} {ACT_NAMES[m.group(1)]}"
            return f["text"]
        if f["type"] == "act":
            return f["text"]
        return f["text"]

    # ------------------------------------------------------------------ write
    def write(self, session_id, turn, user_msg, answer, state):
        """Only the USER's message is mined for facts. The bot's answer, retrieved documents
        and tool output are never stored (they stay in graph state and in the trace)."""
        table = self.facts.setdefault(session_id, [])
        self.turn_now[session_id] = turn
        is_correction = bool(CORRECTION.search(user_msg))
        written = []
        for c in extract_facts(user_msg):
            imp = IMPORTANCE[c["type"]]
            same = [f for f in table if f["active"] and f["type"] == c["type"]]
            dup = any(f["value"].lower() == c["value"].lower() for f in same)
            if dup:
                for f in same:   # refresh recency of a repeated fact
                    if f["value"].lower() == c["value"].lower():
                        f["turn"] = turn
                continue
            novelty = 1.0
            score = imp * novelty
            if score < self.keep_threshold:
                continue
            replaced = []
            if is_correction and c["type"] in ("date", "party", "amount", "section", "case", "matter", "act"):
                for f in same:
                    f["active"] = False
                    f["superseded_by_turn"] = turn
                    replaced.append(f["value"])
                    # an old narrative line that carries the wrong value is corrected in place
                    for e in table:
                        if e["active"] and e["type"] == "event":
                            for old_txt in {f["text"], f["value"]}:
                                if old_txt and re.search(re.escape(old_txt), e["text"], re.I):
                                    e["text"] = re.sub(re.escape(old_txt), c["text"] + " (corrected)", e["text"],
                                                       flags=re.I)
                                    e["value"] = e["text"]
                                    e.setdefault("corrected_at_turn", []).append(turn)
            fact = dict(c, turn=turn, importance=imp, active=True, write_score=round(score, 3))
            if replaced:
                fact["replaces"] = replaced
            table.append(fact)
            written.append({k: fact[k] for k in ("type", "value", "turn", "write_score")}
                           | ({"replaces": replaced} if replaced else {}))
        # cap the table: evict the least important / oldest active facts
        act = [f for f in table if f["active"]]
        if len(act) > self.max_facts:
            for f in sorted(act, key=lambda f: (f["importance"], f["turn"]))[: len(act) - self.max_facts]:
                f["active"] = False
                f["evicted"] = True
        self.last_user[session_id] = " ".join(user_msg.split()[:60])
        if not written:
            written = [{"turn": turn, "stored": "nothing new (no case facts found)"}]
        return written
