from __future__ import annotations

"""
Decide: determines whether retrieved clauses are good enough to answer,
or whether the system should refuse.

Two checks happen here:
1. Score threshold — if the best-matching clause scores too low, the
   question is probably not covered by the manual.
2. Contradiction detection — if two top-scoring clauses assert conflicting
   things about the same topic, we flag that rather than silently picking one.
"""

import re
from dataclasses import dataclass

from clause_anchor.retriever import ScoredClause


# --- Configurable threshold ---
# A top-1 BM25 score below this means the manual probably doesn't cover
# the question well enough to answer. See DECISIONS.md for how this was chosen.
#
# Reasoning: From score distribution analysis across answerable vs out-of-scope
# questions, genuine matches score ≥ 3.5 and clearly off-topic questions score
# < 1.0. We set the threshold at 1.5 to be conservative — borderline cases
# pass through to the LLM, which has its own instruction to refuse if the
# clauses don't actually answer the question. This means we only hard-refuse
# at the retrieval stage when there's genuinely nothing relevant.
RELEVANCE_THRESHOLD = 1.5


@dataclass
class Decision:
    """The result of the decide step."""
    should_answer: bool
    clauses: list[ScoredClause]       # the clauses to pass to the LLM
    contradiction: Contradiction | None  # set if a contradiction was detected
    refusal_reason: str               # explains why we refused (empty if answering)
    suggested_contact: str            # who to ask instead (empty if answering)


@dataclass
class Contradiction:
    """Two clauses that appear to conflict."""
    clause_a: ScoredClause
    clause_b: ScoredClause
    description: str


# --- Contradiction detection ---

# Patterns that indicate a specific numeric requirement. If two top clauses
# specify different numbers for what looks like the same thing, that's a
# potential contradiction.
NUMBER_PATTERN = re.compile(r"\*?\*?(\d+)\s+(calendar\s+days?|days?|weeks?|per\s+cent|months?)\*?\*?")


def _extract_numeric_requirements(text: str) -> list[tuple[str, str]]:
    """
    Pull out numeric requirements like "10 calendar days" or "20 per cent"
    from clause text. Returns list of (number, unit) tuples.
    """
    return [(m.group(1), m.group(2).strip()) for m in NUMBER_PATTERN.finditer(text)]


def _check_contradiction(top_clauses: list[ScoredClause]) -> Contradiction | None:
    """
    Check if any pair of top-scoring clauses contains conflicting numeric
    requirements. This is deliberately simple: if two clauses both specify
    a number of the same unit (e.g. "10 calendar days" vs "30 calendar days")
    and they're both in the top results for the same query, flag it.

    We only check the top few clauses — if a contradiction exists between
    clause #1 and clause #47, it's not relevant to this query.
    """
    # Only check clauses that scored meaningfully (above threshold)
    relevant = [sc for sc in top_clauses if sc.score >= RELEVANCE_THRESHOLD]
    if len(relevant) < 2:
        return None

    # Extract numeric requirements from each clause
    clause_nums: list[tuple[ScoredClause, list[tuple[str, str]]]] = []
    for sc in relevant:
        nums = _extract_numeric_requirements(sc.clause.text)
        if nums:
            clause_nums.append((sc, nums))

    # Compare pairs for conflicting numbers with the same unit
    for i in range(len(clause_nums)):
        for j in range(i + 1, len(clause_nums)):
            sc_a, nums_a = clause_nums[i]
            sc_b, nums_b = clause_nums[j]

            for num_a, unit_a in nums_a:
                for num_b, unit_b in nums_b:
                    # Normalize unit comparison (singular vs plural)
                    unit_a_norm = unit_a.rstrip("s").replace("calendar ", "").strip()
                    unit_b_norm = unit_b.rstrip("s").replace("calendar ", "").strip()

                    if unit_a_norm == unit_b_norm and num_a != num_b:
                        # Same unit, different numbers — potential contradiction
                        # But only flag it if the clauses seem to be about the
                        # same topic (share a section or cross-reference each other)
                        if _clauses_related(sc_a, sc_b):
                            return Contradiction(
                                clause_a=sc_a,
                                clause_b=sc_b,
                                description=(
                                    f"§{sc_a.clause.clause_id} specifies {num_a} {unit_a}, "
                                    f"but §{sc_b.clause.clause_id} specifies {num_b} {unit_b} "
                                    f"for what appears to be the same requirement."
                                ),
                            )
    return None


def _clauses_related(a: ScoredClause, b: ScoredClause) -> bool:
    """
    Check if two clauses are related — either one explicitly cross-references
    the other's clause or section ID in its text, or they share the exact same section.
    """
    a_id = a.clause.clause_id
    b_id = b.clause.clause_id
    a_text = a.clause.text
    b_text = b.clause.text

    # Section numbers e.g. "4.3", "9.1"
    a_section = ".".join(a_id.split(".")[:2])
    b_section = ".".join(b_id.split(".")[:2])

    # Same section = same topic
    if a_section == b_section:
        return True

    # Explicit cross-reference check
    if f"§{a_section}" in b_text or f"§{b_section}" in a_text:
        return True
    if f"§{a_id}" in b_text or f"§{b_id}" in a_text:
        return True

    return False


def decide(top_clauses: list[ScoredClause]) -> Decision:
    """
    Given the retriever's top matches, decide: answer or refuse.

    Logic:
    1. If the best score is below the threshold, refuse — nothing relevant found.
    2. If a contradiction is detected among top clauses, still answer but flag it.
    3. Otherwise, answer normally.
    """
    if not top_clauses or top_clauses[0].score < RELEVANCE_THRESHOLD:
        return Decision(
            should_answer=False,
            clauses=top_clauses,
            contradiction=None,
            refusal_reason=(
                "The retrieved clauses do not appear to be relevant enough to "
                "answer this question. The policy manual may not cover this topic."
            ),
            suggested_contact=(
                "your supervisor or the district office (Calder Central, "
                "Northgate, Weybridge, or Ash Hill) for guidance on matters "
                "not covered by the Household Support Program policy manual"
            ),
        )

    # Check for contradictions among top results
    contradiction = _check_contradiction(top_clauses)

    return Decision(
        should_answer=True,
        clauses=top_clauses,
        contradiction=contradiction,
        refusal_reason="",
        suggested_contact="",
    )
