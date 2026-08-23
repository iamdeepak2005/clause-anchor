"""
gap_register.py: Audit Register for Diagnostic Refusals.

Persists every system refusal (NOT_COVERED) to a local JSONL register
for policy improvement analysis and audit trailing.
"""

from datetime import datetime
import json
from pathlib import Path
from typing import Dict, List, Optional
from clause_anchor.config import PROJECT_ROOT
from clause_anchor.gap_diagnosis import GapDiagnosis

GAP_REGISTER_PATH = PROJECT_ROOT / "gap_register.jsonl"


def log_gap(
    question: str,
    diagnosis: GapDiagnosis,
    claim_date: Optional[str] = None
) -> Dict:
    """
    Appends a refusal diagnostic entry to the local gap_register.jsonl file.
    """
    entry = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "claim_date": claim_date or "Default (Today)",
        "question": question,
        "closest_clause_id": diagnosis.closest_clause_id,
        "closest_clause_topic": diagnosis.closest_clause_topic,
        "gap_description": diagnosis.gap_description,
        "hypothetical_resolving_clause": diagnosis.hypothetical_resolving_clause,
        "refusal_reason_code": getattr(diagnosis, "refusal_reason_code", "NO_RELEVANT_CLAUSE"),
    }

    try:
        with open(GAP_REGISTER_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass

    return entry


def get_gap_entries() -> List[Dict]:
    """
    Reads and returns all recorded entries from gap_register.jsonl.
    """
    if not GAP_REGISTER_PATH.exists():
        return []

    entries = []
    try:
        with open(GAP_REGISTER_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    entries.append(json.loads(line))
    except Exception:
        pass
    return entries


def summarize_register():
    """
    Prints a formatted Rich table summarizing all logged policy gaps grouped by refusal reason code.
    """
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel

    console = Console()
    entries = get_gap_entries()

    if not entries:
        console.print(
            Panel(
                "[yellow]No policy gaps currently recorded in gap_register.jsonl.[/yellow]",
                title="Policy Gap Register Audit Report",
                border_style="cyan"
            )
        )
        return

    table = Table(
        title="📋 Policy Gap Register — Accumulated Diagnostic Refusals",
        border_style="magenta",
        header_style="bold cyan",
        show_lines=True
    )

    table.add_column("#", style="dim", width=4)
    table.add_column("Reason Code", style="bold red", width=22)
    table.add_column("Refused Question", style="white", width=30)
    table.add_column("Closest Provision", style="yellow", width=16)
    table.add_column("Policy Gap Description", style="red", width=35)

    code_counts = {}

    for idx, entry in enumerate(entries, 1):
        code = entry.get("refusal_reason_code", "NO_RELEVANT_CLAUSE")
        code_counts[code] = code_counts.get(code, 0) + 1
        table.add_row(
            str(idx),
            f"[bold red]{code}[/bold red]",
            entry.get("question", ""),
            f"{entry.get('closest_clause_id', '')}\n[dim]{entry.get('closest_clause_topic', '')}[/dim]",
            entry.get("gap_description", "")
        )

    console.print(table)

    # Grouping Summary Table
    summary_table = Table(
        title="📊 Refusal Reason Taxonomy Breakdown",
        border_style="cyan",
        header_style="bold yellow"
    )
    summary_table.add_column("Reason Code Taxonomy", style="bold white")
    summary_table.add_column("Count", style="bold green", justify="right")

    for code, count in code_counts.items():
        summary_table.add_row(code, str(count))

    console.print(summary_table)
