# Plugin adapters

An adapter tells the automated runner (`scoring/run_case.py`, `scoring/run_all.py`)
how to invoke one specific plugin headlessly. Copy `_template.yaml` to
`<plugin_name>.yaml` in this directory and fill it in — the filename (minus
`.yaml`) is the plugin's identity everywhere else in the benchmark (results
directory, leaderboard rows, history snapshots).

This mechanism only applies to plugins that run inside Claude Code and can be
driven non-interactively via `claude -p`. If the plugin under test is a
different framework entirely, skip the adapter and use the manual workflow
described in the top-level README instead — the scoring/aggregation/history
tooling doesn't care how a `run_record.yaml` came to exist.

## Isolation model

Every case is run as:

```
claude -p \
  --safe-mode \
  --plugin-dir <plugin_dir> \
  --permission-mode <permission_mode> \
  --output-format json \
  "<case prompt>"
```

with the working directory set to a fresh, empty scratch directory that is
deleted after the case finishes (unless `--save-workdir` is passed to the
runner).

- **`--safe-mode`** strips every ambient CLAUDE.md, skill, plugin, hook, and
  MCP config — both your global `~/.claude` setup and anything a project
  directory would normally contribute. Nothing loads except what this adapter
  explicitly declares.
- **`--plugin-dir`** loads exactly one plugin, for that one session only. It
  is never installed into your global Claude Code config, so it can't leak
  into unrelated sessions and other installed plugins can't leak into this
  test.
- **A throwaway scratch cwd per case** means cases can't see each other's
  artifacts and nothing lands in your real projects.

What this does **not** do: sandbox the filesystem or network. A plugin
running with `acceptEdits` or `bypassPermissions` can still run arbitrary
Bash commands and touch anything the OS-level user running the benchmark can
touch — it's just scoped to a directory nobody cares about, not walled off at
the OS level. If you're testing a plugin whose code you don't fully trust, or
that needs `bypassPermissions`, don't rely on this alone — run it inside a
container or VM you're prepared to throw away.

## Fields

See `_template.yaml` for the full field list and defaults. The only required
fields are `plugin_name` (must match the filename) and `plugin_dir`.

## Two-turn phase 1 cases

Phase 1 cases test whether a plugin asks a clarifying question *and* whether
the final build honors the answer. Since `claude -p` is single-shot per
invocation, `run_case.py` simulates the follow-up turn itself: if the case's
`metadata.yaml` has a `clarification_answer` field, the runner sends it as a
second turn via `--resume <session_id>` after turn 1 completes, regardless of
whether turn 1 actually asked a question — this mirrors an operator handing
over the "right answer" either because it was asked for or proactively, and
keeps the flow deterministic and reproducible across plugins. Cases with no
`clarification_answer` (the clean control case) stay single-turn.
