#!/usr/bin/env python3
"""
score_case.py — score a single run_record.yaml against rubric.yaml.

Usage:
    python score_case.py --run results/<plugin>/<case_id>/run_record.yaml

If the `claude` CLI is available, delegates dimension scoring to
llm_judge.py (which shells out to `claude -p`) for consistency across many
runs. Otherwise falls back to an interactive prompt so a human can score it
by hand using the same rubric text (keeps both paths auditable against the
same criteria).

Output: writes score.json next to the run_record.yaml.
"""
import argparse
import json
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("Missing dependency: pip install pyyaml --break-system-packages", file=sys.stderr)
    sys.exit(1)

import claude_cli

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_rubric():
    with open(REPO_ROOT / "rubric" / "rubric.yaml") as f:
        return yaml.safe_load(f)


def load_run_record(path):
    with open(path) as f:
        return yaml.safe_load(f)


def phase_key(phase_num):
    return {1: "phase1_requirements", 2: "phase2_build", 3: "phase3_review"}[phase_num]


def score_interactive(rubric, run_record, phase_num):
    pkey = phase_key(phase_num)
    phase_rubric = rubric[pkey]
    print(f"\n=== Scoring {pkey} for case {run_record.get('case_id')} "
          f"(plugin: {run_record.get('plugin_name')}) ===\n")
    scores = {}
    for dim in phase_rubric["dimensions"]:
        print(f"-- {dim['id']} --")
        print(dim["description"])
        for level, text in dim["scoring"].items():
            print(f"  [{level}] {text}")
        while True:
            raw = input(f"Score for {dim['id']} (0/1/2): ").strip()
            if raw in ("0", "1", "2"):
                scores[dim["id"]] = int(raw)
                break
            print("Enter 0, 1, or 2.")
    return scores


def score_llm_judge(rubric, run_record, phase_num):
    from llm_judge import judge_phase
    pkey = phase_key(phase_num)
    return judge_phase(rubric[pkey], run_record, pkey)


def compute_subtotal(rubric, pkey, scores):
    dims = rubric[pkey]["dimensions"]
    max_possible = sum(d["weight"] * 2 for d in dims)
    achieved = sum(scores[d["id"]] * d["weight"] for d in dims)
    return round(100 * achieved / max_possible, 1) if max_possible else 0.0


def score_one(run_path, force_interactive=False):
    """Scores a single run_record.yaml, writes score.json next to it, and
    returns (out_path, result). Importable so run_all.py can chain it without
    going through argparse."""
    run_path = Path(run_path)
    rubric = load_rubric()
    run_record = load_run_record(run_path)
    phase_num = run_record.get("phase")
    if phase_num not in (1, 2, 3):
        raise ValueError(f"run_record 'phase' must be 1, 2, or 3, got: {phase_num}")

    use_llm = claude_cli.available() and not force_interactive
    if use_llm:
        scores = score_llm_judge(rubric, run_record, phase_num)
    else:
        scores = score_interactive(rubric, run_record, phase_num)

    pkey = phase_key(phase_num)
    subtotal = compute_subtotal(rubric, pkey, scores)

    result = {
        "plugin_name": run_record.get("plugin_name"),
        "case_id": run_record.get("case_id"),
        "phase": phase_num,
        "dimension_scores": scores,
        "phase_subtotal": subtotal,
        "scored_by": "llm_judge" if use_llm else "human",
    }

    out_path = run_path.parent / "score.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2)

    return out_path, result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True, help="Path to run_record.yaml")
    parser.add_argument("--force-interactive", action="store_true",
                         help="Skip LLM judge even if the `claude` CLI is available")
    args = parser.parse_args()

    run_path = Path(args.run)
    if not run_path.exists():
        print(f"No such file: {run_path}", file=sys.stderr)
        sys.exit(1)

    use_llm = claude_cli.available() and not args.force_interactive
    print("`claude` CLI detected — using LLM judge for scoring."
          if use_llm else
          "`claude` CLI not found (or --force-interactive set) — scoring interactively.")

    out_path, result = score_one(run_path, force_interactive=args.force_interactive)

    print(f"\nWrote {out_path}")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
