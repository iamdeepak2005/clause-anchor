"""
CLI entry point for clause-anchor (Phase 6 Diagnostic Engine).

Usages:
    Interactive Session Mode:
        python -m clause_anchor

    One-off Command Mode:
        python -m clause_anchor "What is the monthly income threshold for a household of 4?"
        python -m clause_anchor "What is the monthly income threshold for a household of 4?" --date 2026-02-15

    Automated Test Runner Mode:
        python -m clause_anchor --run-tests

    Policy Gap Audit Report:
        python -m clause_anchor --gap-report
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
from clause_anchor.compose import compose_answer, format_refusal, StructuredAnswer
from clause_anchor.config import GEMINI_API_KEY, POLICY_MANUAL_PATH, TOP_N_RESULTS
from clause_anchor.decide import decide
from clause_anchor.gap_register import summarize_register
from clause_anchor.retriever import ScoredClause, build_index
from clause_anchor.temporal import parse_date_input, resolve_clause_for_context

console = Console()


def print_startup_banner():
    """Print the Phase 6 interactive mode startup banner."""
    banner_text = (
        "[bold cyan]Clause-Anchor Policy Assistant[/bold cyan] (Calder County HSP)\n"
        "[dim]Sentence-Level Attribution & Diagnostic Refusal Engine[/dim]\n\n"
        "• [bold green]Interactive Mode:[/] Enter claim dates and policy questions.\n"
        "• Press [bold yellow]Enter[/] on date prompt to reuse previous date (defaults to today).\n"
        "• Type [bold red]exit[/] or [bold red]quit[/] at any prompt to exit.\n"
        "• Run with [bold yellow]--run-tests[/] for 20-question verification suite.\n"
        "• Run with [bold magenta]--gap-report[/] for policy gap audit table."
    )
    console.print(Panel(banner_text, title="[bold blue]Welcome to Clause-Anchor (Phase 6)[/bold blue]", border_style="blue"))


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

        decision = decide(resolved_matches, ctx=ctx, question=question)

        structured_ans: StructuredAnswer | None = None
        if decision.should_answer and GEMINI_API_KEY:
            structured_ans = compose_answer(question, decision, claim_date=date_str or ctx.as_of_date.isoformat())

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
        elif structured_ans:
            # Sentence & Claim-level attribution rendering
            rendered_lines = []
            for s in structured_ans.sentences:
                cids_str = f" [{' '.join(s.clause_ids)}]" if s.clause_ids else ""
                if s.verification_status == "VERIFIED_GROUNDED":
                    rendered_lines.append(f"[bold green]✓ {s.text}[/bold green][dim cyan]{cids_str}[/dim cyan]")
                elif s.verification_status == "UNVERIFIED_GROUNDED":
                    reason = f" ({s.unverified_reason})" if s.unverified_reason else ""
                    rendered_lines.append(f"[bold yellow]⚠ {s.text}[/bold yellow][dim yellow]{cids_str} — [FLAGGED: LLM claimed clause but text does not support{reason}][/dim yellow]")
                else:  # UNGROUNDED
                    rendered_lines.append(f"[bold red]✗ {s.text}[/bold red] [dim red][UNGROUNDED CLAIM][/dim red]")

                # Render sub-claims if multiple claims exist in the sentence
                if len(s.claims) > 1:
                    for idx, c in enumerate(s.claims, 1):
                        c_symbol = "  ├─ Claim" if idx < len(s.claims) else "  └─ Claim"
                        c_status = f"[green]✓ Verified[/green]" if c.verification_status == "VERIFIED_GROUNDED" else f"[yellow]⚠ {c.verification_status}[/yellow]"
                        rendered_lines.append(f"  [dim cyan]{c_symbol} {idx}: {c.text} ({c_status})[/dim cyan]")

            ans_body = "\n\n".join(rendered_lines)
            summary_line = f"\n\n[dim]─── Sentence Verification: [bold green]{structured_ans.verified_count}/{len(structured_ans.sentences)} verified grounded[/bold green], [bold yellow]{structured_ans.unverified_count} unverified[/bold yellow], [bold red]{structured_ans.ungrounded_count} ungrounded[/bold red] ───[/dim]"
            ans_body += summary_line

            # Panel style selection based on overall_status
            if structured_ans.overall_status == "PARTIALLY_SUPPORTED":
                panel_title = "[bold dark_orange]PARTIALLY SUPPORTED POLICY ANSWER[/bold dark_orange]"
                border_col = "dark_orange"
            elif structured_ans.overall_status == "CONFLICT":
                panel_title = "[bold yellow]CONFLICTING POLICY ANSWER[/bold yellow]"
                border_col = "yellow"
            elif structured_ans.overall_status == "NOT_COVERED":
                panel_title = "[bold red]🔴 NOT COVERED FROM POLICY MANUAL[/bold red]"
                border_col = "red"
                ref_text = format_refusal(decision, structured_ans.gap_diagnosis)
                ans_body = ref_text
            else:
                panel_title = "[bold green]VERIFIED GROUNDED POLICY ANSWER[/bold green]"
                border_col = "green"

            console.print(Panel(ans_body, border_style=border_col, title=panel_title))
            console.print(Rule("[dim]Retrieved & Resolved Clauses[/dim]"))
            _print_clauses_rich(decision)
    else:
        refusal_msg = format_refusal(decision, decision.gap_diagnosis)
        console.print(Panel(refusal_msg, border_style="red", title="[bold red]🔴 Out-of-Scope Diagnostic Refusal[/bold red]"))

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
    """Run built-in automated test suite (Q1-Q25) and print Rich summary table."""
    from clause_anchor.config import PROJECT_ROOT
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))

    from tests.test_all import TEST_CASES, run_tests

    console.print(Rule("[bold blue]Running Clause-Anchor Automated Test Suite (25 Evaluation Benchmarks)[/bold blue]"))
    
    if not POLICY_MANUAL_PATH.exists():
        console.print(f"[bold red]Error:[/] Policy manual not found at {POLICY_MANUAL_PATH}")
        sys.exit(1)

    clauses = load_clauses(POLICY_MANUAL_PATH.parent)
    index = build_index(clauses)

    passed_count = 0
    total_count = len(TEST_CASES)

    results_table = Table(title="Test Verification Results (Q1 - Q25)", show_header=True, header_style="bold blue")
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

            decision = decide(resolved_matches, ctx=ctx, question=qtext)

            test_passed = True
            if tc.get("custom_test") == "q17_sentence_verification":
                sample_clause = clauses[0]
                from clause_anchor.compose import verify_sentence_grounding
                valid_attr = verify_sentence_grounding(f"Under §{sample_clause.clause_id}, rules apply.", [f"§{sample_clause.clause_id}"], True, [sample_clause])
                fake_attr = verify_sentence_grounding("Bonus $99,999 awarded.", [f"§{sample_clause.clause_id}"], True, [sample_clause])
                ungrounded_attr = verify_sentence_grounding("Ungrounded claim.", [], False, [sample_clause])
                test_passed = (valid_attr.verification_status == "VERIFIED_GROUNDED" and fake_attr.verification_status == "UNVERIFIED_GROUNDED" and ungrounded_attr.verification_status == "UNGROUNDED")
            elif tc.get("custom_test") == "q18_student_gap_diagnosis":
                from clause_anchor.gap_diagnosis import diagnose_gap
                near_misses = [sc.clause for sc in resolved_matches]
                diag = diagnose_gap(qtext, near_misses, date_str)
                test_passed = bool(diag.closest_clause_id) and bool(diag.hypothetical_resolving_clause)
            elif tc.get("custom_test") == "q19_stage1_refusal_logging":
                test_passed = (not decision.should_answer) and (decision.gap_diagnosis is not None)
            elif tc.get("custom_test") == "q20_gap_register_audit":
                from clause_anchor.gap_register import get_gap_entries
                test_passed = len(get_gap_entries()) >= 1
            elif tc.get("custom_test") == "q23_housing_gap_diagnosis":
                from clause_anchor.gap_diagnosis import diagnose_gap
                near_misses = [sc.clause for sc in resolved_matches]
                diag = diagnose_gap(qtext, near_misses, date_str)
                test_passed = bool(diag.closest_clause_id) and len(diag.gap_description) > 5
            elif tc.get("custom_test") == "q24_sentence_number_mismatch":
                sample_clause = clauses[0]
                from clause_anchor.compose import verify_sentence_grounding
                mismatch_attr = verify_sentence_grounding(f"Under §{sample_clause.clause_id}, allowance is $888,888.", [f"§{sample_clause.clause_id}"], True, [sample_clause])
                test_passed = (mismatch_attr.verification_status == "UNVERIFIED_GROUNDED" and bool(mismatch_attr.unverified_reason) and "888" in mismatch_attr.unverified_reason)
            elif tc.get("custom_test") == "q25_register_persistence":
                from clause_anchor.gap_register import log_gap, get_gap_entries, GapDiagnosis
                dummy_diag = GapDiagnosis("§9.9.9", "Topic", "Gap", "Clause")
                logged = log_gap("Unit Test Question Q25", dummy_diag, "2026-08-23")
                entries = get_gap_entries()
                test_passed = any(e.get("question") == "Unit Test Question Q25" for e in entries)
            else:
                status_ok = (decision.should_answer == tc["expect_answer"])
                has_contra = bool(decision.contradiction)
                contra_ok = (has_contra == tc["expect_contradiction"])
                spanning_ok = (ctx.is_spanning == tc["expect_spanning"])

                top_ids = [r.clause.clause_id for r in resolved_matches]
                clause_ok = True
                if tc["expected_clause"]:
                    clause_ok = any(tc["expected_clause"] in cid for cid in top_ids)

                text_sub_ok = True
                if "expected_text_contains" in tc and tc["expected_text_contains"]:
                    text_sub_ok = any(tc["expected_text_contains"] in r.clause.text for r in resolved_matches)

                test_passed = status_ok and contra_ok and clause_ok and spanning_ok and text_sub_ok

            if test_passed:
                passed_count += 1
                status_cell = "[bold green]PASS[/bold green]"
            else:
                status_cell = "[bold red]FAIL[/bold red]"

            top1_str = f"§{resolved_matches[0].clause.clause_id}" if resolved_matches else "None"
            date_cell = tc["date_str"] if tc["date_str"] else "Default (Today)"
            
            flags = []
            if bool(decision.contradiction):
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
        help="Run the automated test suite (Q1-Q20) and display verification summary table",
    )
    parser.add_argument(
        "--gap-report", "-g",
        action="store_true",
        help="Print accumulated policy gap register table and exit",
    )

    args = parser.parse_args()

    # Handle --gap-report flag
    if args.gap_report:
        summarize_register()
        return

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
