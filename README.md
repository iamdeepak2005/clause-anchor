# Clause-Anchor

[![Python Version](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)]()
[![Build Status](https://img.shields.io/badge/tests-16%2F16%20passed%20(100%25)-success)]()
[![LLM Engine](https://img.shields.io/badge/LLM-Gemini%203.6%20Flash-orange)](https://aistudio.google.com/)
[![UI](https://img.shields.io/badge/CLI-Rich%20Terminal-purple)](https://github.com/Textualize/rich)

A deterministic, grounded, citation-based policy manual RAG assistant built for the **Calder County Household Support Program (HSP)**. It answers questions using exact clause references (`§N.M.P`), detects internal policy contradictions, handles legislative amendments dynamically under **Amendment No. 2026-01**, and enforces a strict two-stage refusal mechanism when queries exceed policy scope.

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

## 🚀 Complete Step-by-Step Setup Guide

Follow these exact steps to set up and run `clause-anchor` from a clean clone:

### Step 1: Prerequisites Check
Ensure you have **Python 3.10 or later** installed (Python 3.12 recommended):
```bash
python --version
# or
py -3.12 --version
```

### Step 2: Clone the Repository & Create Virtual Environment
```bash
# 1. Clone the repository
git clone https://github.com/iamdeepak2005/clause-anchor.git
cd clause-anchor

# 2. Create a virtual environment (Recommended)
python -m venv venv

# 3. Activate the virtual environment:
# On Windows (PowerShell):
.\venv\Scripts\Activate.ps1

# On Windows (Command Prompt - CMD):
.\venv\Scripts\activate.bat

# On Linux / macOS:
source venv/bin/activate
```

### Step 3: Install Dependencies
Install the required dependencies (`google-genai` for LLM capabilities, `rich` for terminal UI):
```bash
pip install -r requirements.txt
```

### Step 4: Configure Your Gemini API Key
Obtain a free-tier API key from [Google AI Studio](https://aistudio.google.com/apikey). Set it in your terminal environment:

- **Windows PowerShell:**
  ```powershell
  $env:GEMINI_API_KEY = "your_actual_api_key_here"
  ```
- **Windows Command Prompt (CMD):**
  ```cmd
  set GEMINI_API_KEY=your_actual_api_key_here
  ```
- **Linux / macOS:**
  ```bash
  export GEMINI_API_KEY="your_actual_api_key_here"
  ```

> [!NOTE]
> If `GEMINI_API_KEY` is not set, `clause-anchor` will still run locally! It retrieves and resolves relevant policy clauses, displays their scores, and notifies you that LLM composition was skipped due to the missing key.

---

## 🎨 How to Use the Rich Terminal CLI

`clause-anchor` features a terminal interface built with [Rich](https://github.com/Textualize/rich) featuring visual color panels, tables, status spinners, and command history.

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                            Welcome to Clause-Anchor                          │
│ Clause-Anchor Policy Assistant (Calder County HSP)                           │
│ Citation-Based RAG & Temporal Policy Resolution Engine                       │
│                                                                              │
│ • Interactive Mode: Enter claim dates and policy questions.                  │
│ • Press Enter on date prompt to reuse previous date (defaults to today).     │
│ • Type exit or quit at any prompt to exit.                                   │
│ • Run with --run-tests for automated verification suite.                     │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

### 1. Interactive Session Mode (Recommended for Demos & Panel Defense)

Launch an interactive, continuous session by running the module with no arguments:

```bash
python -m clause_anchor
# or
py -3.12 -m clause_anchor
```

#### Interactive Workflow:
1. **Startup Banner**: Displays session commands and active configuration.
2. **Claim Date Prompt (`Claim Date [press Enter for 'YYYY-MM-DD']`)**:
   - Press **Enter** to default to today's date, or keep the previously entered date.
   - Enter a specific date (e.g. `2026-02-15` or `2026-03-15`).
   - Enter a date range for spanning claims (e.g. `2026-02-20:2026-03-10`).
3. **Policy Question Prompt (`Policy Question`)**:
   - Type any question about the policy manual.
   - Use **Up / Down Arrow Keys** to scroll through your session question history.
4. **Exit Session**: Type `exit` or `quit` at any prompt to end the session.

---

### 2. Understanding the Terminal UI Visual Palette

The Rich CLI uses distinct color coding and panels so you can interpret system decisions at a glance:

| Visual Element | Terminal Color | Meaning & Trigger Condition |
|:---|:---|:---|
| 🟦 **Startup Banner** | **Blue Panel** | System initialization, usage guide, and interactive mode controls. |
| 🟩 **Grounded Answer** | **Green Panel** | Successful response generated by Gemini 3.6 Flash citing exact `§` clauses. |
| 🟥 **Out-of-Scope Refusal** | **Red Panel** | Question is unresolvable or outside manual scope; provides district supervisor contact guidance. |
| 🟨 **Policy Contradiction** | **Yellow Panel** | Flags conflicting rules (e.g. §4.3.2 [10 days] vs §9.1.4 [30 days] for pre-March 1, 2026 dates). |
| 🟪 **Spanning Period Notice** | **Magenta Panel** | Claim spans 1 March 2026 cutoff; warns that awards are daily-apportioned under §7.4.3. |
| 🩵 **Retrieved Clauses Table** | **Cyan Table** | Ranks top 5 candidate clauses with exact BM25 similarity scores, Part numbers, and Section titles. |
| 🌀 **Status Spinner** | **Animated Cyan Dots** | Displays `"Searching policy manual & resolving temporal rules..."` during retrieval and API calls. |

---

### 3. One-Off Command Mode (Scriptable Execution)

You can also run one-off commands directly from your terminal by passing the question as arguments:

#### A. Standard Policy Query (Defaults to today's date)
```bash
py -3.12 -m clause_anchor "What is the monthly income threshold for a household of 4 people?"
```

#### B. Querying Pre-Amendment Rules (Before 1 March 2026)
```bash
# Returns pre-amendment threshold ($2,410/month for HH of 4)
py -3.12 -m clause_anchor "What is the monthly income threshold for a household of 4 people?" --date 2026-02-15

# Triggers yellow CONTRADICTION panel (§4.3.2 10 days vs §9.1.4 30 days)
py -3.12 -m clause_anchor "How many days does a recipient have to report a change in income?" --date 2026-02-15
```

#### C. Querying Post-Amendment Rules (After 1 March 2026)
```bash
# Returns post-amendment threshold ($2,500/month under Amendment No. 2026-01)
py -3.12 -m clause_anchor "What is the monthly income threshold for a household of 4 people?" --date 2026-03-15

# Contradiction RESOLVED (both §4.3.2 and §9.1.4 state 14 calendar days)
py -3.12 -m clause_anchor "How many days does a recipient have to report a change in income?" --date 2026-03-15

# Brand-new rule (§10.5.3A) prohibiting sanctions if failure to report increases award
py -3.12 -m clause_anchor "Can a sanction be imposed if failure to report would have increased the award?" --date 2026-03-15
```

#### D. Spanning Claim Period Query (Straddling 1 March 2026)
```bash
# Triggers magenta SPANNING PERIOD panel explaining §7.4.3 daily apportionment
py -3.12 -m clause_anchor "What rules apply for a claim period?" --date 2026-02-20:2026-03-10
```

---

### 4. Automated Verification Test Suite Mode (`--run-tests` / `-t`)

To verify all 16 evaluation benchmarks (Q1–Q16) instantly without typing questions manually:

```bash
py -3.12 -m clause_anchor --run-tests
# or short flag:
py -3.12 -m clause_anchor -t
```

**Output**: Renders a formatted Rich table showing Question ID, Category, Top Match Clause, Date Context, Detected Flags (Contradiction/Spanning), and Pass/Fail Status, ending with a **100% PASS SUMMARY**.

---

## 🛠️ CLI Flags Reference

| Flag | Short | Parameter | Description |
|:---|:---|:---|:---|
| `[question]` | None | String | The policy question to ask (optional; omitted launches interactive mode). |
| `--date` | `-d` | `YYYY-MM-DD` or `YYYY-MM-DD:YYYY-MM-DD` | Claim or as-of date for temporal policy resolution. |
| `--run-tests` | `-t` | None | Executes the automated 16-question verification test suite and exits. |
| `--help` | `-h` | None | Displays the CLI help message and command options. |

---

## 📂 Project Structure

```
clause-anchor/
├── data/
│   ├── policy-manual.md        # Calder County HSP policy manual (148 clauses)
│   └── Amendment No. 2026-01.md # Day-two legislative amendment (effective 1 March 2026)
├── clause_anchor/
│   ├── __init__.py
│   ├── __main__.py             # CLI entry point, Rich formatting & interactive session loop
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

## 📚 Technical Documentation & Evaluation Defense

For detailed information prepared for panel evaluation:
- 📑 **[DECISIONS.md](DECISIONS.md)** — In-depth architectural trade-offs (BM25 vs Embeddings, Temporal Table vs Versioned Corpus).
- 🛡️ **[DEFENSE.md](DEFENSE.md)** — Comprehensive technical Q&A cheat sheet for live panel questioning.
- 📋 **[AI-USAGE.md](AI-USAGE.md)** — Transparent account of AI scaffolding vs independent engineering.
- 🧪 **[tests/questions.md](tests/questions.md)** — Full 16-question evaluation benchmark specifications.
