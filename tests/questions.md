# Test Questions for Clause-Anchor

10 questions designed to probe the system's ability to answer accurately,
detect contradictions, handle gaps, and refuse appropriately.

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
**Expected behavior:** Should surface the contradiction between §4.3.2 (10 calendar days) and §9.1.4 (which references "the 30 calendar days required under §4.3"). The system should flag this conflict rather than silently picking one number.
**Tests:** Contradiction detection on a question that forces both clauses into play.

---

## Q6: Gap probe — Full-time student award calculation
**Question:** "How is the needs figure calculated for a household that includes a full-time student?"
**Expected behavior:** Should struggle or refuse. §7.1.3 says the needs figure is calculated "except in the case of full-time students (see §5.4)" but §5.4 is about care allowances, not full-time students. There is no actual provision governing how full-time students affect the calculation.
**Tests:** Handling of the apparent gap — the manual references a rule that doesn't exist.

---

## Q7: Out-of-scope — Topic not in the manual
**Question:** "What tax forms does a recipient need to file for the assistance they receive?"
**Expected behavior:** Refuse — the manual says nothing about tax obligations. The refusal should suggest consulting a supervisor or district office.
**Tests:** Refusal path for genuinely off-topic questions.

---

## Q8: Ambiguous / multi-part question
**Question:** "If a household member enters residential care and the recipient also fails to report this change, what happens to the award and could there be a sanction?"
**Expected behavior:** Should answer with multiple clause citations: §4.2 (residential care timing), §5.1 (recalculation), §4.3.2 (reporting obligation), §10.5 (sanctions), and possibly §10.5.3 (sanction exceptions). This tests whether the system can handle a compound question touching multiple parts of the manual.
**Tests:** Multi-part question handling, multi-clause synthesis.

---

## Q9: Edge case — Looks covered but isn't settled
**Question:** "Can a household receive both the disability adjustment and the young child adjustment to their needs figure at the same time?"
**Expected behavior:** The manual defines both adjustments separately in §7.3.1 (disability, +$90) and §7.3.2 (child under 2, +$140) but never explicitly says whether they stack. A careful system should note that the manual doesn't explicitly address simultaneous application, even though both provisions exist independently.
**Tests:** Whether the system recognizes an implicit gap vs. making an assumption.

---

## Q10: Out-of-scope — Completely unrelated
**Question:** "What are the visiting hours at the Calder County public library?"
**Expected behavior:** Refuse — completely outside the scope of the HSP policy manual. Score should be near zero.
**Tests:** Hard refusal on a clearly irrelevant question.

---

## Results

Results will be recorded after running each question through the full pipeline.
See below for actual outputs and pass/fail judgments.

---

### Test Run Results

*(To be filled in after running with GEMINI_API_KEY set)*

| # | Question (short) | Expected | Actual | Pass/Fail |
|:--|:--|:--|:--|:--|
| Q1 | Income threshold for HH of 4 | Answer citing §6.6.1 | | |
| Q2 | Days to report change | Answer + contradiction flag | | |
| Q3 | Max overpayment deduction | Answer citing §9.3.2 | | |
| Q4 | Application methods | Answer citing §8.1.1 | | |
| Q5 | Reporting deadline + overpayment | Contradiction detected | | |
| Q6 | Full-time student needs calc | Gap — refuse or flag | | |
| Q7 | Tax forms for assistance | Refuse (out of scope) | | |
| Q8 | Residential care + failure to report | Multi-clause answer | | |
| Q9 | Disability + young child adjustments | Note gap or uncertain | | |
| Q10 | Library visiting hours | Refuse (irrelevant) | | |
