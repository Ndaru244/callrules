"""kit build | list."""
from callruleslib import ui
from callruleslib.kits import build, kit_list
from callruleslib.manifest import manifest
from callruleslib.paths import AGENTS


def register(sub, common):
    g = sub.add_parser("kit", help="build and list ready-to-copy kits").add_subparsers(dest="verb", required=True, metavar="VERB")
    p = g.add_parser("build", parents=[common], help="build kits/<profile>/<agent>/ (other kits stay); writes with -y")
    p.add_argument("agents", nargs="?", help="agents, comma-separated, or all (default: [defaults] agents)")
    p.add_argument("profiles", nargs="?", help="profiles, comma-separated (default: every profile)")
    p.add_argument("--local", action="store_true", help="apply local/ (config, overlays) and build your own profiles too")
    p.set_defaults(func=run_build, late=("agents", "profiles"))
    p = g.add_parser("list", parents=[common], help="kits on disk")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=lambda a: kit_list(a.json) or 0)


def run_build(a):
    agents, names = a.agents, a.profiles
    if agents and not all(x in (*AGENTS, "all") for x in ui.split(agents)) and names is None:
        agents, names = None, agents
    if agents:
        from callruleslib.commands.project import parse_agents
        agents = parse_agents(agents)
    else:
        agents = list(manifest().get("defaults", {}).get("agents") or ["cursor"])
    build(merge_local=a.local, agents=agents, names=ui.split(names) or None, write=a.yes)
    ui.preview(a.yes)
    return 0
