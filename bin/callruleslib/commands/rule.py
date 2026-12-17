"""rule list | new | remove."""
import re

from callruleslib import ui
from callruleslib.author import RULE_RANGES, edit_profile, finish, forget, profile_toml, sync_precedence
from callruleslib.commands.profile import placement, rel, used_by
from callruleslib.manifest import CORE, Rule, load_rule, local_profile_dirs, manifest, rule_path, split_globs
from callruleslib.manifest import rule_files as folder_rules
from callruleslib.paths import LOCAL_DIR, TEMPLATES, TODO_MARK, die, source_dirs


def register(sub, common):
    g = sub.add_parser("rule", help="list, create, and remove rules").add_subparsers(dest="verb", required=True, metavar="VERB")
    p = g.add_parser("list", parents=[common], help="every rule, where it lives, and which profiles use it")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=list_)
    p = g.add_parser("new", parents=[common], help="create a rule from a template")
    p.add_argument("name", help="NN-name, e.g. 35-api (00-19 always on, 20-49 glob, 50+ only with --local)")
    p.add_argument("-d", "--desc", required=True, help="when it applies")
    p.add_argument("-g", "--globs", help="file patterns, comma-separated (default for 20-29: the 20-coding globs)")
    p.add_argument("--always", action="store_true", help="always on, whatever the number")
    p.add_argument("--local", action="store_true", help="your own rule in local/ (gitignored); it wins over the defaults")
    p.add_argument("--to", help="profiles that get it (default: every profile, through default/)")
    p.set_defaults(func=new)
    p = g.add_parser("remove", parents=[common], help="delete a rule and its name in every profile.toml")
    p.add_argument("name")
    p.set_defaults(func=remove)


def rule_files():
    dirs = [*source_dirs(), LOCAL_DIR, *local_profile_dirs()]
    return [f for d in dirs for f in folder_rules(d)]


def new(a):
    mm = re.match(r"^(\d\d)-[a-z0-9-]+$", a.name)
    if not mm:
        die("rule name must be NN-name (lowercase, digits, -), e.g. 35-api")
    num = int(mm.group(1))
    mode = "always" if a.always else next((md for lo, hi, md in RULE_RANGES if lo <= num <= hi), "glob" if a.local else None)
    if mode is None:
        die("numbers 50+ are project-specific: create them in that project, or use --local for your own setup")
    if rule_path(a.name).exists():
        die(f"already exists: {rel(rule_path(a.name))}")
    base, lists, glob = placement(ui.split(a.to), a.local)
    path = base / "rules" / f"{a.name}.md"
    if any(f.name[:2] == mm.group(1) for f in rule_files()):
        print(f"  ! number {mm.group(1)} is already used by another rule; allowed, but consider a different number")
    if mode == "always":
        head = "scope: always"
    else:
        globs = split_globs(a.globs) if a.globs else (load_rule("20-coding").globs if num < 30 and rule_path("20-coding").exists() else [])
        if not globs:
            die("glob rules outside 20-29 need --globs, e.g. -g '**/*.sql,**/migrations/**' (or --always)")
        head = "scope: glob\nglobs:\n" + "".join(f'  - "{g}"\n' for g in globs).rstrip("\n")
    print(f"  + {rel(path)}  ({'always on' if mode == 'always' else 'glob'})")
    for p in lists:
        print(f"  ~ {rel(profile_toml(p, glob))} rules += {a.name}")
    if not a.local:
        print("  ~ templates/default/rules/00-main.md Precedence")
    if not ui.preview(a.yes):
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(encoding="utf-8", newline="\n", data=f"---\ndescription: {a.desc}\n{head}\n---\n\n# {a.name[3:].replace('-', ' ').title()}\n\n"
                    f"- {TODO_MARK}: write what/when, one line per rule; long how-tos belong in a skill.\n")
    for p in lists:
        edit_profile(p, glob, "rules", a.name)
    if not a.local:
        sync_precedence()
    finish()
    return 0


def remove(a):
    if a.name in CORE:
        die(f"{a.name} is a core rule and cannot be removed")
    path = rule_path(a.name)
    if not path.exists():
        ui.unknown("rule", a.name, sorted({f.stem for f in rule_files()}))
    shipped = path.is_relative_to(TEMPLATES)
    print(f"  - {rel(path)}")
    print(f"  ~ every profile.toml that names {a.name}" + (", templates/default/rules/00-main.md Precedence" if shipped else ""))
    if not ui.preview(a.yes):
        return 0
    path.unlink()
    forget(a.name)
    if shipped:
        sync_precedence()
    return 0


def list_(a):
    users = used_by(manifest())
    rows = []
    for f in rule_files():
        r = Rule(f.stem, f.read_text(encoding="utf-8"))
        rows.append({"rule": r.name, "path": rel(f), "mode": "always" if r.always else "glob", "description": r.fm.get("description", ""),
                     "profiles": users.get(r.name, [])})
    if a.json:
        return ui.dump(rows)
    for r in rows:
        print(f"  {r['rule']:22} {r['mode']:6} {r['path']:58} {', '.join(r['profiles']) or '(no profile)'}")
    return 0
