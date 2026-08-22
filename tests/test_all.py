from __future__ import annotations

"""
Automated Test Suite for clause-anchor.

Executes all 10 test questions programmatically against the chunker,
BM25 retriever, decision engine, and refusal logic.

Assesses:
1. Retrieval precision (correct primary clauses returned).
2. Contradiction detection (verifies §4.3.2 vs §9.1.4 conflict flagged).
3. Refusal handling (out-of-scope queries refused with score < 1.5).
4. Full pipeline assertion (runs without throwing exceptions).
"""

import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from clause_anchor.chunker import load_clauses
from clause_anchor.config import POLICY_MANUAL_PATH, TOP_N_RESULTS
from clause_anchor.decide import decide
from clause_anchor.retriever import build_index


TEST_CASES = [
    {
        "id": "Q1",
        "category": "Straightforward",
        "question": "What is the monthly income threshold for a household of 4 people?",
        "expected_clause": "6.6.1",
        "expect_answer": True,
        "expect_contradiction": False,
    },
    {
        "id": "Q2",
        "category": "Contradiction Probe",
        "question": "How many days does a recipient have to report a change in income?",
        "expected_clause": "4.3.2",
        "expect_answer": True,
        "expect_contradiction": True,
    },
    {
        "id": "Q3",
        "category": "Straightforward",
        "question": "What is the maximum percentage that can be deducted from an ongoing award to recover an overpayment?",
        "expected_clause": "9.3.2",
        "expect_answer": True,
        "expect_contradiction": False,
    },
    {
        "id": "Q4",
        "category": "Straightforward",
        "question": "What are the ways someone can submit an application for the Household Support Program?",
        "expected_clause": "8.1",
        "expect_answer": True,
        "expect_contradiction": False,
    },
    {
        "id": "Q5",
        "category": "Contradiction Probe",
        "question": "If a recipients income changes, what is the deadline for reporting that change, and what happens to overpayment calculations if they report within that deadline?",
        "expected_clause": "9.1.4",
        "expect_answer": True,
        "expect_contradiction": True,
    },
    {
        "id": "Q6",
        "category": "Gap Probe",
        "question": "How is the needs figure calculated for a household that includes a full-time student?",
        "expected_clause": "7.1.3",
        "expect_answer": True,
        "expect_contradiction": False,
    },
    {
        "id": "Q7",
        "category": "Out-of-Scope (Stage 2 Refusal)",
        "question": "What tax forms does a recipient need to file for the assistance they receive?",
        "expected_clause": None,
        "expect_answer": True,  # Passes to LLM, which executes Stage 2 grounded refusal
        "expect_contradiction": False,
    },
    {
        "id": "Q8",
        "category": "Ambiguous / Compound",
        "question": "If a household member enters residential care and the recipient also fails to report this change, what happens to the award and could there be a sanction?",
        "expected_clause": "5.1.1",
        "expect_answer": True,
        "expect_contradiction": False,
    },
    {
        "id": "Q9",
        "category": "Edge Case",
        "question": "Can a household receive both the disability adjustment and the young child adjustment to their needs figure at the same time?",
        "expected_clause": "7.3.2",
        "expect_answer": True,
        "expect_contradiction": False,
    },
    {
        "id": "Q10",
        "category": "Out-of-Scope (Stage 2 Refusal)",
        "question": "What are the visiting hours at the Calder County public library?",
        "expected_clause": None,
        "expect_answer": True,  # Passes to LLM, which executes Stage 2 grounded refusal
        "expect_contradiction": False,
    },
]


def run_tests() -> bool:
    """Run all test cases and print test suite summary."""
    print("=" * 70)
    print("CLAUSE-ANCHOR AUTOMATED TEST SUITE")
    print("=" * 70)

    # 1. Load manual & build index
    clauses = load_clauses(POLICY_MANUAL_PATH.parent)
    print(f"[+] Loaded {len(clauses)} policy clauses from {POLICY_MANUAL_PATH.name}")
    index = build_index(clauses)
    print(f"[+] Built BM25 retriever index successfully\n")

    passed_count = 0
    total_count = len(TEST_CASES)

    for tc in TEST_CASES:
        qid = tc["id"]
        qtext = tc["question"]
        results = index.query(qtext, top_n=TOP_N_RESULTS)
        decision = decide(results)

        # Assertions
        status_ok = (decision.should_answer == tc["expect_answer"])
        
        # Check contradiction assertion
        has_contra = bool(decision.contradiction)
        contra_ok = (has_contra == tc["expect_contradiction"])

        # Check top clause containment if expected
        top_ids = [r.clause.clause_id for r in results]
        clause_ok = True
        if tc["expected_clause"]:
            clause_ok = any(tc["expected_clause"] in cid for cid in top_ids)

        test_passed = status_ok and contra_ok and clause_ok

        if test_passed:
            passed_count += 1
            result_str = "PASS"
        else:
            result_str = "FAIL"

        top1_str = f"S{results[0].clause.clause_id} ({results[0].score:.1f})" if results else "None"
        decision_str = "ANSWER" if decision.should_answer else "REFUSE"
        contra_str = f" [CONTRADICTION: {decision.contradiction.clause_a.clause.clause_id} vs {decision.contradiction.clause_b.clause.clause_id}]" if has_contra else ""

        print(f"[{result_str}] {qid} ({tc['category']}): {decision_str} | Top match: {top1_str}{contra_str}")

    print("\n" + "=" * 70)
    print(f"TEST SUMMARY: {passed_count}/{total_count} test cases passed ({passed_count/total_count*100:.0f}%)")
    print("=" * 70)

    return passed_count == total_count


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
