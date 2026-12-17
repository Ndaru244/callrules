import json, os, re, tomllib

from callruleslib.paths import (DEFAULT_DIR, LOCAL_DIR, LOCAL_PROFILES, PROFILES_DIR, ROOT, deep_merge, die, local_config,
                                source_dirs)

# Public `build` sets this False so kits do not pick up this machine's local config and profiles.
merge_local = True


def use_local():
    return merge_local and os.environ.get("CALLRULES_MERGE_LOCAL") != "0"


def local_profile_dirs():
    return sorted(d for d in LOCAL_PROFILES.iterdir() if d.is_dir()) if use_local() and LOCAL_PROFILES.is_dir() else []


def manifest():
    with open(ROOT / "manifest.toml", "rb") as f:
        m = tomllib.load(f)
    mcp = m.setdefault("mcp", {})
    for f in (f for d in [*source_dirs(), *local_profile_dirs()] for f in sorted((d / "mcp").glob("*.toml"))):
        if f.stem in mcp:
            die(f"MCP server {f.stem} is defined twice (manifest.toml or another */mcp/ folder): {f.relative_to(ROOT)}")
        with open(f, "rb") as fh:
            mcp[f.stem] = tomllib.load(fh)
    cfg = local_config()
    if use_local() and cfg.exists():
        with open(cfg, "rb") as f:
            deep_merge(m, tomllib.load(f))
    return m


def default_rules():
    """Rule names shipped in templates/. Any other rule is the user's own and wins over them."""
    return {f.stem for d in source_dirs() for f in rule_files(d)}


CORE = ("00-main", "10-dynamic-access")
PROFILE_KEYS = {"label", "extends", "rules", "skills", "mcp", "drop"}
WORDS = {"api": "API", "ui": "UI", "js": "JS", "ts": "TS", "dotnet": ".NET", "nextjs": "Next.js", "nodejs": "Node.js",
         "reactjs": "React", "vuejs": "Vue", "php": "PHP", "mcp": "MCP", "ios": "iOS"}


def read_profile(d):
    f = d / "profile.toml"
    if not f.exists():
        return {}
    try:
        with open(f, "rb") as fh:
            return tomllib.load(fh)
    except tomllib.TOMLDecodeError as e:
        die(f"{f.relative_to(ROOT)}: {e}")


def profiles():
    """name -> folders, shared first, then the personal overlay. `default` is templates/default/."""
    out = {"default": [DEFAULT_DIR]}
    for d in sorted(PROFILES_DIR.iterdir()) if PROFILES_DIR.is_dir() else []:
        if d.is_dir():
            out.setdefault(d.name, []).append(d)
    for d in local_profile_dirs():
        out.setdefault(d.name, []).append(d)
    return out


def personal(dirs):
    """True for a profile that exists only in local/profiles/."""
    return dirs[0].parent == LOCAL_PROFILES


def label(name, dirs):
    given = next((read_profile(d)["label"] for d in reversed(dirs) if read_profile(d).get("label")), None)
    return given or " ".join(WORDS.get(w, w.capitalize()) for w in name.split("-"))


def resolve_profile(m, name, allp=None):
    """default first, then `extends` depth-first, then the profile itself; each with its personal overlay.
    A folder contributes its rules/*.md, registered skills under skills/, and mcp/*.toml; profile.toml adds by
    name; `drop` removes from the final set. -> (sel, errs)."""
    allp = allp or profiles()
    errs, order, stack = [], [], []

    def visit(n):
        if n in order:
            return
        if n in stack:
            errs.append(f"profile {name}: extends cycle {' -> '.join(stack + [n])}")
            return
        if n not in allp:
            errs.append(f"profile {stack[-1] if stack else name}: unknown profile {n} in extends")
            return
        stack.append(n)
        for d in allp[n]:
            for p in read_profile(d).get("extends", []):
                visit(p)
        stack.pop()
        order.append(n)

    visit("default")
    visit(name)
    sel = {"rules": [], "skills": [], "mcp": [], "files": list(m.get("files", {})), "chain": order}
    drops = []

    def add(kind, x):
        if x not in sel[kind]:
            sel[kind].append(x)
    for n in order:
        for d in allp[n]:
            data = read_profile(d)
            for k in sorted(set(data) - PROFILE_KEYS):
                errs.append(f"{(d / 'profile.toml').relative_to(ROOT)}: unknown key {k}")
            for f in rule_files(d):
                add("rules", f.stem)
            for k, c in m["skills"].items():
                if (ROOT / c["path"]).is_relative_to(d / "skills"):
                    add("skills", k)
            for f in sorted((d / "mcp").glob("*.toml")):
                add("mcp", f.stem)
            for kind in ("rules", "skills", "mcp"):
                for x in data.get(kind, []):
                    add(kind, x)
            drops += data.get("drop", [])
    for x in drops:
        if x in CORE:
            errs.append(f"profile {name}: {x} cannot be dropped")
            continue
        for kind in ("rules", "skills", "mcp"):
            if x in sel[kind]:
                sel[kind].remove(x)
    sel["rules"].sort()
    for r in CORE:
        if r not in sel["rules"]:
            errs.append(f"profile {name}: core rule {r} missing (templates/default/rules/{r}.md)")
    for r in sel["rules"]:
        if not rule_path(r).exists():
            errs.append(f"profile {name}: rule {r} not found")
    for s in sel["skills"]:
        if s not in m["skills"]:
            errs.append(f"profile {name}: skill {s} is not registered")
    for x in sel["mcp"]:
        if x not in m["mcp"]:
            errs.append(f"profile {name}: MCP server {x} is not defined")
    return sel, errs


def parse_fm(text):
    """-> (dict, body, raw_frontmatter). Simple parser: `key: value`, and `key:` followed by `- item` lines (a list)."""
    if not text.startswith("---"):
        return {}, text, ""
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text, ""
    raw = text[3:end].strip("\n")
    body = text[end + 4:].lstrip("\n")
    d, key = {}, None
    for line in raw.splitlines():
        m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if m:
            key = m.group(1)
            d[key] = m.group(2).strip()
            continue
        m = re.match(r"^\s+-\s*(.*)$", line)
        if m and key and (d[key] == "" or isinstance(d[key], list)):
            d[key] = [*d[key], m.group(1).strip()] if d[key] else [m.group(1).strip()]
    return d, body, raw


def split_globs(s):
    """Comma-separated globs; commas inside {a,b} stay."""
    out, depth, cur = [], 0, ""
    for ch in s:
        depth += (ch == "{") - (ch == "}" and depth > 0)
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    return [x.strip().strip('"').strip("'") for x in [*out, cur] if x.strip()]


def expand_braces(g):
    """`**/*.{ts,tsx}` -> [`**/*.ts`, `**/*.tsx`], for agents that take a comma-separated glob string."""
    m = re.search(r"\{([^{}]*)\}", g)
    if not m:
        return [g]
    return [x for alt in m.group(1).split(",") for x in expand_braces(g[:m.start()] + alt + g[m.end():])]


def rule_files(d):
    """A folder's rules/*.md (and legacy *.mdc); .md wins on the same name."""
    by = {f.stem: f for f in sorted((d / "rules").glob("*.mdc"))}
    by.update({f.stem: f for f in sorted((d / "rules").glob("*.md"))})
    return [by[k] for k in sorted(by)]


class Rule:
    def __init__(self, name, text):
        self.name, self.text = name, text
        self.fm, self.body, self.raw = parse_fm(text)
        scope = self.fm.get("scope", "").lower()
        self.always = scope == "always" if scope else str(self.fm.get("alwaysApply", "")).lower() == "true"
        g = self.fm.get("globs", "")
        self.globs = [x.strip('"\'') for x in g if x.strip('"\'')] if isinstance(g, list) else split_globs(g)


USER_DEFAULTS = {"name": "the user", "language": "the language the user writes in", "private_paths": []}


def render(text, m=None):
    """Fill [user] placeholders (manifest + local.toml): {{user}}, {{User}}, {{language}}, private paths."""
    if "{{" not in text:
        return text
    u = {**USER_DEFAULTS, **(m if m is not None else manifest()).get("user", {})}
    paths = list(u["private_paths"])
    text = text.replace("{{private_paths_lines}}\n", "".join(f"{p}\n" for p in paths))
    return (text.replace("{{user}}", u["name"]).replace("{{User}}", u["name"][:1].upper() + u["name"][1:])
            .replace("{{language}}", u["language"]).replace("{{private_paths_inline}}", "".join(f", `{p}`" for p in paths)))


def rule_path(name):
    """templates/{default,profiles/*,extras}/rules/<name>.md (or legacy .mdc), else the user's own local/rules/ or local/profiles/*/rules/."""
    dirs = [*source_dirs(), LOCAL_DIR, *local_profile_dirs()]
    return next((d / "rules" / f"{name}{e}" for d in dirs for e in (".md", ".mdc") if (d / "rules" / f"{name}{e}").exists()),
                source_dirs()[0] / "rules" / f"{name}.md")


def load_rule(name, m=None):
    p = rule_path(name)
    if not p.exists():
        die(f"rule not found: {p}")
    return Rule(name, render(p.read_text(encoding="utf-8"), m))


def resolve(m, profile="default", with_=(), no_mcp=False, without=()):
    """One or more profiles (comma-separated, united; see resolve_profile) + --with - --without."""
    from callruleslib.ui import unknown
    allp = profiles()
    sel = None
    for p in profile.split(","):
        if p not in allp:
            unknown("profile", p, list(allp))
        one, errs = resolve_profile(m, p, allp)
        if errs:
            die("profile errors (see `callrules doctor`):\n  " + "\n  ".join(errs))
        if sel is None:
            sel = one
            continue
        for k in ("rules", "skills", "mcp", "files", "chain"):
            sel[k] += [x for x in one[k] if x not in sel[k]]
    sel["rules"].sort()
    for w in with_:
        if w in m["skills"]:
            if w not in sel["skills"]:
                sel["skills"].append(w)
        elif w in m["mcp"]:
            if w not in sel["mcp"]:
                sel["mcp"].append(w)
        else:
            die(f"unknown --with: {w}")
    for w in without:
        if w not in m["skills"] and w not in m["mcp"]:
            die(f"unknown --without: {w} (skills or MCP only)")
        sel["skills"] = [x for x in sel["skills"] if x != w]
        sel["mcp"] = [x for x in sel["mcp"] if x != w]
    if no_mcp:
        sel["mcp"] = []
    return sel


def skill_files(src):
    for p in sorted(src.rglob("*")):
        if p.is_file() and not p.is_symlink():
            yield p.relative_to(src)


def skill_md(cfg, src):
    """SKILL.md with the manifest `description` override (if any), otherwise as is."""
    text = render((src / "SKILL.md").read_text(encoding="utf-8"))
    desc = cfg.get("description")
    end = text.find("\n---", 3)
    if not desc or not text.startswith("---") or end < 0:
        return text
    out, skip = [], False
    for ln in text[3:end].strip("\n").splitlines():
        if skip and (ln[:1] in (" ", "\t") or not ln.strip()):
            continue
        skip = ln.startswith("description:")
        out.append("description: " + json.dumps(desc, ensure_ascii=False) if skip else ln)
    return "---\n" + "\n".join(out) + text[end:]


def fm_description(text):
    """Full description from frontmatter, including continuation lines (>-, |)."""
    end = text.find("\n---", 3)
    if not text.startswith("---") or end < 0:
        return ""
    lines = text[3:end].strip("\n").splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith("description:"):
            parts = [ln[len("description:"):].strip()]
            for nx in lines[i + 1:]:
                if nx[:1] not in (" ", "\t") and nx.strip():
                    break
                parts.append(nx.strip())
            return " ".join(x for x in parts if x not in (">", ">-", "|", "|-")).strip()
    return ""
