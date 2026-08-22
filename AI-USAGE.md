# AI-USAGE.md

Disclosure of AI tool usage in building clause-anchor.

---

## Phase 1 — Foundation

**AI tool used**: An AI coding assistant (Gemini-family model via Antigravity) was used for scaffolding and initial implementation.

**What it was used for:**
- Writing the initial implementations of the chunker, retriever, CLI, and configuration modules based on detailed specifications I provided.
- Generating boilerplate (gitignore, project structure, README template).
- Testing the chunker and retriever interactively to verify correctness before committing.

**What I did independently:**
- All design decisions (chunking boundaries, retrieval method, project structure) were specified upfront before the agent wrote code.
- Reviewed every module's logic and verified I could explain each function.
- Verified the chunker's output against the manual (148 clauses, correct Part/Section context, sub-items preserved).
- Verified retrieval quality by testing sample queries and checking that relevant clauses appeared in the top N.

**What the AI did NOT do:**
- No design decisions were delegated to the AI.
- The AI did not choose the retrieval algorithm, the chunking boundaries, or the project structure — those were all specified in the prompt.

---

## Phase 2 — Decide, Compose & Refuse

**AI tool used**: AI coding assistant for module scaffolding, prompt template draft, and CLI wiring.

**What it was used for:**
- Writing initial boilerplate for `decide.py` and `compose.py`.
- Formulating system prompt rules for `gemini-2.0-flash`.
- Formatting error handlers for API exceptions and Windows UTF-8 encoding support.

**What I did independently:**
- Selected the refusal threshold strategy (`RELEVANCE_THRESHOLD = 1.5`) based on manual score distribution inspection.
- Designed the contradiction detection logic combining section matching with regex numeric extraction.
- Authored the 10 test question suite (`tests/questions.md`) to systematically test answerability, gaps, contradictions, and refusals.
- Verified that all Gemini API calls strictly respect grounding rules and refusal boundaries.

---

## Phase 3 — Verification, Defense & Submission Prep

**AI tool used**: AI coding assistant for test harness scaffolding and defense guide formatting.

**What it was used for:**
- Writing initial structure for `tests/test_all.py`.
- Structuring `DEFENSE.md` cheat sheet layout based on evaluation criteria.

**What I did independently:**
- Authored all technical defense arguments explaining chunking, BM25 retrieval, and two-stage refusal design.
- Formulated failure mode analysis for manual cross-referencing gaps.
- Ran end-to-end automated verification tests ensuring 100% pass rate.

---

## Phase 4 — Day-Two Amendment Handling (Amendment No. 2026-01)

**AI tool used**: AI coding assistant for temporal module scaffolding and test suite expansion.

**What it was used for:**
- Writing initial dataclass structures for `clause_anchor/temporal.py`.
- Expanding `tests/test_all.py` with Q11–Q16 test cases.

**What I did independently:**
- Analyzed Amendment No. 2026-01 line-by-line to map exact legal bases (`decision_date` vs `event_date`).
- Designed the temporal resolution step architecture (`resolve_clause_for_context`) to avoid modifying retrieval or LLM composition logic.
- Implemented contradiction resolution suppression logic for post-amendment dates.
- Verified end-to-end claim date CLI functionality across pre-cutoff, post-cutoff, and spanning period queries.

---

## Phase 5 — CLI Usability Polish

**AI tool used**: AI coding assistant for Rich terminal formatting and interactive loop wrapper.

**What it was used for:**
- Structuring `rich` console panels, tables, and spinners in `clause_anchor/__main__.py`.
- Wiring the `--run-tests` flag to execute the 16-question verification suite.

**What I did independently:**
- Selected `rich` as the minimal, single-dependency terminal formatting solution.
- Designed the interactive prompt workflow and claim date memory persistence logic.
- Ensured total backward compatibility for non-interactive one-off command executions.
- Performed end-to-end validation across clean-clone scenarios.




