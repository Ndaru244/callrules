import argparse, json, os, re, shutil, subprocess, tempfile, tomllib
from pathlib import Path

from callruleslib.doctor import check_sources
from callruleslib.kits import build
from callruleslib.manifest import fm_description, load_rule, manifest, parse_fm, rule_path
from callruleslib.paths import LOCAL, LOCAL_DIR, ROOT, TODO_MARK, die

MANIFEST = ROOT / "manifest.toml"


def edit_text(path, fn):
    """Apply fn to the file content; for the manifest, the result must be valid TOML before writing."""
    old = path.read_text(encoding="utf-8")
    new = fn(old)
    if path.suffix == ".toml":
        try:
            tomllib.loads(new)
        except tomllib.TOMLDecodeError as e:
            die(f"edit of {path.name} aborted, result is invalid: {e}")
    if new != old:
        path.write_text(encoding="utf-8", newline="\n", data=new)


def section_span(text, name):
    m = re.search(rf"^\[{re.escape(name)}\][ \t]*$", text, re.M)
    if not m:
        return None
    nxt = re.search(r"^\[", text[m.end():], re.M)
    return m.end(), m.end() + nxt.start() if nxt else len(text)


def _rewrite_list(text, section, key, items):
    a, b = section_span(text, section) or die(f"[{section}] not found in manifest.toml")
    body = text[a:b]
    m = re.search(rf"^{key}\s*=\s*\[(.*?)\]", body, re.M | re.S)
    lines, cur = [], f"{key} = ["
    for i, it in enumerate(items):
        piece = f'"{it}"' + (", " if i < len(items) - 1 else "]")
        if len(cur) + len(piece) > 100:
            lines.append(cur.rstrip())
            cur = " " * (len(key) + 4)
        cur += piece
    if not items:
        cur += "]"
    lines.append(cur)
    rendered = "\n".join(lines)
    body = body[:m.start()] + rendered + body[m.end():] if m else "\n" + rendered + body
    return text[:a] + body + text[b:]


def list_add(text, section, key, value):
    """Add value to `key = [...]` in [section] (the list is rewritten, wrapped at 100 columns)."""
    a, b = section_span(text, section) or die(f"[{section}] not found in manifest.toml")
    body = text[a:b]
    m = re.search(rf"^{key}\s*=\s*\[(.*?)\]", body, re.M | re.S)
    items = re.findall(r'"([^"]+)"', m.group(1)) if m else []
    if value in items:
        return text
    items.append(value)
    return _rewrite_list(text, section, key, items)


def list_remove(text, section, key, value):
    """Remove value from `key = [...]` in [section] when present."""
    a, b = section_span(text, section) or (None, None)
    if a is None:
        return text
    body = text[a:b]
    m = re.search(rf"^{key}\s*=\s*\[(.*?)\]", body, re.M | re.S)
    if not m:
        return text
    items = re.findall(r'"([^"]+)"', m.group(1))
    if value not in items:
        return text
    return _rewrite_list(text, section, key, [x for x in items if x != value])


def toml_basic(value):
    """Quoted TOML string. json.dumps escapes backslashes so a Windows path is valid TOML."""
    return json.dumps(value, ensure_ascii=False)


def insert_block(text, block, before):
    """Insert a TOML block before a marker comment line (if present), otherwise at the end."""
    i = text.find(before)
    if i < 0:
        return text.rstrip("\n") + "\n" + block
    return text[:i] + block + text[i:]


def remove_block(text, name):
    """Remove a [name] table (e.g. skills.foo, vendor.pack)."""
    pat = re.compile(rf'^\[{re.escape(name)}\][ \t]*\n(?:(?!\[)[^\n]*\n?)*', re.M)
    return pat.sub("", text)


def sync_precedence():
    """The callrules rule list in the 00-main Precedence = manifest [setup] rules (without local.toml)."""
    with open(MANIFEST, "rb") as f:
        rules = tomllib.load(f)["setup"]["rules"]
    main = ROOT / "rules" / "00-main.mdc"
    if main.exists():
        edit_text(main, lambda t: re.sub(r"(any rule other than )[^;]+;", lambda mm: mm.group(1) + ", ".join(rules) + ";", t, count=1))


def finish(build_after):
    errs, warns, infos, _ = check_sources(manifest())
    for e in errs:
        print("  ERROR " + e)
    for w in warns:
        print("  warn  " + w)
    if errs:
        die("fix the errors above, then `callrules build`")
    if build_after:
        build()
    else:
        print("  next: write the content, `callrules doctor`, then `callrules build`")


RULE_RANGES = [(0, 19, "always"), (20, 49, "glob")]


def edit_local(fn):
    """Edit local.toml (created if missing); [setup] is added when absent."""
    if not LOCAL.exists():
        LOCAL.write_text(encoding="utf-8", newline="\n", data="# Your settings; overrides manifest.toml. See local.example.toml.\n")

    def with_setup(t):
        return fn(t if section_span(t, "setup") else t.rstrip("\n") + "\n\n[setup]\n")
    edit_text(LOCAL, with_setup)


def new_remove(argv):
    """Drop a rule or skill file and its manifest or local.toml registration. Vendor skills use `vendor remove`."""
    ap = argparse.ArgumentParser(prog="callrules new remove")
    ap.add_argument("kind", choices=["rule", "skill"])
    ap.add_argument("name")
    a = ap.parse_args(argv)
    if a.kind == "rule":
        if a.name == "00-main":
            die("refusing to remove 00-main")
        local = LOCAL_DIR / "rules" / f"{a.name}.mdc"
        upstream = ROOT / "rules" / f"{a.name}.mdc"
        if local.is_file():
            local.unlink()
            if LOCAL.exists():
                edit_local(lambda t: list_remove(t, "setup", "rules_add", a.name))
            print(f"  - {local.relative_to(ROOT)}")
        elif upstream.is_file():
            upstream.unlink()
            edit_text(MANIFEST, lambda t: list_remove(t, "setup", "rules", a.name))
            sync_precedence()
            print(f"  - rules/{a.name}.mdc, manifest.toml [setup] rules, rules/00-main.mdc Precedence")
        else:
            die(f"rule not found: {a.name}")
        return 0
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", a.name):
        die("skill name: lowercase, digits, -")
    cfg = manifest().get("skills", {}).get(a.name)
    if cfg and cfg.get("vendor"):
        die(f"skill {a.name} is vendored; use `callrules vendor remove {a.name}`")
    local = LOCAL_DIR / "skills" / a.name
    upstream = ROOT / "skills" / "local" / a.name
    if local.is_dir():
        shutil.rmtree(local)
        if LOCAL.exists():
            def drop(t, n=a.name):
                t = remove_block(t, f"skills.{n}")
                return list_remove(t, "setup", "skills_add", n)
            edit_local(drop)
        print(f"  - local/skills/{a.name}")
    elif upstream.is_dir() or cfg:
        if upstream.is_dir():
            shutil.rmtree(upstream)
        def drop(t, n=a.name):
            t = remove_block(t, f"skills.{n}")
            t = list_remove(t, "setup", "skills", n)
            return list_remove(t, "optional", "skills", n)
        edit_text(MANIFEST, drop)
        print(f"  - skills/local/{a.name}, manifest.toml [skills.{a.name}]")
    else:
        die(f"skill not found: {a.name}")
    return 0


def new_cmd(argv):
    if argv and argv[0] == "remove":
        return new_remove(argv[1:])
    ap = argparse.ArgumentParser(prog="callrules new", description="Create a new rule or skill from a template and register it.")
    ap.add_argument("kind", choices=["rule", "skill"])
    ap.add_argument("name", help="rule: NN-name; skill: skill-name")
    ap.add_argument("-d", "--desc", required=True, help="rule: when it applies; skill: 'Use when ...' (trigger)")
    ap.add_argument("-g", "--globs", help="glob rule: file patterns, comma-separated (default for 20-29: the 20-coding globs)")
    ap.add_argument("--always", action="store_true", help="rule: always on, whatever the number")
    ap.add_argument("--local", action="store_true", help="your own rule/skill: written to local/ (gitignored) and registered in "
                                                          "local.toml, so upstream files are never touched; it wins over the defaults")
    ap.add_argument("--optional", action="store_true", help="skill: not installed by default (use -w); with --local: registered only")
    a = ap.parse_args(argv)
    if a.kind == "rule":
        mm = re.match(r"^(\d\d)-[a-z0-9-]+$", a.name)
        if not mm:
            die("rule name must be NN-name (lowercase, digits, -), e.g. 35-api")
        num = int(mm.group(1))
        mode = "always" if a.always else next((md for lo, hi, md in RULE_RANGES if lo <= num <= hi), "glob" if a.local else None)
        if mode is None:
            die("numbers 50+ are project-specific: create them in that project, or use --local for your own setup")
        path = (LOCAL_DIR if a.local else ROOT) / "rules" / f"{a.name}.mdc"
        if path.exists() or rule_path(a.name).exists():
            die(f"already exists: {rule_path(a.name) if rule_path(a.name).exists() else path}")
        if any(f.name[:2] == mm.group(1) for d in (ROOT / "rules", LOCAL_DIR / "rules") for f in d.glob("*.mdc")):
            print(f"  ! number {mm.group(1)} is already used by another rule; allowed, but consider a different number")
        if mode == "always":
            head = "alwaysApply: true"
        else:
            globs = a.globs or (",".join(load_rule("20-coding").globs) if num < 30 and rule_path("20-coding").exists() else None)
            if not globs:
                die("glob rules outside 20-29 need --globs, e.g. -g '**/*.sql,**/migrations/**' (or --always)")
            head = f"globs: {globs}\nalwaysApply: false"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(encoding="utf-8", newline="\n", data=f"---\ndescription: {a.desc}\n{head}\n---\n\n# {a.name[3:].replace('-', ' ').title()}\n\n"
                        f"- {TODO_MARK}: write what/when, one line per rule; long how-tos belong in a skill.\n")
        print(f"  + {path.relative_to(ROOT)}  ({'always on' if mode == 'always' else 'glob'})")
        if a.local:
            edit_local(lambda t: list_add(t, "setup", "rules_add", a.name))
            print("  ~ local.toml [setup] rules_add (not in the 00-main precedence list, so it overrides the defaults)")
        else:
            edit_text(MANIFEST, lambda t: list_add(t, "setup", "rules", a.name))
            sync_precedence()
            print("  ~ manifest.toml [setup] rules, rules/00-main.mdc Precedence")
        finish(build_after=False)
        return 0
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", a.name):
        die("skill name: lowercase, digits, -")
    if a.name in manifest().get("skills", {}):
        die(f"skill {a.name} is already registered")
    rel = f"local/skills/{a.name}" if a.local else f"skills/local/{a.name}"
    d = ROOT / rel
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(encoding="utf-8", newline="\n", data=f"---\nname: {a.name}\ndescription: {json.dumps(a.desc)}\n---\n\n# {a.name.replace('-', ' ').title()}\n\n"
                                f"{TODO_MARK}: the steps. Move long parts into other files in this folder and link them from here.\n")
    when = a.desc.split(". ")[0][:80].replace('"', "'")
    block = f'[skills.{a.name}]\npath = "{rel}"\nwhen = "{when}"\n'
    if a.local:
        edit_local(lambda t: (lambda t2: t2 if a.optional else list_add(t2, "setup", "skills_add", a.name))(insert_block(t, block, "\0")))
        print(f"  + {rel}/SKILL.md\n  ~ local.toml [skills.{a.name}]" + ("" if a.optional else " + [setup] skills_add"))
    else:
        edit_text(MANIFEST, lambda t: list_add(insert_block(t, block, "# ---------- MCP"), "optional" if a.optional else "setup", "skills", a.name))
        print(f"  + {rel}/SKILL.md\n  ~ manifest.toml [skills.{a.name}] + [{'optional' if a.optional else 'setup'}] skills")
    finish(build_after=False)
    return 0


LICENSES = [("MIT License", "MIT"), ("Apache License", "Apache-2.0"), ("Attribution 4.0", "CC-BY-4.0"),
            ("Mozilla Public License", "MPL-2.0"), ("GNU GENERAL PUBLIC LICENSE", "GPL"), ("BSD", "BSD")]


def git(*args, cwd=None):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        die(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def fetch(repo, ref, tmp):
    git("clone", "--quiet", *([] if ref else ["--depth", "1"]), repo, str(tmp))
    if ref:
        git("checkout", "--quiet", ref, cwd=tmp)
    return git("rev-parse", "HEAD", cwd=tmp)


def find_skills(clone):
    out = {}
    for sk in sorted(clone.rglob("SKILL.md")):
        if ".git" in sk.parts:
            continue
        fm, _, _ = parse_fm(sk.read_text(encoding="utf-8", errors="replace"))
        out[fm.get("name", sk.parent.name).strip("'\"")] = sk.parent
    return out


def copy_licenses(clone, dest):
    found = None
    for lf in sorted(clone.glob("LICEN[CS]E*")) + sorted(clone.glob("COPYING*")):
        if lf.is_file():
            shutil.copy(lf, dest / lf.name)
            head = lf.read_text(encoding="utf-8", errors="replace")[:3000]
            found = found or next((spdx for key, spdx in LICENSES if key in head), "unknown")
    return found


def replace_tree(src, dst):
    """Copy src beside dst, then swap folders so a failed copy leaves dst untouched."""
    parent = dst.parent
    parent.mkdir(parents=True, exist_ok=True)
    new = parent / (dst.name + ".callrules-new")
    old = parent / (dst.name + ".callrules-old")
    if new.exists():
        shutil.rmtree(new)
    if old.exists():
        shutil.rmtree(old)
    try:
        shutil.copytree(src, new, ignore=shutil.ignore_patterns(".git"))
        if dst.exists():
            os.rename(dst, old)
        os.rename(new, dst)
        if old.exists():
            shutil.rmtree(old)
    except Exception:
        if not dst.exists() and old.exists():
            os.rename(old, dst)
        if new.exists():
            shutil.rmtree(new, ignore_errors=True)
        raise


def drop_skill_from_manifest(text, name, cfg):
    text = remove_block(text, f"skills.{name}")
    for sec in ("setup", "optional"):
        text = list_remove(text, sec, "skills", name)
    pack = cfg.get("vendor")
    if pack and not any(
        k != name and c.get("vendor") == pack
        for k, c in tomllib.loads(text).get("skills", {}).items()
    ):
        text = remove_block(text, f"vendor.{pack}")
    return text


def vendor_cmd(argv):
    ap = argparse.ArgumentParser(prog="callrules vendor", description="Add, update, or remove third-party skills (pinned copies + LICENSE).")
    ap.add_argument("action", choices=["add", "update", "remove"])
    ap.add_argument("target", nargs="*", help="add: git repo URL; update: pack names (empty = all); remove: pack or skill names")
    ap.add_argument("-s", "--skill", help="add: skill names in the repo (comma-separated); required if the repo has more than one")
    ap.add_argument("--all", action="store_true", help="add: take every skill in the repo")
    ap.add_argument("--pack", help="add: folder name under skills/vendor/ (default: repo name)")
    ap.add_argument("--ref", help="branch, tag, or commit (default: HEAD of the default branch)")
    ap.add_argument("--optional", action="store_true", help="add: register under [optional]")
    ap.add_argument("-n", "--dry-run", action="store_true")
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args(argv)
    with open(MANIFEST, "rb") as f:
        base = tomllib.load(f)
    if a.action == "remove":
        if not a.target:
            die("vendor remove needs a pack or skill name")
        todo = []
        for name in a.target:
            if name in base.get("vendor", {}):
                skills = sorted(k for k, c in base["skills"].items() if c.get("vendor") == name)
                if not skills:
                    die(f"pack {name} has no registered skills")
                todo.append(("pack", name, skills))
            elif name in base.get("skills", {}) and base["skills"][name].get("vendor"):
                todo.append(("skill", name, [name]))
            else:
                die(f"unknown pack or vendored skill: {name}")
        for kind, name, skills in todo:
            label = f"pack {name}" if kind == "pack" else f"skill {name}"
            print(f"vendor remove {label}: {', '.join(skills)}")
        if a.dry_run:
            return 0
        packs = set()
        for _, _, skills in todo:
            for sk in skills:
                cfg = base["skills"][sk]
                packs.add(cfg["vendor"])
                path = ROOT / cfg["path"]
                if path.exists():
                    shutil.rmtree(path)
                    print(f"  - {cfg['path']}")
                edit_text(MANIFEST, lambda t, n=sk, c=cfg: drop_skill_from_manifest(t, n, c))
                with open(MANIFEST, "rb") as f:
                    base = tomllib.load(f)
        for pack in sorted(packs):
            if pack not in base.get("vendor", {}):
                pdir = ROOT / "skills" / "vendor" / pack
                if pdir.is_dir():
                    shutil.rmtree(pdir)
                    print(f"  - skills/vendor/{pack}/")
        finish(build_after=not a.no_build)
        return 0
    tmp = Path(tempfile.mkdtemp(prefix="callrules-vendor-"))
    try:
        if a.action == "add":
            if len(a.target) != 1:
                die("vendor add needs exactly one repo URL")
            repo = a.target[0]
            pack = a.pack or re.sub(r"\.git$", "", repo.rstrip("/").split("/")[-1])
            if not re.match(r"^[A-Za-z0-9._-]+$", pack):
                die(f"invalid pack name: {pack} (use --pack)")
            commit = fetch(repo, a.ref, tmp)
            found = find_skills(tmp)
            if not found:
                die("no SKILL.md in that repo")
            want = list(found) if a.all or len(found) == 1 else [x.strip() for x in (a.skill or "").split(",") if x.strip()]
            if not want:
                die("the repo has several skills, pick with -s or --all:\n  " + "\n  ".join(found))
            for w in want:
                if w not in found:
                    die(f"skill {w} not in the repo (available: {', '.join(found)})")
                if w in base.get("skills", {}):
                    die(f"skill {w} is already registered; use `callrules vendor update {base['skills'][w].get('vendor', '')}`")
            old = base.get("vendor", {}).get(pack)
            if old and old.get("commit") != commit:
                die(f"pack {pack} is pinned to another commit; run `callrules vendor update {pack}` first")
            print(f"vendor add {repo} @ {commit[:12]} -> skills/vendor/{pack}/: {', '.join(want)}")
            if a.dry_run:
                return 0
            dest = ROOT / "skills" / "vendor" / pack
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
                    t = insert_block(t, f'[vendor.{pack}]\nrepo = {toml_basic(repo)}\ncommit = {toml_basic(commit)}\nlicense = {toml_basic(lic or "unknown")}\n',
                                     "# Not vendored")
                for w in want:
                    when = fm_description((dest / w / "SKILL.md").read_text(encoding="utf-8", errors="replace")).split(". ")[0][:80].replace('"', "'")
                    t = insert_block(t, f'[skills.{w}]\npath = {toml_basic(f"skills/vendor/{pack}/{w}")}\nvendor = {toml_basic(pack)}\nwhen = {toml_basic(when)}\n',
                                     "# ---------- MCP")
                    t = list_add(t, "optional" if a.optional else "setup", "skills", w)
                return t
            edit_text(MANIFEST, apply_add)
            print(f"  ~ manifest.toml: [vendor.{pack}], [skills.*], [{'optional' if a.optional else 'setup'}] skills")
        else:
            packs = a.target or sorted(base.get("vendor", {}))
            for pack in packs:
                v = base.get("vendor", {}).get(pack) or die(f"unknown pack: {pack}")
                work = tmp / pack
                commit = fetch(v["repo"], a.ref, work)
                skills = {k: c for k, c in base["skills"].items() if c.get("vendor") == pack}
                if commit == v.get("commit"):
                    print(f"  = {pack}: up to date ({commit[:12]})")
                    continue
                found = find_skills(work)
                missing = [k for k in skills if k not in found]
                if missing:
                    die(f"{pack}: skill {', '.join(missing)} no longer in the repo; update aborted")
                print(f"  ~ {pack}: {v.get('commit', '?')[:12]} -> {commit[:12]} ({', '.join(skills)})")
                if a.dry_run:
                    continue
                for k, c in skills.items():
                    replace_tree(found[k], ROOT / c["path"])
                copy_licenses(work, ROOT / "skills" / "vendor" / pack)
                edit_text(MANIFEST, lambda t, p=pack, c=commit: re.sub(
                    rf'(\[vendor\.{re.escape(p)}\][^\[]*?commit\s*=\s*")[0-9a-f]+(")', lambda mm: mm.group(1) + c + mm.group(2), t, count=1))
        if a.dry_run:
            return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    finish(build_after=not a.no_build)
    return 0
