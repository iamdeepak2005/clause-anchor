# clause-anchor

A command-line tool that answers policy questions from the Calder County Household Support Program manual, citing exact clauses, and refuses when the manual doesn't cover the question.

## Quick Start

### Prerequisites

- Python 3.10 or later
- A [Google Gemini API key](https://aistudio.google.com/apikey) (free tier is sufficient)

### Setup

```bash
# Clone the repository
git clone https://github.com/iamdeepak2005/clause-anchor.git
cd clause-anchor

# No external dependencies are needed for Phase 1 (retrieval only).
# Phase 2 requires the google-genai SDK:
pip install google-genai

# Set your Gemini API key (used in Phase 2 for answer generation)
# On Windows (PowerShell):
$env:GEMINI_API_KEY = "your-api-key-here"

# On Linux/macOS:
export GEMINI_API_KEY="your-api-key-here"
```

### Running

```bash
# Ask a question about the policy manual
python -m clause_anchor "What is the income threshold for a household of 3?"

# The tool retrieves the most relevant clauses and shows their match scores.
# In Phase 2, it will also generate a grounded answer or refuse if the
# manual doesn't cover the question.
```

## Project Structure

```
clause-anchor/
├── data/
│   └── policy-manual.md      # The policy corpus (Calder County HSP manual)
├── clause_anchor/
│   ├── __init__.py
│   ├── __main__.py            # CLI entry point
│   ├── chunker.py             # Parses manual into individual clauses
│   ├── config.py              # Configuration and environment variables
│   └── retriever.py           # BM25 keyword retriever
├── tests/
├── DECISIONS.md               # Design decisions and reasoning
├── AI-USAGE.md                # AI tool usage disclosure
└── README.md
```

## How It Works

1. **Chunking**: The policy manual is split into individual clauses at each `§Part.Section.Paragraph` boundary (e.g. `§4.3.2`). Sub-items like `(a)`, `(b)` and tables stay with their parent clause.

2. **Retrieval**: Questions are matched against clauses using BM25 scoring — a standard information retrieval algorithm that ranks documents by how well their terms match the query, weighted by how distinctive those terms are across the whole corpus.

3. **Answer / Refuse** *(Phase 2)*: Retrieved clauses are evaluated to decide whether the manual covers the question. If yes, an LLM generates a grounded answer citing specific clauses. If not, the tool refuses and suggests who to ask.

## Environment Variables

| Variable | Required | Description |
|:--|:--|:--|
| `GEMINI_API_KEY` | Yes (Phase 2+) | Google Gemini API key. Get one free at [AI Studio](https://aistudio.google.com/apikey). |

## License

This project is a hackathon submission.
