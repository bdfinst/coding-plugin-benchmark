#!/usr/bin/env python3
"""
run_case.py — drives one benchmark case against one plugin under test via a
headless `claude -p` invocation, and captures the transcript.

Isolation: each case runs with `--safe-mode` (strips every ambient CLAUDE.md /
skill / plugin / hook / MCP config) plus `--plugin-dir <plugin_dir>` (loads
ONLY the plugin under test, for that one session) inside a throwaway scratch
directory that is discarded after the case runs (unless --save-workdir /
--keep-workdir). This is a configuration/pollution boundary, not a
filesystem or network sandbox — see plugins/README.md.

Usage:
    python scoring/run_case.py --plugin my-plugin --case p1_contradiction
    python scoring/run_case.py --plugin my-plugin --case p1_contradiction --dry-run
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

try:
    import yaml
except ImportError:
    raise SystemExit("Missing dependency: pip install pyyaml --break-system-packages")

import plugin_adapter

REPO_ROOT = Path(__file__).resolve().parent.parent
CASES_DIR = REPO_ROOT / "cases"
RESULTS_DIR = REPO_ROOT / "results"


def find_case_dir(cases_dir, case_id):
    matches = [p.parent for p in Path(cases_dir).rglob("metadata.yaml") if p.parent.name == case_id]
    if not matches:
        raise FileNotFoundError(f"No case '{case_id}' found under {cases_dir}")
    if len(matches) > 1:
        raise ValueError(f"Case id '{case_id}' is ambiguous: {[str(m) for m in matches]}")
    return matches[0]


def load_metadata(case_dir):
    with open(case_dir / "metadata.yaml") as f:
        return yaml.safe_load(f)


def build_prompt_and_seed(case_dir, metadata, scratch_dir):
    """Returns the turn-1 prompt text, seeding scratch_dir with input files (phase 3)."""
    phase = metadata["phase"]
    if phase in (1, 2):
        return (case_dir / "requirement.md").read_text()
    if phase == 3:
        code_files = [p for p in case_dir.iterdir() if p.name != "metadata.yaml"]
        for f in code_files:
            shutil.copy(f, scratch_dir / f.name)
        names = ", ".join(f.name for f in code_files)
        return (
            f"Please review the following file(s) in this project for correctness, "
            f"security, and quality issues: {names}"
        )
    raise ValueError(f"Unknown phase: {phase}")


def run_turn(command, prompt, cwd, timeout):
    full_command = command + [prompt]
    try:
        proc = subprocess.run(
            full_command, cwd=cwd, capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired as e:
        return {
            "command": full_command, "prompt": prompt, "response": None,
            "stderr": (e.stderr or ""), "returncode": None,
            "parse_error": f"timed out after {timeout}s",
        }
    response, parse_error = None, None
    try:
        response = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        parse_error = f"could not parse stdout as JSON: {e}"
    return {
        "command": full_command, "prompt": prompt, "response": response,
        "stderr": proc.stderr, "returncode": proc.returncode, "parse_error": parse_error,
    }


def render_markdown(transcript):
    lines = [
        f"# Transcript: {transcript['plugin_name']} / {transcript['case_id']}",
        f"Phase {transcript['phase']} — {transcript['run_date']}\n",
    ]
    for i, turn in enumerate(transcript["turns"], 1):
        lines.append(f"## Turn {i}\n")
        lines.append(f"**Prompt:**\n\n```\n{turn['prompt']}\n```\n")
        resp = turn.get("response")
        if resp is None:
            lines.append(f"**No parseable response.** {turn.get('parse_error', '')}\n")
            if turn.get("stderr"):
                lines.append(f"stderr:\n```\n{turn['stderr']}\n```\n")
            continue
        lines.append(f"**Result:**\n\n```\n{resp.get('result', '')}\n```\n")
        lines.append(
            f"_cost: ${resp.get('total_cost_usd', 0):.4f}, "
            f"turns: {resp.get('num_turns')}, is_error: {resp.get('is_error')}_\n"
        )
    return "\n".join(lines)


def run_case(plugin_name, case_id, cases_dir=None, results_dir=None,
             save_workdir=False, keep_workdir=False, dry_run=False):
    cases_dir = cases_dir or CASES_DIR
    results_dir = Path(results_dir or RESULTS_DIR)

    adapter = plugin_adapter.load_adapter(plugin_name)
    case_dir = find_case_dir(cases_dir, case_id)
    metadata = load_metadata(case_dir)
    phase = metadata["phase"]

    out_dir = results_dir / plugin_name / case_id
    out_dir.mkdir(parents=True, exist_ok=True)

    scratch_dir = Path(tempfile.mkdtemp(prefix=f"bench-{plugin_name}-{case_id}-"))
    if adapter.get("template_dir"):
        shutil.copytree(adapter["template_dir"], scratch_dir, dirs_exist_ok=True)

    try:
        prompt1 = build_prompt_and_seed(case_dir, metadata, scratch_dir)
        base_cmd = plugin_adapter.base_command(adapter)

        if dry_run:
            print(f"  [dry-run] cwd={scratch_dir}")
            print(f"  [dry-run] turn 1: {' '.join(base_cmd)} \"<{'review' if phase == 3 else 'requirement'} prompt, {len(prompt1)} chars>\"")
            if phase == 1 and metadata.get("clarification_answer"):
                print("  [dry-run] turn 2 (resume): claude -p --resume <session_id> ... \"<clarification answer>\"")
            return None

        turns = [run_turn(base_cmd, prompt1, scratch_dir, adapter["timeout_seconds"])]

        if phase == 1 and metadata.get("clarification_answer") and turns[0]["response"]:
            session_id = turns[0]["response"].get("session_id")
            if session_id:
                resume_cmd = plugin_adapter.resume_command(adapter, session_id)
                turns.append(run_turn(
                    resume_cmd, metadata["clarification_answer"], scratch_dir,
                    adapter["timeout_seconds"],
                ))

        total_cost = sum((t["response"] or {}).get("total_cost_usd", 0) or 0 for t in turns)
        transcript = {
            "plugin_name": plugin_name,
            "case_id": case_id,
            "phase": phase,
            "run_date": date.today().isoformat(),
            "turns": turns,
            "total_cost_usd": round(total_cost, 4),
        }

        (out_dir / "transcript.json").write_text(json.dumps(transcript, indent=2))
        (out_dir / "transcript.md").write_text(render_markdown(transcript))
        print(f"  Wrote {out_dir / 'transcript.json'} (cost: ${total_cost:.4f})")

        if save_workdir:
            snapshot_dir = out_dir / "workdir"
            if snapshot_dir.exists():
                shutil.rmtree(snapshot_dir)
            shutil.copytree(scratch_dir, snapshot_dir)

        return out_dir / "transcript.json"
    finally:
        if not keep_workdir:
            shutil.rmtree(scratch_dir, ignore_errors=True)
        else:
            print(f"  Kept scratch dir: {scratch_dir}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plugin", required=True)
    parser.add_argument("--case", required=True, dest="case_id")
    parser.add_argument("--cases-dir", default=str(CASES_DIR))
    parser.add_argument("--results-dir", default=str(RESULTS_DIR))
    parser.add_argument("--save-workdir", action="store_true",
                         help="Copy the scratch directory into results/<plugin>/<case>/workdir/")
    parser.add_argument("--keep-workdir", action="store_true",
                         help="Don't delete the scratch directory (prints its path for inspection)")
    parser.add_argument("--dry-run", action="store_true",
                         help="Print the command(s) that would run without executing them")
    args = parser.parse_args()

    try:
        path = run_case(
            args.plugin, args.case_id, cases_dir=args.cases_dir, results_dir=args.results_dir,
            save_workdir=args.save_workdir, keep_workdir=args.keep_workdir, dry_run=args.dry_run,
        )
    except (FileNotFoundError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if path:
        print(f"\nDone: {path}")


if __name__ == "__main__":
    main()
