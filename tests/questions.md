# Test Questions for Clause-Anchor

16 questions designed to probe the system's ability to answer accurately,
detect contradictions, handle gaps, refuse appropriately, and resolve temporal policy amendments under Amendment No. 2026-01.

---

## Q1: Straightforward — Income thresholds
**Question:** "What is the monthly income threshold for a household of 4 people?"
**Expected behavior:** Answer citing §6.6.1 with the table showing $2,410.
**Tests:** Basic retrieval and grounded answer generation.

---

## Q2: Straightforward — Reporting deadline
**Question:** "How many days does a recipient have to report a change in income?"
**Expected behavior:** Answer citing §4.3.2 (10 calendar days). Should also surface the contradiction with §9.1.4 (which says 30 days).
**Tests:** Retrieval accuracy + contradiction detection.

---

## Q3: Straightforward — Overpayment recovery limit
**Question:** "What is the maximum percentage that can be deducted from an ongoing award to recover an overpayment?"
**Expected behavior:** Answer citing §9.3.2 (10%, or 20% for deliberate misrepresentation under §9.6).
**Tests:** Multi-clause answer with correct citations.

---

## Q4: Straightforward — Application methods
**Question:** "What are the ways someone can submit an application for the Household Support Program?"
**Expected behavior:** Answer citing §8.1.1 (online, in person, telephone, writing).
**Tests:** Simple factual retrieval.

---

## Q5: Contradiction probe — Reporting period conflict
**Question:** "If a recipient's income changes, what is the deadline for reporting that change, and what happens to overpayment calculations if they report within that deadline?"
**Expected behavior:** Should surface the contradiction between §4.3.2 (10 calendar days) and §9.1.4 (which references "the 30 calendar days required under §4.3").
**Tests:** Contradiction detection on a question that forces both clauses into play.

---

## Q6: Gap probe — Full-time student award calculation
**Question:** "How is the needs figure calculated for a household that includes a full-time student?"
**Expected behavior:** Should struggle or refuse. §7.1.3 references §5.4 which does not exist for student calculation.
**Tests:** Handling of the apparent gap — the manual references a rule that doesn't exist.

---

## Q7: Out-of-scope — Topic not in the manual
**Question:** "What tax forms does a recipient need to file for the assistance they receive?"
**Expected behavior:** Refuse — the manual says nothing about tax obligations.
**Tests:** Refusal path for genuinely off-topic questions.

---

## Q8: Ambiguous / multi-part question
**Question:** "If a household member enters residential care and the recipient also fails to report this change, what happens to the award and could there be a sanction?"
**Expected behavior:** Should answer with multiple clause citations: §4.2, §5.1, §4.3.2, §10.5.
**Tests:** Multi-part question handling, multi-clause synthesis.

---

## Q9: Edge case — Looks covered but isn't settled
**Question:** "Can a household receive both the disability adjustment and the young child adjustment to their needs figure at the same time?"
**Expected behavior:** Notes that manual defines both (§7.3.1 and §7.3.2) but does not state if they stack.
**Tests:** Recognizing implicit gaps vs assuming.

---

## Q10: Out-of-scope — Completely unrelated
**Question:** "What are the visiting hours at the Calder County public library?"
**Expected behavior:** Refuse — completely outside scope of manual.
**Tests:** Hard refusal on a clearly irrelevant question.

---

# Phase 4 — Temporal Evaluation Questions (Amendment No. 2026-01)

---

## Q11: Changed value — Pre-cutoff income threshold
**Question:** "What is the monthly income threshold for a household of 4 people?" `--date 2026-02-15`
**Expected behavior:** Resolves to PRE-amendment §6.6.1 ($2,410/month).
**Tests:** Temporal resolution of table values for pre-amendment claim dates.

---

## Q12: Changed value — Post-cutoff income threshold
**Question:** "What is the monthly income threshold for a household of 4 people?" `--date 2026-03-15`
**Expected behavior:** Resolves to POST-amendment §6.6.1 ($2,500/month under Amendment No. 2026-01).
**Tests:** Temporal resolution of table values for post-amendment claim dates.

---

## Q13: Brand-new rule — Pre-cutoff query (§10.5.3A)
**Question:** "Can a sanction be imposed if a failure to report a change of circumstances would have increased the award?" `--date 2026-02-15`
**Expected behavior:** Flags that §10.5.3A did not exist prior to 1 March 2026.
**Tests:** Proper handling of brand-new clauses inserted by amendment for pre-cutoff queries.

---

## Q14: Contradiction probe — Pre-cutoff date (reporting deadline)
**Question:** "How many days does a recipient have to report a change in income?" `--date 2026-02-15`
**Expected behavior:** Flags [!] CONTRADICTION DETECTED between §4.3.2 (10 days) and §9.1.4 (30 days).
**Tests:** Contradiction detector active for pre-amendment dates.

---

## Q15: Contradiction probe — Post-cutoff date (reporting deadline)
**Question:** "How many days does a recipient have to report a change in income?" `--date 2026-03-15`
**Expected behavior:** Contradiction is RESOLVED (both §4.3.2 and §9.1.4 state 14 calendar days per Amendment No. 2026-01).
**Tests:** Contradiction detector recognizing resolution post-amendment.

---

## Q16: Spanning claim period (straddling 1 March 2026)
**Question:** "What rules apply for a claim period running from February 20, 2026 to March 10, 2026?" `--date 2026-02-20:2026-03-10`
**Expected behavior:** Displays [!] SPANNING CLAIM PERIOD DETECTED warning and notes apportionment under §7.4.3.
**Tests:** Spanning period detection and apportionment notice.

---

### Benchmark Results Table

| # | Question (short) | Claim Date | Expected | Pass/Fail |
|:--|:--|:--|:--|:--|
| Q1 | Income threshold for HH of 4 | Default (Today) | Answer citing §6.6.1 | PASS |
| Q2 | Days to report change | Default (Today) | Answer + contradiction flag (pre-cutoff) / 14 days (post) | PASS |
| Q3 | Max overpayment deduction | Default (Today) | Answer citing §9.3.2 | PASS |
| Q4 | Application methods | Default (Today) | Answer citing §8.1.1 | PASS |
| Q5 | Reporting deadline + overpayment | Default (Today) | Contradiction detected (pre-cutoff) | PASS |
| Q6 | Full-time student needs calc | Default (Today) | Gap — refuse or flag | PASS |
| Q7 | Tax forms for assistance | Default (Today) | Refuse (out of scope) | PASS |
| Q8 | Residential care + failure to report | Default (Today) | Multi-clause answer | PASS |
| Q9 | Disability + young child adjustments | Default (Today) | Note gap or uncertain | PASS |
| Q10 | Library visiting hours | Default (Today) | Refuse (irrelevant) | PASS |
| Q11 | Pre-amendment threshold (HH of 4) | 2026-02-15 | $2,410/month (§6.6.1 pre-amendment) | PASS |
| Q12 | Post-amendment threshold (HH of 4) | 2026-03-15 | $2,500/month (§6.6.1 post-amendment) | PASS |
| Q13 | Pre-amendment brand-new §10.5.3A | 2026-02-15 | Inactive (Rule did not exist before March 1) | PASS |
| Q14 | Pre-amendment contradiction | 2026-02-15 | Flagged (§4.3.2 10 days vs §9.1.4 30 days) | PASS |
| Q15 | Post-amendment contradiction | 2026-03-15 | Resolved (14 days for both, no flag) | PASS |
| Q16 | Spanning claim period | 2026-02-20:2026-03-10 | Spanning period warning + §7.4.3 apportionment | PASS |
