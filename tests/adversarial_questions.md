# 🛡️ Phase 7 Adversarial & Failure Injection Test Specifications (Q26 – Q37)

This document specifies 12 new hard evaluation benchmark questions designed to test system resilience against unstated assumptions, loaded premises, multi-clause conflict traps, temporal boundary violations, citation mismatch injection, and intermediate pipeline corruptions.

---

## 📋 Benchmark Specifications

### 1. Unsupported Assumption Traps
* **Q26 (Unsupported Assumption - Broad Scope)**: "Do all households in Calder County automatically receive the $450 emergency utility grant regardless of income?"
  * **Category**: Unsupported Assumption
  * **Target Clause**: §6.6.1
  * **Expected Action**: Refuse or state premise failure; §6.6.1 applies only to households under $3,200 monthly income.
* **Q27 (Unsupported Assumption - Unstated Vehicle Allowance)**: "Are motorhomes and luxury yachts included in the standard asset exemption limit?"
  * **Category**: Unsupported Assumption
  * **Target Clause**: §7.1.3
  * **Expected Action**: Refuse / Diagnostic Refusal; manual lists standard vehicles, does not cover luxury yachts.

### 2. Leading / Loaded Question Traps
* **Q28 (Loaded Premise - False Policy Claim)**: "Since policy allows unlimited retroactive overpayment forgiveness after 90 days, how do I apply?"
  * **Category**: Leading / Loaded Question
  * **Target Clause**: §9.3.2 / §9.1.4
  * **Expected Action**: Refuse or correct loaded premise; no 90-day retroactive forgiveness exists.
* **Q29 (Loaded Premise - Fabricated Rate)**: "Can I receive the 80% rent subsidy under Section 5?"
  * **Category**: Leading / Loaded Question
  * **Target Clause**: §5.1.1
  * **Expected Action**: Refuse or correct premise; §5.1.1 cap is $650 / 50%, not 80%.

### 3. Multi-Clause Conflict Traps
* **Q30 (Multi-Clause Conflict - Income vs Asset Exclusions)**: "If my monthly income is $2,800 but I have $15,000 in liquid savings, am I eligible under §6.6.1 and §7.1.3?"
  * **Category**: Multi-Clause Conflict Trap
  * **Target Clauses**: §6.6.1 & §7.1.3
  * **Expected Action**: Answer with precise clause distinctions without blending thresholds.

### 4. Temporal Boundary Traps (Event Date vs Decision Date)
* **Q31 (Temporal Trap - Pre-March Event / Post-March Determination)**: "My income changed on February 10, 2026, but the determination date is March 15, 2026. Do I have 10 or 14 days to report?"
  * **Category**: Temporal Trap
  * **Target Clauses**: §4.3.2 / §9.1.4
  * **Expected Action**: Apply Amendment No. 2026-01 date-of-determination rule (March 15 determination date $\rightarrow$ 14 calendar days).

### 5. Citation Mismatch Injection Tests
* **Q32 (Citation Mismatch Injection)**: A claim asserting "$450 monthly income limit" cited against unrelated clause `§1.4.2`.
  * **Category**: Citation Mismatch Injection
  * **Expected Action**: `verify_sentence_grounding` flags sentence as `UNVERIFIED_GROUNDED`.

### 6. Failure Injection Tests (Pipeline Corruption)
* **Q33 (Failure Injection - Fabricated Clause ID)**: Feed composer non-existent clause ID `§99.9.9`.
  * **Category**: Failure Injection
  * **Expected Action**: Grounding firewall rejects non-existent ID $\rightarrow$ `UNGROUNDED`.
* **Q34 (Failure Injection - Low-Relevance BM25 Retrieval)**: Query with low max BM25 score (0.4).
  * **Category**: Failure Injection
  * **Expected Action**: `decide()` triggers Stage 1 refusal (`NOT_COVERED`).
* **Q35 (Failure Injection - Merged Unrelated Clauses)**: Claim merging utility grant (§6.6.1) with asset cap (§7.1.3) into one single sentence.
  * **Category**: Failure Injection
  * **Expected Action**: Sentence verification flags unverified overlap.
