import hashlib, os, sys
from pathlib import Path

VERSION = "0.2.0"
CHECKOUT = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = CHECKOUT if (CHECKOUT / "manifest.toml").is_file() else Path.home() / "AgentRules"
ROOT = Path(os.environ.get("AGENTRULES_HOME", str(DEFAULT_ROOT))).resolve()
LOCAL = ROOT / "local.toml"
LOCAL_DIR = ROOT / "local"
TODO_MARK = "TODO(callrules)"
LOCK = ".callrules.lock"
AGENTS = ["cursor", "claude", "codex", "gemini", "antigravity", "copilot", "generic"]
# agents without native glob rules: conditional rules go into AGENTS.md ("Conditional" sections)
NO_GLOB = ("codex", "gemini", "generic")
# agents that read .agents/skills; claude uses .claude/skills
AGENTS_DIR = ("cursor", "antigravity", "generic", "codex", "gemini", "copilot")
BEGIN = "<!-- callrules:begin (generated from AgentRules; edit there) -->"
OLD_BEGINS = ("<!-- callrules:begin (generated dari ~/AgentRules; edit di sana) -->",)
END = "<!-- callrules:end -->"
CMDS = {"install", "migrate", "update", "uninstall", "build", "doctor", "list", "status"}


def find_begin(txt):
    """Index of the callrules block start (current or older marker), or -1."""
    return next((i for i in (txt.find(b) for b in (BEGIN, *OLD_BEGINS)) if i >= 0), -1)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def die(msg):
    print(f"callrules: {msg}", file=sys.stderr)
    sys.exit(2)


def deep_merge(base, over):
    """Tables merge per key; other values (including lists) are replaced."""
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            deep_merge(base[k], v)
        else:
            base[k] = v
    return base
