#!/usr/bin/env python3
"""
aggregate.py — walks results/<plugin>/<case_id>/score.json files and produces
a leaderboard comparing plugins, broken out by phase (never aggregate-only).

Usage:
    python aggregate.py
    python aggregate.py --results-dir results --out-csv results/leaderboard.csv
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

REPO_ROOT = Path(__file__).resolve().parent.parent

PHASE_WEIGHTS = {1: 0.33, 2: 0.33, 3: 0.34}  # matches rubric.yaml weight_in_aggregate


def find_scores(results_dir):
    scores = []
    for score_path in Path(results_dir).rglob("score.json"):
        with open(score_path) as f:
            scores.append(json.load(f))
    return scores


def aggregate(scores):
    # plugin_name -> phase -> list of phase_subtotal
    by_plugin_phase = defaultdict(lambda: defaultdict(list))
    for s in scores:
        by_plugin_phase[s["plugin_name"]][s["phase"]].append(s["phase_subtotal"])

    rows = []
    for plugin, phases in by_plugin_phase.items():
        phase_avgs = {}
        for phase_num in (1, 2, 3):
            vals = phases.get(phase_num, [])
            phase_avgs[phase_num] = round(sum(vals) / len(vals), 1) if vals else None

        available = {p: v for p, v in phase_avgs.items() if v is not None}
        if available:
            total_weight = sum(PHASE_WEIGHTS[p] for p in available)
            weighted = sum(v * PHASE_WEIGHTS[p] for p, v in available.items()) / total_weight
        else:
            weighted = None

        rows.append({
            "plugin_name": plugin,
            "phase1_requirements": phase_avgs[1],
            "phase2_build": phase_avgs[2],
            "phase3_review": phase_avgs[3],
            "aggregate": round(weighted, 1) if weighted is not None else None,
            "n_cases_scored": sum(len(v) for v in phases.values()),
        })

    rows.sort(key=lambda r: (r["aggregate"] is None, -(r["aggregate"] or 0)))
    return rows


def write_csv(rows, out_path):
    fieldnames = ["plugin_name", "phase1_requirements", "phase2_build",
                  "phase3_review", "aggregate", "n_cases_scored"]
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def print_markdown(rows):
    print("\n| Plugin | Phase 1 (Reqs) | Phase 2 (Build) | Phase 3 (Review) | Aggregate | N cases |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        def fmt(v):
            return "—" if v is None else v
        print(f"| {r['plugin_name']} | {fmt(r['phase1_requirements'])} | "
              f"{fmt(r['phase2_build'])} | {fmt(r['phase3_review'])} | "
              f"**{fmt(r['aggregate'])}** | {r['n_cases_scored']} |")
    print("\nNote: never read the Aggregate column alone — a plugin can be strong "
          "in one phase and weak in another; check the per-phase columns for where.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-dir", default=str(REPO_ROOT / "results"))
    parser.add_argument("--out-csv", default=str(REPO_ROOT / "results" / "leaderboard.csv"))
    args = parser.parse_args()

    scores = find_scores(args.results_dir)
    if not scores:
        print(f"No score.json files found under {args.results_dir}. "
              "Run score_case.py on your run records first.")
        return

    rows = aggregate(scores)
    write_csv(rows, args.out_csv)
    print(f"Wrote {args.out_csv}")
    print_markdown(rows)


if __name__ == "__main__":
    main()
