"""
CLI entry point for clause-anchor.

Usage:
    python -m clause_anchor "What is the income threshold for a household of 3?"

This phase: prints the top matching clauses and their BM25 scores.
Phase 2 will add answer generation and refusal logic.
"""

import sys

from clause_anchor.chunker import load_clauses
from clause_anchor.config import POLICY_MANUAL_PATH, TOP_N_RESULTS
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
    print(f"Loading policy manual from {POLICY_MANUAL_PATH}...")
    clauses = load_clauses(POLICY_MANUAL_PATH.parent)
    print(f"Parsed {len(clauses)} clauses.")
    print()

    index = build_index(clauses)
    results = index.query(question, top_n=TOP_N_RESULTS)

    # Display results
    print(f"Question: {question}")
    print(f"Top {len(results)} matching clauses:")
    print("=" * 70)

    for rank, result in enumerate(results, 1):
        c = result.clause
        print(f"\n  [{rank}] §{c.clause_id}  (score: {result.score:.2f})")
        print(f"      Part {c.part_number}: {c.part_title}")
        print(f"      Section {c.section_number}: {c.section_title}")
        print(f"      ---")
        # Show the clause text, indented
        for line in c.text.split("\n"):
            if line.strip():
                print(f"      {line.strip()}")

    print()
    print("=" * 70)
    print("(Phase 1: retrieval only — answer generation comes in Phase 2)")


if __name__ == "__main__":
    main()
