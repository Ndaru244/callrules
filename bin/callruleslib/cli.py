"""callrules: install agent rules, skills, and MCP from a callrules checkout into a project (one setup for all).

Commands:
  callrules --version
  callrules [install] [DIR] [-a cursor,claude,codex,gemini,antigravity,copilot,generic|all] [-w add] [-x drop] [--no-mcp] [--apply|-n]
  Agents that only read AGENTS.md (Windsurf, opencode, and others): -a generic --apply. Copilot CLI MCP is pasted into ~/.copilot; VS Code uses .vscode/mcp.json.
  Flow: install --apply → status / migrate → uninstall. A project with no lock only previews until --apply.
  (per-machine skill/MCP choices: local.toml overrides manifest.toml in the source checkout; see README)
  callrules migrate [DIR] [--apply]   (dry-run by default; only updates files you have not edited)
  callrules uninstall [DIR] [--apply] (dry-run by default; remove unedited managed files, keep edits)
  callrules build [--local]           (kits from manifest.toml; --local also applies local.toml)
  callrules doctor [DIR]              (sources, token overhead, CLI tools, MCP, project status; --mcp starts each server)
  callrules status [DIR] | list

Authoring sources (rules/, skills/, manifest.toml):
  callrules new rule NN-name -d "when it applies" [-g 'glob,glob']  (00-19 always on, 20-49 glob; 50+ = project)
  callrules new skill name -d "Use when ..." [--optional]
  callrules new remove rule|skill NAME   (drop the file and its manifest or local.toml entry)
  callrules vendor add <url-repo> [-s skill,skill | --all] [--pack P] [--ref R] [--optional] [-n]
  callrules vendor update [pack ...] [--ref R] [-n]                 (then doctor + build automatically)
  callrules vendor remove <pack|skill> ... [-n]                   (folder + manifest; drops [vendor] when empty)
"""

import argparse, sys
from pathlib import Path

from callruleslib.author import new_cmd, vendor_cmd
from callruleslib.doctor import doctor
from callruleslib.install import check_target, read_lock, run, status, uninstall
from callruleslib.kits import build, list_
from callruleslib.manifest import manifest
from callruleslib.paths import AGENTS, CMDS, LOCK, VERSION, die


def main():
    # a Windows pipe uses a narrow code page: print "?" for what it cannot hold instead of crashing
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    argv = sys.argv[1:]
    if argv and argv[0] == "new":
        return new_cmd(argv[1:])
    if argv and argv[0] == "vendor":
        return vendor_cmd(argv[1:])
    if argv and argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd = argv.pop(0) if argv and argv[0] in CMDS else "install"
    ap = argparse.ArgumentParser(prog=f"callrules {cmd}")
    ap.add_argument("--version", action="version", version=f"callrules {VERSION}")
    ap.add_argument("dir", nargs="?", default=".")
    ap.add_argument("-p", "--profile", help="deprecated: one setup for all, this option is ignored")
    ap.add_argument("-a", "--agents", help="cursor,claude,codex,gemini,antigravity,copilot,generic or all")
    ap.add_argument("-w", "--with", dest="with_", help="add optional skills/MCP (comma-separated; `none` = clear)")
    ap.add_argument("-x", "--without", help="drop skills/MCP from the setup (comma-separated; `none` = clear)")
    ap.add_argument("--no-mcp", action="store_true")
    ap.add_argument("-n", "--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true", help="install (first time), migrate, uninstall: write changes")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--mcp", action="store_true", help="doctor: start each MCP server and test initialize")
    ap.add_argument("--local", action="store_true", help="build: merge local.toml into the kits")
    a = ap.parse_args(argv)
    if cmd == "list":
        return list_()
    if cmd == "build":
        return build(merge_local=a.local)
    if a.dir in AGENTS + ["all"] and "/" not in a.dir and "\\" not in a.dir:
        die(f"'{a.dir}' was read as the target folder; did you mean `-a {a.dir}`? Use ./{a.dir} if that folder is the project.")
    target = Path(a.dir).expanduser().resolve()
    if cmd == "doctor":
        return doctor(target if a.dir != "." or (target / LOCK).exists() else None, check_mcp=a.mcp)
    if cmd == "status":
        return status(target)
    if cmd == "uninstall":
        dry = not a.apply or a.dry_run
        uninstall(target, dry=dry, verbose=a.verbose)
        return 0
    check_target(target)
    m = manifest()
    lock = read_lock(target) if target.exists() else None
    split = lambda s: [x.strip() for x in s.split(",") if x.strip()]
    if a.profile:
        print(f"  ! -p/--profile ('{a.profile}') ignored: one setup for all")
    agents = split(a.agents) if a.agents else (lock or {}).get("agents") or list(m["defaults"]["agents"])
    if "all" in agents:
        agents = list(AGENTS)
    pick = lambda v, key: (lock or {}).get(key, []) if v is None else ([] if v.strip().lower() == "none" else split(v))
    with_ = pick(a.with_, "with")
    without = pick(a.without, "without")
    no_mcp = a.no_mcp or (lock or {}).get("no_mcp", False)
    if cmd == "install":
        first = not lock
        dry = a.dry_run or (first and not a.apply)
        if not dry:
            target.mkdir(parents=True, exist_ok=True)
        st = run(target, agents, with_, no_mcp, "install", dry, verbose=a.verbose, without=without)
        if dry and first:
            print("  (dry-run) nothing installed yet. Run again with --apply")
        elif st.get("skip") and not dry:
            print("  info: skipped files are not overwritten. Update unedited files: callrules migrate . --apply")
        return 0
    if cmd in ("migrate", "update"):
        if not target.is_dir():
            die(f"folder not found: {target}")
        if not a.agents and not lock:
            die("no .callrules.lock, cannot guess the agents: pass them, e.g. `callrules migrate . -a claude`")
        dry = not a.apply or a.dry_run
        run(target, agents, with_, no_mcp, "migrate", dry, verbose=a.verbose, without=without)
        if dry:
            print("  (dry-run) run again with --apply to apply")
        return 0
