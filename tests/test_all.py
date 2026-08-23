from __future__ import annotations

"""
Automated Test Suite for clause-anchor (Phases 1 - 6).

Executes all 25 test questions programmatically against:
1. Chunker & BM25 retriever precision.
2. Contradiction detection engine (§4.3.2 vs §9.1.4).
3. Two-stage refusal handling.
4. Temporal resolution engine (Amendment No. 2026-01).
5. Phase 6: Sentence-level attribution, verification firewall, PARTIALLY_SUPPORTED status, and Diagnostic Refusal Engine (gap_diagnosis + gap_register).
"""

import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from clause_anchor.chunker import load_clauses
from clause_anchor.compose import compose_answer, verify_sentence_grounding, SentenceAttribution
from clause_anchor.config import POLICY_MANUAL_PATH, TOP_N_RESULTS
from clause_anchor.decide import decide
from clause_anchor.gap_diagnosis import diagnose_gap, GapDiagnosis
from clause_anchor.gap_register import get_gap_entries, log_gap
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
        "expect_contradiction": False,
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
    # Phase 6 — Diagnostic & Attribution Questions (Q17 - Q20)
    {
        "id": "Q17",
        "category": "Sentence Verification & Partial Support",
        "question": "Sentence Attribution Firewall Validation",
        "date_str": None,
        "expected_clause": None,
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
        "custom_test": "q17_sentence_verification",
    },
    {
        "id": "Q18",
        "category": "Diagnostic Counterfactual Gap",
        "question": "How is the needs figure calculated for a household that includes a full-time student?",
        "date_str": None,
        "expected_clause": "7.1.3",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
        "custom_test": "q18_student_gap_diagnosis",
    },
    {
        "id": "Q19",
        "category": "Stage 1 Diagnostic Refusal Logging",
        "question": "What is the stock price of Apple Inc.?",
        "date_str": None,
        "expected_clause": None,
        "expect_answer": False,
        "expect_contradiction": False,
        "expect_spanning": False,
        "custom_test": "q19_stage1_refusal_logging",
    },
    {
        "id": "Q20",
        "category": "Policy Gap Register Audit Report",
        "question": "Policy Gap Register Audit Validation",
        "date_str": None,
        "expected_clause": None,
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
        "custom_test": "q20_gap_register_audit",
    },
    # Additional Hard Checking Benchmark Suite (Q21 - Q25)
    {
        "id": "Q21",
        "category": "Temporal Boundary (Pre-March 1 Last Day)",
        "question": "How much is the first earnings disregard per month from employment for a household under 6.4.1?",
        "date_str": "2026-02-28",
        "expected_clause": "6.4.1",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
        "expected_text_contains": "$120 per month",
    },
    {
        "id": "Q22",
        "category": "Multi-Clause Overpayment Deduction Limit",
        "question": "What is the maximum percentage that can be deducted from an ongoing award to recover an overpayment?",
        "date_str": "2026-03-15",
        "expected_clause": "9.3.2",
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
    },
    {
        "id": "Q23",
        "category": "Off-Topic Refusal Diagnostic Alignment",
        "question": "How do I request structural roof repair for a municipal housing unit?",
        "date_str": None,
        "expected_clause": None,
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
        "custom_test": "q23_housing_gap_diagnosis",
    },
    {
        "id": "Q24",
        "category": "Firewall Number Mismatch Override",
        "question": "Sentence Grounding Number Mismatch Override Validation",
        "date_str": None,
        "expected_clause": None,
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
        "custom_test": "q24_sentence_number_mismatch",
    },
    {
        "id": "Q25",
        "category": "Policy Gap Register Persistence Integrity",
        "question": "Policy Gap Register Persistence Validation",
        "date_str": None,
        "expected_clause": None,
        "expect_answer": True,
        "expect_contradiction": False,
        "expect_spanning": False,
        "custom_test": "q25_register_persistence",
    },
]


def run_tests() -> bool:
    """Run all 25 test cases and print test suite summary."""
    print("=" * 70)
    print("CLAUSE-ANCHOR AUTOMATED TEST SUITE (25 HARD EVALUATION BENCHMARKS)")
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

        resolved_matches = []
        for sc in results:
            res_clause, _ = resolve_clause_for_context(sc.clause, ctx)
            resolved_matches.append(ScoredClause(clause=res_clause, score=sc.score))

        decision = decide(resolved_matches, ctx=ctx, question=qtext)

        test_passed = True

        # Custom assertions for Phase 6 & Hard Checking (Q17-Q25)
        if tc.get("custom_test") == "q17_sentence_verification":
            sample_clause = clauses[0]
            valid_attr = verify_sentence_grounding(
                text=f"Under §{sample_clause.clause_id}, eligibility rules apply.",
                clause_ids=[f"§{sample_clause.clause_id}"],
                claims_grounded=True,
                retrieved_clauses=[sample_clause]
            )
            fake_attr = verify_sentence_grounding(
                text="The system awards a bonus of $99,999 to all residents.",
                clause_ids=[f"§{sample_clause.clause_id}"],
                claims_grounded=True,
                retrieved_clauses=[sample_clause]
            )
            ungrounded_attr = verify_sentence_grounding(
                text="General ungrounded sentence without citations.",
                clause_ids=[],
                claims_grounded=False,
                retrieved_clauses=[sample_clause]
            )
            test_passed = (
                valid_attr.verification_status == "VERIFIED_GROUNDED" and
                fake_attr.verification_status == "UNVERIFIED_GROUNDED" and
                ungrounded_attr.verification_status == "UNGROUNDED"
            )

        elif tc.get("custom_test") == "q18_student_gap_diagnosis":
            near_misses = [sc.clause for sc in resolved_matches]
            diag = diagnose_gap(qtext, near_misses, date_str)
            test_passed = bool(diag.closest_clause_id) and bool(diag.hypothetical_resolving_clause)

        elif tc.get("custom_test") == "q19_stage1_refusal_logging":
            test_passed = (not decision.should_answer) and (decision.gap_diagnosis is not None)

        elif tc.get("custom_test") == "q20_gap_register_audit":
            entries = get_gap_entries()
            test_passed = len(entries) >= 1

        elif tc.get("custom_test") == "q23_housing_gap_diagnosis":
            near_misses = [sc.clause for sc in resolved_matches]
            diag = diagnose_gap(qtext, near_misses, date_str)
            test_passed = bool(diag.closest_clause_id) and len(diag.gap_description) > 5

        elif tc.get("custom_test") == "q24_sentence_number_mismatch":
            sample_clause = clauses[0]
            mismatch_attr = verify_sentence_grounding(
                text=f"Under §{sample_clause.clause_id}, the allowance is $888,888 per month.",
                clause_ids=[f"§{sample_clause.clause_id}"],
                claims_grounded=True,
                retrieved_clauses=[sample_clause]
            )
            test_passed = (
                mismatch_attr.verification_status == "UNVERIFIED_GROUNDED" and
                bool(mismatch_attr.unverified_reason) and
                "888" in mismatch_attr.unverified_reason
            )

        elif tc.get("custom_test") == "q25_register_persistence":
            dummy_diag = GapDiagnosis("§9.9.9", "Test Topic", "Test Gap", "Test Clause")
            logged = log_gap("Unit Test Question Q25", dummy_diag, "2026-08-23")
            entries = get_gap_entries()
            test_passed = any(e.get("question") == "Unit Test Question Q25" for e in entries)

        else:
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
                text_sub_ok = any(tc["expected_text_contains"] in r.clause.text for r in resolved_matches)

            test_passed = status_ok and contra_ok and clause_ok and spanning_ok and text_sub_ok

        result_str = "PASS" if test_passed else "FAIL"
        if test_passed:
            passed_count += 1

        top1_str = f"S{resolved_matches[0].clause.clause_id} ({resolved_matches[0].score:.1f})" if resolved_matches else "None"
        date_info = f" [Date: {tc['date_str']}]" if tc['date_str'] else ""
        contra_info = f" [CONTRADICTION DETECTED]" if bool(decision.contradiction) else ""
        span_info = " [SPANNING PERIOD]" if ctx.is_spanning else ""

        print(f"[{result_str}] {qid} ({tc['category']}): {top1_str}{date_info}{contra_info}{span_info}")

    print("\n" + "=" * 70)
    print(f"BASE BENCHMARK SUMMARY: {passed_count}/{total_count} test cases passed ({passed_count/total_count*100:.0f}%)")
    print("=" * 70 + "\n")

    # Run Adversarial & Failure Injection Test Suite (Q26 - Q35)
    from tests.test_adversarial import run_adversarial_tests
    adv_success = run_adversarial_tests()

    total_accumulated = total_count + 10
    total_passed = passed_count + (10 if adv_success else 0)

    print("\n" + "=" * 70)
    print(f"TOTAL ACCUMULATED SUITE: {total_passed}/{total_accumulated} test cases passed ({total_passed/total_accumulated*100:.0f}%)")
    print("=" * 70)

    return (passed_count == total_count) and adv_success


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
