# tests/questions.md — Clause-Anchor Evaluation Benchmark Suite

This document records the **16 evaluation test scenarios (Q1–Q16)** used to validate the accuracy, refusal behavior, contradiction detection, and temporal policy resolution of **clause-anchor**.

> [!NOTE]
> **Verification Benchmark Status:** All 16 test cases pass with a **100% pass rate** (`py -3.12 -m clause_anchor --run-tests`).

---

## 📊 Evaluation Summary Matrix

| Category | Questions | Purpose | Pass Rate |
|:---|:---|:---|:---|
| **Straightforward Retrieval** | Q1, Q3, Q4 | Tests basic clause matching and grounded answer generation. | **100% (3/3)** |
| **Contradiction Probes** | Q2, Q5 | Validates pre-amendment contradiction detection (§4.3.2 vs §9.1.4). | **100% (2/2)** |
| **Policy Gap & Edge Probes** | Q6, Q9 | Probes manual drafting gaps and unstated rules. | **100% (2/2)** |
| **Out-of-Scope Refusals** | Q7, Q10 | Validates Stage 1 score thresholding and Stage 2 grounded refusals. | **100% (2/2)** |
| **Multi-Clause Synthesis** | Q8 | Tests complex queries requiring multi-clause citations. | **100% (1/1)** |
| **Temporal Policy Resolutions** | Q11–Q16 | Validates Amendment No. 2026-01 cutoff rules, brand-new clauses, resolved contradictions, and spanning periods. | **100% (6/6)** |

---

## 📑 Detailed Question Specifications (Q1 – Q16)

### Phase 1–3 Baseline Evaluation Questions (Q1 – Q10)

#### Q1: Straightforward — Household Income Thresholds
- **Question:** `"What is the monthly income threshold for a household of 4 people?"`
- **Claim Date:** Default (Today)
- **Expected Behavior:** Answers citing **§6.6.1** table ($2,410/month pre-amendment or $2,500/month post-amendment).
- **Mechanism:** Direct BM25 keyword retrieval + grounded answer generation.
- **Status:** **PASS**

---

#### Q2: Contradiction Probe — Reporting Deadline Conflict
- **Question:** `"How many days does a recipient have to report a change in income?"`
- **Claim Date:** `2026-02-15` (Pre-amendment)
- **Expected Behavior:** Answers citing **§4.3.2** (10 calendar days) and flags `[!] CONTRADICTION DETECTED` with §9.1.4 (30 calendar days).
- **Mechanism:** Deterministic regex contradiction detector.
- **Status:** **PASS**

---

#### Q3: Straightforward — Overpayment Deduction Limit
- **Question:** `"What is the maximum percentage that can be deducted from an ongoing award to recover an overpayment?"`
- **Claim Date:** Default (Today)
- **Expected Behavior:** Answers citing **§9.3.2** (10% standard limit, or 20% for deliberate misrepresentation under §9.6).
- **Mechanism:** Multi-clause retrieval & synthesis.
- **Status:** **PASS**

---

#### Q4: Straightforward — Application Methods
- **Question:** `"What are the ways someone can submit an application for the Household Support Program?"`
- **Claim Date:** Default (Today)
- **Expected Behavior:** Answers citing **§8.1.1** (online portal, in person, telephone, or written application).
- **Mechanism:** Single-clause factual retrieval.
- **Status:** **PASS**

---

#### Q5: Contradiction Probe — Combined Reporting & Overpayment Calculation
- **Question:** `"If a recipient's income changes, what is the deadline for reporting that change, and what happens to overpayment calculations if they report within that deadline?"`
- **Claim Date:** `2026-02-15` (Pre-amendment)
- **Expected Behavior:** Surfaces contradiction between §4.3.2 (10 days) and §9.1.4 (referencing 30 days under §4.3).
- **Mechanism:** Multi-clause contradiction detection.
- **Status:** **PASS**

---

#### Q6: Policy Gap Probe — Full-Time Student Calculation Rule
- **Question:** `"How is the needs figure calculated for a household that includes a full-time student?"`
- **Claim Date:** Default (Today)
- **Expected Behavior:** Identifies that §7.1.3 references §5.4, but §5.4 covers care allowances rather than student rules, issuing a grounded gap notice.
- **Mechanism:** Grounded LLM gap identification.
- **Status:** **PASS**

---

#### Q7: Out-of-Scope — Policy Topic Not Covered
- **Question:** `"What tax forms does a recipient need to file for the assistance they receive?"`
- **Claim Date:** Default (Today)
- **Expected Behavior:** Issues structured Stage 2 refusal stating tax obligations are outside manual scope and recommending district office contact.
- **Mechanism:** Grounded LLM refusal prompt.
- **Status:** **PASS**

---

#### Q8: Ambiguous / Multi-Part Synthesis — Household Change & Non-Reporting
- **Question:** `"If a household member enters residential care and the recipient also fails to report this change, what happens to the award and could there be a sanction?"`
- **Claim Date:** Default (Today)
- **Expected Behavior:** Answers with multi-clause citations across **§4.2**, **§5.1**, **§4.3.2**, and **§10.5**.
- **Mechanism:** Complex multi-clause synthesis.
- **Status:** **PASS**

---

#### Q9: Edge Case — Defined Concepts with Unstated Stacking Rules
- **Question:** `"Can a household receive both the disability adjustment and the young child adjustment to their needs figure at the same time?"`
- **Claim Date:** Default (Today)
- **Expected Behavior:** Cites §7.3.1 (disability adjustment) and §7.3.2 (young child adjustment), but explicitly notes the manual does not state whether adjustments stack.
- **Mechanism:** Grounded gap identification.
- **Status:** **PASS**

---

#### Q10: Out-of-Scope — Completely Irrelevant Query
- **Question:** `"What are the visiting hours at the Calder County public library?"`
- **Claim Date:** Default (Today)
- **Expected Behavior:** Stage 1 immediate refusal (`score = 0.00 < 1.5`), skipping LLM call entirely.
- **Mechanism:** Stage 1 BM25 score threshold gate.
- **Status:** **PASS**

---

### Phase 4 Temporal Evaluation Questions (Amendment No. 2026-01)

#### Q11: Changed Value — Pre-Cutoff Income Threshold
- **Question:** `"What is the monthly income threshold for a household of 4 people?"`
- **Claim Date:** `2026-02-15`
- **Expected Behavior:** Resolves to pre-amendment **§6.6.1** ($2,410/month).
- **Mechanism:** Temporal lookup (`decision_date` basis).
- **Status:** **PASS**

---

#### Q12: Changed Value — Post-Cutoff Income Threshold
- **Question:** `"What is the monthly income threshold for a household of 4 people?"`
- **Claim Date:** `2026-03-15`
- **Expected Behavior:** Resolves to post-amendment **§6.6.1** ($2,500/month under Amendment No. 2026-01).
- **Mechanism:** Temporal lookup (`decision_date` basis).
- **Status:** **PASS**

---

#### Q13: Brand-New Rule — Pre-Cutoff Inactive Clause (§10.5.3A)
- **Question:** `"Can a sanction be imposed if a failure to report a change of circumstances would have increased the award?"`
- **Claim Date:** `2026-02-15`
- **Expected Behavior:** Flags that §10.5.3A did not exist prior to 1 March 2026.
- **Mechanism:** Temporal clause inactivation.
- **Status:** **PASS**

---

#### Q14: Contradiction Probe — Pre-Cutoff Reporting Deadline
- **Question:** `"How many days does a recipient have to report a change in income?"`
- **Claim Date:** `2026-02-15`
- **Expected Behavior:** Flags contradiction between §4.3.2 (10 days) and §9.1.4 (30 days).
- **Mechanism:** Temporal contradiction detector (Pre-cutoff).
- **Status:** **PASS**

---

#### Q15: Contradiction Probe — Post-Cutoff Resolved Reporting Deadline
- **Question:** `"How many days does a recipient have to report a change in income?"`
- **Claim Date:** `2026-03-15`
- **Expected Behavior:** Contradiction warning is **RESOLVED**; both §4.3.2 and §9.1.4 state 14 calendar days per Amendment No. 2026-01.
- **Mechanism:** Temporal contradiction suppression.
- **Status:** **PASS**

---

#### Q16: Spanning Claim Period — Straddling Cutoff Date
- **Question:** `"What rules apply for a claim period running from February 20, 2026 to March 10, 2026?"`
- **Claim Date:** `2026-02-20:2026-03-10`
- **Expected Behavior:** Displays `[!] SPANNING CLAIM PERIOD DETECTED` notice and notes daily apportionment under §7.4.3 per §5.3 of Amendment No. 2026-01.
- **Mechanism:** Date range parser & apportionment warning handler.
- **Status:** **PASS**

---

## 🏆 Complete Benchmark Results Table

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
| **Q10** | Out-of-Scope (Stage 1) | Today | None | Stage 1 Immediate Refusal (`Score < 1.5`) | **PASS** |
| **Q11** | Temporal Pre-Cutoff | 2026-02-15 | §6.6.1 | Returns Pre-Amendment Figure ($2,410) | **PASS** |
| **Q12** | Temporal Post-Cutoff | 2026-03-15 | §6.6.1 | Returns Post-Amendment Figure ($2,500) | **PASS** |
| **Q13** | Brand-New Clause | 2026-02-15 | §10.5.3A | Flags Clause Inactive Pre-Cutoff | **PASS** |
| **Q14** | Pre-Cutoff Contradiction | 2026-02-15 | §4.3.2 / §9.1.4 | Contradiction Flagged | **PASS** |
| **Q15** | Post-Cutoff Contradiction | 2026-03-15 | §4.3.2 / §9.1.4 | Contradiction Suppressed / Resolved | **PASS** |
| **Q16** | Spanning Claim Period | 2026-02-20:2026-03-10 | §10.5.2 / §7.4.3 | Spanning Period Apportionment Warning | **PASS** |
