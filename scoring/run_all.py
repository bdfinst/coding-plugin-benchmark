#!/usr/bin/env python3
"""
run_all.py — the full automated benchmark loop for one plugin: run every
case -> auto-draft its run_record.yaml -> score it -> aggregate ->
snapshot to results/history/.

Usage:
    python scoring/run_all.py --plugin my-plugin
    python scoring/run_all.py --plugin my-plugin --case p1_contradiction --case p3_defect_bundle
    python scoring/run_all.py --plugin my-plugin --dry-run

Requires plugins/<plugin>.yaml (see plugins/_template.yaml) and the `claude`
CLI installed and authenticated (subscription login, or ANTHROPIC_API_KEY) —
used both for the plugin's own `claude -p` calls and for the LLM run-record
extraction / scoring steps.
"""
import argparse
import sys
from pathlib import Path

import aggregate
import claude_cli
import generate_run_record
import run_case
import score_case

REPO_ROOT = Path(__file__).resolve().parent.parent


def discover_cases(cases_dir):
    return sorted(p.parent.name for p in Path(cases_dir).rglob("metadata.yaml"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plugin", required=True)
    parser.add_argument("--case", action="append", dest="cases",
                         help="Restrict to specific case id(s). Repeatable. Default: every case in --cases-dir.")
    parser.add_argument("--cases-dir", default=str(REPO_ROOT / "cases"))
    parser.add_argument("--results-dir", default=str(REPO_ROOT / "results"))
    parser.add_argument("--save-workdir", action="store_true",
                         help="Keep each case's scratch directory under results/<plugin>/<case>/workdir/")
    parser.add_argument("--force", action="store_true",
                         help="Overwrite an existing run_record.yaml instead of writing run_record.auto.yaml")
    parser.add_argument("--dry-run", action="store_true",
                         help="Print the commands each case would run, without executing, extracting, or scoring")
    args = parser.parse_args()

    if not args.dry_run and not claude_cli.available():
        print(
            "The `claude` CLI was not found on PATH — required both to run the "
            "plugin under test and to auto-draft/score run records. Install/log "
            "in to Claude Code and re-run, or pass --dry-run to just inspect the "
            "commands.",
            file=sys.stderr,
        )
        sys.exit(1)

    case_ids = args.cases or discover_cases(args.cases_dir)
    print(f"Running {len(case_ids)} case(s) against plugin '{args.plugin}'...")

    scored = []
    for case_id in case_ids:
        print(f"\n=== {case_id} ===")
        try:
            transcript_path = run_case.run_case(
                args.plugin, case_id,
                cases_dir=args.cases_dir, results_dir=args.results_dir,
                save_workdir=args.save_workdir, dry_run=args.dry_run,
            )
        except Exception as e:
            print(f"  [run] FAILED: {e}", file=sys.stderr)
            continue

        if args.dry_run:
            continue

        try:
            run_record_path = generate_run_record.extract_run_record(transcript_path, force=args.force)
        except Exception as e:
            print(f"  [extract] FAILED: {e}", file=sys.stderr)
            continue

        try:
            score_path, result = score_case.score_one(run_record_path, force_interactive=False)
            print(f"  [score] {case_id}: {result['phase_subtotal']}")
            scored.append(result)
        except Exception as e:
            print(f"  [score] FAILED: {e}", file=sys.stderr)
            continue

    if args.dry_run:
        print("\nDry run complete — nothing was executed, extracted, or scored.")
        return

    if not scored:
        print("\nNo cases scored successfully — skipping aggregate/history.", file=sys.stderr)
        sys.exit(1)

    all_scores = aggregate.find_scores(args.results_dir)
    rows = aggregate.aggregate(all_scores)
    aggregate.write_csv(rows, Path(args.results_dir) / "leaderboard.csv")
    aggregate.print_markdown(rows)

    snapshot_path = aggregate.write_history_snapshot(args.plugin, results_dir=args.results_dir)
    print(f"\nWrote history snapshot: {snapshot_path}")


if __name__ == "__main__":
    main()
