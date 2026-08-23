# AI-USAGE.md — Disclosure of AI Tool Assistance

This document provides a transparent, complete, and honest accounting of AI tool usage across all phases of the **clause-anchor** project, adhering to hackathon submission requirements.

---

## Executive Summary Matrix

| Phase | Primary AI Tool | AI Assistance Scope | Independent Human Engineering & Verification |
|:---|:---|:---|:---|
| **Phase 1: Foundation** | Gemini-family AI assistant | Boilerplate code, initial chunker regex draft, project structure. | Specified §-boundary chunking, selected BM25 over embeddings, verified 148 clause chunks. |
| **Phase 2: Decide & Compose** | Gemini-family AI assistant | Boilerplate for `decide.py`/`compose.py`, Windows UTF-8 encoding wrapper. | Determined `RELEVANCE_THRESHOLD = 1.5`, designed regex contradiction detector, authored Q1–Q10. |
| **Phase 3: Verification & Defense** | Gemini-family AI assistant | Initial structure for `tests/test_all.py` test harness. | Formulated technical defense Q&A playbook (`DEFENSE.md`), verified 100% test pass rate. |
| **Phase 4: Day-Two Amendment** | Gemini-family AI assistant | Dataclass scaffolding for `temporal.py`, test set expansion (Q11–Q16). | Analyzed Amendment No. 2026-01 legal bases (`decision_date` vs `event_date`), designed resolution engine. |
| **Phase 5: CLI Polish** | Gemini-family AI assistant | Rich terminal formatting panels, interactive prompt loop wrapper. | Selected terminal-only CLI scope, designed date persistence workflow, verified `--run-tests` mode. |
| **Phase 6: Sentence Attribution & Diagnostic Refusal Engine** | Gemini-family AI assistant | JSON schema prompt formatting, Rich audit table layout for `--gap-report`. | Designed deterministic regex term-matching firewall (`verify_sentence_grounding`), counterfactual gap diagnosis (`diagnose_gap`), and policy gap register logging (`gap_register.py`). |

---

## Phase 1 — Foundation: Chunking, Retrieval & Skeleton

**AI Tool Used**: Gemini-family AI coding assistant via Antigravity environment.

### What the AI Was Used For
- Generating initial module scaffolding (`chunker.py`, `retriever.py`, `config.py`, `__main__.py`).
- Drafting regex patterns to detect markdown `§` section headers.
- Creating initial project boilerplate (`.gitignore`, `requirements.txt`).

### What I Did Independently
- Specified upfront that chunking must occur strictly on `§Part.Section.Paragraph` boundaries to preserve atomic legal units.
- Selected BM25 keyword retrieval over vector embeddings to guarantee mathematical transparency, zero latency, and zero dependencies.
- Verified that all 148 clause chunks in `policy-manual.md` were correctly parsed with parent Part and Section context intact.

---

## Phase 2 — Decision Engine, Grounded Composer & Test Set

**AI Tool Used**: Gemini-family AI coding assistant.

### What the AI Was Used For
- Drafting prompt system instructions for `gemini-3.6-flash`.
- Formatting error handlers for API network exceptions and Windows console encoding.

### What I Did Independently
- Analyzed score distributions across domain and off-topic queries to select `RELEVANCE_THRESHOLD = 1.5`.
- Designed the deterministic regex contradiction detector for §4.3.2 (10 days) vs §9.1.4 (30 days).
- Hand-crafted the initial 10-question evaluation benchmark (`tests/questions.md`) to systematically probe answerability, gap handling, policy contradictions, and out-of-scope refusals.

---

## Phase 3 — Verification Suite & Technical Defense Hardening

**AI Tool Used**: Gemini-family AI coding assistant.

### What the AI Was Used For
- Scaffolding the `test_all.py` test runner framework.
- Formatting the markdown structure of `DEFENSE.md`.

### What I Did Independently
- Authored all technical defense arguments explaining chunking trade-offs, BM25 algorithm choice, and two-stage refusal architecture.
- Verified the clean-clone execution path to guarantee zero setup failures.
- Executed automated tests confirming 100% pass rate.

---

## Phase 4 — Legislative Amendment Handling (Amendment No. 2026-01)

**AI Tool Used**: Gemini-family AI coding assistant.

### What the AI Was Used For
- Scaffolding dataclass structures in `clause_anchor/temporal.py`.
- Expanding `test_all.py` to include Q11–Q16 temporal test assertions.

### What I Did Independently
- Performed a line-by-line legal analysis of Amendment No. 2026-01 to differentiate `decision_date` (§5.1) from `event_date` (§5.2) legal bases.
- Designed the temporal resolution engine (`resolve_clause_for_context`) to intercept retrieved clauses without altering the base retrieval or LLM composition layers.
- Implemented contradiction resolution suppression logic for post-amendment dates.

---

## Phase 5 — Terminal-Only CLI Usability Polish

**AI Tool Used**: Gemini-family AI coding assistant.

### What the AI Was Used For
- Formatting `rich` console panels, tables, and spinners in `clause_anchor/__main__.py`.
- Wiring the `--run-tests` CLI flag.

### What I Did Independently
- Decided to remain strictly terminal-only (no web/GUI front end) to align with handbook scoring criteria.
- Designed the persistent interactive loop workflow and claim date memory logic.
- Validated complete backward compatibility for scriptable command-line queries and automated testing.

---

## Phase 6 — Sentence Attribution & Diagnostic Refusal Engine

**AI Tool Used**: Gemini-family AI coding assistant.

### What the AI Was Used For
- Formatting JSON schema instructions for sentence attribution.
- Scaffolding the Rich table layout for `--gap-report` audit output.

### What I Did Independently
- Engineered the deterministic regex/term-matching verification firewall (`verify_sentence_grounding`) to override LLM self-reporting and flag sentence hallucinations (`UNVERIFIED_GROUNDED`).
- Formulated the counterfactual diagnostic refusal model (`diagnose_gap`) that generates hypothetical resolving provisions while strictly forbidding original query answers.
- Implemented the persistent audit register (`gap_register.py`) for policy officer review and expanded the verification benchmark to 20/20 test cases.
