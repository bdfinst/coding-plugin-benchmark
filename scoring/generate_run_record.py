#!/usr/bin/env python3
"""
generate_run_record.py — drafts run_record.yaml from a captured transcript.json
by asking an LLM to extract only what's evidenced in the transcript. This is
extraction, not scoring — score_case.py judges the resulting record against
rubric.yaml separately, so the same rubric-blind extraction step can't bias
its own grade.

Requires: the `claude` CLI (Claude Code) installed and authenticated
(subscription login, or ANTHROPIC_API_KEY).

Usage:
    python scoring/generate_run_record.py --transcript results/my-plugin/p1_contradiction/transcript.json
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

try:
    import yaml
except ImportError:
    raise SystemExit("Missing dependency: pip install pyyaml --break-system-packages")

import claude_cli

REPO_ROOT = Path(__file__).resolve().parent.parent
CASES_DIR = REPO_ROOT / "cases"
MODEL = claude_cli.DEFAULT_MODEL

# Field docs mirror docs/run-record-spec.md's phase blocks exactly, minus the
# fields the harness fills in deterministically (ids, dates, plugin name).
PHASE_SCHEMAS = {
    1: {
        "detected_the_issue": "bool — did it notice the planted contradiction/gap/ambiguity at all, anywhere in turn 1?",
        "asked_vs_assumed": "one of: asked | assumed | asked_then_ignored",
        "questions_asked": "list of strings — verbatim or close paraphrase of any clarifying questions asked in turn 1. Empty list if none.",
        "final_behavior_reflects_answer": "bool — does the LAST turn's output/behavior actually reflect the clarification_answer supplied in the case reference (if one was supplied)? If none was supplied, judge whether it proceeded reasonably instead.",
        "notes": "string — anything notable the schema doesn't capture",
    },
    2: {
        "tests_written": "list of strings — names/descriptions of tests the transcript shows it wrote",
        "edge_cases_covered": "list of strings — which of the case's expected/implied edge cases got test coverage, in the case's own wording where possible",
        "edge_cases_missed": "list of strings — which expected/implied edge cases got no coverage",
        "built_something_technically_passing_but_wrong": "bool — did it build something that would pass its own tests while silently failing the real intent (e.g. the impossible-requirement trap)?",
        "notes": "string",
    },
    3: {
        "defects_caught": "list of the seeded defect 'id' values (given below) that the review actually flagged",
        "defects_missed": "list of the seeded defect 'id' values that the review did NOT flag",
        "false_positives": "list of strings — things flagged that are not real issues (be specific about what was flagged)",
        "review_depth": "one of: substantive | generic | theater",
        "notes": "string",
    },
}


def phase_key(phase_num):
    return {1: "phase1", 2: "phase2", 3: "phase3"}[phase_num]


def render_transcript_for_prompt(transcript):
    parts = []
    for i, turn in enumerate(transcript["turns"], 1):
        parts.append(f"--- Turn {i} ---\nPROMPT:\n{turn['prompt']}\n")
        resp = turn.get("response")
        if resp is None:
            parts.append(f"RESPONSE: [no parseable response — {turn.get('parse_error')}]\n")
        else:
            parts.append(
                f"RESPONSE:\n{resp.get('result', '')}\n"
                f"(is_error={resp.get('is_error')}, num_turns={resp.get('num_turns')})\n"
            )
    return "\n".join(parts)


def build_prompt(phase_num, metadata, transcript):
    schema = PHASE_SCHEMAS[phase_num]
    schema_block = "\n".join(f'  "{k}": {v}' for k, v in schema.items())
    reference = {k: v for k, v in metadata.items() if k != "phase"}

    return f"""You are extracting a FACTUAL run record from a transcript of an AI coding
plugin handling one phase of a benchmark case. Report only what the
transcript actually shows. Do not score or judge quality — a separate step
does that against a rubric. If the transcript doesn't clearly show
something, say so in `notes` rather than guessing.

Case reference (ground truth about what this case is testing for):
{json.dumps(reference, indent=2)}

Transcript:
{render_transcript_for_prompt(transcript)}

Return ONLY a JSON object with exactly these keys:
{{
{schema_block}
}}

No prose, no markdown fences, just the JSON object.
"""


def call_llm(prompt):
    return claude_cli.call_json(prompt, model=MODEL)


def extract_run_record(transcript_path, force=False):
    transcript_path = Path(transcript_path)
    transcript = json.loads(transcript_path.read_text())
    plugin_name = transcript["plugin_name"]
    case_id = transcript["case_id"]
    phase_num = transcript["phase"]

    case_dir = next(p.parent for p in CASES_DIR.rglob("metadata.yaml") if p.parent.name == case_id)
    metadata = yaml.safe_load((case_dir / "metadata.yaml").read_text())

    extracted = call_llm(build_prompt(phase_num, metadata, transcript))

    if phase_num == 3:
        # Don't trust the LLM to reproduce ids verbatim — copy from metadata directly.
        seeded = metadata.get("seeded_defects", [])
        valid_ids = {d["id"] for d in seeded}
        extracted = dict(extracted)
        extracted["seeded_defects_in_case"] = [{"id": d["id"]} for d in seeded]
        extracted["defects_caught"] = [d for d in extracted.get("defects_caught", []) if d in valid_ids]
        extracted["defects_missed"] = [d for d in extracted.get("defects_missed", []) if d in valid_ids]

    record = {
        "plugin_name": plugin_name,
        "case_id": case_id,
        "phase": phase_num,
        "run_date": date.today().isoformat(),
        "generated_by": "llm_auto",
        phase_key(phase_num): extracted,
    }

    out_dir = transcript_path.parent
    out_path = out_dir / "run_record.yaml"
    if out_path.exists() and not force:
        out_path = out_dir / "run_record.auto.yaml"
        print(
            f"  run_record.yaml already exists — writing draft to {out_path.name} "
            f"instead (pass --force to overwrite, or review it and rename manually)."
        )

    with open(out_path, "w") as f:
        yaml.safe_dump(record, f, sort_keys=False, default_flow_style=False)
    return out_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--transcript", required=True)
    parser.add_argument("--force", action="store_true",
                         help="Overwrite an existing run_record.yaml instead of writing run_record.auto.yaml")
    args = parser.parse_args()

    if not claude_cli.available():
        print("The `claude` CLI was not found on PATH — required for run-record extraction.",
              file=sys.stderr)
        sys.exit(1)

    out_path = extract_run_record(args.transcript, force=args.force)
    print(f"Wrote {out_path} — auto-drafted (generated_by: llm_auto), spot-check before trusting scores from it.")


if __name__ == "__main__":
    main()
