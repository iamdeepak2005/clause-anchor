# Clause-Anchor

[![Python Version](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)]()
[![Build Status](https://img.shields.io/badge/tests-16%2F16%20passed%20(100%25)-success)]()
[![LLM Engine](https://img.shields.io/badge/LLM-Gemini%203.6%20Flash-orange)](https://aistudio.google.com/)

A deterministic, grounded, citation-based policy manual RAG assistant built for the **Calder County Household Support Program (HSP)**. It resolves policy queries by citing exact section clauses (`§N.M.P`), detects internal policy contradictions, handles legislative amendments dynamically under **Amendment No. 2026-01**, and enforces a strict two-stage refusal mechanism when queries exceed policy scope.

> [!IMPORTANT]
> **Key Architecture Guarantee:** `clause-anchor` never hallucinates policy rules. If a query is outside the scope of `policy-manual.md` or unresolvable, the engine skips generation or instructs the user to contact district supervisors, citing exact administrative contacts.

---

## 🏛️ System Architecture

The pipeline processes user questions through a four-stage deterministic workflow before passing context to **Gemini 3.6 Flash**:

```mermaid
graph TD
    A["User Query<br>(Optional --date YYYY-MM-DD)"] --> B["BM25 Keyword Search Engine<br>(clause_anchor/retriever.py)"]
    B -->|"Top-5 Scored Clauses"| C["Temporal Resolution Engine<br>(clause_anchor/temporal.py)"]
    C -->|"Resolves rules for claim date vs cutoff"| D["Decision & Contradiction Engine<br>(clause_anchor/decide.py)"]
    
    D -->|"Score < 1.5 (Off-topic)"| E["Stage 1 Refusal<br>(Skip LLM, format contact advice)"]
    D -->|"Score >= 1.5"| F{"Contradiction Check"}
    F -->|"Pre-March 1, 2026 (§4.3.2 vs §9.1.4)"| G["Flag Policy Contradiction Notice"]
    F -->|"Aligned / Post-March 1"| H["Gemini 3.6 Flash Composer<br>(clause_anchor/compose.py)"]
    G --> H
    H --> I["Cited Grounded Answer OR<br>Stage 2 Content Refusal"]
```

---

## 🚀 Quick Start

### 1. Prerequisites
* **Python 3.10+** (Python 3.12 recommended)
* **Google Gemini API Key** (Free tier is sufficient). Obtain one from [Google AI Studio](https://aistudio.google.com/apikey).

### 2. Installation & Setup
```bash
# Clone the repository
git clone https://github.com/iamdeepak2005/clause-anchor.git
cd clause-anchor

# Install lightweight dependencies
pip install -r requirements.txt

# Set your Gemini API key
# Windows (PowerShell):
$env:GEMINI_API_KEY = "your_actual_api_key_here"

# Linux / macOS:
export GEMINI_API_KEY="your_actual_api_key_here"
```

> [!NOTE]
> If `GEMINI_API_KEY` is not set in your environment, the system gracefully falls back to displaying top retrieved and resolved policy clauses without crashing.

---

## 🖥️ Usage Modes

`clause-anchor` provides three terminal execution modes:

| Mode | Command | Description |
|:---|:---|:---|
| **Interactive Session** | `py -3.12 -m clause_anchor` | Persistent interactive loop with date memory, Rich panels, and startup banner. Ideal for live demos. |
| **One-Off Query** | `py -3.12 -m clause_anchor "<question>" --date <date>` | Scriptable CLI execution returning cited answers or structured refusals for a specific claim date. |
| **Automated Verification** | `py -3.12 -m clause_anchor --run-tests` | Executes the complete 16-question evaluation benchmark (Q1–Q16) and renders a Rich summary table. |

### Command Examples

#### 1. Interactive Session Mode
```bash
py -3.12 -m clause_anchor
```

#### 2. Pre-Amendment vs Post-Amendment Queries (Amendment No. 2026-01)
```bash
# Pre-amendment threshold (Returns $2,410 for HH of 4)
py -3.12 -m clause_anchor "What is the monthly income threshold for a household of 4 people?" --date 2026-02-15

# Post-amendment threshold (Returns $2,500 for HH of 4 under Amendment No. 2026-01)
py -3.12 -m clause_anchor "What is the monthly income threshold for a household of 4 people?" --date 2026-03-15
```

#### 3. Handling Policy Contradictions & Resolution
```bash
# Pre-amendment (Flags conflict between §4.3.2 [10 days] and §9.1.4 [30 days])
py -3.12 -m clause_anchor "How many days does a recipient have to report a change in income?" --date 2026-02-15

# Post-amendment (Contradiction RESOLVED to 14 days per Amendment No. 2026-01)
py -3.12 -m clause_anchor "How many days does a recipient have to report a change in income?" --date 2026-03-15
```

#### 4. Spanning Claim Period Apportionment
```bash
# Claim period straddling 1 March 2026 cutoff (Triggers §7.4.3 apportionment notice)
py -3.12 -m clause_anchor "What rules apply for a claim period?" --date 2026-02-20:2026-03-10
```

#### 5. Running the 16-Question Automated Verification Suite
```bash
py -3.12 -m clause_anchor --run-tests
```

---

## 📂 Project Structure

```
clause-anchor/
├── data/
│   ├── policy-manual.md        # Calder County HSP policy manual (148 clauses)
│   └── Amendment No. 2026-01.md # Day-two legislative amendment (effective 1 March 2026)
├── clause_anchor/
│   ├── __init__.py
│   ├── __main__.py             # CLI pipeline entry point, Rich formatting & interactive loop
│   ├── chunker.py              # Clause-boundary markdown parser (§-level chunks)
│   ├── config.py               # Settings & API key configuration
│   ├── decide.py               # Decision engine (thresholding & contradiction detection)
│   ├── compose.py              # Gemini 3.6 Flash composer & structured refusal formatter
│   ├── retriever.py            # BM25 transparent keyword search engine
│   └── temporal.py             # Temporal rules table & legal cutoff resolution engine
├── tests/
│   ├── __init__.py
│   ├── questions.md            # 16-question evaluation suite documentation & benchmarks
│   └── test_all.py             # Automated test suite runner (100% pass rate)
├── DECISIONS.md                # Detailed architectural trade-offs & design decisions
├── DEFENSE.md                  # Q&A defense playbook for live panel evaluation
├── AI-USAGE.md                 # Honest disclosure of AI tool usage across phases
├── requirements.txt            # Python dependencies (google-genai, rich)
└── README.md
```

---

## ⚙️ Core Engineering Principles

1. **Clause-Boundary Chunking**: The manual is parsed into 148 atomic, self-contained clause objects based on `§Part.Section.Paragraph` headers (e.g. `§4.3.2`). Sub-lists `(a)`, `(b)` and tables remain attached to their parent clause.
2. **Transparent BM25 Retrieval**: Uses term-frequency (TF) and inverse document frequency (IDF) to score clause relevance without opaque vector embedding projections.
3. **Temporal Policy Engine**: Dynamically resolves modified clause values based on `decision_date` (§5.1) or `event_date` (§5.2) legal bases under Amendment No. 2026-01.
4. **Two-Stage Refusal Protection**:
   - **Stage 1 (Retrieval Gate)**: If top match score is `< 1.5`, the system refuses immediately without making an LLM API call.
   - **Stage 2 (Grounding Gate)**: When matches pass Stage 1, Gemini 3.6 Flash executes with `temperature=0.1` under strict system prompt instructions to cite `§` clauses or refuse if information is missing.

---

## 📚 Technical Documentation & Evaluation Defense

For detailed information prepared for panel evaluation:
- 📑 **[DECISIONS.md](DECISIONS.md)** — In-depth architectural trade-offs (BM25 vs Embeddings, Temporal Table vs Versioned Corpus).
- 🛡️ **[DEFENSE.md](DEFENSE.md)** — Comprehensive technical Q&A cheat sheet for live panel questioning.
- 📋 **[AI-USAGE.md](AI-USAGE.md)** — Transparent account of AI scaffolding vs independent engineering.
- 🧪 **[tests/questions.md](tests/questions.md)** — Full 16-question evaluation benchmark specifications.
