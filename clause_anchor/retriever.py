from __future__ import annotations

"""
Retriever: ranks clauses against a question using BM25 scoring.

BM25 (Best Matching 25) is a bag-of-words ranking function. For each query
term, it asks: how often does this term appear in this document, relative
to how common the term is across all documents? Documents where a rare
query term appears frequently score higher.

Why BM25 and not embeddings:
- No external API calls or model downloads needed for retrieval.
- The scoring is fully transparent — you can trace exactly why a clause
  scored high by looking at which query terms matched and their weights.
- For a 148-clause corpus with structured legal text, keyword matching
  works well because policy questions tend to use the same vocabulary as
  the manual itself.
"""

import math
import re
from dataclasses import dataclass

from clause_anchor.chunker import Clause


# ---------- tokenization ----------

# Words we strip out — they appear everywhere and carry no signal.
# Kept small and obvious; not trying to be comprehensive.
STOP_WORDS = frozenset([
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "shall",
    "should", "may", "might", "can", "could", "must",
    "and", "but", "or", "nor", "not", "no", "so", "if", "then",
    "of", "in", "on", "at", "to", "for", "with", "by", "from", "as",
    "that", "this", "it", "its", "they", "them", "their",
    "who", "which", "what", "where", "when", "how",
    "any", "all", "each", "every",
])


def tokenize(text: str) -> list[str]:
    """
    Lowercase, strip markdown formatting, split on non-alphanumeric chars,
    and remove stop words. Returns a list of tokens (with duplicates — BM25
    needs term frequency).
    """
    # Remove markdown bold markers and section symbols
    text = text.replace("**", "").replace("§", "")
    # Split on anything that isn't a letter, digit, or dollar sign
    words = re.findall(r"[a-z0-9$]+", text.lower())
    return [w for w in words if w not in STOP_WORDS]


# ---------- BM25 scoring ----------

# BM25 parameters — standard values from the original paper.
# k1 controls term frequency saturation: higher = more weight to repeated terms.
# b controls length normalization: 0 = no normalization, 1 = full normalization.
K1 = 1.5
B = 0.75


@dataclass
class ScoredClause:
    """A clause with its BM25 match score against a query."""
    clause: Clause
    score: float


class BM25Index:
    """
    A BM25 index over a list of clauses.

    How scoring works, step by step:
    1. Each clause is tokenized into a bag of words.
    2. For each query term, we compute IDF (inverse document frequency):
       how rare is this term across all clauses? Rarer terms matter more.
    3. For each clause, we compute the term frequency component: how often
       does the query term appear in this clause, adjusted for clause length?
    4. The clause's total score is the sum of (IDF * TF_component) for every
       query term.
    """

    def __init__(self, clauses: list[Clause]):
        self.clauses = clauses

        # Tokenize every clause once
        self.clause_tokens: list[list[str]] = [
            tokenize(f"{c.part_title} {c.section_title} {c.text}")
            for c in clauses
        ]

        # Document lengths and average length (for length normalization)
        self.doc_lengths = [len(tokens) for tokens in self.clause_tokens]
        self.avg_dl = sum(self.doc_lengths) / len(self.doc_lengths) if self.doc_lengths else 1

        # How many clauses contain each term (for IDF)
        self.doc_freq: dict[str, int] = {}
        for tokens in self.clause_tokens:
            for term in set(tokens):  # set() so each doc counts once per term
                self.doc_freq[term] = self.doc_freq.get(term, 0) + 1

        self.n_docs = len(clauses)

    def _idf(self, term: str) -> float:
        """
        Inverse document frequency for a term.

        Uses the standard BM25 IDF formula:
          ln((N - df + 0.5) / (df + 0.5) + 1)

        where N = total documents, df = documents containing the term.
        A term appearing in every document gets IDF ≈ 0 (no signal).
        A rare term gets a high IDF.
        """
        df = self.doc_freq.get(term, 0)
        return math.log((self.n_docs - df + 0.5) / (df + 0.5) + 1)

    def query(self, question: str, top_n: int = 5) -> list[ScoredClause]:
        """
        Score all clauses against the question and return the top N.

        For each clause, the score is:
          sum over query terms of: IDF(term) * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * dl/avgdl))

        where tf = term frequency in this clause, dl = clause token count.
        """
        query_tokens = tokenize(question)
        if not query_tokens:
            return []

        scores: list[float] = []

        for i, doc_tokens in enumerate(self.clause_tokens):
            # Count term frequencies in this document
            tf_map: dict[str, int] = {}
            for t in doc_tokens:
                tf_map[t] = tf_map.get(t, 0) + 1

            score = 0.0
            dl = self.doc_lengths[i]

            for term in query_tokens:
                if term not in tf_map:
                    continue
                tf = tf_map[term]
                idf = self._idf(term)
                # BM25 term score
                numerator = tf * (K1 + 1)
                denominator = tf + K1 * (1 - B + B * dl / self.avg_dl)
                score += idf * numerator / denominator

            scores.append(score)

        # Pair scores with clauses, sort descending, take top N
        scored = [
            ScoredClause(clause=self.clauses[i], score=scores[i])
            for i in range(self.n_docs)
        ]
        scored.sort(key=lambda s: s.score, reverse=True)
        return scored[:top_n]


def build_index(clauses: list[Clause]) -> BM25Index:
    """Build a BM25 index from a list of clauses."""
    return BM25Index(clauses)
