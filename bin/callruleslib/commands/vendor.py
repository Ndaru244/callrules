"""vendor list | add | update | remove: third-party skills as pinned copies plus LICENSE."""
import re, shutil, tempfile, tomllib
from pathlib import Path

from callruleslib import ui
from callruleslib.author import (MANIFEST, copy_licenses, drop_skill_from_manifest, edit_profile, edit_text, fetch, find_skills, finish,
                                 forget, insert_block, profile_toml, replace_tree, toml_basic)
from callruleslib.commands.profile import rel, used_by
from callruleslib.manifest import fm_description, manifest, personal, profiles
from callruleslib.paths import EXTRAS_DIR, ROOT, die, vendor_pack_dir

NEXT = "`callrules doctor`, then `callrules kit build all -y`"


def register(sub, common):
    g = sub.add_parser("vendor", help="add, update, and remove third-party skills").add_subparsers(dest="verb", required=True, metavar="VERB")
    p = g.add_parser("list", parents=[common], help="pinned packs: repo, commit, license, skills")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=list_)
    p = g.add_parser("add", parents=[common], help="copy skills from a git repo (no installers run)")
    p.add_argument("repo", help="git repo URL or path")
    p.add_argument("-s", "--skill", help="skill names in the repo, comma-separated; required when it has several")
    p.add_argument("--all", action="store_true", help="take every skill in the repo")
    p.add_argument("--pack", help="folder name under templates/extras/skills/vendor/ (default: repo name)")
    p.add_argument("--ref", help="branch, tag, or commit (default: HEAD of the default branch)")
    p.add_argument("--to", help="shared profiles that list the new skills (default: none; use -w or `profile add`)")
    p.set_defaults(func=add)
    p = g.add_parser("update", parents=[common], help="move packs to the newest (or --ref) commit")
    p.add_argument("packs", nargs="*", help="pack names (default: all)")
    p.add_argument("--ref", help="branch, tag, or commit")
    p.set_defaults(func=update)
    p = g.add_parser("remove", parents=[common], help="delete packs or single vendored skills")
    p.add_argument("names", nargs="+", help="pack or skill names")
    p.set_defaults(func=remove)


def base():
    with open(MANIFEST, "rb") as f:
        return tomllib.load(f)


def add(a):
    b = base()
    to = ui.split(a.to)
    allp = profiles()
    for p in to:
        if p not in allp:
            ui.unknown("profile", p, list(allp))
        if personal(allp[p]):
            die(f"{p} is a personal profile: vendor packs go to shared profiles; use `callrules profile add {p} <skill> -y` instead")
    pack = a.pack or re.sub(r"\.git$", "", a.repo.rstrip("/").split("/")[-1])
    if not re.match(r"^[A-Za-z0-9._-]+$", pack):
        die(f"invalid pack name: {pack} (use --pack)")
    tmp = Path(tempfile.mkdtemp(prefix="callrules-vendor-"))
    try:
        commit = fetch(a.repo, a.ref, tmp)
        found = find_skills(tmp)
        if not found:
            die("no SKILL.md in that repo")
        want = list(found) if a.all or len(found) == 1 else ui.split(a.skill)
        if not want:
            die("the repo has several skills, pick with -s or --all:\n  " + "\n  ".join(found))
        for w in want:
            if w not in found:
                die(f"skill {w} not in the repo{ui.suggest(w, found)} (available: {', '.join(found)})")
            if w in b.get("skills", {}):
                die(f"skill {w} is already registered; use `callrules vendor update {b['skills'][w].get('vendor', '')} -y`")
        old = b.get("vendor", {}).get(pack)
        if old and old.get("commit") != commit:
            die(f"pack {pack} is pinned to another commit; run `callrules vendor update {pack} -y` first")
        dest = vendor_pack_dir(pack)
        print(f"vendor add {a.repo} @ {commit[:12]} -> {rel(dest)}/: {', '.join(want)}")
        print(f"  ~ manifest.toml [vendor.{pack}], [skills.{'|'.join(want)}]")
        for p in to:
            print(f"  ~ {rel(profile_toml(p, True))} skills += {', '.join(want)}")
        if not ui.preview(a.yes):
            return 0
        dest.mkdir(parents=True, exist_ok=True)
        lic = copy_licenses(tmp, dest)
        if not lic:
            print("  ! repo without a LICENSE: do not republish until the terms are clear")
        for w in want:
            if (dest / w).exists():
                die(f"folder already exists: {dest / w}")
            shutil.copytree(found[w], dest / w, ignore=shutil.ignore_patterns(".git"))
            desc = fm_description((dest / w / "SKILL.md").read_text(encoding="utf-8", errors="replace"))
            if len(desc.split()) > 45:
                print(f"  ! description {w} {len(desc.split())} words: consider `description = \"...\"` in [skills.{w}]")

        def apply_add(t):
            if not old:
                t = insert_block(t, f'[vendor.{pack}]\nrepo = {toml_basic(a.repo)}\ncommit = {toml_basic(commit)}\nlicense = {toml_basic(lic or "unknown")}\n',
                                 "# Not vendored")
            for w in want:
                when = fm_description((dest / w / "SKILL.md").read_text(encoding="utf-8", errors="replace")).split(". ")[0][:80].replace('"', "'")
                t = insert_block(t, f'[skills.{w}]\npath = {toml_basic((dest / w).relative_to(ROOT).as_posix())}\nvendor = {toml_basic(pack)}\nwhen = {toml_basic(when)}\n',
                                 "# ---------- MCP")
            return t
        edit_text(MANIFEST, apply_add)
        for p in to:
            for w in want:
                edit_profile(p, True, "skills", w)
        if not to and dest.is_relative_to(EXTRAS_DIR):
            print(f"  info: in no profile yet; `callrules profile add <profile> {','.join(want)} -y`, or install with -w")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    finish(NEXT)
    return 0


def update(a):
    b = base()
    tmp = Path(tempfile.mkdtemp(prefix="callrules-vendor-"))
    changed = False
    try:
        for pack in a.packs or sorted(b.get("vendor", {})):
            v = b.get("vendor", {}).get(pack)
            if not v:
                ui.unknown("pack", pack, sorted(b.get("vendor", {})))
            work = tmp / pack
            commit = fetch(v["repo"], a.ref, work)
            skills = {k: c for k, c in b["skills"].items() if c.get("vendor") == pack}
            if commit == v.get("commit"):
                print(f"  = {pack}: up to date ({commit[:12]})")
                continue
            found = find_skills(work)
            missing = [k for k in skills if k not in found]
            if missing:
                die(f"{pack}: skill {', '.join(missing)} no longer in the repo; update aborted")
            print(f"  ~ {pack}: {v.get('commit', '?')[:12]} -> {commit[:12]} ({', '.join(skills)})")
            if not a.yes:
                continue
            changed = True
            for k, c in skills.items():
                replace_tree(found[k], ROOT / c["path"])
            copy_licenses(work, vendor_pack_dir(pack))
            edit_text(MANIFEST, lambda t, p=pack, c=commit: re.sub(
                rf'(\[vendor\.{re.escape(p)}\][^\[]*?commit\s*=\s*")[0-9a-f]+(")', lambda mm: mm.group(1) + c + mm.group(2), t, count=1))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not a.yes:
        ui.preview(False)
    elif changed:
        finish(NEXT)
    return 0


def remove(a):
    b = base()
    todo = []
    for name in a.names:
        if name in b.get("vendor", {}):
            skills = sorted(k for k, c in b["skills"].items() if c.get("vendor") == name)
            if not skills:
                die(f"pack {name} has no registered skills")
            todo.append(("pack", name, skills))
        elif b.get("skills", {}).get(name, {}).get("vendor"):
            todo.append(("skill", name, [name]))
        else:
            vendored = [*b.get("vendor", {}), *(k for k, c in b.get("skills", {}).items() if c.get("vendor"))]
            ui.unknown("pack or vendored skill", name, vendored)
    for kind, name, skills in todo:
        print(f"vendor remove {kind} {name}: {', '.join(skills)} (folders, manifest entries, names in every profile.toml)")
    if not ui.preview(a.yes):
        return 0
    packs = set()
    for _, _, skills in todo:
        for sk in skills:
            cfg = b["skills"][sk]
            packs.add(cfg["vendor"])
            path = ROOT / cfg["path"]
            if path.exists():
                shutil.rmtree(path)
                print(f"  - {cfg['path']}")
            edit_text(MANIFEST, lambda t, n=sk, c=cfg: drop_skill_from_manifest(t, n, c))
            forget(sk)
            b = base()
    for pack in sorted(packs):
        if pack not in b.get("vendor", {}):
            pdir = vendor_pack_dir(pack)
            if pdir.is_dir():
                shutil.rmtree(pdir)
                print(f"  - {rel(pdir)}/")
    finish(NEXT)
    return 0


def list_(a):
    m = manifest()
    users = used_by(m)
    rows = []
    for pack, v in m.get("vendor", {}).items():
        skills = [k for k, c in m["skills"].items() if c.get("vendor") == pack]
        rows.append({"pack": pack, "repo": v.get("repo", ""), "commit": v.get("commit", ""), "license": v.get("license", ""),
                     "path": rel(vendor_pack_dir(pack)), "skills": {k: users.get(k, []) for k in skills}})
    if a.json:
        return ui.dump(rows)
    for r in rows:
        print(f"  {r['pack']:22} {r['commit'][:12]:12} {r['license']:10} {r['path']}")
        print(f"    {r['repo']}")
        for k, ps in r["skills"].items():
            print(f"    - {k}: {', '.join(ps) or '(no profile)'}")
    return 0
