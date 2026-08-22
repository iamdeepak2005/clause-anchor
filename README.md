# clause-anchor

A grounded, citation-based policy manual assistant for the Calder County Household Support Program. It answers questions using exact clause references (`§N.M.P`), flags internal policy contradictions, and enforces a strict two-stage refusal mechanism when queries are out of scope.

---

## Quick Start

### Prerequisites

- Python 3.10 or later (Python 3.12 recommended)
- A [Google Gemini API key](https://aistudio.google.com/apikey) (free tier is sufficient)

### Setup & Installation

```bash
# Clone the repository
git clone https://github.com/iamdeepak2005/clause-anchor.git
cd clause-anchor

# Install dependencies
pip install -r requirements.txt

# Set your Gemini API key
# Windows (PowerShell):
$env:GEMINI_API_KEY = "your-api-key-here"

# Linux/macOS:
export GEMINI_API_KEY="your-api-key-here"
```

### Running the Assistant

```bash
# Standard policy query
py -3.12 -m clause_anchor "What is the monthly income threshold for a household of 4 people?"

# Query triggering internal policy contradiction detection (§4.3.2 vs §9.1.4)
py -3.12 -m clause_anchor "How many days does a recipient have to report a change in income?"

# Out-of-scope query triggering refusal
py -3.12 -m clause_anchor "What is the weather forecast for tomorrow?"
```

### Running Automated Verification Tests

```bash
py -3.12 tests/test_all.py
```

---

## Project Structure

```
clause-anchor/
├── data/
│   └── policy-manual.md        # Calder County HSP policy corpus (148 clauses)
├── clause_anchor/
│   ├── __init__.py
│   ├── __main__.py             # CLI pipeline entry point
│   ├── chunker.py              # Clause-boundary markdown parser (§-level chunks)
│   ├── config.py               # Settings & API key configuration
│   ├── decide.py               # Decision engine (thresholding & contradiction detection)
│   ├── compose.py              # Gemini 3.6 Flash composer & refusal formatter
│   └── retriever.py            # BM25 transparent keyword search engine
├── tests/
│   ├── questions.md            # 10-question evaluation suite & benchmark results
│   └── test_all.py             # Automated test runner script
├── DECISIONS.md                # Architectural design decisions & trade-offs
├── DEFENSE.md                  # Live technical evaluation Q&A defense guide
├── AI-USAGE.md                 # Disclosure of AI assistance
├── requirements.txt            # Python dependencies (google-genai)
└── README.md
```

---

## How It Works

1. **Clause-Boundary Chunking**: The manual is parsed into 148 self-contained clauses at each `§Part.Section.Paragraph` boundary (e.g. `§4.3.2`). Tables and sub-lists remain with their parent clause.
2. **Transparent BM25 Retrieval**: Candidate clauses are retrieved and scored using term-frequency and inverse document frequency (IDF).
3. **Decision & Contradiction Engine**: Checks if top match score meets `RELEVANCE_THRESHOLD = 1.5`. Runs deterministic regex check for conflicting numeric rules between related clauses (§4.3.2 10 days vs §9.1.4 30 days).
4. **Grounded Generation / Refusal**: Answers are generated via `gemini-3.6-flash` at `temperature=0.1` citing exact `§` clauses. If out of scope, the system skips LLM calls and formats a structured refusal with supervisor/district office contact advice.

---

## Technical Defense & Evaluation

For a detailed breakdown of design choices, trade-offs (BM25 vs Vector Search, Clause boundaries vs Fixed-token windows), and live Q&A panel preparation, see **[DEFENSE.md](DEFENSE.md)** and **[DECISIONS.md](DECISIONS.md)**.
