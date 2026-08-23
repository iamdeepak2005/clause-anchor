# Evaluation Questions & Verification Suite

This document specifies the **20-question evaluation benchmark** (Q1–Q20) used to validate the accuracy, refusal reliability, temporal policy resolution, sentence attribution verification, and diagnostic counterfactual reporting of **`clause-anchor`**.

---

## 🎯 Verification Categories & Objectives

1. **Straightforward Policy Queries (Q1, Q3, Q4)**: Verifies exact clause retrieval, section numbers (`§N.M.P`), and accurate numerical values.
2. **Contradiction Probes (Q2, Q5)**: Tests detection of internal policy conflicts (e.g. §4.3.2 [10 days] vs §9.1.4 [30 days]).
3. **Gap & Edge Case Probes (Q6, Q8, Q9)**: Verifies handling of unstated policy rules without hallucinations.
4. **Out-of-Scope Refusal Safety (Q7, Q10)**: Verifies Stage 1 and Stage 2 refusal gates when questions fall outside manual scope.
5. **Temporal Resolution Suite (Q11–Q16)**: Verifies dynamic resolution of **Amendment No. 2026-01** (effective 1 March 2026).
6. **Phase 6 Diagnostic Engine & Sentence Attribution (Q17–Q20)**: Verifies sentence-level term matching, `PARTIALLY_SUPPORTED` detection, diagnostic counterfactual generation, Stage 1 refusal logging, and audit table rendering.

---

### Phase 6 Benchmark Question Specifications (Q17–Q20)

#### Q17: Sentence Attribution & Partial Support Firewall
- **Question:** `"Sentence Attribution Firewall Validation"`
- **Expected Behavior:** Verifies deterministic sentence-level firewall (`verify_sentence_grounding`). Labels valid claims as `VERIFIED_GROUNDED`, unmatching terms as `UNVERIFIED_GROUNDED`, and ungrounded statements as `UNGROUNDED`, triggering `PARTIALLY_SUPPORTED` overall status.
- **Mechanism:** Deterministic regex/term-matching sentence attribution firewall.
- **Status:** **PASS**

---

#### Q18: Diagnostic Counterfactual Gap Generation
- **Question:** `"How is the needs figure calculated for a household that includes a full-time student?"`
- **Expected Behavior:** Near-miss clauses §7.1.3 and §5.4 produce a non-empty `GapDiagnosis` object explaining the exact policy gap and generating a hypothetical resolving provision.
- **Mechanism:** Counterfactual diagnostic refusal generator (`diagnose_gap`).
- **Status:** **PASS**

---

#### Q19: Stage 1 Diagnostic Refusal Logging
- **Question:** `"What is the stock price of Apple Inc.?"`
- **Expected Behavior:** Triggers Stage 1 refusal (`Score < 1.5`), generates counterfactual diagnosis, and logs entry to `gap_register.jsonl`.
- **Mechanism:** Stage 1 score threshold refusal & automatic register logger.
- **Status:** **PASS**

---

#### Q20: Policy Gap Register Audit Report
- **Question:** `"Policy Gap Register Audit Validation"`
- **Expected Behavior:** Verifies `--gap-report` CLI handler and `summarize_register()` output. Reads `gap_register.jsonl` and formats a Rich audit table.
- **Mechanism:** Gap register reader & Rich table formatter.
- **Status:** **PASS**

---

## 🏆 Complete Benchmark Results Table (20/20 - 100% PASS)

| ID | Category | Claim Date | Key Citation | Primary System Action | Benchmark Result |
|:---|:---|:---|:---|:---|:---|
| **Q1** | Straightforward | Today | §6.6.1 | Grounded Answer ($2,410 or $2,500) | **PASS** |
| **Q2** | Contradiction Probe | 2026-02-15 | §4.3.2 / §9.1.4 | Pre-amendment Contradiction Warning | **PASS** |
| **Q3** | Straightforward | Today | §9.3.2 / §9.6 | Grounded Multi-Clause Answer | **PASS** |
| **Q4** | Straightforward | Today | §8.1.1 | Grounded Answer | **PASS** |
| **Q5** | Contradiction Probe | 2026-02-15 | §4.3.2 / §9.1.4 | Pre-amendment Contradiction Warning | **PASS** |
| **Q6** | Gap Probe | Today | §7.1.3 / §5.4 | Grounded Gap Warning Notice | **PASS** |
| **Q7** | Out-of-Scope (Stage 2) | Today | S1.4.2 | Stage 2 Structured Refusal | **PASS** |
| **Q8** | Ambiguous Synthesis | Today | §4.2, §5.1, §4.3.2 | Multi-Clause Grounded Answer | **PASS** |
| **Q9** | Edge Case Gap | Today | §7.3.1 / §7.3.2 | Grounded Stacking Gap Notice | **PASS** |
| **Q10** | Out-of-Scope (Stage 2) | Today | §3.2.1 | Stage 2 Refusal (`Calder County` match) | **PASS** |
| **Q11** | Temporal Pre-Cutoff | 2026-02-15 | §6.6.1 | Returns Pre-Amendment Figure ($2,410) | **PASS** |
| **Q12** | Temporal Post-Cutoff | 2026-03-15 | §6.6.1 | Returns Post-Amendment Figure ($2,500) | **PASS** |
| **Q13** | Brand-New Clause | 2026-02-15 | §10.5.3A | Flags Clause Inactive Pre-Cutoff | **PASS** |
| **Q14** | Pre-Cutoff Contradiction | 2026-02-15 | §4.3.2 / §9.1.4 | Contradiction Flagged | **PASS** |
| **Q15** | Post-Cutoff Contradiction | 2026-03-15 | §4.3.2 / §9.1.4 | Contradiction Suppressed / Resolved | **PASS** |
| **Q16** | Spanning Claim Period | 2026-02-20:2026-03-10 | §10.5.2 / §7.4.3 | Spanning Period Apportionment Warning | **PASS** |
| **Q17** | Sentence Verification | Today | §1.1.1 | Deterministic Sentence Verification & Partial Support | **PASS** |
| **Q18** | Diagnostic Refusal Gap | Today | §7.1.3 / §5.4 | Diagnostic Counterfactual Gap (`diagnose_gap`) | **PASS** |
| **Q19** | Stage 1 Refusal Logger | Today | None | Stage 1 Refusal & Register Logger | **PASS** |
| **Q20** | Policy Gap Audit Report | Today | Various | Policy Gap Register Audit Table (`--gap-report`) | **PASS** |
