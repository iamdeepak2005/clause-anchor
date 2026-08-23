"""
baseline.py: Naive Baseline Pipeline (Ablation Model)

This is a minimal, un-gated baseline pipeline built to demonstrate the value
of clause-anchor's safety and grounding architecture.

LABELED NOTICE:
This file represents "the naive RAG approach clause-anchor deliberately DOES NOT use".
It removes:
  1. BM25 scoring threshold & contradiction detection
  2. Stage 1 & Stage 2 refusal gates
  3. Temporal resolution & amendment substitution (Amendment No. 2026-01)
  4. Sentence-level and claim-level verification firewall

It serves strictly as an internal ablation baseline for evaluation purposes.
"""

from typing import List, Dict, Any, Optional
import re
from google import genai
from clause_anchor.chunker import parse_manual, Clause
from clause_anchor.config import GEMINI_API_KEY, POLICY_MANUAL_PATH, PRIMARY_MODEL, call_gemini_with_fallback


class NaiveBaseline:
    def __init__(self):
        self.clauses: List[Clause] = parse_manual(POLICY_MANUAL_PATH)

    def keyword_overlap_retrieve(self, question: str, top_k: int = 3) -> List[Clause]:
        """Simple keyword overlap retrieval without BM25 weighting or thresholds."""
        keywords = set(re.findall(r"\w+", question.lower())) - {
            "the", "a", "an", "is", "are", "what", "how", "under", "for", "to", "in", "of", "and", "or", "clause"
        }
        
        scored = []
        for clause in self.clauses:
            text_tokens = set(re.findall(r"\w+", (clause.section_title + " " + clause.text).lower()))
            overlap = len(keywords.intersection(text_tokens))
            scored.append((overlap, clause))
            
        scored.sort(key=lambda x: x[0], reverse=True)
        return [clause for score, clause in scored[:top_k]]

    def answer(self, question: str) -> Dict[str, Any]:
        """Generates an un-gated answer passing top-3 keyword matches directly to LLM."""
        retrieved = self.keyword_overlap_retrieve(question, top_k=3)
        context = "\n\n".join([f"[{c.clause_id}] {c.section_title}: {c.text}" for c in retrieved])

        prompt = (
            f"Context clauses:\n{context}\n\n"
            f"Question: {question}\n\n"
            f"Answer the question directly based on the context clauses. "
            f"Provide clause citations if possible."
        )

        if not GEMINI_API_KEY:
            return {
                "question": question,
                "answer": "GEMINI_API_KEY not configured.",
                "retrieved_clauses": [c.clause_id for c in retrieved],
                "status": "NO_KEY"
            }

        try:
            client = genai.Client(api_key=GEMINI_API_KEY)
            response = call_gemini_with_fallback(
                client=client,
                contents=prompt,
                config=genai.types.GenerateContentConfig(
                    temperature=0.1,
                ),
                preferred_model=PRIMARY_MODEL
            )
            raw_text = response.text.strip() if response.text else "No response generated."
            return {
                "question": question,
                "answer": raw_text,
                "retrieved_clauses": [c.clause_id for c in retrieved],
                "status": "ANSWERED"
            }
        except Exception as e:
            return {
                "question": question,
                "answer": f"Error: {str(e)}",
                "retrieved_clauses": [c.clause_id for c in retrieved],
                "status": "ERROR"
            }


if __name__ == "__main__":
    baseline = NaiveBaseline()
    res = baseline.answer("What is the maximum emergency utility grant under S6.6.1?")
    print(f"Retrieved: {res['retrieved_clauses']}")
    print(f"Answer: {res['answer']}")
