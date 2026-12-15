"""skill list | new | remove."""
import json, re, shutil

from callruleslib import ui
from callruleslib.author import MANIFEST, edit_local, edit_profile, edit_text, finish, forget, insert_block, profile_toml, remove_block
from callruleslib.commands.profile import placement, rel, used_by
from callruleslib.manifest import manifest
from callruleslib.paths import LOCAL_DIR, ROOT, TODO_MARK, die, local_config


def register(sub, common):
    g = sub.add_parser("skill", help="list, create, and remove skills").add_subparsers(dest="verb", required=True, metavar="VERB")
    p = g.add_parser("list", parents=[common], help="every registered skill and which profiles use it")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=list_)
    p = g.add_parser("new", parents=[common], help="create a skill from a template and register it")
    p.add_argument("name", help="lowercase, digits, -")
    p.add_argument("-d", "--desc", required=True, help="'Use when ...' (decides when agents read it)")
    p.add_argument("--local", action="store_true", help="your own skill in local/ (gitignored)")
    p.add_argument("--to", help="profiles that get it (default: every profile, through default/)")
    p.set_defaults(func=new)
    p = g.add_parser("remove", parents=[common], help="delete a skill, its registration, and its name in every profile.toml")
    p.add_argument("name")
    p.set_defaults(func=remove)


def new(a):
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", a.name):
        die("skill name: lowercase, digits, -")
    if a.name in manifest().get("skills", {}):
        die(f"skill {a.name} is already registered")
    base, lists, glob = placement(ui.split(a.to), a.local)
    d = base / "skills" / a.name if base == LOCAL_DIR else base / "skills" / "local" / a.name
    path = d.relative_to(ROOT).as_posix()
    when = a.desc.split(". ")[0][:80].replace('"', "'")
    block = f'[skills.{a.name}]\npath = "{path}"\nwhen = "{when}"\n'
    print(f"  + {path}/SKILL.md")
    print(f"  ~ {rel(local_config()) if a.local else 'manifest.toml'} [skills.{a.name}]")
    for p in lists:
        print(f"  ~ {rel(profile_toml(p, glob))} skills += {a.name}")
    if not ui.preview(a.yes):
        return 0
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(encoding="utf-8", newline="\n", data=f"---\nname: {a.name}\ndescription: {json.dumps(a.desc)}\n---\n\n"
                                f"# {a.name.replace('-', ' ').title()}\n\n{TODO_MARK}: the steps. Move long parts into other files in this folder and link them from here.\n")
    if a.local:
        edit_local(lambda t: insert_block(t, block, "\0"))
    else:
        edit_text(MANIFEST, lambda t: insert_block(t, block, "# ---------- MCP"))
    for p in lists:
        edit_profile(p, glob, "skills", a.name)
    finish()
    return 0


def remove(a):
    m = manifest()
    cfg = m.get("skills", {}).get(a.name)
    if not cfg:
        ui.unknown("skill", a.name, list(m.get("skills", {})))
    if cfg.get("vendor"):
        die(f"skill {a.name} is vendored; use `callrules vendor remove {a.name} -y`")
    path = ROOT / cfg["path"]
    local = path.is_relative_to(LOCAL_DIR)
    print(f"  - {cfg['path']}/")
    print(f"  ~ {rel(local_config()) if local else 'manifest.toml'} [skills.{a.name}], every profile.toml that names it")
    if not ui.preview(a.yes):
        return 0
    if path.is_dir():
        shutil.rmtree(path)
    if local:
        edit_local(lambda t: remove_block(t, f"skills.{a.name}"))
    else:
        edit_text(MANIFEST, lambda t: remove_block(t, f"skills.{a.name}"))
    forget(a.name)
    return 0


def list_(a):
    m = manifest()
    users = used_by(m)
    rows = [{"skill": k, "path": c["path"], "vendor": c.get("vendor", ""), "when": c.get("when", ""), "profiles": users.get(k, [])}
            for k, c in m.get("skills", {}).items()]
    if a.json:
        return ui.dump(rows)
    for r in rows:
        print(f"  {r['skill']:24} {', '.join(r['profiles']) or '(no profile; -w)':40} {r['when']}")
    return 0
