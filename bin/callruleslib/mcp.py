import json, os, re, shutil

from callruleslib.paths import sha


def browser_candidates():
    """Chromium-based browsers in preference order: names on PATH, then fixed install paths (Linux, macOS, Windows)."""
    names = ["brave-browser", "brave", "google-chrome", "google-chrome-stable", "chromium", "chromium-browser"]
    paths = ["/opt/brave.com/brave/brave",
             "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            paths += [os.path.join(base, "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
                      os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")]
    return names, paths


def find_browser():
    names, paths = browser_candidates()
    return next((p for p in map(shutil.which, names) if p), None) or next((p for p in paths if os.path.isfile(p)), None)


def resolve_command(cmd):
    """Bare command name -> full path from PATH (GUI agents often have a different PATH)."""
    return cmd if os.path.isabs(cmd) or "/" in cmd or os.sep in cmd else (shutil.which(cmd) or cmd)


def resolve_args(args, portable=False):
    """`{browser}` -> installed Chromium-based browser; none (or portable) -> drop it with the preceding flag (Playwright uses its own Chromium)."""
    out, browser = [], None
    for x in args:
        if "{browser}" in x:
            browser = None if portable else browser or find_browser()
            if not browser:
                if out and out[-1].startswith("--"):
                    out.pop()
                continue
            x = x.replace("{browser}", browser)
        out.append(x)
    return out


def mcp_entry(cfg, agent, portable=False):
    """portable=True (kits): bare command and no machine paths, so a kit works on another machine."""
    if "url" in cfg:
        u = cfg["url"]
        return {"cursor": {"url": u}, "claude": {"type": "http", "url": u}, "antigravity": {"serverUrl": u},
                "gemini": {"httpUrl": u}, "copilot": {"type": "http", "url": u}, "codex": {"url": u}}[agent]
    return {"command": cfg["command"] if portable else resolve_command(cfg["command"]), "args": resolve_args(cfg.get("args", []), portable)}


def mcp_digest(e):
    return sha(json.dumps(e, sort_keys=True).encode())


def mcp_reconcile(cur, want, tracked, mode):
    """callrules-owned MCP servers are tracked per name (sha of the entry). -> (ops, new_tracked, pending)."""
    ops, newt, pend = [], {}, []
    for n, e in want.items():
        d = mcp_digest(e)
        if n not in cur:
            ops.append(("+", n, e))
            newt[n] = d
        elif mcp_digest(cur[n]) == d:
            newt[n] = d
        elif tracked.get(n) == mcp_digest(cur[n]):
            if mode == "migrate":
                ops.append(("~", n, e))
                newt[n] = d
            else:
                pend.append(n)
                newt[n] = tracked[n]
        elif n in tracked:
            newt[n] = tracked[n]
    for n, d in tracked.items():
        if n not in want and n in cur and mcp_digest(cur[n]) == d:
            ops.append(("-", n, None))
    return ops, newt, pend


def toml_set(txt, n, e):
    """Replace, remove, or add the [mcp_servers.<n>] table in TOML text without touching the rest."""
    pat = re.compile(rf'^[ \t]*\[mcp_servers\.["\']?{re.escape(n)}["\']?\][^\n]*\n?(?:(?![ \t]*\[)[^\n]*(?:\n|$))*', re.M)
    new = toml_servers({n: e}) if e is not None else ""
    m = pat.search(txt)
    if m:
        tail = "\n" if new and m.end() < len(txt) else ""
        return txt[:m.start()] + new + tail + txt[m.end():]
    if not new:
        return txt
    sep = "" if not txt or txt.endswith("\n\n") else ("\n" if txt.endswith("\n") else "\n\n")
    return txt + sep + new


# agent -> (file MCP project, key JSON). codex memakai TOML (.codex/config.toml).
MCP_FILES = {"cursor": (".cursor/mcp.json", "mcpServers"), "claude": (".mcp.json", "mcpServers"),
             "antigravity": (".agents/mcp_config.json", "mcpServers"), "gemini": (".gemini/settings.json", "mcpServers"),
             "copilot": (".vscode/mcp.json", "servers")}


def toml_servers(servers):
    out = []
    for n, e in servers.items():
        out.append(f"[mcp_servers.{n}]")
        for k, v in e.items():
            out.append(f"{k} = {json.dumps(v)}")
        out.append("")
    return "\n".join(out)
