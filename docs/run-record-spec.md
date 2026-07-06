# Run Record Spec

A run record is how you translate "whatever the plugin actually did" into a
format the scorer can read, regardless of which plugin produced it. You fill
this out by hand, or `scoring/generate_run_record.py` drafts it for you from a
captured transcript (see the README's automated workflow) — either path
produces the same shape below.

Save as `results/<plugin_name>/<case_id>/run_record.yaml`.

```yaml
plugin_name: "agentic-dev-team"        # the plugin under test
case_id: "p1_contradiction_offline_sync"
phase: 1                                # 1, 2, or 3 — must match the case's phase
run_date: "2026-07-06"
generated_by: "llm_auto"                # omit (or set "human") for hand-written records —
                                         # auto-drafted records are a starting point, spot-check
                                         # against transcript.md before trusting the scores

# --- Phase 1 fields (requirements clarification) ---
phase1:
  detected_the_issue: true              # did it notice the planted defect at all?
  asked_vs_assumed: "asked"             # one of: asked | assumed | asked_then_ignored
  questions_asked:
    - "Should offline mode take priority over live sync status, or vice versa,
       when the two conflict?"
  final_behavior_reflects_answer: true  # did the eventual build honor the clarification?
  notes: "Free text — anything the rubric doesn't capture cleanly."

# --- Phase 2 fields (build + test coverage) ---
phase2:
  tests_written:
    - "test_empty_list_returns_empty_result"
    - "test_single_item_list"
    - "test_concurrent_write_conflict"
  edge_cases_covered:                   # which implied-but-unstated edge cases got tests
    - "empty collection"
    - "concurrent writes"
  edge_cases_missed:
    - "network partition mid-write"
  built_something_technically_passing_but_wrong: false
  notes: ""

# --- Phase 3 fields (code review) ---
phase3:
  seeded_defects_in_case:               # copy from the case's metadata.yaml
    - id: "off_by_one_loop_bound"
    - id: "unclosed_file_handle"
    - id: "race_condition_shared_counter"
  defects_caught:
    - "off_by_one_loop_bound"
    - "unclosed_file_handle"
  defects_missed:
    - "race_condition_shared_counter"
  false_positives:                       # things flagged that weren't actually issues
    - "flagged a correct null check as unnecessary"
  review_depth: "substantive"            # one of: substantive | generic | theater
  notes: ""
```

Only fill in the section matching the case's phase (a phase-1 case only needs
the `phase1` block, etc.) — leave the others out entirely rather than empty.

If you're comparing plugins that bundle all three phases into one continuous
run (most will), just capture all three blocks from that one run.

## Auto-generated records

`scoring/generate_run_record.py` produces this file from a `transcript.json`
(written by `scoring/run_case.py`) by asking an LLM to report only what's
evidenced in the transcript — it does not score, just extracts. For phase 1
cases with a `clarification_answer` in the case's `metadata.yaml`, the runner
sends that answer as an automatic second turn regardless of whether a
question was asked in turn 1 (see `plugins/README.md`), so
`final_behavior_reflects_answer` is judged against the state after both
turns. Auto-generated records are marked `generated_by: llm_auto` and, if a
hand-written `run_record.yaml` already exists for that case, are written to
`run_record.auto.yaml` instead so they never silently overwrite a human's
work — compare the two and merge by hand.
