#!/usr/bin/env python3
"""
history_report.py — shows one plugin's score trend across the snapshots
written to results/history/ by aggregate.py's --snapshot-history (or
run_all.py, which calls it automatically after every full run).

Usage:
    python scoring/history_report.py --plugin my-plugin
"""
import argparse
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

FIELDS = ["phase1_requirements", "phase2_build", "phase3_review", "aggregate"]


def load_snapshots(plugin_name, history_dir):
    snaps = []
    for p in Path(history_dir).glob(f"*_{plugin_name}.json"):
        with open(p) as f:
            snaps.append(json.load(f))
    snaps.sort(key=lambda s: s["date"])
    return snaps


def fmt_cell(prev, cur, field):
    if cur is None:
        return "—"
    prev_val = prev.get(field) if prev else None
    if prev_val is None:
        return str(cur)
    delta = round(cur - prev_val, 1)
    sign = "+" if delta >= 0 else ""
    return f"{cur} ({sign}{delta})"


def print_trend(plugin_name, snaps):
    if not snaps:
        print(f"No history snapshots found for '{plugin_name}'.")
        return

    print(f"\nHistory for {plugin_name} — {len(snaps)} snapshot(s)\n")
    header = f"{'Date':<12} {'Phase1':>14} {'Phase2':>14} {'Phase3':>14} {'Aggregate':>14} {'N cases':>8}"
    print(header)
    print("-" * len(header))

    prev = None
    for s in snaps:
        cells = [fmt_cell(prev, s.get(field), field) for field in FIELDS]
        print(f"{s['date']:<12} {cells[0]:>14} {cells[1]:>14} {cells[2]:>14} {cells[3]:>14} "
              f"{s.get('n_cases_scored', ''):>8}")
        prev = s


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plugin", required=True)
    parser.add_argument("--history-dir", default=str(REPO_ROOT / "results" / "history"))
    args = parser.parse_args()

    snaps = load_snapshots(args.plugin, args.history_dir)
    print_trend(args.plugin, snaps)


if __name__ == "__main__":
    main()
