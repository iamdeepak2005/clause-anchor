from __future__ import annotations

"""
Chunker: splits policy-manual.md into individual clauses.

Each clause is identified by its §Part.Section.Paragraph number (e.g. §4.3.2).
The chunker splits on bold paragraph numbers like **4.3.2** and attaches
the Part title and Section title to each chunk for context.

Sub-items (a), (b), etc. and tables are kept with their parent paragraph —
they're part of the same clause.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Clause:
    """A single clause from the policy manual."""
    clause_id: str          # e.g. "4.3.2"
    part_number: int        # e.g. 4
    part_title: str         # e.g. "Exclusions"
    section_number: str     # e.g. "4.3"
    section_title: str      # e.g. "Recipient obligations"
    text: str               # the full text of the paragraph, including sub-items


# Patterns for recognizing structure in the markdown
PART_PATTERN = re.compile(r"^#\s+Part\s+(\d+)\s*[—–-]\s*(.+)$")
SECTION_PATTERN = re.compile(r"^##\s+(\d+\.\d+)\s+(.+)$")
PARAGRAPH_PATTERN = re.compile(r"^\*\*(\d+\.\d+\.\d+)(?:\s+.+?)?\*\*")


def parse_manual(filepath: str | Path) -> list[Clause]:
    """
    Parse the policy manual into a list of Clause objects.

    Walks through the file line by line. When it hits a Part heading, it
    updates the current part context. Same for Section headings. When it
    hits a bold paragraph number like **4.3.2**, it starts collecting text
    for a new clause. Everything until the next paragraph number (or next
    section/part heading) belongs to that clause.
    """
    filepath = Path(filepath)
    lines = filepath.read_text(encoding="utf-8").splitlines()

    clauses: list[Clause] = []

    # Current context as we walk through the file
    current_part_num = 0
    current_part_title = ""
    current_section_num = ""
    current_section_title = ""

    # The clause we're currently accumulating text for
    current_clause_id = None
    current_text_lines: list[str] = []

    def _save_current_clause():
        """Flush the accumulated text into a Clause object."""
        if current_clause_id is None:
            return
        text = "\n".join(current_text_lines).strip()
        if text:
            clauses.append(Clause(
                clause_id=current_clause_id,
                part_number=current_part_num,
                part_title=current_part_title,
                section_number=current_section_num,
                section_title=current_section_title,
                text=text,
            ))

    for line in lines:
        stripped = line.strip()

        # Check for Part heading: # Part 4 — Exclusions
        part_match = PART_PATTERN.match(stripped)
        if part_match:
            _save_current_clause()
            current_clause_id = None
            current_text_lines = []
            current_part_num = int(part_match.group(1))
            current_part_title = part_match.group(2).strip()
            current_section_num = ""
            current_section_title = ""
            continue

        # Check for Section heading: ## 4.3 Recipient obligations
        section_match = SECTION_PATTERN.match(stripped)
        if section_match:
            _save_current_clause()
            current_clause_id = None
            current_text_lines = []
            current_section_num = section_match.group(1)
            current_section_title = section_match.group(2).strip()
            continue

        # Check for paragraph start: **4.3.2** or **1.4.5 Dependent child**
        para_match = PARAGRAPH_PATTERN.match(stripped)
        if para_match:
            _save_current_clause()
            current_clause_id = para_match.group(1)
            current_text_lines = [stripped]
            continue

        # Skip top-level headings that aren't Part headings (the title block),
        # horizontal rules, and blank lines at the start of a clause
        if stripped.startswith("# ") and not PART_PATTERN.match(stripped):
            continue
        if stripped == "---":
            continue

        # If we're inside a clause, accumulate this line
        if current_clause_id is not None:
            current_text_lines.append(line)

    # Don't forget the last clause
    _save_current_clause()

    return clauses


def load_clauses(data_dir: str | Path = "data") -> list[Clause]:
    """Load clauses from the default policy manual location."""
    return parse_manual(Path(data_dir) / "policy-manual.md")
