"""
CLI entry point for clause-anchor (Phase 5 Polish).

Usages:
    Interactive Session Mode:
        python -m clause_anchor

    One-off Command Mode:
        python -m clause_anchor "What is the monthly income threshold for a household of 4?"
        python -m clause_anchor "What is the monthly income threshold for a household of 4?" --date 2026-02-15

    Automated Test Runner Mode:
        python -m clause_anchor --run-tests
"""

import argparse
from datetime import date
import io
import os
import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Try importing readline for command history support in interactive mode
try:
    import readline  # noqa: F401
except ImportError:
    pass

# Force UTF-8 output on Windows to handle section symbols and formatting
if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

# Import Rich for terminal formatting and status indicators
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.rule import Rule
from rich.table import Table

from clause_anchor.chunker import load_clauses
from clause_anchor.compose import compose_answer, format_refusal
from clause_anchor.config import GEMINI_API_KEY, POLICY_MANUAL_PATH, TOP_N_RESULTS
from clause_anchor.decide import decide
from clause_anchor.retriever import ScoredClause, build_index
from clause_anchor.temporal import parse_date_input, resolve_clause_for_context

console = Console()


def print_startup_banner():
    """Print the Phase 5 interactive mode startup banner."""
    banner_text = (
        "[bold cyan]Clause-Anchor Policy Assistant[/bold cyan] (Calder County HSP)\n"
        "[dim]Citation-Based RAG & Temporal Policy Resolution Engine[/dim]\n\n"
        "• [bold green]Interactive Mode:[/] Enter claim dates and policy questions.\n"
        "• Press [bold yellow]Enter[/] on date prompt to reuse previous date (defaults to today).\n"
        "• Type [bold red]exit[/] or [bold red]quit[/] at any prompt to exit.\n"
        "• Run with [bold yellow]--run-tests[/] for automated verification suite."
    )
    console.print(Panel(banner_text, title="[bold blue]Welcome to Clause-Anchor[/bold blue]", border_style="blue"))


def run_pipeline(question: str, date_str: str | None, index, clauses) -> None:
    """Execute retrieval, temporal resolution, decision, and answer generation for a single query."""
    if not question.strip():
        return

    # Parse date context
    try:
        ctx = parse_date_input(date_str)
    except Exception as e:
        console.print(f"[bold red]Date Error:[/] Invalid date format '{date_str}'. Use YYYY-MM-DD. ({e})")
        return

    # Status feedback spinner during retrieval & processing
    with console.status("[bold cyan]Searching policy manual & resolving temporal rules...[/bold cyan]", spinner="dots"):
        top_matches = index.query(question, top_n=TOP_N_RESULTS)

        resolved_matches: list[ScoredClause] = []
        resolution_notes: list[str] = []
        for sc in top_matches:
            res_clause, note = resolve_clause_for_context(sc.clause, ctx)
            resolved_matches.append(ScoredClause(clause=res_clause, score=sc.score))
            if note:
                resolution_notes.append(note)

        decision = decide(resolved_matches, ctx=ctx)

        answer_text = None
        if decision.should_answer and GEMINI_API_KEY:
            answer_text = compose_answer(question, decision)

    # Render results with rich formatting
    console.print()
    console.print(f"[bold]Question:[/] {question}")
    
    if not date_str:
        console.print(f"[dim info]Claim date not specified. Defaulting to today ({ctx.as_of_date}).[/dim info]")
    else:
        console.print(f"[dim info]Claim / As-of date:[/] [bold yellow]{ctx.as_of_date}[/bold yellow]")

    if ctx.is_spanning:
        spanning_msg = (
            f"[bold red]SPANNING CLAIM PERIOD DETECTED[/bold red]\n"
            f"Claim spans 1 March 2026 cutoff ({ctx.span_start} to {ctx.span_end}).\n"
            f"Under §5.3 of Amendment No. 2026-01, awards are apportioned under §7.4.3;\n"
            f"both pre-amendment and post-amendment figures apply for their respective days."
        )
        console.print(Panel(spanning_msg, border_style="magenta", title="[bold magenta]Spanning Period Notice[/bold magenta]"))

    if decision.should_answer:
        if decision.contradiction:
            c = decision.contradiction
            contra_msg = f"[bold yellow]CONTRADICTION DETECTED[/bold yellow]\n{c.description}"
            console.print(Panel(contra_msg, border_style="yellow", title="[bold yellow]Policy Ambiguity Notice[/bold yellow]"))

        if not GEMINI_API_KEY:
            console.print(Panel("[bold red]GEMINI_API_KEY not set.[/bold red] Showing retrieved clauses only.", border_style="red"))
            _print_clauses_rich(decision)
        else:
            console.print(Panel(Markdown(answer_text), border_style="green", title="[bold green]Grounded Answer[/bold green]"))
            console.print(Rule("[dim]Retrieved & Resolved Clauses[/dim]"))
            _print_clauses_rich(decision)
    else:
        refusal_msg = format_refusal(decision)
        console.print(Panel(refusal_msg, border_style="red", title="[bold red]Out-of-Scope Refusal[/bold red]"))

    console.print()


def _print_clauses_rich(decision):
    """Render retrieved clauses table using Rich."""
    table = Table(title="Top Retrieved Clauses", show_header=True, header_style="bold cyan")
    table.add_column("Rank", style="dim", width=6)
    table.add_column("Clause ID", style="bold yellow", width=12)
    table.add_column("Score", style="bold green", width=8)
    table.add_column("Location & Section Title", style="white")

    for rank, sc in enumerate(decision.clauses, 1):
        c = sc.clause
        table.add_row(
            str(rank),
            f"§{c.clause_id}",
            f"{sc.score:.2f}",
            f"Part {c.part_number}: {c.part_title} > {c.section_title}"
        )
    console.print(table)


def run_interactive_loop(index, clauses):
    """Run persistent interactive session loop."""
    print_startup_banner()
    current_date = str(date.today())

    while True:
        try:
            date_input = Prompt.ask(
                f"\n[bold cyan]Claim Date[/bold cyan] [dim](press Enter for '{current_date}')[/dim]",
                default=current_date,
            ).strip()

            if date_input.lower() in ("exit", "quit"):
                console.print("[bold yellow]Exiting Clause-Anchor session. Goodbye![/bold yellow]")
                break

            current_date = date_input

            question_input = Prompt.ask("[bold green]Policy Question[/bold green]").strip()
            if question_input.lower() in ("exit", "quit"):
                console.print("[bold yellow]Exiting Clause-Anchor session. Goodbye![/bold yellow]")
                break

            if not question_input:
                continue

            run_pipeline(question_input, current_date, index, clauses)

        except (KeyboardInterrupt, EOFError):
            console.print("\n[bold yellow]Session interrupted. Goodbye![/bold yellow]")
            break


def run_tests_cmd():
    """Run built-in automated test suite and print Rich summary table."""
    from clause_anchor.config import PROJECT_ROOT
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))

    from tests.test_all import TEST_CASES

    console.print(Rule("[bold blue]Running Clause-Anchor Automated Test Suite[/bold blue]"))
    
    if not POLICY_MANUAL_PATH.exists():
        console.print(f"[bold red]Error:[/] Policy manual not found at {POLICY_MANUAL_PATH}")
        sys.exit(1)

    clauses = load_clauses(POLICY_MANUAL_PATH.parent)
    index = build_index(clauses)

    passed_count = 0
    total_count = len(TEST_CASES)

    results_table = Table(title="Test Verification Results (Q1 - Q16)", show_header=True, header_style="bold blue")
    results_table.add_column("ID", style="bold", width=5)
    results_table.add_column("Category", style="dim", width=22)
    results_table.add_column("Top Match", style="yellow", width=12)
    results_table.add_column("Date Context", style="cyan", width=16)
    results_table.add_column("Flags Detected", style="magenta", width=24)
    results_table.add_column("Status", width=8)

    with console.status("[bold cyan]Executing test suite...[/bold cyan]", spinner="dots"):
        for tc in TEST_CASES:
            qid = tc["id"]
            qtext = tc["question"]
            date_str = tc["date_str"]

            ctx = parse_date_input(date_str)
            results = index.query(qtext, top_n=TOP_N_RESULTS)

            resolved_matches = []
            for sc in results:
                res_clause, _ = resolve_clause_for_context(sc.clause, ctx)
                resolved_matches.append(ScoredClause(clause=res_clause, score=sc.score))

            decision = decide(resolved_matches, ctx=ctx)

            status_ok = (decision.should_answer == tc["expect_answer"])
            has_contra = bool(decision.contradiction)
            contra_ok = (has_contra == tc["expect_contradiction"])
            spanning_ok = (ctx.is_spanning == tc["expect_spanning"])

            top_ids = [r.clause.clause_id for r in resolved_matches]
            clause_ok = True
            if tc["expected_clause"]:
                clause_ok = any(tc["expected_clause"] in cid for cid in top_ids)

            test_passed = status_ok and contra_ok and clause_ok and spanning_ok

            if test_passed:
                passed_count += 1
                status_cell = "[bold green]PASS[/bold green]"
            else:
                status_cell = "[bold red]FAIL[/bold red]"

            top1_str = f"§{resolved_matches[0].clause.clause_id}" if resolved_matches else "None"
            date_cell = tc["date_str"] if tc["date_str"] else "Default (Today)"
            
            flags = []
            if has_contra:
                flags.append("Contradiction")
            if ctx.is_spanning:
                flags.append("Spanning")
            flag_str = ", ".join(flags) if flags else "None"

            results_table.add_row(qid, tc["category"], top1_str, date_cell, flag_str, status_cell)

    console.print(results_table)
    summary_color = "green" if passed_count == total_count else "red"
    console.print(Panel(
        f"[bold {summary_color}]TEST SUMMARY: {passed_count}/{total_count} test cases passed ({passed_count/total_count*100:.0f}%)[/bold {summary_color}]",
        border_style=summary_color,
    ))


def main():
    parser = argparse.ArgumentParser(
        description="Clause-Anchor Policy Manual Assistant (Calder County HSP)",
        epilog="Run with no arguments to launch interactive session mode.",
    )
    parser.add_argument("question", nargs="*", help="The policy question to ask (optional)")
    parser.add_argument(
        "--date", "-d",
        default=None,
        help="As-of or claim date (e.g. 2026-02-15, 2026-03-15, or range 2026-02-20:2026-03-10)",
    )
    parser.add_argument(
        "--run-tests", "-t",
        action="store_true",
        help="Run the automated test suite (Q1-Q16) and display verification summary table",
    )

    args = parser.parse_args()

    # Handle --run-tests flag
    if args.run_tests:
        run_tests_cmd()
        return

    # Check manual existence with human-friendly message
    if not POLICY_MANUAL_PATH.exists():
        console.print(Panel(
            f"[bold red]Error:[/] Policy manual not found at '{POLICY_MANUAL_PATH}'.\n"
            "Please ensure 'data/policy-manual.md' exists in your workspace directory.",
            border_style="red",
            title="[bold red]Missing Manual File[/bold red]",
        ))
        sys.exit(1)

    # Load manual & index
    try:
        clauses = load_clauses(POLICY_MANUAL_PATH.parent)
        index = build_index(clauses)
    except Exception as e:
        console.print(f"[bold red]Error loading policy manual:[/] {e}")
        sys.exit(1)

    # Interactive mode if no question argument provided
    if not args.question:
        run_interactive_loop(index, clauses)
    else:
        question = " ".join(args.question)
        run_pipeline(question, args.date, index, clauses)


if __name__ == "__main__":
    main()
