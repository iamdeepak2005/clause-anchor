"""
gap_diagnosis.py: Diagnostic Refusal Engine.

When a policy query is refused (NOT_COVERED), generates a specific counterfactual
statement explaining what fact, clause, or amendment would be required in the
policy manual for the query to become answerable.
"""

from dataclasses import dataclass
import json
import re
from typing import List, Optional
from clause_anchor.chunker import Clause
from clause_anchor.config import GEMINI_API_KEY


@dataclass
class GapDiagnosis:
    closest_clause_id: str
    closest_clause_topic: str
    gap_description: str
    hypothetical_resolving_clause: str
    refusal_reason_code: str = "NO_RELEVANT_CLAUSE"  # NO_RELEVANT_CLAUSE | AMBIGUOUS_LANGUAGE | CONFLICTING_CLAUSES | TEMPORAL_UNCERTAINTY | MISSING_REQUIRED_DATE | PARTIAL_EVIDENCE

    def to_dict(self) -> dict:
        return {
            "closest_clause_id": self.closest_clause_id,
            "closest_clause_topic": self.closest_clause_topic,
            "gap_description": self.gap_description,
            "hypothetical_resolving_clause": self.hypothetical_resolving_clause,
            "refusal_reason_code": self.refusal_reason_code,
        }


def diagnose_gap(
    question: str,
    near_miss_clauses: List[Clause],
    claim_date: Optional[str] = None,
    reason_code: Optional[str] = None
) -> GapDiagnosis:
    """
    Analyzes a refused question against near-miss candidate clauses to produce
    a diagnostic counterfactual explaining why the manual is insufficient and
    what hypothetical provision would resolve it.
    """
    closest_clause_id = near_miss_clauses[0].clause_id if near_miss_clauses else "§0.0.0"
    closest_clause_topic = (
        f"{near_miss_clauses[0].section_title} ({near_miss_clauses[0].part_title})"
        if near_miss_clauses else "General Policy Manual Scope"
    )

    # Classify refusal reason code if not explicitly provided
    if not reason_code:
        if not near_miss_clauses:
            reason_code = "NO_RELEVANT_CLAUSE"
        elif "date" in question.lower() and not claim_date:
            reason_code = "MISSING_REQUIRED_DATE"
        elif "span" in question.lower() or ":" in (claim_date or ""):
            reason_code = "TEMPORAL_UNCERTAINTY"
        else:
            reason_code = "PARTIAL_EVIDENCE"

    if not GEMINI_API_KEY:
        return GapDiagnosis(
            closest_clause_id=closest_clause_id,
            closest_clause_topic=closest_clause_topic,
            gap_description=f"The policy manual does not contain provisions governing '{question}'.",
            hypothetical_resolving_clause=f"An amendment under {closest_clause_id} explicitly establishing rules for {question}.",
            refusal_reason_code=reason_code
        )

    context_str = ""
    for idx, c in enumerate(near_miss_clauses[:3], 1):
        context_str += f"\n--- Candidate Clause {idx}: {c.clause_id} ({c.section_title}) ---\n{c.text}\n"

    prompt = f"""You are a policy analyst diagnosing why a policy manual cannot answer a question.

NEAR-MISS CLAUSES IN MANUAL:
{context_str}

USER QUESTION:
"{question}"

TASK:
State precisely what fact, clause, or amendment would need to exist in the policy manual for this question to become answerable.
Reference the closest existing provision by clause_id and explain the specific gap between it and the question.
DO NOT answer the original question.

Respond ONLY with valid JSON following this exact schema:
{{
  "closest_clause_id": "{closest_clause_id}",
  "closest_clause_topic": "{closest_clause_topic}",
  "gap_description": "<concise explanation of what specific rule or parameter is missing from the manual>",
  "hypothetical_resolving_clause": "<plain-language statement of the hypothetical clause text that would resolve this question>"
}}
"""

    try:
        from google import genai
        from google.genai import types
        from clause_anchor.config import PRIMARY_MODEL, call_gemini_with_fallback

        client = genai.Client(api_key=GEMINI_API_KEY)
        response = call_gemini_with_fallback(
            client=client,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.1,
                response_mime_type="application/json",
            ),
            preferred_model=PRIMARY_MODEL
        )

        text = response.text.strip()
        # Clean any accidental markdown code fences
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\n?", "", text)
            text = re.sub(r"\n?```$", "", text)

        data = json.loads(text)
        return GapDiagnosis(
            closest_clause_id=data.get("closest_clause_id", closest_clause_id),
            closest_clause_topic=data.get("closest_clause_topic", closest_clause_topic),
            gap_description=data.get("gap_description", "The policy manual lacks explicit rules covering this query."),
            hypothetical_resolving_clause=data.get("hypothetical_resolving_clause", "Addition of an explicit clause governing this scenario."),
            refusal_reason_code=reason_code
        )
    except Exception as e:
        return GapDiagnosis(
            closest_clause_id=closest_clause_id,
            closest_clause_topic=closest_clause_topic,
            gap_description=f"Manual lacks explicit provisions for '{question}'.",
            hypothetical_resolving_clause=f"A specific clause under {closest_clause_id} defining terms for '{question}'.",
            refusal_reason_code=reason_code
        )
