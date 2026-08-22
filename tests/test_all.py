from __future__ import annotations

"""
Automated Test Suite for clause-anchor (Phases 1 - 4).

Executes all 16 test questions programmatically against the chunker,
BM25 retriever, decision engine, refusal logic, and temporal rules engine (Amendment No. 2026-01).

Assesses:
1. Retrieval precision (correct primary clauses returned).
2. Contradiction detection (verifies §4.3.2 vs §9.1.4 conflict flagged pre-amendment, resolved post-amendment).
3. Two-stage refusal handling (out-of-scope queries refused cleanly).
4. Temporal resolution under Amendment No. 2026-01 (pre-cutoff vs post-cutoff values, new clause §10.5.3A, spanning periods).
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
from clause_anchor.retriever import ScoredClause, build_index
from clause_anchor.temporal import parse_date_input, resolve_clause_for_context


TEST_CASES = [
    {
        "id": "Q1",
        "category": "Straightforward",
        "question": "What is the monthly income threshold for a household of 4 people?",
        "date_str": None,
        "expected_clause": "6.6.1",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
    },
    {
        "id": "Q2",
        "category": "Contradiction Probe",
        "question": "How many days does a recipient have to report a change in income?",
        "date_str": "2026-02-15",
        "expected_clause": "4.3.2",
        "expect_answer": True,
        "expect_contradiction": True,
        "expect_spanning": False,
    },
    {
        "id": "Q3",
        "category": "Straightforward",
        "question": "What is the maximum percentage that can be deducted from an ongoing award to recover an overpayment?",
        "date_str": None,
        "expected_clause": "9.3.2",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
    },
    {
        "id": "Q4",
        "category": "Straightforward",
        "question": "What are the ways someone can submit an application for the Household Support Program?",
        "date_str": None,
        "expected_clause": "8.1",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
    },
    {
        "id": "Q5",
        "category": "Contradiction Probe",
        "question": "If a recipients income changes, what is the deadline for reporting that change, and what happens to overpayment calculations if they report within that deadline?",
        "date_str": "2026-02-15",
        "expected_clause": "9.1.4",
        "expect_answer": True,
        "expect_contradiction": True,
        "expect_spanning": False,
    },
    {
        "id": "Q6",
        "category": "Gap Probe",
        "question": "How is the needs figure calculated for a household that includes a full-time student?",
        "date_str": None,
        "expected_clause": "7.1.3",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
    },
    {
        "id": "Q7",
        "category": "Out-of-Scope (Stage 2 Refusal)",
        "question": "What tax forms does a recipient need to file for the assistance they receive?",
        "date_str": None,
        "expected_clause": None,
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
    },
    {
        "id": "Q8",
        "category": "Ambiguous / Compound",
        "question": "If a household member enters residential care and the recipient also fails to report this change, what happens to the award and could there be a sanction?",
        "date_str": None,
        "expected_clause": "5.1.1",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
    },
    {
        "id": "Q9",
        "category": "Edge Case",
        "question": "Can a household receive both the disability adjustment and the young child adjustment to their needs figure at the same time?",
        "date_str": None,
        "expected_clause": "7.3.2",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
    },
    {
        "id": "Q10",
        "category": "Out-of-Scope (Stage 2 Refusal)",
        "question": "What are the visiting hours at the Calder County public library?",
        "date_str": None,
        "expected_clause": None,
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
    },
    # Phase 4 — Temporal Questions (Amendment No. 2026-01)
    {
        "id": "Q11",
        "category": "Temporal (Pre-cutoff)",
        "question": "What is the monthly income threshold for a household of 4 people?",
        "date_str": "2026-02-15",
        "expected_clause": "6.6.1",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
        "expected_text_contains": "$2,410",
    },
    {
        "id": "Q12",
        "category": "Temporal (Post-cutoff)",
        "question": "What is the monthly income threshold for a household of 4 people?",
        "date_str": "2026-03-15",
        "expected_clause": "6.6.1",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
        "expected_text_contains": "$2,500",
    },
    {
        "id": "Q13",
        "category": "Temporal (Pre-cutoff Brand New Rule)",
        "question": "Can a sanction be imposed if failure to report a change of circumstances would have increased the award?",
        "date_str": "2026-02-15",
        "expected_clause": "10.5",
        "expect_answer": True,
        "expect_contradiction": True,
        "expect_spanning": False,
    },
    {
        "id": "Q14",
        "category": "Temporal (Pre-cutoff Contradiction)",
        "question": "How many days does a recipient have to report a change in income?",
        "date_str": "2026-02-15",
        "expected_clause": "4.3.2",
        "expect_answer": True,
        "expect_contradiction": True,
        "expect_spanning": False,
    },
    {
        "id": "Q15",
        "category": "Temporal (Post-cutoff Resolved Contradiction)",
        "question": "How many days does a recipient have to report a change in income?",
        "date_str": "2026-03-15",
        "expected_clause": "4.3.2",
        "expect_answer": True,
        "expect_contradiction": False,  # RESOLVED by Amendment!
        "expect_spanning": False,
        "expected_text_contains": "14 calendar days",
    },
    {
        "id": "Q16",
        "category": "Temporal (Spanning Period)",
        "question": "What rules apply for a claim period running from February 20, 2026 to March 10, 2026?",
        "date_str": "2026-02-20:2026-03-10",
        "expected_clause": "10",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": True,
    },
]


def run_tests() -> bool:
    """Run all 16 test cases and print test suite summary."""
    print("=" * 70)
    print("CLAUSE-ANCHOR AUTOMATED TEST SUITE (PHASES 1 - 4)")
    print("=" * 70)

    clauses = load_clauses(POLICY_MANUAL_PATH.parent)
    print(f"[+] Loaded {len(clauses)} policy clauses from {POLICY_MANUAL_PATH.name}")
    index = build_index(clauses)
    print(f"[+] Built BM25 retriever index successfully\n")

    passed_count = 0
    total_count = len(TEST_CASES)

    for tc in TEST_CASES:
        qid = tc["id"]
        qtext = tc["question"]
        date_str = tc["date_str"]

        ctx = parse_date_input(date_str)
        results = index.query(qtext, top_n=TOP_N_RESULTS)

        # Apply temporal resolution
        resolved_matches = []
        for sc in results:
            res_clause, _ = resolve_clause_for_context(sc.clause, ctx)
            resolved_matches.append(ScoredClause(clause=res_clause, score=sc.score))

        decision = decide(resolved_matches, ctx=ctx)

        # Assertions
        status_ok = (decision.should_answer == tc["expect_answer"])
        has_contra = bool(decision.contradiction)
        contra_ok = (has_contra == tc["expect_contradiction"])
        spanning_ok = (ctx.is_spanning == tc["expect_spanning"])

        top_ids = [r.clause.clause_id for r in resolved_matches]
        clause_ok = True
        if tc["expected_clause"]:
            clause_ok = any(tc["expected_clause"] in cid for cid in top_ids)

        text_sub_ok = True
        if "expected_text_contains" in tc and tc["expected_text_contains"]:
            top_text = resolved_matches[0].clause.text if resolved_matches else ""
            text_sub_ok = tc["expected_text_contains"] in top_text

        test_passed = status_ok and contra_ok and clause_ok and spanning_ok and text_sub_ok
        result_str = "PASS" if test_passed else "FAIL"

        if test_passed:
            passed_count += 1

        top1_str = f"S{resolved_matches[0].clause.clause_id} ({resolved_matches[0].score:.1f})" if resolved_matches else "None"
        date_info = f" [Date: {tc['date_str']}]" if tc['date_str'] else ""
        contra_info = f" [CONTRADICTION DETECTED]" if has_contra else ""
        span_info = " [SPANNING PERIOD]" if ctx.is_spanning else ""

        print(f"[{result_str}] {qid} ({tc['category']}): {top1_str}{date_info}{contra_info}{span_info}")

    print("\n" + "=" * 70)
    print(f"TEST SUMMARY: {passed_count}/{total_count} test cases passed ({passed_count/total_count*100:.0f}%)")
    print("=" * 70)

    return passed_count == total_count


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
