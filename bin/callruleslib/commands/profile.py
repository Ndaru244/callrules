"""profile list | show | new | add | drop | remove."""
import re

from callruleslib import ui
from callruleslib.author import edit_profile, profile_files, profile_toml
from callruleslib.doctor import always_on, tok
from callruleslib.manifest import CORE, label, manifest, personal, profiles, read_profile, resolve_profile, rule_path
from callruleslib.paths import AGENTS, ROOT, die

KEYS = {"rule": "rules", "skill": "skills", "mcp": "mcp"}


def register(sub, common):
    g = sub.add_parser("profile", help="list, show, create, and edit profiles").add_subparsers(dest="verb", required=True, metavar="VERB")
    p = g.add_parser("list", parents=[common], help="every profile")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=list_)
    p = g.add_parser("show", parents=[common], help="extends chain, resolved rules/skills/MCP, token estimate")
    p.add_argument("profile")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=show)
    p = g.add_parser("new", parents=[common], help="write a skeleton profile.toml (local/profiles/ unless --global)")
    p.add_argument("profile")
    p.add_argument("-e", "--extends", help="parent profiles, comma-separated (default/ is always included)")
    p.add_argument("--label", help="display name (default: generated from the name)")
    p.add_argument("--global", dest="glob", action="store_true", help="write to templates/profiles/ (shared) instead of local/profiles/")
    p.set_defaults(func=lambda a: create(a.profile, ui.split(a.extends), a.label, a.glob, a.yes))
    for verb, text in (("add", "add rules, skills, or MCP servers by name"), ("drop", "remove items from the profile's result")):
        p = g.add_parser(verb, parents=[common], help=text)
        p.add_argument("profile")
        p.add_argument("names", help="comma-separated names")
        p.add_argument("--kind", choices=list(KEYS), help="needed only when a name is ambiguous")
        p.add_argument("--global", dest="glob", action="store_true", help="edit the shared profile.toml in templates/")
        p.set_defaults(func=add if verb == "add" else drop)
    p = g.add_parser("remove", parents=[common], help="delete a profile folder that holds only profile.toml")
    p.add_argument("profile")
    p.add_argument("--global", dest="glob", action="store_true", help="remove templates/profiles/<profile>/")
    p.set_defaults(func=remove)


def check_name(name):
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", name) or name in (*AGENTS, "all"):
        die(f"profile name '{name}': lowercase letters, digits, hyphens; not an agent name")


def known(name):
    allp = profiles()
    if name not in allp:
        ui.unknown("profile", name, list(allp))
    return allp


def rel(p):
    return p.relative_to(ROOT).as_posix()


def kind_of(m, n, kind=None):
    kinds = [k for k, ok in (("rule", rule_path(n).exists()), ("skill", n in m["skills"]), ("mcp", n in m["mcp"])) if ok]
    if kind:
        if kind not in kinds:
            die(f"no {kind} named {n}" + ui.suggest(n, [*m["skills"], *m["mcp"]]))
        return kind
    if not kinds:
        die(f"unknown rule, skill, or MCP server: {n}{ui.suggest(n, [*m['skills'], *m['mcp']])}. Register it first with "
            "`callrules rule new`, `skill new`, `vendor add`, or `mcp add`; ask before searching with find-skills")
    if len(kinds) > 1:
        die(f"{n} is a {' and a '.join(kinds)}: pass --kind {'|'.join(kinds)}")
    return kinds[0]


SKELETON = """{label_line}
extends = {extends}           # default/ is always included; do not list it
rules   = []                   # registered rules by name (callrules rule list)
skills  = []                   # registered skills by name (callrules skill list)
mcp     = []                   # MCP servers by name (callrules mcp list)
drop    = []                   # remove items inherited from default or extends
"""


def create(name, extends, label_, global_, yes):
    check_name(name)
    allp = profiles()
    if name in allp:
        die(f"profile {name} already exists; edit it with `callrules profile add|drop {name} ...`")
    for e in extends:
        if e not in allp:
            ui.unknown("profile", e, list(allp))
    path = profile_toml(name, global_)
    gen = label(name, [path.parent])
    line = f'label = "{label_}"' if label_ else f'# label = "{gen}"   # optional; generated from the folder name'
    print(f"  + {rel(path)}  ({'shared' if global_ else 'personal'} profile {name}{', extends ' + ','.join(extends) if extends else ''})")
    if not ui.preview(yes):
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(encoding="utf-8", newline="\n", data=SKELETON.format(label_line=line, extends="[" + ", ".join(f'"{e}"' for e in extends) + "]"))
    print(f"  next: callrules profile add {name} <name,...> -y   then: callrules install <agent> {name} -y")
    return 0


def add(a):
    known(a.profile)
    m = manifest()
    path = profile_toml(a.profile, a.glob)
    todo = []
    for n in ui.split(a.names):
        k = kind_of(m, n, a.kind)
        if k == "mcp" and m["mcp"][n].get("cloud"):
            print(f"  ! {n} is a cloud MCP server: install skips it unless named in -w")
        todo.append((KEYS[k], n))
    for key, n in todo:
        print(f"  ~ {rel(path)} {key} += {n}")
    if not ui.preview(a.yes):
        return 0
    for key, n in todo:
        edit_profile(a.profile, a.glob, key, n)
        edit_profile(a.profile, a.glob, "drop", n, add=False)
    return check(a.profile)


def drop(a):
    known(a.profile)
    m = manifest()
    path = profile_toml(a.profile, a.glob)
    names = ui.split(a.names)
    for n in names:
        if n in CORE:
            die(f"{n} is a core rule and cannot be dropped")
        kind_of(m, n, a.kind)
        print(f"  ~ {rel(path)} drop += {n}")
    if not ui.preview(a.yes):
        return 0
    for n in names:
        for key in KEYS.values():
            edit_profile(a.profile, a.glob, key, n, add=False)
        edit_profile(a.profile, a.glob, "drop", n)
    return check(a.profile)


def check(name):
    _, errs = resolve_profile(manifest(), name)
    for e in errs:
        print("  ERROR " + e)
    return 1 if errs else 0


def remove(a):
    known(a.profile)
    if a.profile == "default" and a.glob:
        die("templates/default/ is the base of every profile and cannot be removed")
    folder = profile_toml(a.profile, a.glob).parent
    if not folder.is_dir():
        die(f"no folder {rel(folder)}" + ("" if a.glob else "; a shared profile needs --global"))
    other = sorted(p.name for p in folder.iterdir() if p.name != "profile.toml")
    if other:
        die(f"{rel(folder)} also holds {', '.join(other)}: move or delete them first")
    users = [f for f in profile_files() if a.profile in read_profile(f.parent).get("extends", [])]
    if users:
        die(f"{', '.join(rel(f) for f in users)} extends {a.profile}: change that first")
    print(f"  - {rel(folder)}/")
    if not ui.preview(a.yes):
        return 0
    (folder / "profile.toml").unlink(missing_ok=True)
    folder.rmdir()
    return 0


def list_(a):
    allp = profiles()
    rows = [{"profile": n, "label": label(n, d), "kind": "personal" if personal(d) else ("shared + overlay" if len(d) > 1 else "shared"),
             "folders": [rel(x) for x in d]} for n, d in allp.items()]
    if a.json:
        return ui.dump(rows)
    for r in rows:
        print(f"  {r['profile']:20} {r['label']:24} {r['kind']:17} {', '.join(r['folders'])}")
    return 0


def show(a):
    allp = known(a.profile)
    m = manifest()
    sel, errs = resolve_profile(m, a.profile, allp)
    for e in errs:
        print("  ERROR " + e)
    if errs:
        return 1
    rules, al, meta = always_on(m, sel)
    data = {"profile": a.profile, "label": label(a.profile, allp[a.profile]), "extends": [x for x in sel["chain"] if x != a.profile],
            "rules": {r.name: "always" if r.always else "glob" for r in rules}, "skills": sel["skills"], "mcp": sel["mcp"],
            "files": sel["files"], "tokens": {"rules": tok(al), "skills": tok(meta), "always_on": tok(al + meta)}}
    if a.json:
        return ui.dump(data)
    print(f"{a.profile}  ({data['label']})")
    print(f"  chain : {' -> '.join(sel['chain'])}")
    print(f"  rules : {', '.join(f'{k} ({v})' for k, v in data['rules'].items())}")
    print(f"  skills: {', '.join(sel['skills']) or '-'}")
    print(f"  mcp   : {', '.join(sel['mcp']) or '-'}")
    print(f"  tokens: always-on {tok(al + meta)} (rules {tok(al)} + skill metadata {tok(meta)}; chars/4, Cursor)")
    return 0



def used_by(m):
    """name -> profiles whose result holds it (rules, skills, MCP)."""
    out = {}
    allp = profiles()
    for p in allp:
        sel, errs = resolve_profile(m, p, allp)
        if not errs:
            for x in (*sel["rules"], *sel["skills"], *sel["mcp"]):
                out.setdefault(x, []).append(p)
    return out


def placement(to, local):
    """Where `rule new` / `skill new` write, and which profile.toml files must name the item.
    -> (base folder, profiles to list it in, global flag for those profile.toml files)."""
    from callruleslib.paths import DEFAULT_DIR, EXTRAS_DIR, LOCAL_DIR, LOCAL_PROFILES, PROFILES_DIR
    allp = profiles()
    for p in to:
        if p not in allp:
            ui.unknown("profile", p, list(allp))
    if local:
        if not to:
            return LOCAL_DIR, ["default"], False
        return (LOCAL_PROFILES / to[0], [], False) if len(to) == 1 else (LOCAL_DIR, to, False)
    for p in to:
        if personal(allp[p]):
            die(f"{p} is a personal profile: add --local")
    if not to:
        return DEFAULT_DIR, [], True
    if len(to) == 1:
        return (DEFAULT_DIR if to[0] == "default" else PROFILES_DIR / to[0]), [], True
    return EXTRAS_DIR, to, True
