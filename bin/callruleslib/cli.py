"""callrules: install agent rules, skills, and MCP into projects, per profile.

Project (run in the project folder, or pass -C DIR):
  callrules                                     terminal: wizard; otherwise status + ready-to-run commands
  callrules install <agent,...> [profile,...] [-w ITEM,...] [-x ITEM,...] [--no-mcp] [-y]
  callrules status [--json] | migrate [-y] | uninstall [-y]
  callrules doctor [profile] [--mcp]
Sources (this checkout):
  callrules profile list | show <p> | new <p> [-e parent,...] [--label T] | add <p> <name,...> | drop <p> <name,...> | remove <p>
  callrules rule list | new <NN-name> -d "When ..." [-g 'glob,...'] [--local] [--to p,...] | remove <NN-name>
  callrules skill list | new <name> -d "Use when ..." [--local] [--to p,...] | remove <name>
  callrules vendor list | add <repo> [-s skill,... | --all] [--pack P] [--ref R] [--to p,...] | update [pack ...] | remove <pack|skill> ...
  callrules mcp list | add <name> (--command CMD [--args "a b"] | --url URL) [--cloud] [--to p,...] | remove <name> | check [name]
  callrules kit build [agent,...|all] [profile,...] [--local] [-y] | kit list

Writing commands preview first and write only with -y (--apply works too). `profile`/`mcp` write to local/ unless --global.
Agents: cursor, claude, codex, gemini, antigravity, copilot, generic, all. Exit codes: 0 ok, 1 failed check, 2 invalid or missing input.
Help per command: callrules <command> -h, e.g. callrules profile add -h
"""

import argparse, sys

from callruleslib import ui
from callruleslib.commands import kit, mcp, profile, project, rule, skill, vendor
from callruleslib.paths import VERSION, die

OLD = {"-a": "callrules install <agent> [profile] -y", "--agents": "callrules install <agent> [profile] -y",
       "build": "callrules kit build [agent,...|all] [profile,...]", "list": "callrules profile list / profile show <profile>",
       "new": "callrules rule new ... -y / skill new ... -y / rule remove NAME -y / skill remove NAME -y", "update": "callrules migrate -y"}


def parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-y", "--yes", "--apply", dest="yes", action="store_true", help="write (otherwise: preview)")
    common.add_argument("--no-input", action="store_true", help="never prompt")
    ap = argparse.ArgumentParser(prog="callrules", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 parents=[common], usage="callrules [command] ...")
    ap.add_argument("--version", action="version", version=f"callrules {VERSION}")
    ap.add_argument("-C", "--dir", default=".", help="project folder for the bare command")
    sub = ap.add_subparsers(dest="cmd", metavar="COMMAND")
    for mod in (project, profile, rule, skill, vendor, mcp, kit):
        mod.register(sub, common)
    return ap, sub


def main():
    # a Windows pipe uses a narrow code page: print "?" for what it cannot hold instead of crashing
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    argv = sys.argv[1:]
    if argv and argv[0] == "help":
        argv = ["--help"]
    ap, sub = parser()
    if argv and argv[0] in OLD:
        die(f"`callrules {argv[0]}` was replaced in 0.4.0: use `{OLD[argv[0]]}` (see CHANGELOG.md)")
    if argv and not argv[0].startswith("-") and argv[0] not in sub.choices:
        die(f"unknown command: {argv[0]}{ui.suggest(argv[0], sub.choices)}; commands: {', '.join(sub.choices)}")
    a, extra = ap.parse_known_args(argv)
    # argparse does not fill an optional positional that comes after a flag (install cursor -x a frontend-template)
    for name in getattr(a, "late", ()):
        if getattr(a, name) is None and extra and not extra[0].startswith("-"):
            setattr(a, name, extra.pop(0))
    if extra:
        ap.error(f"unrecognized arguments: {' '.join(extra)}")
    ui.no_input = a.no_input
    if not a.cmd:
        return project.home(a)
    return a.func(a) or 0
