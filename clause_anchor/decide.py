from __future__ import annotations

"""
Decide: determines whether retrieved clauses are good enough to answer,
or whether the system should refuse.

Two checks happen here:
1. Score threshold — if the best-matching clause scores too low, the
   question is probably not covered by the manual.
2. Contradiction detection — if two top-scoring clauses assert conflicting
   things about the same topic, we flag that rather than silently picking one.

Phase 6: Integrates Diagnostic Refusal Engine (gap_diagnosis) for Stage 1 refusals.
"""

import re
from dataclasses import dataclass
from datetime import date
from typing import Optional

from clause_anchor.retriever import ScoredClause
from clause_anchor.temporal import DateContext
from clause_anchor.gap_diagnosis import GapDiagnosis, diagnose_gap
from clause_anchor.gap_register import log_gap


# --- Configurable threshold ---
RELEVANCE_THRESHOLD = 1.5


@dataclass
class Decision:
    """The result of the decide step."""
    should_answer: bool
    clauses: list[ScoredClause]       # the clauses to pass to the LLM
    contradiction: Contradiction | None  # set if a contradiction was detected
    refusal_reason: str               # explains why we refused (empty if answering)
    suggested_contact: str            # who to ask instead (empty if answering)
    gap_diagnosis: Optional[GapDiagnosis] = None  # Diagnostic counterfactual refusal details


@dataclass
class Contradiction:
    """Two clauses that appear to conflict."""
    clause_a: ScoredClause
    clause_b: ScoredClause
    description: str


# --- Contradiction detection ---

# Patterns that indicate a specific numeric requirement.
NUMBER_PATTERN = re.compile(r"\*?\*?(\d+)\s+(calendar\s+days?|days?|weeks?|per\s+cent|months?)\*?\*?")


def _extract_numeric_requirements(text: str) -> list[tuple[str, str]]:
    """
    Pull out numeric requirements like "10 calendar days" or "20 per cent"
    from clause text. Returns list of (number, unit) tuples.
    """
    return [(m.group(1), m.group(2).strip()) for m in NUMBER_PATTERN.finditer(text)]


def _check_contradiction(top_clauses: list[ScoredClause], ctx: DateContext | None = None) -> Contradiction | None:
    """
    Check if any pair of top-scoring clauses contains conflicting numeric requirements.
    
    Under Amendment No. 2026-01 (effective 1 March 2026), the §4.3.2 vs §9.1.4
    contradiction was explicitly resolved (both updated to 14 days).
    Therefore, for claim/event dates on or after 2026-03-01, this conflict is resolved.
    """
    relevant = [sc for sc in top_clauses if sc.score >= RELEVANCE_THRESHOLD]
    if len(relevant) < 2:
        return None

    clause_nums: list[tuple[ScoredClause, list[tuple[str, str]]]] = []
    for sc in relevant:
        nums = _extract_numeric_requirements(sc.clause.text)
        if nums:
            clause_nums.append((sc, nums))

    for i in range(len(clause_nums)):
        for j in range(i + 1, len(clause_nums)):
            sc_a, nums_a = clause_nums[i]
            sc_b, nums_b = clause_nums[j]

            for num_a, unit_a in nums_a:
                for num_b, unit_b in nums_b:
                    unit_a_norm = unit_a.rstrip("s").replace("calendar ", "").strip()
                    unit_b_norm = unit_b.rstrip("s").replace("calendar ", "").strip()

                    if unit_a_norm == unit_b_norm and num_a != num_b:
                        cid_a = sc_a.clause.clause_id
                        cid_b = sc_b.clause.clause_id

                        # On or after 1 March 2026, Amendment No. 2026-01 aligned §4.3.2 & §9.1.4 to 14 days
                        if ctx:
                            relevant_date = ctx.event_date if ctx.event_date else ctx.as_of_date
                            if relevant_date >= date(2026, 3, 1):
                                if (cid_a in ("4.3.2", "9.1.4")) and (cid_b in ("4.3.2", "9.1.4")):
                                    # Resolved by amendment! Skip flagging
                                    continue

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

    a_section = ".".join(a_id.split(".")[:2])
    b_section = ".".join(b_id.split(".")[:2])

    if a_section == b_section:
        return True

    if f"§{a_section}" in b_text or f"§{b_section}" in a_text:
        return True
    if f"§{a_id}" in b_text or f"§{b_id}" in a_text:
        return True

    return False


def decide(
    top_clauses: list[ScoredClause],
    ctx: DateContext | None = None,
    question: str = ""
) -> Decision:
    """
    Given the retriever's top matches and optional date context, decide: answer or refuse.
    For Stage 1 refusals (score < RELEVANCE_THRESHOLD), triggers gap_diagnosis & logging.
    """
    if not top_clauses or top_clauses[0].score < RELEVANCE_THRESHOLD:
        near_misses = [sc.clause for sc in top_clauses]
        claim_date_str = ctx.as_of_date.isoformat() if ctx else None
        gap_diag = diagnose_gap(question, near_misses, claim_date_str)
        log_gap(question, gap_diag, claim_date_str)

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
            gap_diagnosis=gap_diag,
        )

    # Check for contradictions among top results given date context
    contradiction = _check_contradiction(top_clauses, ctx=ctx)

    return Decision(
        should_answer=True,
        clauses=top_clauses,
        contradiction=contradiction,
        refusal_reason="",
        suggested_contact="",
        gap_diagnosis=None,
    )
