import hashlib, os, sys
from pathlib import Path

VERSION = "0.4.1"
CHECKOUT = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = CHECKOUT if (CHECKOUT / "manifest.toml").is_file() else Path.home() / "AgentRules"
ROOT = Path(os.environ.get("AGENTRULES_HOME", str(DEFAULT_ROOT))).resolve()
TEMPLATES = ROOT / "templates"
DEFAULT_DIR = TEMPLATES / "default"     # inherited by every profile
PROFILES_DIR = TEMPLATES / "profiles"   # one folder per profile
EXTRAS_DIR = TEMPLATES / "extras"       # available, active in no profile (-w / profile add)
RULES_DIR = DEFAULT_DIR / "rules"       # 00-main lives here; `new rule` writes here
SKILLS_DIR = DEFAULT_DIR / "skills"     # `new skill` writes to skills/local here
VENDOR_DIR = EXTRAS_DIR / "skills" / "vendor"  # `vendor add` writes new packs here


def source_dirs():
    """default, each profile, extras: every folder that holds rules/, skills/, mcp/."""
    profiles = sorted(p for p in PROFILES_DIR.iterdir() if p.is_dir()) if PROFILES_DIR.is_dir() else []
    return [DEFAULT_DIR, *profiles, EXTRAS_DIR]


def vendor_pack_dir(pack):
    """Folder of a vendor pack wherever it lives; new packs go to VENDOR_DIR."""
    return next((d / "skills" / "vendor" / pack for d in source_dirs() if (d / "skills" / "vendor" / pack).is_dir()),
                VENDOR_DIR / pack)


LOCAL_DIR = ROOT / "local"
LOCAL = LOCAL_DIR / "config.toml"       # personal settings (gitignored)
LEGACY_LOCAL = ROOT / "local.toml"      # 0.3 location; read until `callrules migrate` in the checkout moves it
LOCAL_PROFILES = LOCAL_DIR / "profiles"  # own profiles, and overlays named like a shared profile
OVERLAY = LOCAL_PROFILES / "default" / "profile.toml"  # personal changes to every profile
LEGACY_PROFILE = "frontend-template"    # a lock from 0.3 (no profile) had this setup


def local_config():
    """local/config.toml, or local.toml while only the old file exists."""
    return LEGACY_LOCAL if LEGACY_LOCAL.exists() and not LOCAL.exists() else LOCAL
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
