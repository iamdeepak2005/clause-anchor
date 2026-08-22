"""
CLI entry point for clause-anchor.

Usage:
    python -m clause_anchor "What is the monthly income threshold for a household of 4?"
    python -m clause_anchor "What is the monthly income threshold for a household of 4?" --date 2026-02-15
    python -m clause_anchor "What is the monthly income threshold for a household of 4?" --date 2026-03-15
    python -m clause_anchor "What is the award amount?" --date 2026-02-20:2026-03-10

Takes a plain-language question and optional claim/as-of date, retrieves relevant clauses,
resolves applicable rule versions under Amendment No. 2026-01, decides whether to answer or refuse,
and generates a cited answer via Gemini 3.6 Flash.
"""

import argparse
import io
import sys

# Force UTF-8 output on Windows to handle section symbols and dashes
if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from clause_anchor.chunker import load_clauses
from clause_anchor.compose import compose_answer, format_refusal
from clause_anchor.config import GEMINI_API_KEY, POLICY_MANUAL_PATH, TOP_N_RESULTS
from clause_anchor.decide import decide
from clause_anchor.retriever import ScoredClause, build_index
from clause_anchor.temporal import parse_date_input, resolve_clause_for_context


def main():
    parser = argparse.ArgumentParser(description="Clause-Anchor Policy Manual Assistant")
    parser.add_argument("question", nargs="+", help="The policy question to ask")
    parser.add_argument(
        "--date", "-d",
        default=None,
        help="As-of or claim date (e.g. 2026-02-15, 2026-03-15, or range 2026-02-20:2026-03-10)",
    )
    args = parser.parse_args()

    question = " ".join(args.question)
    date_str = args.date

    # Parse date context
    ctx = parse_date_input(date_str)

    # Check manual path
    if not POLICY_MANUAL_PATH.exists():
        print(f"Error: policy manual not found at {POLICY_MANUAL_PATH}")
        sys.exit(1)

    # Load manual & index
    clauses = load_clauses(POLICY_MANUAL_PATH.parent)
    index = build_index(clauses)

    # Retrieve top matches
    top_matches = index.query(question, top_n=TOP_N_RESULTS)

    # Temporal resolution lookup step
    # For any retrieved clause touched by Amendment No. 2026-01, resolve the version
    resolved_matches: list[ScoredClause] = []
    resolution_notes: list[str] = []

    for sc in top_matches:
        res_clause, note = resolve_clause_for_context(sc.clause, ctx)
        resolved_matches.append(ScoredClause(clause=res_clause, score=sc.score))
        if note:
            resolution_notes.append(note)

    # Decide using resolved clauses and date context
    decision = decide(resolved_matches, ctx=ctx)

    # Output formatting
    print()
    print(f"Question: {question}")

    if not date_str:
        print(f"[info] Claim date not specified. Defaulting to today ({ctx.as_of_date}).")
    else:
        print(f"[info] Claim / As-of date: {ctx.as_of_date}")

    if ctx.is_spanning:
        print()
        print("[!] SPANNING CLAIM PERIOD DETECTED")
        print(f"    Claim spans 1 March 2026 cutoff ({ctx.span_start} to {ctx.span_end}).")
        print("    Under §5.3 of Amendment No. 2026-01, awards are apportioned under §7.4.3;")
        print("    both pre-amendment and post-amendment figures apply for their respective days.")

    print("=" * 70)

    if decision.should_answer:
        if decision.contradiction:
            c = decision.contradiction
            print()
            print("[!] CONTRADICTION DETECTED")
            print(f"    {c.description}")
            print()

        if not GEMINI_API_KEY:
            print()
            print("[!] GEMINI_API_KEY not set -- showing retrieved clauses only.")
            print()
            _print_clauses(decision)
        else:
            answer = compose_answer(question, decision)
            print()
            print(answer)
            print()
            print("-" * 70)
            print("Retrieved & Resolved Clauses:")
            _print_clauses(decision)
    else:
        print()
        print(format_refusal(decision))

    print()


def _print_clauses(decision):
    """Print the retrieved & resolved clauses with scores for verification."""
    for rank, sc in enumerate(decision.clauses, 1):
        c = sc.clause
        print(f"  [{rank}] S{c.clause_id}  (score: {sc.score:.2f})")
        print(f"      Part {c.part_number}: {c.part_title} > {c.section_title}")


if __name__ == "__main__":
    main()
