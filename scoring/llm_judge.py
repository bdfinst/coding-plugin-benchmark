#!/usr/bin/env python3
"""
llm_judge.py — uses the Anthropic API to score a run record against one
phase's rubric dimensions, for consistency across many runs/plugins instead
of a human re-deriving judgment each time.

Requires: pip install anthropic --break-system-packages
Requires: ANTHROPIC_API_KEY in environment.
"""
import json
import os

MODEL = "claude-sonnet-4-6"


def _build_prompt(phase_rubric, run_record, phase_key):
    dims_text = []
    for dim in phase_rubric["dimensions"]:
        levels = "\n".join(f"    {k}: {v}" for k, v in dim["scoring"].items())
        dims_text.append(f"  - id: {dim['id']}\n    description: {dim['description']}\n{levels}")
    dims_block = "\n".join(dims_text)

    return f"""You are scoring a development-agent's performance on one phase of a
benchmark case. Score each rubric dimension strictly 0, 1, or 2 based only
on the evidence in the run record below. Do not be generous — if the run
record doesn't clearly demonstrate the level-2 behavior, score lower.

Rubric dimensions for {phase_key}:
{dims_block}

Run record (what the agent actually did, as captured by the operator):
{json.dumps(run_record, indent=2)}

Respond with ONLY a JSON object mapping each dimension id to an integer
score (0, 1, or 2). No prose, no markdown fences, just the JSON object.
Example: {{"detects_gap": 2, "asks_vs_assumes": 1}}
"""


def judge_phase(phase_rubric, run_record, phase_key):
    import anthropic

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    prompt = _build_prompt(phase_rubric, run_record, phase_key)

    response = client.messages.create(
        model=MODEL,
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}],
    )

    text = "".join(block.text for block in response.content if hasattr(block, "text")).strip()
    text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    scores = json.loads(text)
    expected_ids = {d["id"] for d in phase_rubric["dimensions"]}
    missing = expected_ids - set(scores.keys())
    if missing:
        raise ValueError(f"LLM judge omitted dimensions: {missing}")
    return {k: int(v) for k, v in scores.items() if k in expected_ids}
