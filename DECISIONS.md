# DECISIONS.md

Design decisions and reasoning for clause-anchor.

---

## Phase 1 — Foundation

### Why chunk on § boundaries

The policy manual uses a consistent `§Part.Section.Paragraph` numbering scheme (e.g. `§4.3.2`). Each numbered paragraph is a self-contained policy statement — it's the unit that caseworkers reference and that citations need to point to.

**Alternatives considered:**
- **Fixed-size chunks** (e.g. 200 tokens): Would split mid-clause, losing the natural semantic boundary. A citation to "chunk 47" is useless to a caseworker — they need `§4.3.2`.
- **Section-level chunks** (one chunk per `##` heading): Too coarse. A section like §6.4 "Disregards" contains 3 separate paragraphs covering different disregard rules. Chunking at the section level would return all of them when only one is relevant, diluting precision and making citations vague.
- **Sentence-level**: Too fine. Many clauses have sub-items `(a)`, `(b)` etc. that only make sense with their parent paragraph. Splitting those apart would break the clause.

The `§` boundary gives us exactly what the manual's own citation system expects: a chunk that is one policy statement, identifiable by a number that staff already use.

### Why BM25 over embeddings for retrieval

BM25 (keyword/term-frequency based retrieval) was chosen over embedding-based retrieval for Phase 1 for three reasons:

1. **Transparency**: Every BM25 score can be traced to specific term matches. If someone asks "why did §6.6.1 score highest?", I can show exactly which query terms matched and what their IDF weights were. With embeddings, the score is a black-box cosine similarity.

2. **No external dependencies**: BM25 runs locally with zero API calls and zero model downloads. Embeddings would require either an API call per query (adds latency, cost, and a failure mode) or downloading a model (adds a dependency and setup complexity).

3. **Good enough for this corpus**: The manual uses precise, consistent terminology. Policy questions from caseworkers tend to use the same vocabulary as the manual ("income threshold", "change of circumstances", "dependent child"). BM25 handles this vocabulary overlap well. Embeddings would add value mainly for semantic paraphrase ("money limit" → "income threshold"), which we can revisit in Phase 2 if BM25 proves insufficient.

**Known limitation**: BM25 will rank some irrelevant clauses high if they happen to share common terms with the query. The Phase 2 LLM step acts as a second filter — the retriever just needs to get the right clause into the top N, not necessarily at rank 1.

### What was deliberately left out of Phase 1

- **Answer generation**: Phase 1 proves retrieval works. Adding LLM generation before retrieval is solid would mean debugging two things at once.
- **Refusal logic**: Depends on having a threshold for "good enough match", which requires seeing real score distributions first. Phase 1 gives us those distributions.
- **Embeddings / hybrid retrieval**: See above. Start simple, add complexity only if the simple thing fails.
- **Stemming / lemmatization**: Could improve recall (matching "eligible" when the query says "eligibility"), but adds a dependency (nltk or similar) and complexity. BM25 with exact token matching is working well enough on test queries.

---

## Phase 2 — Decide, Compose & Refuse

### Refusal Threshold Choice & Design

The refusal threshold is set as a named constant `RELEVANCE_THRESHOLD = 1.5` in `decide.py`.

**Reasoning & Distribution Analysis:**
- Questions completely outside the domain ("weather forecast") yield top scores of **0.00**.
- Questions with coincidental word overlap ("federal tax return", matching generic terms like "return" or "file") yield top scores < 5.0, but zero matching clauses.
- Relevant domain policy questions ("income threshold", "reporting deadlines", "overpayments") yield top scores ranging from **3.89 to 18.10**.

Setting `RELEVANCE_THRESHOLD = 1.5` ensures that completely off-topic questions (score 0.0) are immediately refused at the retrieval stage without wasting LLM API calls or latency. Borderline questions pass through to the Gemini model, which enforces strict grounding rules in the prompt to refuse if the retrieved text does not contain the answer.

### Contradiction Detection Strategy

Rather than relying on the LLM to randomly spot contradictions, `decide.py` contains an explicit numeric rule check:
1. Regex extracts numeric requirements (e.g. `10 calendar days`, `30 calendar days`).
2. Candidate clauses are checked for cross-references or shared sections (`_clauses_related`).
3. If two related clauses specify differing numbers for the same unit (e.g. §4.3.2 specifying 10 days vs §9.1.4 referencing 30 days under §4.3), a `Contradiction` object is constructed and passed to the LLM prompt.

This guarantees that known policy contradictions (such as the reporting deadline contradiction in the HSP manual) are explicitly highlighted to caseworkers and explicitly addressed by the model.

### LLM Integration & Grounding Prompt (`gemini-2.0-flash`)

`compose.py` uses `gemini-2.0-flash` via the official `google-genai` Python SDK.
- **Why `gemini-2.0-flash`**: It offers sub-second response times, zero-cost free-tier quota, and high fidelity for strict instruction-following.
- **Temperature = 0.1**: Minimizes creative extrapolation and forces strict adherence to the provided context.
- **System Instruction**: Explicitly forbids using outside knowledge, mandates clause-level citations (`§N.M.P`), and requires flagging gaps or contradictions.

### Graceful Error & Refusal Handling

When the retriever score is below threshold or the LLM cannot answer:
- The system **skips LLM generation entirely** if refused at the decision stage.
- It formats a standardized refusal message containing the reason for refusal, top candidate clauses considered, and a specific contact recommendation (supervisor or district offices).
- API authentication errors, rate limits, and network errors are caught and returned as clean diagnostic messages without crashing the CLI.

---

## Phase 3 — Verification, Defense & Submission Prep

### Automated Verification Test Suite (`tests/test_all.py`)

Rather than relying on manual inspection, Phase 3 implements `tests/test_all.py` to programmatically validate all 10 query scenarios:
1. **Retrieval Precision**: Confirms expected `§` clause containment among top matches.
2. **Deterministic Contradiction Detection**: Asserts that §4.3.2 (10 days) vs §9.1.4 (30 days) triggers the `[!] CONTRADICTION DETECTED` warning flag.
3. **Two-Stage Refusal Logic**: Confirms that off-topic queries (score < 1.5) immediately refuse at Stage 1, while borderline queries execute Stage 2 grounded refusals via the LLM prompt.

### Technical Defense Readiness (`DEFENSE.md`)

To ensure the author can defend every design choice in a live Q&A panel, `DEFENSE.md` explicitly documents:
- **Chunking Trade-offs**: Why `§`-clause boundaries outperform arbitrary fixed-token splits.
- **Retrieval Engine Trade-offs**: Why transparent BM25 keyword search outperforms vector embeddings for structured legal text.
- **Refusal System Architecture**: How score thresholding combined with low-temperature LLM system rules prevents hallucinations.
- **Edge Cases & Failure Modes**: Handling of manual cross-referencing gaps (e.g. §7.1.3 referencing non-existent student rules in §5.4).

---

## Phase 4 — Day-Two Amendment Handling (Amendment No. 2026-01)

### Design Choice: Temporal Rules Table vs Full Database Versioning

When Amendment No. 2026-01 (effective 1 March 2026) was introduced, we evaluated three approaches:
1. **Full Date-Versioned Corpus**: Duplicating or version-tagging all 148 clause chunks in a database.
2. **LLM Prompt Context Injection**: Injecting the raw amendment text into the system prompt.
3. **Explicit Temporal Rules Table (`clause_anchor/temporal.py`)**: A lightweight, deterministic lookup table mapping exact clause modifications.

We chose **Option 3 (Temporal Rules Table)** because:
- **Zero Architectural Distortion**: The retrieval index and Gemini composer remain completely unchanged — only the text passed to them is dynamically resolved based on the claim date.
- **Deterministic Basis Handling**: Allows explicit differentiation between `decision_date` (§5.1) and `event_date` (§5.2).

### Legal Cutoff Basis Mapping

| Clause | Description | Basis | Cutoff Date | Pre-Cutoff Rule | Post-Cutoff Rule |
|:---|:---|:---|:---|:---|:---|
| **§6.4.1(a)** | Earnings disregard | `decision_date` | 1 March 2026 | $120 / month | **$175 / month** |
| **§4.3.2** | Reporting deadline | `event_date` | 1 March 2026 | 10 calendar days | **14 calendar days** |
| **§9.1.4** | Overpayment reference | `decision_date` | 1 March 2026 | 30 calendar days | **14 calendar days** |
| **§6.6.1** | Income thresholds | `decision_date` | 1 March 2026 | HH 4: $2,410 | **HH 4: $2,500** |
| **§10.5.2** | Sanction percentage | `decision_date` | 1 March 2026 | 20 per cent | **15 per cent** |
| **§10.5.3A** | Sanction exception | `decision_date` | 1 March 2026 | *Did not exist* | **Sanctions prohibited if change increases award** |

### Contradiction Resolution Logic

Paragraph 2.2 of Amendment No. 2026-01 explicitly aligned §9.1.4 (14 days) with §4.3.2 (14 days). The decision engine (`decide.py`) was updated so that for claim/event dates on or after 1 March 2026, the `[!] CONTRADICTION DETECTED` flag is **automatically suppressed**, while remaining active for pre-amendment dates.

### Spanning Claim Period Handling

Per §5.3 of the amendment and §7.4.3 of the manual, claim periods straddling 1 March 2026 (e.g. Feb 20 to March 10) are detected via `parse_date_input()`. The CLI outputs a clear `[!] SPANNING CLAIM PERIOD DETECTED` notice informing the user that awards are apportioned across both pre- and post-amendment figures.

---

## Phase 5 — CLI Usability Polish (Terminal-Only Refinement)

### Rationale: Terminal-Only CLI vs Web/GUI Front End

We deliberately chose to remain strictly inside the terminal and not build a web UI, FastAPI server, or chat interface for the following reasons:
1. **Handbook & Evaluation Alignment**: The problem statement explicitly notes that front-end interface quality is not scored for this challenge, and no web front end is required.
2. **Demonstration & Scriptability Efficiency**: A rich terminal application provides an instant, zero-setup demonstration experience for judges running the code from a clean terminal while preserving automated CLI scriptability (`--run-tests`).

### Friction Removed by Phase 5 Enhancements

| Usability Enhancement | Specific Friction Removed | Technical Implementation |
|:---|:---|:---|
| **1. Persistent Interactive Loop** | Eliminates needing to re-run `python -m clause_anchor` for every question during live panel defense. Remembers last entered claim date. | `run_interactive_loop()` with date persistence and `exit`/`quit` triggers. |
| **2. Rich Terminal Styling** | Replaces plain text walls with distinct visual panels for Answers (Green), Refusals (Red), Contradictions (Yellow), and Spanning Periods (Magenta). | Built using Python `rich` library (`Panel`, `Table`, `Rule`). |
| **3. Startup Help Banner** | Provides instant on-screen guidance when launched, removing the need to consult external README documentation. | Rich `Panel` displayed on interactive session start. |
| **4. Processing Status Indicators** | Eliminates user uncertainty during network API latency or BM25 indexing by showing active status feedback. | Wrapped using `console.status(..., spinner="dots")`. |
| **5. Built-in Test Runner (`--run-tests`)** | Enables instant validation of all 16 evaluation questions in a single command, producing a clean Rich summary table. | `run_tests_cmd()` integrated directly into CLI argument parser. |
| **6. Input History Navigation** | Allows up-arrow key navigation to recall prior questions and date inputs within an interactive session. | Python `readline` module binding. |
| **7. Human-Readable Error Handling** | Replaces raw Python tracebacks (e.g., missing API key, bad date format, missing manual file) with clear, actionable advice. | Friendly error panels catching `FileNotFoundError`, `ValueError`, and network errors. |




