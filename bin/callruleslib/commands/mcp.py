"""mcp list | add | remove | check."""
import os, re, shlex, tomllib

from callruleslib import ui
from callruleslib.author import edit_local, edit_profile, forget, insert_block, profile_toml, remove_block, toml_basic
from callruleslib.commands.profile import rel, used_by
from callruleslib.doctor import mcp_handshake
from callruleslib.manifest import local_profile_dirs, manifest, personal, profiles
from callruleslib.mcp import mcp_entry
from callruleslib.paths import EXTRAS_DIR, LOCAL_DIR, die, local_config, source_dirs


def register(sub, common):
    g = sub.add_parser("mcp", help="list, add, remove, and check MCP servers").add_subparsers(dest="verb", required=True, metavar="VERB")
    p = g.add_parser("list", parents=[common], help="every MCP server, where it is defined, and which profiles use it")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=list_)
    p = g.add_parser("add", parents=[common], help="define a server (local/config.toml unless --global)")
    p.add_argument("name")
    p.add_argument("--command", help="stdio server command (looked up on PATH at install)")
    p.add_argument("--args", help='arguments as one string, e.g. "--port 3000"')
    p.add_argument("--url", help="remote server URL")
    p.add_argument("--cloud", action="store_true", help="mark as a cloud service: install skips it unless named in -w")
    p.add_argument("--global", dest="glob", action="store_true", help="write templates/extras/mcp/<name>.toml (shared)")
    p.add_argument("--to", help="profiles that get it (comma-separated)")
    p.set_defaults(func=add)
    p = g.add_parser("remove", parents=[common], help="delete a definition (yours unless --global) and its name in profile.toml files")
    p.add_argument("name")
    p.add_argument("--global", dest="glob", action="store_true", help="delete the shared file in templates/")
    p.set_defaults(func=remove)
    p = g.add_parser("check", parents=[common], help="start each stdio server and test the initialize handshake")
    p.add_argument("name", nargs="?")
    p.set_defaults(func=check)


def files():
    """name -> definition file in templates/ or local/profiles/."""
    return {f.stem: f for d in [*source_dirs(), *local_profile_dirs()] for f in sorted((d / "mcp").glob("*.toml"))}


def config_servers():
    cfg = local_config()
    if not cfg.exists():
        return {}
    with open(cfg, "rb") as f:
        return tomllib.load(f).get("mcp", {})


def add(a):
    m = manifest()
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", a.name):
        die("MCP server name: lowercase, digits, - (Gemini rejects `_`)")
    if a.name in m["mcp"]:
        die(f"MCP server {a.name} is already defined; change it in {rel(files()[a.name]) if a.name in files() else rel(local_config())}")
    if bool(a.command) == bool(a.url):
        die("pass exactly one of --command or --url")
    to = ui.split(a.to)
    allp = profiles()
    for p in to:
        if p not in allp:
            ui.unknown("profile", p, list(allp))
        if a.glob and personal(allp[p]):
            die(f"{p} is a personal profile: drop --global, or list it without --to")
    lines = ([f"command = {toml_basic(a.command)}", f"args = [{', '.join(toml_basic(x) for x in shlex.split(a.args or ''))}]"]
             if a.command else [f"url = {toml_basic(a.url)}"]) + (["cloud = true"] if a.cloud else [])
    path = EXTRAS_DIR / "mcp" / f"{a.name}.toml"
    print(f"  + {rel(path)}" if a.glob else f"  ~ {rel(local_config())} [mcp.{a.name}]")
    for p in to:
        print(f"  ~ {rel(profile_toml(p, a.glob))} mcp += {a.name}")
    if a.cloud and to:
        print("  ! cloud server: install skips it unless named in -w")
    if not ui.preview(a.yes):
        return 0
    if a.glob:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(encoding="utf-8", newline="\n", data="\n".join(lines) + "\n")
    else:
        edit_local(lambda t: insert_block(t, f"\n[mcp.{a.name}]\n" + "\n".join(lines) + "\n", "\0"))
    for p in to:
        edit_profile(p, a.glob, "mcp", a.name)
    print(f"  next: callrules mcp check {a.name}")
    return 0


def remove(a):
    f = files().get(a.name)
    mine = a.name in config_servers()
    if a.glob:
        if not f or f.is_relative_to(LOCAL_DIR):
            die(f"no shared definition of {a.name} in templates/" + ("; it is yours: drop --global" if mine or f else ""))
        print(f"  - {rel(f)}")
    elif f and f.is_relative_to(LOCAL_DIR):
        print(f"  - {rel(f)}")
    elif mine:
        print(f"  ~ {rel(local_config())} [mcp.{a.name}] removed")
    else:
        die(f"{a.name} is not defined by you" + ("; the shared definition needs --global" if f else ui.suggest(a.name, manifest()["mcp"])))
    gone = a.glob or not f or f.is_relative_to(LOCAL_DIR)
    if gone:
        print(f"  ~ every profile.toml that names {a.name}")
    if not ui.preview(a.yes):
        return 0
    if a.glob or (f and f.is_relative_to(LOCAL_DIR)):
        f.unlink()
    else:
        edit_local(lambda t: remove_block(t, f"mcp.{a.name}"))
    if gone:
        forget(a.name)
    return 0


def check(a):
    m = manifest()
    names = [a.name] if a.name else list(m["mcp"])
    fail = 0
    for n in names:
        if n not in m["mcp"]:
            ui.unknown("MCP server", n, list(m["mcp"]))
        cfg = m["mcp"][n]
        if "url" in cfg:
            print(f"  url     {n:20} {cfg['url']} (remote, not started)")
            continue
        e = mcp_entry(cfg, "cursor")
        if not (os.path.isabs(e["command"]) and os.path.isfile(e["command"])):
            print(f"  missing {n:20} {e['command']}")
            fail = 1
            continue
        res = mcp_handshake(e)
        print(f"  {'ok' if res.startswith('ok') else 'fail':7} {n:20} {res}")
        fail |= not res.startswith("ok")
    return fail


def list_(a):
    m = manifest()
    users = used_by(m)
    fs, mine = files(), config_servers()
    rows = []
    for n, cfg in m["mcp"].items():
        where = rel(fs[n]) if n in fs else rel(local_config())
        if n in fs and n in mine:
            where += f" (+ {rel(local_config())})"
        rows.append({"mcp": n, "source": where, "command": cfg.get("command", ""), "args": cfg.get("args", []), "url": cfg.get("url", ""),
                     "cloud": bool(cfg.get("cloud")), "profiles": users.get(n, [])})
    if a.json:
        return ui.dump(rows)
    for r in rows:
        target = r["url"] or " ".join([r["command"], *r["args"]])
        print(f"  {r['mcp']:22} {'cloud ' if r['cloud'] else ''}{target}")
        print(f"    {r['source']}; profiles: {', '.join(r['profiles']) or '(none; -w)'}")
    return 0
