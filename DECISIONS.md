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
