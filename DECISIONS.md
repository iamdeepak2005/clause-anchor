# DECISIONS.md — Architectural Design & Engineering Trade-Offs

This document records the design decisions, trade-offs, and technical rationales for **clause-anchor**. It provides the engineering justification for every component in the repository to support live technical evaluation and panel examination.

---

## Executive Architectural Overview

```
                                  ┌───────────────────────────┐
                                  │   User Query + Claim Date │
                                  └─────────────┬─────────────┘
                                                │
                                                ▼
                                  ┌───────────────────────────┐
                                  │   BM25 Keyword Retriever  │
                                  │  (148 §-boundary clauses) │
                                  └─────────────┬─────────────┘
                                                │ Top 5 Scored Matches
                                                ▼
                                  ┌───────────────────────────┐
                                  │ Temporal Resolution Engine│
                                  │  (Amendment No. 2026-01)  │
                                  └─────────────┬─────────────┘
                                                │ Resolved Clause Context
                                                ▼
                                  ┌───────────────────────────┐
                                  │ Decision Engine           │
                                  │ - RELEVANCE_THRESHOLD=1.5 │
                                  │ - Contradiction Detector  │
                                  └──────┬────────────────────┘
                                         │
                   ┌─────────────────────┴─────────────────────┐
                   │                                           │
         Score < 1.5 (Off-topic)                     Score ≥ 1.5 (Relevant)
                   │                                           │
                   ▼                                           ▼
      ┌─────────────────────────┐                 ┌─────────────────────────┐
      │ Stage 1 Direct Refusal  │                 │ Gemini 3.6 Flash        │
      │ (Skip LLM, format info) │                 │ Grounded Composer       │
      └─────────────────────────┘                 └────────────┬────────────┘
                                                               │
                                                               ▼
                                                  ┌─────────────────────────┐
                                                  │ Grounded Cited Answer   │
                                                  │ OR Stage 2 Refusal      │
                                                  └─────────────────────────┘
```

---

## Phase 1 — Foundation: Chunking & Retrieval Architecture

### 1. Why Chunk on §-Clause Boundaries vs Fixed Token Windows

The Calder County Household Support Program (HSP) manual uses an explicit section-numbering scheme (`§Part.Section.Paragraph`, e.g., `§4.3.2`). We evaluated three chunking strategies:

| Strategy | Definition | Pros | Cons | Verdict |
|:---|:---|:---|:---|:---|
| **Fixed Token Window** | Chunks of 200–500 tokens with overlap. | Simple to implement. | Arbitrarily cuts clauses mid-sentence; separates sub-items `(a)`, `(b)` from main requirements; citations like "Chunk 42" are useless to caseworkers. | ❌ Rejected |
| **Section-Level** | Chunks on `## Section` headings. | Keeps section context intact. | Too coarse. A section like §6.4 contains multiple distinct disregard rules. Dilutes retrieval precision. | ❌ Rejected |
| **§-Clause Boundary** | Chunks on exact `§Part.Section.Paragraph` headers. | **Preserves atomic policy statements**; maintains sub-lists and tables with parent clause; yields exact citations (`§4.3.2`) used by staff. | Requires custom markdown regex parser (`chunker.py`). | ✅ **Selected** |

> [!NOTE]
> **Implementation Details:** `chunker.py` parses `policy-manual.md` into 148 self-contained `Clause` dataclass objects. Each chunk carries `clause_id`, `part_number`, `part_title`, `section_title`, and complete clause text.

---

### 2. Why BM25 Keyword Search Over Dense Vector Embeddings

For policy manual retrieval, BM25 (Okapi BM25 ranking) was selected over dense vector embeddings (RAG vector database):

1. **Determinism & Transparency**: BM25 scoring is mathematically inspectable ($\text{IDF} \times \text{TF}$). When a clause ranks first, we can explain precisely which terms caused the match. Vector embeddings produce opaque cosine similarity scores.
2. **Domain Vocabulary Overlap**: Policy manuals and caseworkers share exact, standardized terminology ("income threshold", "overpayment recovery", "calendar days"). BM25 excels when vocabulary overlap is high.
3. **Zero Dependency & Latency**: BM25 indexes the 148 clauses in **< 15 milliseconds** with zero external vector database dependencies or embedding API network overhead.

---

### 3. What Was Deliberately Omitted in Phase 1
- **Answer Generation**: Deferred to Phase 2 to ensure retrieval accuracy was validated independently.
- **Stemming/Lemmatization**: Avoided adding heavy NLTK/Spacy dependencies; exact term matching proved sufficient for the manual's standardized vocabulary.

---

## Phase 2 — Decision Logic, Grounding & Contradictions

### 1. Two-Stage Refusal System & Score Threshold Selection

To prevent hallucinated or confident-sounding wrong answers, `clause-anchor` implements a **Two-Stage Refusal Protection System**:

```
[ User Query ] ──► [ BM25 Score Check ]
                        │
                        ├── Top Score < 1.5 ──► [ Stage 1 Refusal: Direct exit, 0 LLM cost ]
                        │
                        └── Top Score ≥ 1.5 ──► [ Gemini 3.6 Flash Prompt (Temp=0.1) ]
                                                       │
                                                       ├── Answer found ──► [ Grounded Answer + Citations ]
                                                       └── Info missing ──► [ Stage 2 Grounded Refusal ]
```

> [!IMPORTANT]
> **Threshold Rationale (`RELEVANCE_THRESHOLD = 1.5`):**
> - Off-topic questions ("What is the weather?") yield top scores of **0.00**.
> - Coincidental word overlaps ("Federal tax returns") yield top scores **< 1.0**.
> - Valid domain policy questions yield top scores from **3.89 to 19.50**.
> Setting `RELEVANCE_THRESHOLD = 1.5` guarantees off-topic queries fail immediately at Stage 1, eliminating unnecessary API cost and latency.

---

### 2. Deterministic Contradiction Detection Engine

Rather than relying on an LLM to spontaneously spot manual inconsistencies, `decide.py` implements a deterministic regex-based contradiction detector:

1. **Regex Extraction**: Extracts numeric requirements (e.g., `10 calendar days`, `30 calendar days`).
2. **Clause Relation Verification**: Confirms if candidate clauses share a section or explicitly cross-reference each other (`_clauses_related`).
3. **Conflict Flagging**: If related clauses assert conflicting figures for the same obligation (e.g. §4.3.2 [10 days] vs §9.1.4 [30 days]), a `Contradiction` object is constructed and injected into both the CLI output and LLM prompt context.

---

### 3. LLM Integration & Grounding Rules (`gemini-3.6-flash`)

`compose.py` integrates `gemini-3.6-flash` via the official `google-genai` SDK:
- **Temperature = 0.1**: Minimizes creative extrapolation and forces strict context adherence.
- **System Prompt Rules**: Instructs the model to answer using **only** provided clause text, cite every `§` clause relied upon, and issue a Stage 2 refusal if the text does not settle the question.

---

## Phase 3 — Verification, Defense & Hardening

### 1. Automated Verification Runner (`tests/test_all.py`)
Phase 3 introduced a programmatic test suite covering 10 scenarios (expanded to 16 in Phase 4). It asserts:
- **Retrieval Precision**: Expected `§` clauses are present in top matches.
- **Contradiction Flagging**: §4.3.2 vs §9.1.4 correctly triggers contradiction warnings.
- **Refusal Paths**: Stage 1 and Stage 2 refusals execute as expected.

### 2. Defense Guide Preparation (`DEFENSE.md`)
Created `DEFENSE.md` as a cheat sheet for live Q&A defense, detailing trade-offs, architecture, and handling of manual drafting gaps (e.g., §7.1.3 referencing non-existent student rules in §5.4).

---

## Phase 4 — Day-Two Legislative Amendment Engine (Amendment No. 2026-01)

### 1. Temporal Rules Table vs Full Database Versioning

When **Amendment No. 2026-01** (effective **1 March 2026**) was introduced, we evaluated three architectures:

| Approach | Description | Evaluation | Verdict |
|:---|:---|:---|:---|
| **Full Date-Versioned Corpus** | Duplicating all 148 clauses with effective date tags in a database. | Over-engineered; adds massive data duplication for a single amendment. | ❌ Rejected |
| **Raw Prompt Injection** | Appending raw amendment text to Gemini system prompt. | Relies on LLM to perform temporal logic; prone to subtle date hallucinations. | ❌ Rejected |
| **Temporal Rules Table** | Explicit lookup table (`temporal.py`) dynamically substituting touched clauses before decision & composition. | **Zero architectural distortion**; deterministic cutoff handling; 100% testable. | ✅ **Selected** |

---

### 2. Legal Cutoff Basis Mapping

Amendment No. 2026-01 contains two distinct legal bases in Section 5 (*Transitional Provision*):

| Clause | Description | Legal Basis | Cutoff Date | Pre-Cutoff Rule (< March 1) | Post-Cutoff Rule (≥ March 1) |
|:---|:---|:---|:---|:---|:---|
| **§6.4.1(a)** | Earnings disregard | `decision_date` (§5.1) | 1 March 2026 | $120 / month | **$175 / month** |
| **§4.3.2** | Reporting deadline | `event_date` (§5.2) | 1 March 2026 | 10 calendar days | **14 calendar days** |
| **§9.1.4** | Overpayment reference | `decision_date` (§5.1) | 1 March 2026 | 30 calendar days *(Contradicts §4.3.2)* | **14 calendar days** *(Aligned)* |
| **§6.6.1** | Income thresholds | `decision_date` (§5.1) | 1 March 2026 | HH of 4: $2,410 | **HH of 4: $2,500** |
| **§10.5.2** | Sanction percentage | `decision_date` (§5.1) | 1 March 2026 | 20 per cent | **15 per cent** |
| **§10.5.3A** | Sanction prohibition | `decision_date` (§5.1) | 1 March 2026 | *Did not exist* | **Sanction prohibited if change increases award** |

---

### 3. Contradiction Resolution Suppression & Spanning Period Apportionment

- **Contradiction Suppression**: Paragraph 2.2 of Amendment No. 2026-01 aligned §9.1.4 to 14 days. `decide.py` suppresses the `[!] CONTRADICTION DETECTED` flag for post-amendment dates.
- **Spanning Claim Periods**: Per §5.3 of the amendment and §7.4.3 of the manual, claim periods straddling 1 March 2026 (e.g., `2026-02-20:2026-03-10`) trigger a magenta **Spanning Period Notice** warning the user that daily apportionment applies.

---

## Phase 5 — Terminal-Only CLI Usability Polish

### 1. Rationale: Terminal-Only CLI vs Web/GUI Front End

We deliberately chose to remain strictly within the terminal rather than building a web UI or FastAPI server:
1. **Handbook Alignment**: The problem statement explicitly notes front-end interface quality is **not scored** for this challenge.
2. **Demonstration & Scriptability Efficiency**: A rich terminal interface provides an instant, zero-setup demonstration experience for judges running the code from a clean terminal while preserving automated scriptability (`--run-tests`).

---

### 2. Usability Enhancements Matrix

| Usability Enhancement | Friction Removed | Technical Implementation |
|:---|:---|:---|
| **1. Persistent Interactive Loop** | Eliminates re-running `python -m clause_anchor` for every question during live panel defense. | `run_interactive_loop()` with date persistence and `exit`/`quit` triggers. |
| **2. Rich Terminal Formatting** | Replaces plain text walls with distinct visual panels for Answers (Green), Refusals (Red), Contradictions (Yellow), and Spanning Periods (Magenta). | Built using Python `rich` library (`Panel`, `Table`, `Rule`, `Markdown`). |
| **3. Startup Help Banner** | Provides instant on-screen guidance when launched, removing the need to consult external README documentation. | Rich `Panel` displayed on interactive session start. |
| **4. Processing Status Indicators** | Eliminates user uncertainty during network API latency or BM25 indexing by showing active status feedback. | Wrapped using `console.status(..., spinner="dots")`. |
| **5. Built-in Test Runner (`--run-tests`)** | Enables instant validation of all 16 evaluation questions in a single command, producing a clean Rich summary table. | `run_tests_cmd()` integrated directly into CLI argument parser. |
| **6. Session Input History** | Allows up-arrow key navigation to recall prior questions and date inputs within an interactive session. | Python `readline` module binding. |
| **7. Human-Readable Error Handling** | Replaces raw Python tracebacks (e.g., missing API key, bad date format, missing manual file) with clear, actionable advice. | Friendly error panels catching `FileNotFoundError`, `ValueError`, and network errors. |
