import json, os, re, shutil, subprocess, tomllib

from callruleslib.doctor import check_sources
from callruleslib.manifest import default_rules, manifest, parse_fm, rule_path
from callruleslib.paths import (DEFAULT_DIR, LEGACY_LOCAL, LOCAL, LOCAL_PROFILES, OVERLAY, PROFILES_DIR, ROOT, die,
                                local_config)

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
    """Body of [name]; name None = the top-level keys before the first table."""
    if name is None:
        nxt = re.search(r"^\[", text, re.M)
        return 0, nxt.start() if nxt else len(text)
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
    if m:
        body = body[:m.start()] + rendered + body[m.end():]
    else:
        body = "\n" + rendered + body if section else body.rstrip("\n") + ("\n" if body.strip() else "") + rendered + "\n"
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
    """The callrules rule list in the 00-main Precedence = every rule shipped in templates/."""
    rules = sorted(default_rules())
    main = rule_path("00-main")
    if main.exists():
        edit_text(main, lambda t: re.sub(r"(any rule other than )[^;]+;", lambda mm: mm.group(1) + ", ".join(rules) + ";", t, count=1))


def finish(note="write the content, then `callrules doctor` and `callrules kit build all -y`"):
    errs, warns, _, _ = check_sources(manifest())
    for e in errs:
        print("  ERROR " + e)
    for w in warns:
        print("  warn  " + w)
    if errs:
        die("fix the errors above, then `callrules kit build all -y`")
    print(f"  next: {note}")


RULE_RANGES = [(0, 19, "always"), (20, 49, "glob")]


def edit_local(fn):
    """Edit the local config (local/config.toml, created if missing)."""
    cfg = local_config()
    if not cfg.exists():
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text(encoding="utf-8", newline="\n", data="# Your settings; overrides manifest.toml (tables merge per key). Keys: see README.\n")
    edit_text(cfg, fn)


OVERLAY_HEAD = ("# Your changes to the default profile, so to every profile (local/ is gitignored).\n"
                "# rules, skills, mcp: added by name. drop: removed from the result (00-main and 10-dynamic-access stay).\n")


def profile_toml(name, global_):
    """Where `profile add/drop` writes: local/profiles/<name>/ by default, templates/ with --global."""
    if global_:
        return (DEFAULT_DIR if name == "default" else PROFILES_DIR / name) / "profile.toml"
    return LOCAL_PROFILES / name / "profile.toml"


def edit_profile(name, global_, key, value, add=True):
    """Add or remove a name in a profile.toml list (the file is created when adding). -> path."""
    path = profile_toml(name, global_)
    if not path.exists():
        if not add:
            return path
        path.parent.mkdir(parents=True, exist_ok=True)
        head = (OVERLAY_HEAD if name == "default" and not global_ else
                f"# Your changes to profile {name} (local/ is gitignored). rules, skills, mcp: added by name; drop: removed.\n" if not global_ else
                f"# Profile {name}: rules, skills, mcp are added by name to what this folder holds; drop: removed.\n")
        path.write_text(encoding="utf-8", newline="\n", data=head)
    edit_text(path, lambda t: (list_add if add else list_remove)(t, None, key, value))
    return path


def edit_overlay(key, value, add=True):
    """Add or remove a name in local/profiles/default/profile.toml."""
    edit_profile("default", False, key, value, add)


def profile_files():
    files = [DEFAULT_DIR / "profile.toml", *(f for base in (PROFILES_DIR, LOCAL_PROFILES) if base.is_dir() for f in sorted(base.glob("*/profile.toml")))]
    return [f for f in files if f.exists()]


def forget(name):
    """Remove a name from every profile.toml list (after its rule, skill, or MCP server is removed)."""
    def drop(t):
        for k in ("rules", "skills", "mcp", "drop"):
            t = list_remove(t, None, k, name)
        return t
    for f in profile_files():
        edit_text(f, drop)


def migrate_config(dry):
    """local.toml -> local/config.toml; its [setup] *_add/*_drop -> local/profiles/default/profile.toml. -> changed."""
    src = local_config()
    if not src.exists():
        return False
    text = src.read_text(encoding="utf-8")
    data = tomllib.loads(text)
    setup = data.get("setup", {})
    if src == LOCAL and "setup" not in data and "optional" not in data:
        return False
    whole = [k for k in ("rules", "skills", "mcp", "files") if k in setup]
    if whole:
        die(f"{src.relative_to(ROOT)} [setup] {', '.join(whole)} replace whole lists, which profiles do not do. Rewrite them as "
            "rules/skills/mcp/drop in local/profiles/default/profile.toml (or your own profile), delete them from [setup], and run again")
    adds = [(k, x) for k in ("rules", "skills", "mcp") for x in setup.get(f"{k}_add", [])]
    drops = [x for k in ("rules", "skills", "mcp") for x in setup.get(f"{k}_drop", [])]
    if src == LEGACY_LOCAL:
        print(f"  ~ {src.name} -> {LOCAL.relative_to(ROOT)}")
    for k, x in adds:
        print(f"  ~ {OVERLAY.relative_to(ROOT)} {k} += {x}")
    for x in drops:
        print(f"  ~ {OVERLAY.relative_to(ROOT)} drop += {x}")
    if "setup" in data or "optional" in data:
        print("  - [setup] and [optional] removed from the config (every registered skill or MCP works with -w)")
    if dry:
        return True
    for k, x in adds:
        edit_overlay(k, x)
    for x in drops:
        edit_overlay("drop", x)
    new = remove_block(remove_block(text, "setup"), "optional").replace("See local.example.toml.", "Keys: see README.")
    LOCAL.parent.mkdir(parents=True, exist_ok=True)
    LOCAL.write_text(encoding="utf-8", newline="\n", data=new)
    if src == LEGACY_LOCAL:
        src.unlink()
    return True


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
    pack = cfg.get("vendor")
    if pack and not any(
        k != name and c.get("vendor") == pack
        for k, c in tomllib.loads(text).get("skills", {}).items()
    ):
        text = remove_block(text, f"vendor.{pack}")
    return text
