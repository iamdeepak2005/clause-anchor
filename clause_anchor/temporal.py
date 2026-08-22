from __future__ import annotations

"""
Temporal Rules Engine: handles Amendment No. 2026-01 (effective 1 March 2026).

Maps how specific clauses changed under Amendment No. 2026-01, capturing:
1. Clause ID
2. What changed (description, old text vs new text)
3. Effective cutoff date (2026-03-01)
4. Legal basis for cutoff:
   - "decision_date": applies to any determination made on/after 1 March 2026 (§5.1).
   - "event_date": applies ONLY when the change of circumstances occurred on/after 1 March 2026 (§5.2).

Also handles spanning periods (claims straddling 1 March 2026 per §5.3).
"""

from dataclasses import dataclass
from datetime import date, datetime
from clause_anchor.chunker import Clause

AMENDMENT_EFFECTIVE_DATE = date(2026, 3, 1)


@dataclass
class TemporalRule:
    """A rule defining a change introduced by Amendment No. 2026-01."""
    clause_id: str
    description: str
    basis: str  # "decision_date" or "event_date"
    effective_date: date
    old_summary: str
    new_summary: str
    text_replacements: list[tuple[str, str]]  # (old_sub_string, new_sub_string)
    is_new_clause: bool = False


# Table of all changes in Amendment No. 2026-01
TEMPORAL_RULES: dict[str, TemporalRule] = {
    # 1. Earnings disregard (§6.4.1(a)): $120 -> $175 per month (Basis: decision_date per §5.1)
    "6.4.1": TemporalRule(
        clause_id="6.4.1",
        description="Earnings disregard increased from $120 per month to $175 per month",
        basis="decision_date",
        effective_date=AMENDMENT_EFFECTIVE_DATE,
        old_summary="$120 per month disregard",
        new_summary="$175 per month disregard",
        text_replacements=[
            ("$120 per month", "$175 per month"),
        ],
    ),
    # 2. Reporting deadline (§4.3.2): 10 calendar days -> 14 calendar days (Basis: event_date per §5.2)
    "4.3.2": TemporalRule(
        clause_id="4.3.2",
        description="Reporting deadline for change of circumstances extended from 10 calendar days to 14 calendar days",
        basis="event_date",
        effective_date=AMENDMENT_EFFECTIVE_DATE,
        old_summary="10 calendar days to report",
        new_summary="14 calendar days to report",
        text_replacements=[
            ("10 calendar days", "14 calendar days"),
        ],
    ),
    # 3. Overpayment reporting reference (§9.1.4): 30 calendar days -> 14 calendar days (Basis: event_date / decision_date)
    "9.1.4": TemporalRule(
        clause_id="9.1.4",
        description="Overpayment reporting reference aligned from 30 calendar days to 14 calendar days (resolving conflict with §4.3.2)",
        basis="decision_date",
        effective_date=AMENDMENT_EFFECTIVE_DATE,
        old_summary="30 calendar days reference (contradicts §4.3.2)",
        new_summary="14 calendar days reference (aligned with §4.3.2)",
        text_replacements=[
            ("30 calendar days", "14 calendar days"),
        ],
    ),
    # 4. Income thresholds table (§6.6.1): Updated threshold table (Basis: decision_date per §5.1)
    "6.6.1": TemporalRule(
        clause_id="6.6.1",
        description="Monthly countable income thresholds increased across all household sizes",
        basis="decision_date",
        effective_date=AMENDMENT_EFFECTIVE_DATE,
        old_summary="Household 1: $1,180 | 2: $1,590 | 3: $2,000 | 4: $2,410 | 5: $2,820 | +$410",
        new_summary="Household 1: $1,225 | 2: $1,650 | 3: $2,075 | 4: $2,500 | 5: $2,925 | +$425",
        text_replacements=[
            ("$1,180", "$1,225"),
            ("$1,590", "$1,650"),
            ("$2,000", "$2,075"),
            ("$2,410", "$2,500"),
            ("$2,820", "$2,925"),
            ("+$410", "+$425"),
        ],
    ),
    # 5. Sanction percentage (§10.5.2): 20 per cent -> 15 per cent (Basis: decision_date per §5.1)
    "10.5.2": TemporalRule(
        clause_id="10.5.2",
        description="Sanction deduction percentage reduced from 20 per cent to 15 per cent",
        basis="decision_date",
        effective_date=AMENDMENT_EFFECTIVE_DATE,
        old_summary="20 per cent sanction deduction",
        new_summary="15 per cent sanction deduction",
        text_replacements=[
            ("20 per cent", "15 per cent"),
        ],
    ),
    # 6. New Sanction Exception (§10.5.3A): Inserted brand-new rule (Basis: decision_date per §5.1)
    "10.5.3A": TemporalRule(
        clause_id="10.5.3A",
        description="Sanctions prohibited if failure to report a change would have INCREASED the award",
        basis="decision_date",
        effective_date=AMENDMENT_EFFECTIVE_DATE,
        old_summary="[Rule did not exist before 1 March 2026]",
        new_summary="§10.5.3A: A sanction must not be imposed in respect of a failure to report where the change of circumstances in question would have increased the award.",
        text_replacements=[],
        is_new_clause=True,
    ),
}


@dataclass
class DateContext:
    """Carries date parameters for resolving applicable policy version."""
    as_of_date: date            # Determination / claim date
    event_date: date | None     # Date the change of circumstances occurred
    is_spanning: bool           # True if claim period straddles 1 March 2026
    span_start: date | None = None
    span_end: date | None = None


def parse_date_input(date_str: str | None) -> DateContext:
    """
    Parse a date or date range string.
    
    Supported formats:
    - None -> Today's date
    - "2026-02-15" -> Single date
    - "2026-02-20:2026-03-10" or "2026-02-20 to 2026-03-10" -> Spanning range
    """
    if not date_str or date_str.strip() == "":
        today = date.today()
        return DateContext(as_of_date=today, event_date=None, is_spanning=False)

    date_str = date_str.strip()

    # Range separator check
    for sep in [":", " to ", " - "]:
        if sep in date_str:
            parts = date_str.split(sep)
            start_d = datetime.strptime(parts[0].strip(), "%Y-%m-%d").date()
            end_d = datetime.strptime(parts[1].strip(), "%Y-%m-%d").date()
            is_span = (start_d < AMENDMENT_EFFECTIVE_DATE <= end_d)
            return DateContext(
                as_of_date=end_d,
                event_date=start_d,
                is_spanning=is_span,
                span_start=start_d,
                span_end=end_d,
            )

    # Single date parsing
    d = datetime.strptime(date_str, "%Y-%m-%d").date()
    return DateContext(as_of_date=d, event_date=d, is_spanning=False)


def resolve_clause_for_context(clause: Clause, ctx: DateContext) -> tuple[Clause, str]:
    """
    Resolve a clause's text based on the date context and rule basis.
    
    Returns: (resolved_clause, resolution_note)
    """
    cid = clause.clause_id

    # Check if this clause is defined in the temporal rules
    rule = TEMPORAL_RULES.get(cid)
    if not rule:
        return clause, ""

    # Determine which date applies for this rule's basis
    relevant_date = ctx.event_date if (rule.basis == "event_date" and ctx.event_date) else ctx.as_of_date
    is_post_amendment = (relevant_date >= AMENDMENT_EFFECTIVE_DATE)

    # Special handling for brand-new clause §10.5.3A
    if rule.is_new_clause:
        if not is_post_amendment:
            # Pre-amendment: Clause did not exist!
            inactive_clause = Clause(
                clause_id=clause.clause_id,
                part_number=clause.part_number,
                part_title=clause.part_title,
                section_number=clause.section_number,
                section_title=clause.section_title,
                text=f"[INACTIVE BEFORE 1 MARCH 2026]: {rule.description}. (As of {relevant_date}, this provision did not exist).",
            )
            note = f"§{cid} did not exist prior to 1 March 2026."
            return inactive_clause, note
        else:
            note = f"§{cid} applies (effective 1 March 2026 under Amendment No. 2026-01)."
            return clause, note

    # Pre- vs Post-amendment resolution
    resolved_text = clause.text
    if is_post_amendment:
        for old_sub, new_sub in rule.text_replacements:
            resolved_text = resolved_text.replace(old_sub, new_sub)
        note = f"§{cid} resolved to POST-amendment version (effective 1 March 2026 via {rule.basis})."
    else:
        note = f"§{cid} resolved to PRE-amendment version (as of {relevant_date} via {rule.basis})."

    resolved_clause = Clause(
        clause_id=clause.clause_id,
        part_number=clause.part_number,
        part_title=clause.part_title,
        section_number=clause.section_number,
        section_title=clause.section_title,
        text=resolved_text,
    )

    return resolved_clause, note
