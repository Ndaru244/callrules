import json, os, re, tomllib

from callruleslib.paths import LOCAL, LOCAL_DIR, ROOT, deep_merge, die

# Public `build` sets this False so kits do not pick up this machine's local.toml.
merge_local = True


def manifest():
    with open(ROOT / "manifest.toml", "rb") as f:
        m = tomllib.load(f)
    use_local = merge_local and os.environ.get("CALLRULES_MERGE_LOCAL") != "0"
    if use_local and LOCAL.exists():
        with open(LOCAL, "rb") as f:
            deep_merge(m, tomllib.load(f))
    return m


def default_rules():
    """Rule names shipped by manifest.toml. Any other rule is the user's own and wins over them."""
    with open(ROOT / "manifest.toml", "rb") as f:
        return set(tomllib.load(f)["setup"]["rules"])


def parse_fm(text):
    """-> (dict, body, raw_frontmatter). Simple key: value parser (enough for .mdc/SKILL.md)."""
    if not text.startswith("---"):
        return {}, text, ""
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text, ""
    raw = text[3:end].strip("\n")
    body = text[end + 4:].lstrip("\n")
    d = {}
    for line in raw.splitlines():
        m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if m:
            d[m.group(1)] = m.group(2).strip()
    return d, body, raw


class Rule:
    def __init__(self, name, text):
        self.name, self.text = name, text
        self.fm, self.body, self.raw = parse_fm(text)
        self.always = self.fm.get("alwaysApply", "").lower() == "true"
        g = self.fm.get("globs", "").strip().strip('"').strip("'")
        self.globs = [x.strip() for x in g.split(",") if x.strip()]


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
    """rules/<name>.mdc, or the user's own local/rules/<name>.mdc."""
    p = ROOT / "rules" / f"{name}.mdc"
    q = LOCAL_DIR / "rules" / f"{name}.mdc"
    return q if not p.exists() and q.exists() else p


def load_rule(name, m=None):
    p = rule_path(name)
    if not p.exists():
        die(f"rule not found: {p}")
    return Rule(name, render(p.read_text(encoding="utf-8"), m))


def resolve(m, with_=(), no_mcp=False, without=()):
    """One setup for all: [setup] (manifest + local.toml, incl. <kind>_add/_drop) + --with - --without."""
    s = m["setup"]
    sel = {k: list(s.get(k, [])) for k in ("rules", "skills", "mcp", "files")}
    for k in ("rules", "skills", "mcp"):
        sel[k] += [x for x in s.get(f"{k}_add", []) if x not in sel[k]]
        sel[k] = [x for x in sel[k] if x not in s.get(f"{k}_drop", [])]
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
