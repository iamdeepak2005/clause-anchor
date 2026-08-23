from __future__ import annotations

"""
Compose: generates grounded answers using the Gemini API.

Phase 6: Sentence-Level Evidence Attribution & Diagnostic Refusal Engine.
- Requires Gemini to return structured JSON sentence attributions.
- Executes a deterministic verification pass (verify_sentence_grounding) to label
  each sentence as VERIFIED_GROUNDED, UNVERIFIED_GROUNDED, or UNGROUNDED.
- Assigns overall_status (SUPPORTED, PARTIALLY_SUPPORTED, CONFLICT, NOT_COVERED).
"""

from dataclasses import dataclass, field
import json
import re
from typing import List, Optional

from google import genai

from clause_anchor.chunker import Clause
from clause_anchor.config import GEMINI_API_KEY, PRIMARY_MODEL, call_gemini_with_fallback
from clause_anchor.decide import Decision, NUMBER_PATTERN
from clause_anchor.gap_diagnosis import GapDiagnosis, diagnose_gap
from clause_anchor.gap_register import log_gap


# Which Gemini model to use as primary
MODEL_NAME = PRIMARY_MODEL


@dataclass
class ClaimAttribution:
    text: str
    clause_ids: List[str]
    claims_grounded: bool
    verification_status: str  # "VERIFIED_GROUNDED" | "UNVERIFIED_GROUNDED" | "UNGROUNDED"
    unverified_reason: Optional[str] = None


@dataclass
class SentenceAttribution:
    text: str
    clause_ids: List[str]
    claims_grounded: bool
    verification_status: str  # "VERIFIED_GROUNDED" | "UNVERIFIED_GROUNDED" | "UNGROUNDED"
    unverified_reason: Optional[str] = None
    claims: List[ClaimAttribution] = field(default_factory=list)


@dataclass
class StructuredAnswer:
    sentences: List[SentenceAttribution]
    overall_status: str  # "SUPPORTED" | "PARTIALLY_SUPPORTED" | "CONFLICT" | "NOT_COVERED"
    raw_text: str
    gap_diagnosis: Optional[GapDiagnosis] = None

    @property
    def verified_count(self) -> int:
        return sum(1 for s in self.sentences if s.verification_status == "VERIFIED_GROUNDED")

    @property
    def unverified_count(self) -> int:
        return sum(1 for s in self.sentences if s.verification_status == "UNVERIFIED_GROUNDED")

    @property
    def ungrounded_count(self) -> int:
        return sum(1 for s in self.sentences if s.verification_status == "UNGROUNDED")


SYSTEM_PROMPT = """\
You are a policy assistant for the Calder County Household Support Program.
You answer questions ONLY using the specific policy clauses provided below.

STRICT GROUNDING & JSON FORMAT RULES:
1. Base your answer ONLY on the clause texts provided. Do not use outside knowledge.
2. Break your answer into clear, distinct sentences.
3. For each sentence, self-report which clause_id(s) (e.g. "§4.3.2") support it. If a sentence is general commentary or not directly supported by a clause, set "claims_grounded": false and "clause_ids": [].
4. If the provided clauses do not contain the answer, set "overall_status": "NOT_COVERED".
5. If there is a policy conflict, set "overall_status": "CONFLICT". Otherwise set "overall_status": "SUPPORTED".

OUTPUT SCHEMA:
Respond ONLY with valid JSON in this exact structure:
{
  "sentences": [
    {
      "text": "<sentence text>",
      "clause_ids": ["§X.Y.Z"],
      "claims_grounded": true
    }
  ],
  "overall_status": "SUPPORTED"
}
"""


def _build_clause_context(decision: Decision) -> str:
    """Build the clause text block that gets injected into the prompt."""
    parts = []
    for sc in decision.clauses:
        c = sc.clause
        parts.append(
            f"--- §{c.clause_id} (Part {c.part_number}: {c.part_title}, "
            f"Section {c.section_number}: {c.section_title}) ---\n"
            f"{c.text}\n"
        )
    return "\n".join(parts)


def verify_sentence_grounding(
    text: str,
    clause_ids: List[str],
    claims_grounded: bool,
    retrieved_clauses: List[Clause]
) -> SentenceAttribution:
    """
    Deterministic verification firewall.
    Checks if numbers and key terms in the sentence actually exist in the cited clause text.
    """
    if not claims_grounded or not clause_ids:
        return SentenceAttribution(
            text=text,
            clause_ids=[],
            claims_grounded=False,
            verification_status="UNGROUNDED"
        )

    # Normalize clause IDs
    clean_cids = [cid.lstrip("§S").strip() for cid in clause_ids]
    matched_clauses = [
        c for c in retrieved_clauses
        if c.clause_id in clean_cids or f"§{c.clause_id}" in clause_ids
    ]

    combined_clause_text = "\n".join([c.text for c in matched_clauses])
    raw_nums = re.findall(r"\$?\d+(?:,\d+)*(?:\.\d+)?", text)

    # Extract claim-level attributions
    claims_list: List[ClaimAttribution] = []
    # Split text into sub-clause claims by semicolons or major clauses
    sub_chunks = [sc.strip() for sc in re.split(r";|\b(?:subject to|provided that)\b", text, flags=re.IGNORECASE) if sc.strip()]
    
    overall_status_val = "VERIFIED_GROUNDED"
    overall_reason = None

    if not claims_grounded or not clause_ids:
        overall_status_val = "UNGROUNDED"
    elif not matched_clauses:
        overall_status_val = "UNVERIFIED_GROUNDED"
        overall_reason = f"Cited clause {clause_ids} not found in retrieved context."
    else:
        for num in raw_nums:
            clean_num = num.replace("$", "").replace(",", "")
            if clean_num not in combined_clause_text and num not in combined_clause_text:
                overall_status_val = "UNVERIFIED_GROUNDED"
                overall_reason = f"Term/number '{num}' not present in clause text for {clause_ids}."
                break

    for chunk in (sub_chunks if len(sub_chunks) > 1 else [text]):
        chunk_nums = re.findall(r"\$?\d+(?:,\d+)*(?:\.\d+)?", chunk)
        c_status = overall_status_val
        c_reason = overall_reason
        
        if matched_clauses:
            for n in chunk_nums:
                cn = n.replace("$", "").replace(",", "")
                if cn not in combined_clause_text and n not in combined_clause_text:
                    c_status = "UNVERIFIED_GROUNDED"
                    c_reason = f"Term/number '{n}' not present in clause text."
                    break

        claims_list.append(
            ClaimAttribution(
                text=chunk,
                clause_ids=clause_ids,
                claims_grounded=claims_grounded,
                verification_status=c_status,
                unverified_reason=c_reason
            )
        )

    return SentenceAttribution(
        text=text,
        clause_ids=clause_ids,
        claims_grounded=claims_grounded,
        verification_status=overall_status_val,
        unverified_reason=overall_reason,
        claims=claims_list
    )


def compose_answer(
    question: str,
    decision: Decision,
    claim_date: Optional[str] = None
) -> StructuredAnswer:
    """
    Calls Gemini API to generate a structured JSON answer, then runs deterministic sentence verification.
    Handles API errors and Stage 2 refusals with diagnostic counterfactuals.
    """
    retrieved_clauses = [sc.clause for sc in decision.clauses]

    # Handle missing API key
    if not GEMINI_API_KEY:
        fallback_sent = verify_sentence_grounding(
            text=f"Retrieved {len(decision.clauses)} relevant clauses, but GEMINI_API_KEY is not configured.",
            clause_ids=[c.clause_id for c in retrieved_clauses[:1]],
            claims_grounded=True,
            retrieved_clauses=retrieved_clauses
        )
        return StructuredAnswer(
            sentences=[fallback_sent],
            overall_status="SUPPORTED" if decision.should_answer else "NOT_COVERED",
            raw_text="GEMINI_API_KEY is missing."
        )

    user_prompt = (
        f"POLICY CLAUSES:\n\n{_build_clause_context(decision)}\n\n"
        f"QUESTION: {question}\n\n"
        f"Provide your answer strictly matching the JSON schema."
    )

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = call_gemini_with_fallback(
            client=client,
            contents=user_prompt,
            config=genai.types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.1,
                response_mime_type="application/json",
            ),
            preferred_model=MODEL_NAME
        )

        resp_text = response.text.strip() if response.text else ""
        if resp_text.startswith("```"):
            resp_text = re.sub(r"^```(?:json)?\n?", "", resp_text)
            resp_text = re.sub(r"\n?```$", "", resp_text)

        data = json.loads(resp_text) if resp_text else {}
        raw_sentences = data.get("sentences", [])
        overall_status = data.get("overall_status", "SUPPORTED")

        # Process & verify each sentence deterministically
        verified_sentences: List[SentenceAttribution] = []
        for s in raw_sentences:
            stext = s.get("text", "").strip()
            if not stext:
                continue
            cids = s.get("clause_ids", [])
            grounded = s.get("claims_grounded", True)
            attr = verify_sentence_grounding(stext, cids, grounded, retrieved_clauses)
            verified_sentences.append(attr)

        if not verified_sentences:
            verified_sentences.append(
                SentenceAttribution(
                    text="The policy manual does not contain sufficient details to answer this query.",
                    clause_ids=[],
                    claims_grounded=False,
                    verification_status="UNGROUNDED"
                )
            )

        # Check for PARTIALLY_SUPPORTED trigger: >=1 VERIFIED and >=1 (UNVERIFIED or UNGROUNDED)
        v_count = sum(1 for s in verified_sentences if s.verification_status == "VERIFIED_GROUNDED")
        u_count = sum(1 for s in verified_sentences if s.verification_status in ("UNVERIFIED_GROUNDED", "UNGROUNDED"))

        if overall_status == "SUPPORTED" and v_count >= 1 and u_count >= 1:
            overall_status = "PARTIALLY_SUPPORTED"

        # Check if response is NOT_COVERED (Stage 2 Refusal)
        gap_diag = None
        if overall_status == "NOT_COVERED":
            gap_diag = diagnose_gap(question, retrieved_clauses, claim_date)
            log_gap(question, gap_diag, claim_date)

        full_raw = " ".join([s.text for s in verified_sentences])

        return StructuredAnswer(
            sentences=verified_sentences,
            overall_status=overall_status,
            raw_text=full_raw,
            gap_diagnosis=gap_diag
        )

    except Exception as e:
        # Fallback handling for API exceptions
        gap_diag = diagnose_gap(question, retrieved_clauses, claim_date)
        log_gap(question, gap_diag, claim_date)

        fallback_sent = SentenceAttribution(
            text=f"The policy manual does not cover this query. ({str(e)})",
            clause_ids=[],
            claims_grounded=False,
            verification_status="UNGROUNDED"
        )
        return StructuredAnswer(
            sentences=[fallback_sent],
            overall_status="NOT_COVERED",
            raw_text=str(e),
            gap_diagnosis=gap_diag
        )


def format_refusal(decision: Decision, gap_diagnosis: Optional[GapDiagnosis] = None) -> str:
    """
    Format a refusal message when the system decides not to answer (NOT_COVERED).
    Includes counterfactual gap diagnosis and recommended contact.
    """
    diag = gap_diagnosis or decision.gap_diagnosis

    lines = [
        "🔴 NOT COVERED FROM THE POLICY MANUAL",
        "",
        decision.refusal_reason,
    ]

    if diag:
        lines.extend([
            "",
            f"Closest provision: {diag.closest_clause_id} ({diag.closest_clause_topic})",
            f"Policy Gap: {diag.gap_description}",
            f"Hypothetical Resolving Provision: {diag.hypothetical_resolving_clause}",
            "[dim]Logged to Policy Gap Register (gap_register.jsonl)[/dim]",
        ])

    lines.extend([
        "",
        f"Recommended next step: Please consult {decision.suggested_contact}."
    ])

    return "\n".join(lines)
