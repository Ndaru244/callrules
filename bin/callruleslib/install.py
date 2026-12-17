import datetime, difflib, json, os, re, shutil, stat, tomllib
from pathlib import Path

from callruleslib.cursor import cursor_rule
from callruleslib.manifest import default_rules, expand_braces, load_rule, manifest, render, resolve, skill_files, skill_md
from callruleslib.mcp import MCP_FILES, mcp_entry, mcp_reconcile, toml_set
from callruleslib.ui import dump
from callruleslib.paths import AGENTS, AGENTS_DIR, BEGIN, END, LEGACY_PROFILE, LOCK, NO_GLOB, ROOT, die, find_begin, sha


def short_diff(path, old, new, limit=40):
    lines = list(difflib.unified_diff(
        old.splitlines(), new.splitlines(), fromfile=f"a/{path}", tofile=f"b/{path}", lineterm="", n=2))
    if len(lines) > limit:
        lines = lines[:limit] + [f"... ({len(lines) - limit} more lines)"]
    return lines


def via_symlink(target, p):
    """True if p, or a folder between target and p, is a symlink."""
    return any(q.is_symlink() for q in (p, *p.parents) if q != target and target in q.parents)


def in_project(target, rel):
    """True if a path read from the lock names something inside the project."""
    path = Path(rel)
    if path.anchor or ".." in path.parts or not path.parts:
        return False
    return (target / path).parent.resolve().is_relative_to(target.resolve())


def flat_globs(r):
    """Globs for agents that take one comma-separated string: braces are expanded so their commas do not split a pattern."""
    return [g for x in r.globs for g in expand_braces(x)]


def native_glob_files(r, agents):
    """Glob (non-always) rule -> native file per agent (only agents with glob support)."""
    acts = []
    desc = r.fm.get("description", r.name).replace('"', "'")
    if "cursor" in agents:
        acts.append(cursor_rule(r))
    if "claude" in agents:
        fm = "---\npaths:\n" + "".join(f'  - "{g}"\n' for g in r.globs) + "---\n\n"
        acts.append(dict(path=f".claude/rules/{r.name}.md", kind="file", data=(fm + r.body).encode(), src=f"rule:{r.name}"))
    if "antigravity" in agents:
        fm = f'---\ntrigger: glob\ndescription: "{desc}"\nglobs: "{", ".join(flat_globs(r))}"\n---\n\n'
        acts.append(dict(path=f".agents/rules/{r.name}.md", kind="file", data=(fm + r.body).encode(), src=f"rule:{r.name}"))
    if "copilot" in agents:
        fm = f'---\napplyTo: "{",".join(flat_globs(r))}"\n---\n\n'
        acts.append(dict(path=f".github/instructions/{r.name}.instructions.md", kind="file", data=(fm + r.body).encode(), src=f"rule:{r.name}"))
    return acts


def native_always_files(r, agents):
    """Only when AGENTS.md is user-owned (fallback): core rules go to each agent's rules folder."""
    acts = []
    desc = r.fm.get("description", r.name).replace('"', "'")
    if "cursor" in agents:
        acts.append(cursor_rule(r))
    if "claude" in agents:
        acts.append(dict(path=f".claude/rules/{r.name}.md", kind="file", data=r.body.encode(), src=f"rule:{r.name}"))
    if "antigravity" in agents:
        fm = f'---\ntrigger: always_on\ndescription: "{desc}"\n---\n\n'
        acts.append(dict(path=f".agents/rules/{r.name}.md", kind="file", data=(fm + r.body).encode(), src=f"rule:{r.name}"))
    if "copilot" in agents:
        fm = '---\napplyTo: "**"\n---\n\n'
        acts.append(dict(path=f".github/instructions/{r.name}.instructions.md", kind="file", data=(fm + r.body).encode(), src=f"rule:{r.name}"))
    return acts


def demote(body, levels):
    """Push markdown headings down by `levels`; fenced code is left as is."""
    out, fenced = [], False
    for line in body.split("\n"):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        out.append("#" * levels + line if not fenced and re.match(r"#+ ", line) else line)
    return "\n".join(out)


def user_section(rules):
    """The user's own rules inside AGENTS.md, set apart and named so they are not read as defaults."""
    parts = ["## User rules\n\nThese win over every rule above where they conflict."]
    for r in rules:
        when = "" if r.always else "Only for files matching " + ", ".join(f"`{g}`" for g in r.globs) + ".\n\n"
        parts.append(f"### {r.name}: {r.fm.get('description', r.name)}\n\n{when}{demote(r.body.strip(), 3)}")
    return "\n\n".join(parts)


def plan(m, sel, agents, target=None, kit=False):
    """List of actions: dict(path, kind, ...). Reads disk only. kit=True: real copies only (no symlinks)."""
    acts = []
    others = [a for a in agents if a != "cursor"]
    am = target / "AGENTS.md" if target else None
    # user-owned AGENTS.md (no callrules block) is left alone -> core rules go to per-agent rules folders
    # a broken symlink or a folder named AGENTS.md is user-owned too
    fallback = bool(am and os.path.lexists(am)
                    and (not am.is_file() or find_begin(am.read_text(encoding="utf-8", errors="replace")) < 0))
    rules = sorted((load_rule(r, m) for r in sel["rules"]), key=lambda r: r.name)
    rules = [r for r in rules if r.fm.get("checkoutOnly", "").lower() != "true"]
    always = [r for r in rules if r.always]
    cond = [r for r in rules if not r.always]
    # One instruction in one place: if any agent lacks native globs, conditional rules go into AGENTS.md
    # (read by every agent) and native glob files are not written.
    cond_in_agents_md = bool(others) and not fallback and any(a in agents for a in NO_GLOB)

    # rules
    if not others:
        for r in rules:
            acts.append(cursor_rule(r))
    elif fallback:
        print("  ! AGENTS.md exists (user-owned): core rules go to each agent's rules folder; AGENTS.md is left alone")
        for r in always:
            acts += native_always_files(r, agents)
        for r in cond:
            acts += native_glob_files(r, agents)
        if any(a in agents for a in NO_GLOB):
            print("  ! codex/gemini/generic need AGENTS.md: run `callrules kit build` and copy the block from kits/<profile>/<agent>/files/AGENTS.md in the source checkout")
    else:
        shipped = default_rules()
        # one file, so each rule keeps its name as a heading: the Precedence list in 00-main names them
        parts = [f"# {r.name}: {r.fm.get('description', r.name)}\n\n" + demote(r.body.strip(), 1) for r in always if r.name in shipped]
        if cond_in_agents_md:
            for r in [x for x in cond if x.name in shipped]:
                only = ", ".join(f"`{g}`" for g in r.globs)
                parts.append(f"# {r.name} (conditional): {r.fm.get('description', r.name)}\n\nOnly for files matching {only}.\n\n"
                             + demote(r.body.strip(), 1))
        own = [r for r in (always + cond if cond_in_agents_md else always) if r.name not in shipped]
        if own:
            parts.append(user_section(own))
        acts.append(dict(path="AGENTS.md", kind="block", text="\n\n".join(parts) + "\n", src="agents-md"))
        if not cond_in_agents_md:
            for r in cond:
                acts += native_glob_files(r, agents)
    if "claude" in agents:
        acts.append(dict(path="CLAUDE.md", kind="import_md", line="@AGENTS.md\n", token="AGENTS.md", src="claude-md"))
    if "gemini" in agents:
        acts.append(dict(path="GEMINI.md", kind="import_md", line="@./AGENTS.md\n", token="AGENTS.md", src="gemini-md"))

    # skills
    agents_dir = any(a in agents for a in AGENTS_DIR)

    def copy_skill(s, src, base, cfg):
        for rel in skill_files(src):
            data = skill_md(cfg, src).encode() if str(rel) == "SKILL.md" else (src / rel).read_bytes()
            acts.append(dict(path=f"{base}/{s}/{rel.as_posix()}", kind="file", data=data, src=f"skill:{s}",
                             mode=(src / rel).stat().st_mode & 0o777))

    for s in sel["skills"]:
        cfg = m["skills"][s]
        src = ROOT / cfg["path"]
        if not kit:
            for base in (".agents/skills", ".claude/skills"):
                acts.append(dict(path=f"{base}/{s}", kind="unlink_old", target=str(src), src=f"skill:{s}"))
        if agents_dir:
            copy_skill(s, src, ".agents/skills", cfg)
        if "claude" in agents:
            if agents_dir and not kit and os.name != "nt":
                acts.append(dict(path=f".claude/skills/{s}", kind="link", target=f"../../.agents/skills/{s}", src=f"skill:{s}"))
            else:
                copy_skill(s, src, ".claude/skills", cfg)

    # mcp (always planned, even when empty, so old unedited servers can be removed)
    for a in agents:
        if a not in MCP_FILES and a != "codex":
            continue
        servers = {n: mcp_entry(m["mcp"][n], a, portable=kit) for n in sel["mcp"]}
        if a in MCP_FILES:
            f, key = MCP_FILES[a]
            acts.append(dict(path=f, kind="mcp", fmt="json", key=key, src="mcp", servers=servers))
        elif a == "codex":
            acts.append(dict(path=".codex/config.toml", kind="mcp", fmt="toml", key="mcp_servers", src="mcp", servers=servers))
    # template files
    for f in sel["files"]:
        cfg = m["files"][f]
        acts.append(dict(path=cfg["dest"], kind="file", data=render((ROOT / cfg["src"]).read_text(encoding="utf-8"), m).encode(), src=f"file:{f}"))
    return acts


def write_bytes(p, data, replace=False, mode=None):
    p.parent.mkdir(parents=True, exist_ok=True)
    if replace:
        # keep the permissions of the file being replaced (a config with tokens may be 0600)
        if mode is None and p.exists():
            mode = stat.S_IMODE(p.stat().st_mode)
        tmp = p.with_name(p.name + ".callrules-tmp")
        tmp.unlink(missing_ok=True)
        # private until chmod below, so the content is never more readable than the original
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666 if mode is None else 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        if mode is not None:
            os.chmod(tmp, mode)
        os.replace(tmp, p)
        return
    else:
        with open(p, "xb") as f:
            f.write(data)
    if mode is not None:
        os.chmod(p, mode)


def apply(acts, target, mode, dry, old_lock):
    """mode: install (never overwrites) | migrate (updates only what the user has not edited)."""
    oldf = (old_lock or {}).get("files", {})
    newf = {}
    log = []
    stats = {}
    orphans = {}
    diffs = []

    def note(st, path, extra=""):
        stats[st] = stats.get(st, 0) + 1
        log.append((st, path, extra))

    def note_text_diff(rel, old, new):
        if dry:
            try:
                diffs.append(short_diff(rel, old, new))
            except (TypeError, ValueError):
                pass

    def mcp_apply(rel, fmt, key, want):
        p = target / rel
        tracked = oldf.get(rel, {}).get("mcp", {})

        def leave(why):
            note("skip", rel, why + ", left untouched")
            if tracked:
                newf[rel] = oldf[rel]

        if via_symlink(target, p):
            return leave("symlink")
        try:
            txt = p.read_text(encoding="utf-8") if p.is_file() else ""
            data = (json.loads(txt or "{}") if fmt == "json" else tomllib.loads(txt)) if txt.strip() else {}
        except (UnicodeDecodeError, json.JSONDecodeError, tomllib.TOMLDecodeError):
            return leave(f"invalid {fmt.upper()}")
        if not isinstance(data, dict) or not isinstance(data.get(key, {}), dict):
            return leave(f"unexpected {fmt.upper()} layout")
        cur = data.get(key, {})
        ops, newt, pend = mcp_reconcile(cur, want, tracked, mode)
        if ops:
            if fmt == "json":
                servers = data.setdefault(key, {})
                for op, n, e in ops:
                    if op == "-":
                        servers.pop(n, None)
                    else:
                        servers[n] = e
                out = "" if data == {key: {}} else json.dumps(data, indent=2) + "\n"
            else:
                out = txt
                for _, n, e in ops:
                    out = toml_set(out, n, e)
                out = "" if not out.strip() else out
                # Text replacement must preserve every unrelated TOML value.
                # Unusual layouts (e.g. multiline strings) may resemble headers.
                expected = dict(data)
                expected[key] = dict(cur)
                for op, n, e in ops:
                    if op == "-":
                        expected[key].pop(n, None)
                    else:
                        expected[key][n] = e
                if not expected[key]:
                    expected.pop(key)
                try:
                    parsed = tomllib.loads(out)
                    if not parsed.get(key):
                        parsed.pop(key, None)
                except tomllib.TOMLDecodeError:
                    parsed = None
                if parsed != expected:
                    return leave("unsupported TOML layout")
            if not dry:
                if out:
                    write_bytes(p, out.encode(), replace=p.exists())
                elif p.exists():
                    p.unlink()
            note("merge", rel, " ".join(op + n for op, n, _ in ops))
        elif pend:
            note("skip", rel, f"MCP update available ({','.join(pend)}) -> callrules migrate")
        elif p.exists():
            note("ok", rel)
        if newt:
            newf[rel] = {"mcp": newt, "src": "mcp"}

    gone = set()
    # Legacy-link cleanup is not a desired output. A tracked link that is
    # becoming a directory must be removed before its files are copied.
    planned = {a["path"] for a in acts if a["kind"] != "unlink_old"}
    old_orphans = (old_lock or {}).get("orphans", {})
    for rel in sorted(set(oldf) | set(old_orphans)):
        p = target / rel
        if rel in planned or not os.path.lexists(p):
            continue
        info = oldf.get(rel) or old_orphans.get(rel) or {}
        if not in_project(target, rel):
            note("skip", rel, "lock path outside the project, ignored")
            continue
        if "mcp" in info:
            key = next((kk for f, kk in MCP_FILES.values() if f == rel), "mcp_servers")
            mcp_apply(rel, "toml" if rel.endswith(".toml") else "json", key, {})
            continue
        if "link" in info:
            ours = p.is_symlink() and os.readlink(p) == info["link"]
        elif "block_sha" in info:
            txt = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
            i, j = find_begin(txt), txt.find(END)
            if not p.is_file() or i < 0 or j < i:
                ours = False
            else:
                cur_block = txt[i:j + len(END)] + "\n"
                ours = sha(cur_block.encode()) == info["block_sha"]
                if ours:
                    gone.add(rel)
                    note("remove", rel, "no longer used, unedited (removed)")
                    if not dry:
                        rest = txt[:i] + txt[j + len(END):]
                        if rest.startswith("\n"):
                            rest = rest[1:]
                        rest = rest.rstrip("\n")
                        if rest:
                            write_bytes(p, (rest + "\n").encode(), replace=True)
                        else:
                            p.unlink()
                    if not dry and not p.exists():
                        for d in p.parents:
                            if d == target or target not in d.parents:
                                break
                            if d.is_symlink() or not d.is_dir():
                                break
                            left = [f for f in d.iterdir() if str(f.relative_to(target)) not in gone]
                            if left:
                                break
                            try:
                                d.rmdir()
                            except OSError:
                                break
                            gone.add(str(d.relative_to(target)))
                    continue
        else:
            ours = p.is_file() and not p.is_symlink() and not info.get("user") and sha(p.read_bytes()) == info.get("sha")
        if not ours:
            note("orphan", rel, "no longer used, edited (kept)")
            orphans[rel] = info
            continue
        gone.add(rel)
        note("remove", rel, "no longer used, unedited (removed)")
        if not dry:
            p.unlink()
        for d in p.parents:
            if d == target or target not in d.parents:
                break
            if d.is_symlink() or not d.is_dir():
                break
            left = [f for f in d.iterdir() if str(f.relative_to(target)) not in gone]
            if left:
                break
            if not dry:
                try:
                    d.rmdir()
                except OSError:
                    break
            gone.add(str(d.relative_to(target)))

    # a skill folder that already holds someone else's SKILL.md is theirs: add nothing to it
    theirs = set()
    for a in acts:
        rel, p = a["path"], target / a["path"]
        if not (a["kind"] == "file" and a["src"].startswith("skill:") and rel.count("/") == 3 and rel.endswith("/SKILL.md")):
            continue
        info = oldf.get(rel)
        if (info is None or info.get("user")) and p.is_file() and not via_symlink(target, p) and sha(p.read_bytes()) != sha(a["data"]):
            theirs.add(rel.removesuffix("SKILL.md"))

    for a in acts:
        rel, p = a["path"], target / a["path"]
        k = a["kind"]
        folder = next((x for x in theirs if rel.startswith(x)), None)
        if folder:
            if rel in oldf:
                newf[rel] = oldf[rel]
            if rel == folder + "SKILL.md":
                note("skip", folder, "your own skill with this name, left untouched")
            continue
        removed = rel in gone or any(rel.startswith(g + "/") for g in gone)
        if k == "file":
            want = sha(a["data"])
            if removed:
                note("create", rel)
                newf[rel] = {"sha": want, "src": a["src"]}
                if not dry:
                    write_bytes(p, a["data"], mode=a.get("mode"))
            elif not os.path.lexists(p):
                if any(os.path.islink(q) for q in [p.parent, *p.parent.parents] if str(q).startswith(str(target)) and q != target):
                    note("skip", rel, "inside a symlink")
                    continue
                if not dry:
                    write_bytes(p, a["data"], mode=a.get("mode"))
                note("create", rel)
                newf[rel] = {"sha": want, "src": a["src"]}
            elif p.is_symlink() or not p.is_file():
                note("skip", rel, "exists (different type)")
            else:
                cur = sha(p.read_bytes())
                if cur == want:
                    note("ok", rel)
                    newf[rel] = {"sha": want, "src": a["src"]}
                    continue
                base = oldf.get(rel, {}).get("sha")
                if mode == "migrate" and base == cur:
                    if dry:
                        try:
                            note_text_diff(rel, p.read_text(encoding="utf-8"), a["data"].decode("utf-8"))
                        except UnicodeDecodeError:
                            pass
                    else:
                        write_bytes(p, a["data"], replace=True, mode=a.get("mode"))
                    note("update", rel)
                    newf[rel] = {"sha": want, "src": a["src"]}
                elif base == cur:
                    note("skip", rel, "update available -> callrules migrate")
                    newf[rel] = oldf.get(rel, {"sha": cur, "src": a["src"]})
                else:
                    note("skip", rel, "exists / edited by user")
                    newf[rel] = oldf.get(rel) or {"sha": want, "src": a["src"], "user": True}
        elif k == "unlink_old":
            if p.is_symlink() and os.readlink(p) == a["target"]:
                if not dry:
                    p.unlink()
                gone.add(rel)
                note("update", rel, "symlink to the source checkout -> real copy")
        elif k == "link":
            if removed or not os.path.lexists(p):
                if not dry:
                    p.parent.mkdir(parents=True, exist_ok=True)
                    os.symlink(a["target"], p)
                note("link", rel, "-> " + a["target"])
                newf[rel] = {"link": a["target"], "src": a["src"]}
            elif p.is_symlink() and os.readlink(p) == a["target"]:
                note("ok", rel)
                newf[rel] = {"link": a["target"], "src": a["src"]}
            else:
                note("skip", rel, "exists")
        elif k == "mcp":
            mcp_apply(rel, a["fmt"], a["key"], a["servers"])
        elif k == "block":
            block = f"{BEGIN}\n{a['text']}{END}\n"
            want = sha(block.encode())
            if not p.exists():
                if not dry:
                    write_bytes(p, block.encode())
                note("create", rel)
                newf[rel] = {"block_sha": want, "src": a["src"]}
                continue
            txt = p.read_text(encoding="utf-8")
            i, j = find_begin(txt), txt.find(END)
            if i < 0 or j < 0:
                note("skip", rel, "exists without a callrules block; copy it by hand from kits/")
                continue
            cur_block = txt[i:j + len(END)] + "\n"
            cur = sha(cur_block.encode())
            if cur == want:
                note("ok", rel)
                newf[rel] = {"block_sha": want, "src": a["src"]}
            elif mode == "migrate" and oldf.get(rel, {}).get("block_sha") == cur:
                if dry:
                    note_text_diff(rel, cur_block, block)
                else:
                    write_bytes(p, (txt[:i] + block + txt[j + len(END) + 1:]).encode(), replace=True)
                note("update", rel, "callrules block")
                newf[rel] = {"block_sha": want, "src": a["src"]}
            else:
                note("skip", rel, "update available -> callrules migrate" if oldf.get(rel, {}).get("block_sha") == cur else "block edited by user")
                if rel in oldf:
                    newf[rel] = oldf[rel]
        elif k == "import_md":
            data = a["line"].encode()
            want = sha(data)
            if not os.path.lexists(p):
                if not dry:
                    write_bytes(p, data)
                note("create", rel)
                newf[rel] = {"sha": want, "src": a["src"]}
            elif p.is_file() and not p.is_symlink() and sha(p.read_bytes()) == want:
                note("ok", rel)
                newf[rel] = {"sha": want, "src": a["src"]}
            elif rel in oldf:
                note("skip", rel, "exists / edited by user")
                newf[rel] = oldf[rel]
            elif p.is_file() and not p.is_symlink() and a["token"] in p.read_text(encoding="utf-8", errors="replace"):
                note("ok", rel)
            else:
                note("skip", rel, f"exists; add the line {a['line'].strip()} by hand")
    return log, stats, newf, orphans, diffs


def print_log(log, stats, verbose, diffs=()):
    sym = {"create": "+", "update": "~", "link": "@", "merge": "m", "ok": "=", "skip": "!", "orphan": "?", "remove": "-"}
    grouped = {}
    for st, path, extra in log:
        if st == "ok" and not verbose:
            continue
        key = path
        mm = re.match(r"^(\.agents/skills/[^/]+|\.claude/skills/[^/]+)/", path)
        if mm and st in ("create", "ok", "update", "link", "remove") and not verbose:
            key = mm.group(1) + "/"
        grouped.setdefault((st, key, extra if key == path else ""), 0)
        grouped[(st, key, extra if key == path else "")] += 1
    for (st, key, extra), n in grouped.items():
        cnt = f" ({n} file)" if n > 1 else ""
        print(f"  {sym[st]} {key}{cnt}{'  ' + extra if extra else ''}")
    for d in diffs:
        for line in d:
            print(f"  {line}")
    print("  summary: " + ", ".join(f"{k} {v}" for k, v in sorted(stats.items())))


def read_lock(target):
    p = target / LOCK
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print("  ! broken lock, ignored")
    return None


def lock_profile(lock):
    """The profile a lock names; a lock from 0.3 or older had the setup of LEGACY_PROFILE."""
    if not lock:
        return None
    return lock.get("profile") or LEGACY_PROFILE


def check_target(target):
    t = target.resolve()
    if t in (Path("/"), Path.home().resolve()):
        die(f"refusing to install into {t}")
    if t == ROOT or ROOT in t.parents and (ROOT / "kits") not in [t, *t.parents]:
        die("refusing to install inside the callrules checkout (except kits/)")


def run(target, agents, with_, no_mcp, mode, dry, write_lock=True, verbose=False, quiet=False, kit=False, without=(), profile="default"):
    m = manifest()
    for a in agents:
        if a not in AGENTS:
            die(f"unknown agent: {a} (choose: {', '.join(AGENTS)})")
    sel = resolve(m, profile, with_, no_mcp, without)
    skipped = [n for n in sel["mcp"] if m["mcp"][n].get("cloud") and n not in with_]
    if skipped:
        sel["mcp"] = [n for n in sel["mcp"] if n not in skipped]
        if not quiet:
            print(f"  ! cloud MCP {', '.join(skipped)} in the profile skipped; install it with -w {','.join(skipped)}")
    if len(sel["mcp"]) > 2:
        print(f"  ! warning: {len(sel['mcp'])} MCP (> 2)")
    for n in sel["mcp"]:
        if m["mcp"][n].get("cloud"):
            print(f"  ! warning: MCP {n} is a cloud service (not fully local)")
    for n in sel["mcp"]:
        cmd = m["mcp"][n].get("command")
        if cmd and not quiet and not shutil.which(cmd):
            print(f"  ! warning: MCP {n}: '{cmd}' not found, so the agent cannot start it. Install it, or drop it with -x {n}")
    for o in m.get("overlap", []):
        if o.get("kind") == "conflict" and all(s in sel["skills"] for s in o["skills"]):
            print(f"  ! warning: {' + '.join(o['skills'])} overlap: {o['note']}")
    old = read_lock(target)
    acts = plan(m, sel, agents, target, kit=kit)
    log, stats, newf, orphans, diffs = apply(acts, target, mode, dry, old)
    if not quiet:
        print(f"{'[preview] ' if dry else ''}{mode} -> {target}  profile={profile} agents={','.join(agents)}"
              f"{' with=' + ','.join(with_) if with_ else ''}{' without=' + ','.join(without) if without else ''}"
              f"{' mcp=off' if no_mcp else ''}")
        print_log(log, stats, verbose, diffs if dry else ())
    if write_lock and not dry:
        lock = {"tool": "callrules", "version": 3, "profile": profile, "agents": agents, "with": list(with_),
                "without": list(without), "no_mcp": no_mcp, "updated": datetime.datetime.now().isoformat(timespec="seconds"), "files": newf,
                "orphans": orphans}
        (target / LOCK).write_text(encoding="utf-8", newline="\n", data=json.dumps(lock, indent=2) + "\n")
    return stats


def uninstall(target, dry=True, verbose=False):
    """Remove unedited callrules files from a project; edited paths stay. Dry-run by default."""
    check_target(target)
    if not target.is_dir():
        die(f"folder not found: {target}")
    old = read_lock(target)
    if not old:
        die("no .callrules.lock; nothing to uninstall (install with `callrules install <agent> [profile] -y` first)")
    log, stats, _, orphans, _ = apply([], target, "migrate", dry, old)
    print(f"{'[preview] ' if dry else ''}uninstall -> {target}")
    print_log(log, stats, verbose)
    if orphans:
        print(f"  info: kept {len(orphans)} edited path(s); they are yours now")
    if dry:
        print("  (preview) nothing written; run again with -y to write")
        return stats
    lock_path = target / LOCK
    if lock_path.exists():
        lock_path.unlink()
        print(f"  - {LOCK}")
    return stats


def file_state(target, rel, info):
    p = target / rel
    if "link" in info:
        if not os.path.lexists(p):
            return "missing"
        return "ok" if p.is_symlink() and os.readlink(p) == info["link"] else "edited"
    if "block_sha" in info:
        txt = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
        i, j = find_begin(txt), txt.find(END)
        if i < 0 or j < i:
            return "missing" if not os.path.lexists(p) else "edited"
        return "ok" if sha((txt[i:j + len(END)] + "\n").encode()) == info["block_sha"] else "edited"
    if "mcp" in info:
        return "ok" if p.exists() else "missing"
    if not p.exists():
        return "missing"
    return "ok" if sha(p.read_bytes()) == info["sha"] else "edited"


def status(target, as_json=False):
    lock = read_lock(target)
    if as_json:
        if not lock:
            dump({"project": str(target), "lock": False})
            return
        files = {rel: file_state(target, rel, info) for rel, info in lock["files"].items()}
        dump({"project": str(target), "lock": True, "profile": lock_profile(lock), "agents": lock["agents"],
              "with": lock.get("with", []), "without": lock.get("without", []), "updated": lock.get("updated"),
              "summary": {s: sum(1 for v in files.values() if v == s) for s in ("ok", "edited", "missing")}, "files": files})
        return
    print(f"\n== Project status {target}")
    if not lock:
        print("  no .callrules.lock (install with `callrules install <agent> [profile] -y`; existing files are treated as yours)")
        return
    note = "" if lock.get("profile") else " (lock from 0.3, read as this profile; `callrules migrate -y` records it)"
    print(f"  profile={lock_profile(lock)} agents={','.join(lock['agents'])} updated={lock.get('updated')}{note}")
    c = {"ok": 0, "edited": 0, "missing": 0}
    for rel, info in lock["files"].items():
        st = file_state(target, rel, info)
        c[st] += 1
        if st == "edited" and info.get("user"):
            print(f"  edited  {rel}  (differed from the source from the start, not managed)")
        elif st != "ok":
            print(f"  {st:7} {rel}")
    print(f"  summary: ok {c['ok']}, edited {c['edited']}, missing {c['missing']}")
