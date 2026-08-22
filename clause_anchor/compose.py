from __future__ import annotations

"""
Compose: generates grounded answers using the Gemini API.

Only called when the decide module says "answer". The LLM sees ONLY the
retrieved clause texts — never the full manual, never outside knowledge.
The prompt explicitly instructs the model to cite every clause and to say
so if the clauses don't fully settle the question.

Model: gemini-2.0-flash — chosen because it's fast, free-tier eligible,
and good at instruction-following for this kind of structured task.
We don't need a large context window (we're passing ~5 short clauses)
and we don't need creative generation — we need precise, grounded answers.
"""

import sys

from google import genai

from clause_anchor.config import GEMINI_API_KEY
from clause_anchor.decide import Decision


# Which Gemini model to use. gemini-3.6-flash is the latest recommended model:
MODEL_NAME = "gemini-3.6-flash"


SYSTEM_PROMPT = """\
You are a policy assistant for the Calder County Household Support Program.
You answer questions ONLY using the specific policy clauses provided below.

STRICT RULES:
1. Base your answer ONLY on the clause texts provided. Do not use outside knowledge.
2. Cite every clause you rely on using its §number (e.g. §4.3.2).
3. If the provided clauses do not fully answer the question, say so explicitly.
   Do not guess or fill in gaps with general knowledge.
4. If you see conflicting information between clauses, point out the conflict
   rather than silently choosing one interpretation.
5. Keep your answer concise and direct — this is for caseworkers who need
   a quick, reliable answer they can verify.

FORMAT:
- Start with a direct answer to the question.
- Then list every clause you cited, with its §number and a one-line summary
  of what it says, under a "Cited clauses:" heading.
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


def _build_user_prompt(question: str, decision: Decision) -> str:
    """Build the full user prompt including clause context and the question."""
    clause_context = _build_clause_context(decision)

    contradiction_note = ""
    if decision.contradiction:
        c = decision.contradiction
        contradiction_note = (
            f"\n[!] NOTE: A potential contradiction has been detected between "
            f"§{c.clause_a.clause.clause_id} and §{c.clause_b.clause.clause_id}: "
            f"{c.description}\n"
            f"Please address this conflict in your answer.\n"
        )

    return (
        f"POLICY CLAUSES:\n\n{clause_context}\n"
        f"{contradiction_note}\n"
        f"QUESTION: {question}\n\n"
        f"Answer the question using ONLY the clauses above. Cite each clause "
        f"you use with its §number."
    )


def compose_answer(question: str, decision: Decision) -> str:
    """
    Call the Gemini API to generate a grounded answer from retrieved clauses.

    Returns the generated answer text. Handles API errors gracefully.
    """
    # Check API key
    if not GEMINI_API_KEY:
        return (
            "ERROR: GEMINI_API_KEY environment variable is not set.\n"
            "Please set it before running:\n"
            "  Windows (PowerShell): $env:GEMINI_API_KEY = \"your-key\"\n"
            "  Linux/macOS: export GEMINI_API_KEY=\"your-key\"\n"
            "Get a free key at: https://aistudio.google.com/apikey"
        )

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)

        user_prompt = _build_user_prompt(question, decision)

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=user_prompt,
            config=genai.types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.1,  # low temperature for factual, grounded answers
                max_output_tokens=1024,
            ),
        )

        if response.text:
            return response.text.strip()
        else:
            return (
                "The model returned an empty response. This may happen if the "
                "question triggered a safety filter. Please try rephrasing."
            )

    except Exception as e:
        error_msg = str(e)

        if "API_KEY" in error_msg.upper() or "401" in error_msg or "403" in error_msg:
            return (
                f"ERROR: Gemini API authentication failed. Check your GEMINI_API_KEY.\n"
                f"Detail: {error_msg}"
            )
        elif "429" in error_msg or "RATE" in error_msg.upper():
            return (
                f"ERROR: Gemini API rate limit reached. Please wait a moment and try again.\n"
                f"Detail: {error_msg}"
            )
        elif "NETWORK" in error_msg.upper() or "CONNECTION" in error_msg.upper():
            return (
                f"ERROR: Network error reaching the Gemini API. Check your internet connection.\n"
                f"Detail: {error_msg}"
            )
        else:
            return (
                f"ERROR: Gemini API call failed.\n"
                f"Detail: {error_msg}"
            )


def format_refusal(decision: Decision) -> str:
    """
    Format a refusal message when the system decides not to answer.
    Includes which clauses were considered and why they weren't sufficient.
    """
    lines = [
        "[!] UNABLE TO ANSWER FROM THE POLICY MANUAL",
        "",
        decision.refusal_reason,
        "",
    ]

    if decision.clauses:
        lines.append("Clauses considered (but not sufficiently relevant):")
        for sc in decision.clauses[:3]:
            c = sc.clause
            lines.append(
                f"  S{c.clause_id} (score: {sc.score:.2f}) - "
                f"{c.section_title}"
            )
        lines.append("")

    lines.append(
        f"Recommended next step: Please consult {decision.suggested_contact}."
    )

    return "\n".join(lines)
