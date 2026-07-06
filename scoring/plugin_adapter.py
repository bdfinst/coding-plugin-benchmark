"""
plugin_adapter.py — loads plugins/<name>.yaml adapters and builds the isolated
`claude` invocation used by run_case.py. See plugins/README.md for the
isolation model and field reference.
"""
from pathlib import Path

try:
    import yaml
except ImportError:
    raise SystemExit("Missing dependency: pip install pyyaml --break-system-packages")

REPO_ROOT = Path(__file__).resolve().parent.parent
PLUGINS_DIR = REPO_ROOT / "plugins"

DEFAULTS = {
    "description": "",
    "permission_mode": "acceptEdits",
    "model": None,
    "max_budget_usd": 3.0,
    "timeout_seconds": 1800,
    "template_dir": None,
    "extra_args": [],
}

REQUIRED_FIELDS = ("plugin_name", "plugin_dir")


def load_adapter(plugin_name):
    path = PLUGINS_DIR / f"{plugin_name}.yaml"
    if not path.exists():
        raise FileNotFoundError(
            f"No plugin adapter at {path}. Copy plugins/_template.yaml to "
            f"plugins/{plugin_name}.yaml and fill it in."
        )
    with open(path) as f:
        cfg = yaml.safe_load(f) or {}

    merged = {**DEFAULTS, **cfg}
    for field in REQUIRED_FIELDS:
        if not merged.get(field):
            raise ValueError(f"{path} is missing required field: {field}")
    if merged["plugin_name"] != plugin_name:
        raise ValueError(
            f"{path}: plugin_name '{merged['plugin_name']}' does not match "
            f"filename '{plugin_name}.yaml'"
        )

    plugin_dir = Path(merged["plugin_dir"]).expanduser()
    if not plugin_dir.is_dir():
        raise FileNotFoundError(f"{path}: plugin_dir does not exist: {plugin_dir}")
    merged["plugin_dir"] = str(plugin_dir)

    if merged.get("template_dir"):
        template_dir = Path(merged["template_dir"]).expanduser()
        if not template_dir.is_dir():
            raise FileNotFoundError(f"{path}: template_dir does not exist: {template_dir}")
        merged["template_dir"] = str(template_dir)

    return merged


def _shared_flags(adapter):
    flags = [
        "--safe-mode",
        "--plugin-dir", adapter["plugin_dir"],
        "--permission-mode", adapter["permission_mode"],
        "--output-format", "json",
    ]
    if adapter.get("model"):
        flags += ["--model", adapter["model"]]
    if adapter.get("max_budget_usd"):
        flags += ["--max-budget-usd", str(adapter["max_budget_usd"])]
    flags += list(adapter.get("extra_args") or [])
    return flags


def base_command(adapter):
    """Command for a fresh session. The prompt is appended by the caller."""
    return ["claude", "-p"] + _shared_flags(adapter)


def resume_command(adapter, session_id):
    """Command that continues an existing session. The prompt is appended by the caller."""
    return ["claude", "-p", "--resume", session_id] + _shared_flags(adapter)
