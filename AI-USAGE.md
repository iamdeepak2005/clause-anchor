# AI-USAGE.md

Disclosure of AI tool usage in building clause-anchor.

---

## Phase 1 — Foundation

**AI tool used**: An AI coding assistant (Gemini-family model via Antigravity) was used for scaffolding and initial implementation.

**What it was used for:**
- Writing the initial implementations of the chunker, retriever, CLI, and configuration modules based on detailed specifications I provided.
- Generating boilerplate (gitignore, project structure, README template).
- Testing the chunker and retriever interactively to verify correctness before committing.

**What I did independently:**
- All design decisions (chunking boundaries, retrieval method, project structure) were specified upfront before the agent wrote code.
- Reviewed every module's logic and verified I could explain each function.
- Verified the chunker's output against the manual (148 clauses, correct Part/Section context, sub-items preserved).
- Verified retrieval quality by testing sample queries and checking that relevant clauses appeared in the top N.

**What the AI did NOT do:**
- No design decisions were delegated to the AI.
- The AI did not choose the retrieval algorithm, the chunking boundaries, or the project structure — those were all specified in the prompt.
