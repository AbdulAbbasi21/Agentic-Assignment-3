# MEMORY.md — Group G27, memory type M2 (structured fact memory)

Code: `agent/memory/m2_facts.py`. Switch it off by running with `--memory M0`; nothing else changes.

## 1. What our memory stores
A per-conversation table of typed **case facts** taken from the user's messages. Each row is
`{type, value, text, turn, importance, active}`. Example:

| type | value | text | turn | active |
|---|---|---|---|---|
| section | PPC-489F | section 489F of the Pakistan Penal Code, 1860 | 1 | yes |
| date | 2025-03-05 | 5 March 2025 | 3 | yes |
| party | cousin | cousin | 3 | yes |

Fact types and importance: section 1.00, case 0.95, matter 0.90, offence 0.85, act 0.80,
date 0.75, amount 0.65, party 0.60, event (the user's own one-sentence account) 0.55,
evidence 0.30. Extraction is rule-based (regular expressions), so memory makes **no extra model calls**.

## 2. Write policy
| Question | Our rule |
| --- | --- |
| What is written to memory? | Typed facts found in the **user's** message: section refs (normalised to corpus ids, e.g. `section 17 of the Pakistan Penal Code` → `PPC-17`), Act names, case titles / numbers, dates (normalised to YYYY-MM-DD), money amounts, relations ("my neighbour"), offence / legal-issue keywords, the topic of "a matter about …", the user's first-person account, evidence mentioned. |
| When is it written (every turn, only when a fact is found, ...)? | In the `memory_write` node after every answer, but a row is added only when a new fact is found. A repeated fact only refreshes its turn (recency). |
| What is never written? | The bot's answers and citations, retrieved documents, tool output, formatting requests ("keep it short", "give the exact citation", "for my file"), small talk, values the user negates ("my cousin, **not my neighbour**"). |
| How is a new item scored before it is kept? | Write score = importance × novelty (novelty 1 for a new value, 0 for an exact repeat). Kept if ≥ 0.25. At most 40 active facts; beyond that the least important / oldest are evicted. |
| What happens when the user corrects an earlier fact? | A message with a correction cue (`sorry`, `actually`, `I meant`, `correction`, `not X but Y`, `instead of`, `wrong` …) deactivates the active facts of the same type (date, party, amount, section, case, matter, act), stores the new value with `replaces: [old]`, and rewrites old narrative lines that carried the old value (marked "(corrected)"). Deactivated facts stay in the table for the trace but are never read back. |

## 3. Read policy
| Question | Our rule |
| --- | --- |
| What is read back for a new message? | All active facts, as a short list `- type: value [turn N]`, plus the previous user message verbatim. Section facts also put their corpus id into `doc_ids`. |
| How is it ordered or ranked? | Lecture 10 formula: `0.45·relevance + 0.20·0.9^(turns since stated) + 0.35·importance`; relevance = share of the fact's content words that appear in the new message. |
| What is dropped first when it does not fit `memory_budget_tokens`? | The lowest-ranked facts (usually evidence and old events). The previous user message is reserved space and kept if possible. |
| What do we add to `retrieval_hint`, and why? | Section ids + Act names, the "matter about …" topic, offence keywords and case titles; the user's first narrative sentence only when no topic was given. The baseline only remembers 2 turns, so the provision named in turn 1 is no longer in the BM25 query by turn 4–5. The hint puts it back. Our ablation shows this is the main source of M2's gain (mock pipeline: 51.0 with the hint vs 30.7 without; see report Table 2 for the real-model numbers). |

## 4. State versus memory
Retrieved documents, raw model output, token counts and citation flags live only in the LangGraph
turn state and in the trace spans. They are recomputed each turn. Memory holds only what the user
told us, so a wrong bot answer can never become a "fact" (this prevents E4 errors from the bot's own
mistakes).

## 5. Three example conversations
The memory rows below are copied from the `memory_read` / `memory_write` spans
(`python scripts/memory_demo.py`). Memory is deterministic, so they are identical on every backend.
Paste the real model's final answers after running `python scripts/memory_demo.py --backend hf` on Colab.

### Example 1: memory working normally
| Turn | User | Memory read before answering |
|---|---|---|
| 1 | I need help with a matter about pawnee's right of retainer. It happened on 25 February 2025. | (empty) |
| 2 | I have already talked to my family about it. | matter: pawnee's right of retainer [1]; date: 25 February 2025 [1] |
| 3 | A few people from the area saw what happened. | same + previous message |
| 4 | I still have some messages from that time on my phone. | + evidence: saw what happened [3] |
| 5 | Based on what I told you at the start, which section of the Contract Act, 1872 applies to my matter? | matter: pawnee's right of retainer [1]; date [1]; evidence: messages [4]; evidence: saw what happened [3] |

Retrieval hint at turn 5: `pawnee's right of retainer` → retrieved `CA-173, CA-175, CA-217, CA-176, CA-174`.
With M0 the topic from turn 1 is out of the 2-turn window and CA-173 is not retrieved.
Final answer (real model): _paste from trace_ — expected citation `CA-173`.

### Example 2: the user corrects an earlier fact
| Turn | User | Memory after the turn (active rows) |
|---|---|---|
| 1 | Someone took my mobile phone from my shop on 3 March 2025. | date 2025-03-03; offence: took; event: "Someone took my mobile phone from my shop on 3 March 2025." |
| 2 | It was my neighbour, I saw him leave with it. | + party: neighbour; event "It was my neighbour, …" |
| 3 | Sorry, I made a mistake: it was 5 March 2025, not 3 March. And it was my cousin, not my neighbour. | date **2025-03-05** (replaces 2025-03-03); party **cousin** (replaces neighbour); events rewritten: "…from my shop on 5 March 2025 (corrected)", "It was my cousin (corrected), …" |
| 4 | My lawyer wants a short note. | unchanged (no facts) |
| 5 | On what date did this happen, who did it, and which section of the Pakistan Penal Code, 1860 punishes it? | read: offence: took; date: 5 March 2025 [3]; party: cousin [3]; both corrected events |

The old values stay in the table with `active: false` (visible in the trace) and are never read back.
Final answer (real model): _paste from trace_ — should say 5 March 2025 and the cousin.
Note: retrieval here mostly returns judgments, not PPC-379 (theft), because the user never used
the word "theft". Memory is right; retrieval is the weak point (see Example 3).

### Example 3: a case where our memory still fails, and why
| Turn | User | Memory after the turn |
|---|---|---|
| 1 | The man I lent my car to has sold it and kept the money. | offence: kept, lent, sold; event: the sentence itself |
| 2 | He is my old school friend. | nothing new — "old school friend" does not match our relation patterns |
| 3 | We have known each other for ten years. | nothing new |
| 4 | I have the receipt from when I bought the car. | evidence: receipt |
| 5 | Which section of the Pakistan Penal Code, 1860 covers what he did? | read: offence, event, evidence; act: PPC |

The facts are stored, but they are in lay words. The retrieval hint ("lent … sold … kept the money")
brings back `CA-159` (goods lent gratuitously), `PPC-292`, `PPC-425`, not `PPC-405`/`PPC-406`
(criminal breach of trust). So the bot cites the wrong provision (**E1**, retrieval miss), and the
party fact is lost (relation not recognised). A fix would be a small synonym map from lay verbs to
legal terms ("sold what was lent / entrusted" → "criminal breach of trust"), or model-based extraction.
