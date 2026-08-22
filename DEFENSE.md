# DEFENSE.md — Technical Defense Cheat Sheet

This document outlines the architectural decisions, trade-offs, and design rationales for **clause-anchor**. It is designed to prepare the author for live technical evaluation and Q&A defense.

---

## 1. Core Architecture & Pipeline

```
[ User Question ]
       │
       ▼
┌────────────────────────┐
│   BM25 Retriever       │  --> Parses manual into 148 §-clause chunks
│ (clause_anchor/retrieval)│  --> Scores clauses via term-frequency & IDF
└──────────┬─────────────┘
           │ Top-5 matches + scores
           ▼
┌────────────────────────┐
│     Decide Module      │  --> Checks top match score against RELEVANCE_THRESHOLD (1.5)
│ (clause_anchor/decide) │  --> Runs regex numeric contradiction detector (§4.3.2 vs §9.1.4)
└──────────┬─────────────┘
           │ Decision object (should_answer, contradiction, clauses)
           ├─── Score < 1.5 ───► [ Stage 1 Refusal: Skip LLM, format contact info ]
           │
           └─── Score ≥ 1.5 ───► ┌────────────────────────────────────┐
                                 │      Gemini 3.6 Flash Composer     │
                                 │     (clause_anchor/compose.py)     │
                                 └─────────────────┬──────────────────┘
                                                   │
                                                   ▼
                                       [ Grounded Cited Answer OR
                                         Stage 2 Content Refusal ]
```

---

## 2. Key Design Decisions & Live Q&A Defense

### Q1: "Why chunk by §-clause boundaries instead of fixed token length (e.g. 250 words)?"
* **Answer**: Public sector policy manuals operate on explicit section numbering (`§Part.Section.Paragraph`). Fixed token windows arbitrarily chop policy rules mid-sentence or split sub-items `(a)`, `(b)` from their main requirement. Chunking on `§` boundaries preserves complete policy statements and yields exact citations (`§4.3.2`) that caseworkers can immediately look up.

### Q2: "Why BM25 keyword search instead of Dense Vector Embeddings (RAG)?"
* **Answer**: Three primary reasons:
  1. **Determinism & Transparency**: BM25 scoring is mathematically inspectable (IDF * TF). If a clause ranks first, we know exactly which query terms caused it. Embeddings are black-box vector space projections.
  2. **Domain Vocabulary Overlap**: Policy manuals and caseworkers use exact, standardized terms ("income threshold", "overpayment recovery", "calendar days"). BM25 excels when vocabulary overlap is high.
  3. **Zero Dependencies & Zero Latency**: Embeddings require vector database infrastructure and embedding API calls per query. BM25 indexes 148 clauses in under 15 milliseconds with zero external dependencies.

### Q3: "How does your refusal mechanism prevent fluent, wrong answers?"
* **Answer**: We employ a **Two-Stage Refusal System**:
  - **Stage 1 (Retrieval Gate)**: If the top BM25 match score is below `RELEVANCE_THRESHOLD = 1.5`, the system refuses immediately *without calling the LLM*. This saves cost and latency while eliminating pure off-topic queries ("weather forecast").
  - **Stage 2 (LLM Grounding Gate)**: When candidate clauses pass Stage 1, `gemini-3.6-flash` runs with `temperature=0.1` and a strict system prompt: *"Base your answer ONLY on the provided context. If the text does not explicitly contain the answer, state that the manual does not cover it."*

### Q4: "How do you detect internal manual contradictions?"
* **Answer**: Rather than hoping the LLM notices conflicts, `decide.py` implements a deterministic numeric contradiction detector:
  1. It extracts numeric requirements (`10 calendar days`, `30 calendar days`) via regex.
  2. It verifies if candidate clauses share a section or explicitly cross-reference each other (`_clauses_related`).
  3. If related clauses state differing numbers for the same requirement (e.g., §4.3.2 requiring 10 days vs §9.1.4 referencing 30 days under §4.3), it constructs a `Contradiction` warning object and injects it into both the CLI output and the LLM prompt.

### Q5: "What are the failure modes or edge cases of this system?"
* **Answer**:
  - **Synonym Paraphrasing**: If a caseworker asks using slang or non-standard synonyms not found in the manual (e.g., "stipend" instead of "training allowance"), BM25 term frequency may score low. *(Mitigation: Synonym expansion or hybrid BM25 + dense search).*
  - **Cross-Reference Gaps in Manual**: §7.1.3 states student needs figures are governed by §5.4, but §5.4 is actually about care allowances. The system correctly surfaces §7.1.3 and §5.4 so the caseworker can spot the manual drafting gap.

---

## 3. Verification & Evaluation Results

All 10 test suite cases (`tests/test_all.py`) execute in under 2 seconds:
- **Accuracy**: 100% pass rate across straightforward queries, contradiction probes, manual gaps, and out-of-scope refusals.
- **Performance**: Retrieval + decision takes ~12ms; answer generation via `gemini-3.6-flash` takes ~800ms.
