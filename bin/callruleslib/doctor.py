import json, os, re, shutil, subprocess, tempfile, time

from callruleslib.install import status
from callruleslib.manifest import Rule, fm_description, load_rule, manifest, parse_fm, resolve, rule_path, skill_md
from callruleslib.mcp import find_browser, mcp_entry
from callruleslib.paths import LOCAL, LOCAL_DIR, ROOT, TODO_MARK, VERSION

TOOLS = [
    ("rg", ["rg"], "package ripgrep (apt/dnf/pacman/brew), winget BurntSushi.ripgrep.MSVC"),
    ("fd", ["fd", "fdfind"], "package fd-find (apt/dnf) or fd (pacman/brew), winget sharkdp.fd"),
    ("jq", ["jq"], "package jq, winget jqlang.jq"),
    ("shellcheck", ["shellcheck"], "package shellcheck/ShellCheck, winget koalaman.shellcheck"),
    ("ast-grep", ["ast-grep"], "npm install -g @ast-grep/cli  (or brew install ast-grep)"),
    ("biome", ["biome"], "per project: npm install -D --save-exact @biomejs/biome"),
    ("phpstan", ["phpstan"], "per project: composer require --dev phpstan/phpstan  (or composer global require phpstan/phpstan)"),
    ("dart", ["dart"], "only for Dart/Flutter projects: comes with the Flutter SDK"),
    ("node", ["node"], "Node.js 18+: package nodejs, brew install node, winget OpenJS.NodeJS.LTS"),
    ("playwright-cli", ["playwright-cli"], "npm install -g @playwright/cli@latest   (or `npx playwright cli` in projects with Playwright >= 1.59)"),
    ("codebase-memory-mcp", ["codebase-memory-mcp"], "see https://github.com/DeusData/codebase-memory-mcp (put the binary on PATH)"),
    ("graphify", ["graphify"], "pip install --user graphifyy   (alternative code index, CLI; use --code-only only)"),
]


def tok(n):
    return round(n / 4)


def check_sources(m):
    """Validate sources -> (errs, warns, infos, sel). Used by doctor, build, new, vendor."""
    errs, warns = [], []
    # skills
    names = {}
    for base in (ROOT / "skills" / "local", ROOT / "skills" / "vendor", LOCAL_DIR / "skills"):
        for sk in base.rglob("SKILL.md") if base.is_dir() else []:
            fm, _, _ = parse_fm(sk.read_text(encoding="utf-8", errors="replace"))
            n = fm.get("name", "").strip("'\"")
            names.setdefault(n, []).append(sk.parent)
    for n, ps in names.items():
        if len(ps) > 1:
            errs.append(f"duplicate skill name '{n}': " + ", ".join(str(p.relative_to(ROOT)) for p in ps))
    registered = {(ROOT / c["path"]).resolve() for c in m["skills"].values()}
    for ps in names.values():
        for pth in ps:
            if pth.resolve() not in registered:
                warns.append(f"skill {pth.relative_to(ROOT)} is in a folder but not registered in the manifest")
    for key, cfg in m["skills"].items():
        p = ROOT / cfg["path"]
        if not (p / "SKILL.md").exists():
            errs.append(f"skill {key}: SKILL.md not found in {cfg['path']}")
            continue
        fm, _, raw = parse_fm((p / "SKILL.md").read_text(encoding="utf-8", errors="replace"))
        n = fm.get("name", "").strip("'\"")
        if n != key or p.name != key:
            errs.append(f"skill {key}: name '{n}' / folder '{p.name}' must match the key")
        if not fm.get("description"):
            errs.append(f"skill {key}: empty description")
        nested = [x for x in p.rglob("SKILL.md") if x.parent != p]
        if nested:
            warns.append(f"skill {key}: nested SKILL.md (not scanned by Antigravity): {len(nested)}")
        v = cfg.get("vendor")
        if v and v not in m.get("vendor", {}):
            errs.append(f"skill {key}: vendor '{v}' not recorded (repo+commit)")
    # rules
    used_rules = set(resolve(m)["rules"])
    for f in sorted((ROOT / "rules").glob("*")) + sorted((LOCAL_DIR / "rules").glob("*")):
        own = f.parent == LOCAL_DIR / "rules"
        if f.suffix != ".mdc":
            warns.append(f"rule {f.name}: not .mdc (ignored)")
            continue
        if own and (ROOT / "rules" / f.name).exists():
            warns.append(f"rule local/rules/{f.name}: same name as a default rule, so it is ignored; rename it")
        r = Rule(f.stem, f.read_text(encoding="utf-8"))
        if not re.match(r"^\d\d-[a-z0-9-]+$", r.name):
            errs.append(f"rule {f.name}: name must be NN-name")
        if not r.raw:
            errs.append(f"rule {f.name}: missing frontmatter")
        if not r.fm.get("description"):
            warns.append(f"rule {f.name}: empty description")
        num = int(r.name[:2]) if r.name[:2].isdigit() else -1
        if r.always and 30 <= num <= 49:
            warns.append(f"rule {f.name}: alwaysApply in range 30-49 (should be glob)")
        if not r.always and not r.globs:
            warns.append(f"rule {f.name}: neither always nor globs (manual only)")
        if f.stem not in used_rules:
            warns.append(f"rule {f.name}: not listed in [setup] rules")
        if num >= 50 and not own:
            warns.append(f"rule {f.name}: numbers 50+ are project-specific; put it in the project, not in the callrules checkout")
        if TODO_MARK in r.text:
            warns.append(f"rule {f.name}: still contains placeholder `{TODO_MARK}`")
    for sk in [*(ROOT / "skills" / "local").glob("*/SKILL.md"), *(LOCAL_DIR / "skills").glob("*/SKILL.md")]:
        if TODO_MARK in sk.read_text(encoding="utf-8", errors="replace"):
            warns.append(f"skill {sk.parent.name}: still contains placeholder `{TODO_MARK}`")
    s = m["setup"]
    for r in used_rules:
        if not rule_path(r).exists():
            errs.append(f"setup: rule {r} not found")
    main = ROOT / "rules" / "00-main.mdc"
    if main.exists():
        txt = main.read_text(encoding="utf-8")
        for r in s.get("rules", []):
            if r != "00-main" and r not in txt and rule_path(r).parent == ROOT / "rules":
                warns.append(f"rule {r} is not listed in the 00-main Precedence (agents will treat it as a project rule)")
    for k in s.get("skills", []):
        if k not in m["skills"]:
            errs.append(f"setup: skill {k} not in the manifest")
    for x in s.get("mcp", []):
        if x not in m["mcp"]:
            errs.append(f"setup: mcp {x} not found")
    sel0 = resolve(m)
    if len(sel0["mcp"]) > 2:
        warns.append(f"setup: {len(sel0['mcp'])} MCP (> 2)")
    for x in sel0["mcp"]:
        if m["mcp"][x].get("cloud"):
            warns.append(f"setup: MCP cloud {x}")
    for o in m.get("overlap", []):
        for s in o["skills"]:
            if s not in m["skills"] and s not in m["mcp"] and s != "playwright":
                errs.append(f"overlap: '{s}' unknown")
        if o.get("kind") == "conflict" and all(s in resolve(m)["skills"] for s in o["skills"]):
            warns.append(f"setup: {' + '.join(o['skills'])} together ({o['note']})")
    infos = []
    if LOCAL.exists():
        infos.append(f"local.toml active (overrides manifest.toml): {LOCAL}")
    known = set(m["skills"]) | set(m["mcp"])
    picked = set(sel0["skills"]) | set(sel0["mcp"])
    for r in sel0["rules"]:
        if not rule_path(r).exists():
            continue
        text = load_rule(r, m).text
        for ph in sorted(set(re.findall(r"\{\{[A-Za-z_]+\}\}", text))):
            warns.append(f"rule {r}: unknown placeholder {ph}")
        missing = sorted({n for n in re.findall(r"`([a-z0-9-]+)`", text) if n in known and n not in picked})
        if missing:
            infos.append(f"rule {r} mentions {', '.join(missing)} which is not installed (agents skip that step)")
    stamp = ROOT / "kits" / "README.md"
    if stamp.exists():
        srcs = [ROOT / "manifest.toml", LOCAL, ROOT / "bin" / "callrules", ROOT / "bin" / "callruleslib", *(ROOT / d for d in ("rules", "skills", "templates"))]
        newest = max((f.stat().st_mtime for s in srcs if s.exists() for f in ([s] if s.is_file() else s.rglob("*")) if f.is_file() and "__pycache__" not in f.parts), default=0)
        if newest > stamp.stat().st_mtime:
            infos.append("kits/ is older than the sources -> callrules build")
    return errs, warns, infos, sel0


def doctor(target=None, check_mcp=False):
    m = manifest()
    errs, warns, infos, _ = check_sources(m)
    print(f"== Sources {ROOT}")
    for e in errs:
        print("  ERROR " + e)
    for w in warns:
        print("  warn  " + w)
    if not errs and not warns:
        print("  OK")
    for i in infos:
        print("  info  " + i)
    notes = [o for o in m.get("overlap", []) if o.get("kind") == "note"]
    if notes:
        print("  overlaps already resolved:")
        for o in notes:
            print(f"    {' + '.join(o['skills'])}: {o['note']}")
    # token overhead
    print("\n== Always-on token overhead (rough, chars/4; Cursor)")
    sel = resolve(m)
    rules = [load_rule(r) for r in sel["rules"] if rule_path(r).exists()]
    al = sum(len(r.text) for r in rules if r.always)
    meta = 0
    for s in sel["skills"]:
        meta += len(s) + len(fm_description(skill_md(m["skills"][s], ROOT / m["skills"][s]["path"])))
    print(f"  rules always-on : {tok(al):>6}")
    print(f"  skill metadata  : {tok(meta):>6}")
    print(f"  total always-on : {tok(al + meta):>6}")
    for r in rules:
        if not r.always:
            print(f"  + {r.name} ({len(r.globs)} glob patterns) only when files match: +{tok(len(r.text))}")
    # tools
    print("\n== CLI tools")
    missing = []
    for name, bins, how in TOOLS:
        found = next((shutil.which(b) for b in bins if shutil.which(b)), None)
        if not found and target is not None:
            for loc in (target / "node_modules/.bin" / name, target / "vendor/bin" / name):
                if loc.exists():
                    found = str(loc)
        if found:
            print(f"  ok      {name:20} {found}")
        else:
            missing.append((name, how))
            print(f"  missing {name:20} -> {how}")
    print("\n== MCP (after resolve; --mcp = start + initialize test)")
    for n in sel["mcp"]:
        cfg = m["mcp"][n]
        if "url" in cfg:
            print(f"  url     {n:20} {cfg['url']}")
            continue
        e = mcp_entry(cfg, "cursor")
        ok = os.path.isabs(e["command"]) and os.path.isfile(e["command"])
        print(f"  {'ok' if ok else 'missing':7} {n:20} {e['command']} {' '.join(e['args'])}")
        if check_mcp and ok:
            print(f"          handshake: {mcp_handshake(e)}")
    if any("{browser}" in x for n in sel["mcp"] for x in m["mcp"][n].get("args", [])):
        print(f"  browser {'':20} {find_browser() or 'none -> Playwright Chromium (npx playwright install chromium)'}")
    if target is not None:
        status(target)
    return 1 if errs else 0


def mcp_handshake(e, timeout=90):
    """Start a stdio MCP server, send initialize, wait for the id=1 reply (portable: reader thread, no select)."""
    import queue
    import threading
    err = tempfile.TemporaryFile()
    try:
        p = subprocess.Popen([e["command"], *e["args"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err)
    except OSError as x:
        return f"failed to start: {x}"

    def last_err():
        err.seek(0)
        lines = [ln for ln in err.read().decode(errors="replace").splitlines() if ln.strip()]
        return f": {lines[-1].strip()[:160]}" if lines else ""
    try:
        msg = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
               "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "callrules", "version": VERSION}}}
        p.stdin.write((json.dumps(msg) + "\n").encode())
        p.stdin.flush()
        lines = queue.Queue()
        threading.Thread(target=lambda: [lines.put(ln) for ln in p.stdout] + [lines.put(None)], daemon=True).start()
        end = time.time() + timeout
        while time.time() < end:
            try:
                line = lines.get(timeout=0.5)
            except queue.Empty:
                continue
            if line is None:
                p.wait()
                return f"server exited without a reply (exit {p.returncode}){last_err()}"
            try:
                resp = json.loads(line)
            except ValueError:
                continue
            if isinstance(resp, dict) and resp.get("id") == 1:
                if "result" in resp:
                    si = resp["result"].get("serverInfo", {})
                    return f"ok ({si.get('name', '?')} {si.get('version', '')})".rstrip()
                return f"error: {resp.get('error')}"
        return f"timeout {timeout}s"
    finally:
        p.kill()
        p.wait()
        err.close()
