"""Project commands: install, status, migrate, uninstall, doctor, and the bare `callrules` (wizard or next steps)."""
import argparse
from pathlib import Path

from callruleslib import ui
from callruleslib.author import migrate_config
from callruleslib.doctor import doctor
from callruleslib.install import check_target, lock_profile, read_lock, run, status, uninstall
from callruleslib.manifest import label, manifest, profiles
from callruleslib.paths import AGENTS, LEGACY_PROFILE, LOCK, ROOT, VERSION, die


def add_dir(p):
    p.add_argument("-C", "--dir", default=argparse.SUPPRESS, help="project folder (default: the current folder)")


def register(sub, common):
    p = sub.add_parser("install", parents=[common], help="install rules, skills, and MCP into a project")
    p.add_argument("agents", nargs="?", help=f"{','.join(AGENTS)}, or all; comma-separated")
    p.add_argument("profile", nargs="?", help="profile, or several comma-separated (default: the lock's, else default)")
    add_dir(p)
    p.add_argument("-w", "--with", dest="with_", help="add registered skills/MCP (comma-separated; `none` clears)")
    p.add_argument("-x", "--without", help="drop skills/MCP (comma-separated; `none` clears)")
    p.add_argument("--no-mcp", action="store_true", help="no MCP config")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(func=install, late=("agents", "profile"))
    p = sub.add_parser("status", parents=[common], help="managed files: ok / edited / missing")
    add_dir(p)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=lambda a: status(target(a), as_json=a.json) or 0)
    p = sub.add_parser("migrate", parents=[common], help="update files you have not edited (in the checkout: move local.toml)")
    add_dir(p)
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(func=migrate)
    p = sub.add_parser("uninstall", parents=[common], help="remove unedited managed files; edited ones stay")
    add_dir(p)
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(func=lambda a: uninstall(target(a), dry=not a.yes, verbose=a.verbose) and 0)
    p = sub.add_parser("doctor", parents=[common], help="sources, profiles, tokens, CLI tools, MCP, project status")
    p.add_argument("profile", nargs="?", help="show only this profile's token overhead")
    add_dir(p)
    p.add_argument("--mcp", action="store_true", help="start each MCP server and test initialize")
    p.set_defaults(func=run_doctor, late=("profile",))


def target(a):
    return Path(a.dir).expanduser().resolve()


def parse_agents(s):
    out = []
    for x in ui.split(s):
        if x == "all":
            return list(AGENTS)
        if x not in AGENTS:
            ui.unknown("agent", x, [*AGENTS, "all"])
        out.append(x)
    return out


def pick(agents, profile, lock, inp=None):
    """Wizard: ask for what is missing. -> (agents, profile)."""
    m = manifest()
    if not agents:
        d = ((lock or {}).get("agents") or m.get("defaults", {}).get("agents") or ["cursor"])[0]
        opts = [(a, [a]) for a in AGENTS] + [(None, None), ("all agents", list(AGENTS))]
        agents = ui.select("Agent", opts, default=AGENTS.index(d) if d in AGENTS else 0, inp=inp)
    if not profile:
        allp = profiles()
        opts = [(f"{label(n, d)}  ({n})", n) for n, d in allp.items()] + [(None, None), ("new profile", ui.NEW)]
        profile = ui.select("Profile", opts, default=0, inp=inp)
        if profile is ui.NEW:
            from callruleslib.commands.profile import create
            profile = ui.ask("Profile name (lowercase, hyphens): ", inp)
            create(profile, [], None, False, True)
    return agents, profile


def ready_commands():
    m = manifest()
    agents = ",".join(m.get("defaults", {}).get("agents") or ["cursor"])
    names = list(profiles())
    lines = [f"  callrules install {agents} -y"] + [f"  callrules install {agents} {p} -y" for p in names if p != "default"][:3]
    return "\n".join(lines) + f"\nagents: {', '.join(AGENTS)}, all\nprofiles: {', '.join(names)}"


def install(a, inp=None):
    t = target(a)
    check_target(t)
    lock = read_lock(t) if t.exists() else None
    agents = parse_agents(a.agents) if a.agents else (lock or {}).get("agents")
    profile = a.profile or lock_profile(lock)
    if not a.profile and profile == LEGACY_PROFILE and profile not in profiles():
        profile = "default"
    wizard = not a.yes and (inp or ui.interactive()) and (not agents or not profile)
    if wizard:
        agents, profile = pick(agents, profile, lock, inp)
    if not agents:
        die("install needs an agent. Ready to run:\n" + ready_commands())
    profile = profile or "default"
    pick_list = lambda v, key: (lock or {}).get(key, []) if v is None else ([] if v.strip().lower() == "none" else ui.split(v))
    with_ = pick_list(a.with_, "with")
    without = pick_list(a.without, "without")
    no_mcp = a.no_mcp or (lock or {}).get("no_mcp", False)
    go = lambda dry: run(t, agents, with_, no_mcp, "install", dry, verbose=a.verbose, without=without, profile=profile)
    if a.yes:
        t.mkdir(parents=True, exist_ok=True)
        if go(False).get("skip"):
            print("  info: skipped files are not overwritten. Update unedited files: callrules migrate -y")
        return 0
    go(True)
    if wizard and ui.confirm("Write these changes?", inp):
        t.mkdir(parents=True, exist_ok=True)
        go(False)
        return 0
    ui.preview(False)
    return 0


def migrate(a):
    t = target(a)
    dry = not a.yes
    if t == ROOT:
        if not migrate_config(dry):
            print("nothing to migrate in the checkout (local/config.toml is current)")
        else:
            ui.preview(not dry)
        return 0
    check_target(t)
    if not t.is_dir():
        die(f"folder not found: {t}")
    lock = read_lock(t)
    if not lock:
        die("no .callrules.lock here: install first. Ready to run:\n" + ready_commands())
    profile = lock_profile(lock)
    if not lock.get("profile") and profile not in profiles():
        profile = "default"
    run(t, lock["agents"], lock.get("with", []), lock.get("no_mcp", False), "migrate", dry, verbose=a.verbose,
        without=lock.get("without", []), profile=profile)
    ui.preview(not dry)
    return 0


def run_doctor(a):
    t = target(a)
    return doctor(t if a.dir != "." or (t / LOCK).exists() else None, check_mcp=a.mcp, profile=a.profile)


def home(a):
    """Bare `callrules`: the wizard on a terminal, otherwise status and ready-to-run commands."""
    t = target(a)
    if ui.interactive() and t != ROOT:
        a.agents = a.profile = a.with_ = a.without = None
        a.no_mcp = a.verbose = False
        return install(a)
    print(f"callrules {VERSION}: rules, skills, and MCP for AI coding agents, per profile.")
    lock = read_lock(t) if t.is_dir() and t != ROOT else None
    if lock:
        status(t)
        print("\nNext:\n  callrules migrate -y        update files you have not edited\n"
              "  callrules install <agent> [profile] -y   change agents or profile")
    else:
        print("\nNext (run in the project folder):\n" + ready_commands())
    print("Every command: callrules --help")
    return 0
