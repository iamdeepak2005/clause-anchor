"""
CLI entry point for clause-anchor.

Usage:
    python -m clause_anchor "What is the income threshold for a household of 3?"

Takes a plain-language question, retrieves relevant clauses, decides
whether to answer or refuse, and either generates a cited answer via
the Gemini API or outputs a refusal with a next step.
"""

import io
import sys

# Force UTF-8 output on Windows to handle section symbols and dashes
if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from clause_anchor.chunker import load_clauses
from clause_anchor.compose import compose_answer, format_refusal
from clause_anchor.config import GEMINI_API_KEY, POLICY_MANUAL_PATH, TOP_N_RESULTS
from clause_anchor.decide import decide
from clause_anchor.retriever import build_index


def main():
    # Get the question from command-line arguments
    if len(sys.argv) < 2:
        print("Usage: python -m clause_anchor \"<your question>\"")
        print("Example: python -m clause_anchor \"What is the income limit?\"")
        sys.exit(1)

    question = " ".join(sys.argv[1:])

    # Check the manual exists
    if not POLICY_MANUAL_PATH.exists():
        print(f"Error: policy manual not found at {POLICY_MANUAL_PATH}")
        print("Make sure data/policy-manual.md exists.")
        sys.exit(1)

    # Parse and index
    clauses = load_clauses(POLICY_MANUAL_PATH.parent)
    index = build_index(clauses)

    # Retrieve top matching clauses
    top_matches = index.query(question, top_n=TOP_N_RESULTS)

    # Decide: answer or refuse
    decision = decide(top_matches)

    # Output
    print()
    print(f"Question: {question}")
    print("=" * 70)

    if decision.should_answer:
        # Show contradiction warning if detected
        if decision.contradiction:
            c = decision.contradiction
            print()
            print("[!] CONTRADICTION DETECTED")
            print(f"    {c.description}")
            print()

        # Generate answer via Gemini
        if not GEMINI_API_KEY:
            print()
            print("[!] GEMINI_API_KEY not set -- showing retrieved clauses only.")
            print("    Set the key to get generated answers:")
            print("    PowerShell: $env:GEMINI_API_KEY = \"your-key\"")
            print()
            _print_clauses(decision)
        else:
            answer = compose_answer(question, decision)
            print()
            print(answer)
            print()
            print("-" * 70)
            print("Retrieved clauses (for verification):")
            _print_clauses(decision)
    else:
        # Refuse
        print()
        print(format_refusal(decision))

    print()


def _print_clauses(decision):
    """Print the retrieved clauses with scores for verification."""
    for rank, sc in enumerate(decision.clauses, 1):
        c = sc.clause
        print(f"  [{rank}] S{c.clause_id}  (score: {sc.score:.2f})")
        print(f"      Part {c.part_number}: {c.part_title} > {c.section_title}")


if __name__ == "__main__":
    main()
