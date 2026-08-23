# Architectural Decisions & Technical Trade-Offs

This document records the key architectural choices, engineering trade-offs, and design rationale for **`clause-anchor`** across all six implementation phases.

---

## System Overview & Design Philosophy

`clause-anchor` is built to solve a critical operational challenge in public benefit administration: **ensuring AI outputs are 100% grounded in policy rules while handling temporal policy changes, internal policy contradictions, and strict out-of-scope refusals.**

The system adheres to three core design constraints:
1. **Zero Hallucination Tolerance**: If a rule does not exist in the policy manual, the system must refuse or generate an auditable diagnostic gap report rather than guess.
2. **Deterministic Pre-Processing**: All retrieval, temporal rule resolution, and contradiction checks occur before context reaches the LLM.
3. **Auditability & Traceability**: Every answer is broken down into sentence-level verified attributions citing exact section clauses (`§N.M.P`).

---

## 🛠️ Technology Stack Decisions & Rationale

| Layer | Selected Technology | Evaluated Alternatives | Rationale & Key Trade-Offs |
|:---|:---|:---|:---|
| **Core Runtime** | **Python (3.10 – 3.12)** | TypeScript / Node.js, Go, Rust | 🟢 Native standard library (`re`, `dataclasses`, `json`, `pathlib`), zero-compile overhead, seamless SDK ecosystem, high code auditability for judges. |
| **Generative LLM SDK** | **Google GenAI SDK (`google-genai`)** | Legacy `google-generativeai`, OpenAI SDK, LangChain | 🟢 Official modern Google SDK (`from google import genai`), native structured JSON enforcement, clean key management via `GEMINI_API_KEY`. |
| **LLM Model Target** | **`gemini-3.6-flash` (Primary)** | `gemini-3.5-flash`, `gemini-2.5-flash`, GPT-4o | 🟢 Free-tier access (zero paid license requirement), ultra-fast sub-second latency (~800ms), resilient multi-model fallback cascade (`3.6-flash` $\rightarrow$ `3.5-flash` $\rightarrow$ `2.5-flash`) for 503 errors. |
| **User Interface (UI)** | **Rich Terminal Framework (`rich`)** | Web Dashboard (React/Next.js), Streamlit, Plain Print | 🟢 Instant zero-latency startup, color-coded visual palette (Green/Orange/Red/Yellow/Magenta), scriptable CLI flags (`--run-tests`, `--gap-report`), zero web server overhead. |
| **Persistence Store** | **Append-Only JSONL (`gap_register.jsonl`)** | SQLite / Relational DB, Redis | 🟢 Zero-config human-readable audit log, append-only throughput, git-ignorable persistent register, simple JSON serialization. |

---

## Phase 1 — Retrieval Engine & Base Scaffolding

### 1. Chunking Strategy: Clause-Boundary vs Fixed-Token

| Strategy | Rationale | Trade-Off | Decision |
|:---|:---|:---|:---|
| **Fixed Token (e.g. 500 words)** | Easy to implement; uniform chunk sizes. | Breaks across clause boundaries, severing tables from their parent sections. | ❌ Rejected |
| **Paragraph-Based** | Preserves paragraphs. | Splits sub-lists `(a)`, `(b)` from the main section header. | ❌ Rejected |
| **Clause-Boundary Chunking** | Parses by `§Part.Section.Paragraph` headers (e.g. `§4.3.2`). | Non-uniform chunk lengths (50 to 800 words). | ✅ **Selected** |

*Rationale:* In legal and policy documents, rules derive authority from their clause ID. Keeping an entire clause (`§4.3.2`) intact ensures sub-conditions and exceptions remain grounded together.

---

### 2. Retrieval Algorithm: Transparent BM25 vs Dense Vector Embeddings

| Metric / Dimension | BM25 Keyword Search | Vector Embeddings (e.g. FAISS / OpenAI) |
|:---|:---|:---|
| **Exact Term Matching** | 🟢 Superior for exact section numbers & legal terms | 🔴 Struggles with exact clause IDs (`§6.6.1`) |
| **Transparency & Auditability** | 🟢 Exact TF-IDF score computation | 🔴 Black-box cosine similarity in vector space |
| **Local / Offline Performance** | 🟢 Zero extra dependencies, instant build | 🔴 Heavy model downloads (torch, sentence-transformers) |
| **Synonym Generalization** | 🟡 Requires term match | 🟢 Captures semantic similarity |

*Decision:* **BM25** was selected as the primary retriever for Phase 1. Policy manual verification depends heavily on exact terms (e.g. "household of 4", "earnings disregard", "§9.1.4"). BM25 provides fast, transparent scoring without heavy external vector dependencies.

---

## Phase 2 — Decision Engine, Grounding & Refusal Gates

### 1. Two-Stage Refusal Mechanism

```
[User Query]
     │
     ▼
[Stage 1: BM25 Retrieval Gate] ──► (Score < 1.5) ──► [Stage 1 Refusal: Skip LLM, Log Policy Gap]
     │ (Score >= 1.5)
     ▼
[Stage 2: Gemini Grounding Gate] ──► (Unresolvable / Missing Fact) ──► [Stage 2 Diagnostic Refusal]
     │ (Supported)
     ▼
[Sentence Verification Firewall] ──► [VERIFIED_GROUNDED / PARTIALLY_SUPPORTED Output]
```

- **Stage 1 (Retrieval Gate)**: If the top match score is below `1.5`, the engine skips calling the LLM entirely. This saves API costs and prevents LLM hallucination on completely off-topic queries.
- **Stage 2 (Grounding Gate)**: When matches pass Stage 1, Gemini 3.6 Flash operates under system prompt instructions (`temperature=0.1`) to answer strictly from provided clauses or emit structured refusals.

---

## Phase 3 — Contradiction Engine & Verification Benchmark

### 1. Deterministic Contradiction Detection

Internal policy manuals often contain conflicting rules written at different times (e.g., §4.3.2 requiring change reporting within 10 days vs §9.1.4 referencing 30 days).

- **Implementation**: `decide.py` uses regex numeric requirement extractors (`\d+ calendar days`, `\d+ per cent`) to compare top-scoring retrieved clauses.
- **Action**: When conflicting numeric requirements are found between related clauses, the engine flags a `[!] CONTRADICTION DETECTED` notice rather than letting the LLM silently pick one rule.

---

## Phase 4 — Temporal Rules Engine (Amendment No. 2026-01)

### 1. Architectural Approach: Temporal Rules Table vs Versioned Corpus

| Approach | Description | Evaluation | Decision |
|:---|:---|:---|:---|
| **Full Date-Versioned Corpus** | Duplicating all 148 clauses with effective date tags. | Adds data duplication for a single amendment. | ❌ Rejected |
| **Raw Prompt Injection** | Appending raw amendment text to Gemini prompt. | Relies on LLM to perform temporal logic; prone to date hallucinations. | ❌ Rejected |
| **Temporal Rules Table** | Explicit lookup table (`temporal.py`) dynamically substituting touched clauses before decision & composition. | **Zero architectural distortion**; deterministic cutoff handling; 100% testable. | ✅ **Selected** |

---

## Phase 5 — Terminal-Only CLI Usability Polish

Usability features implemented in `clause_anchor/__main__.py`:
- **Persistent Interactive Loop**: Maintaining date context across continuous sessions.
- **Rich Terminal UI**: Color-coded panels for Grounded Answers (Green), Refusals (Red), Contradictions (Yellow), Spanning Periods (Magenta), and Partial Support (Orange).
- **Automated Test Runner (`--run-tests`)**: Execution of full evaluation benchmark.

---

## Phase 6 — Sentence-Level Attribution & Diagnostic Refusal Engine

### 1. Sentence-Level Evidence Attribution Verification Firewall

In Phase 6, answer-level grounding was upgraded to sentence-by-sentence deterministic evidence attribution.

```
[Gemini Structured JSON Output]
           │
           ▼
[verify_sentence_grounding()] ──► Checks regex numbers & key terms against raw clause text
           │
 ┌─────────┼─────────────────────────┐
 ▼         ▼                         ▼
VERIFIED   UNVERIFIED_GROUNDED       UNGROUNDED
(Green)    (Yellow - Flagged)        (Red)
```

#### Verification Strategy Trade-Off Table

| Strategy | Mechanism | Pros | Cons | Decision |
|:---|:---|:---|:---|:---|
| **LLM Self-Reporting** | Asking LLM to self-report which sentences are grounded. | Easy to prompt. | 🔴 Trusting model to grade its own homework; hallucinates claims_grounded=true. | ❌ Rejected as Firewall |
| **Semantic Entailment Model** | Running NLI model (e.g. DeBERTa) on every sentence pair. | High semantic coverage. | 🔴 Heavy dependencies, slow inference speed, potential latency bottlenecks. | ❌ Rejected |
| **Deterministic Term-Match Verification** | Regex numeric extraction & key domain term verification against raw clause text. | 🟢 **Zero extra dependencies, fast, 100% auditable, catches term & number hallucinations.** | 🟡 Requires strict regex patterns for numeric units. | ✅ **Selected** |

---

### 2. Status Enum Expansion: `PARTIALLY_SUPPORTED`

When an answer contains $\ge 1$ `VERIFIED_GROUNDED` sentence alongside $\ge 1$ `UNVERIFIED_GROUNDED` or `UNGROUNDED` sentence, the decision engine assigns an overall status of `PARTIALLY_SUPPORTED`.

- **Visual Rendering**: Displayed in a distinct **Dark Orange / Amber Panel** with explicit sentence counts (`"3/4 sentences verified grounded, 1 flagged for review"`).

---

### 3. Diagnostic Refusal Engine & Policy Gap Register

When the system refuses a query (`NOT_COVERED` at Stage 1 or Stage 2):
1. **Counterfactual Diagnosis (`diagnose_gap`)**: Prompts Gemini (`temperature=0.1`) with near-miss candidate clauses to produce:
   - `closest_clause_id`: Nearest existing policy section.
   - `gap_description`: Precise explanation of what parameter or rule is missing.
   - `hypothetical_resolving_clause`: Plain-language statement of what clause text would make the query answerable.
   - *Strict Boundary Constraint:* The diagnostic prompt explicitly forbids answering the original question.
2. **Policy Gap Register (`gap_register.py`)**: Appends every refusal diagnostic to `gap_register.jsonl`.
3. **Audit Reporting (`--gap-report`)**: Displays all logged policy gaps in a Rich audit table, serving as an action register for policy officers.
