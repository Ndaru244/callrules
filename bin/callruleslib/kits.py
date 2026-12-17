import json, shutil

from callruleslib.doctor import check_sources
from callruleslib.install import run
from callruleslib.manifest import label, manifest, personal, profiles, resolve
from callruleslib.mcp import MCP_FILES, mcp_entry, toml_servers
from callruleslib.paths import AGENTS, ROOT, die
from callruleslib.ui import dump, unknown

AGENT_INFO = {
    "cursor": dict(
        label="Cursor",
        rules=".cursor/rules/*.mdc (alwaysApply + glob). Cursor also reads AGENTS.md.",
        skills=".agents/skills/ (Cursor also reads .cursor/skills and .claude/skills)",
        mcp_global="~/.cursor/mcp.json",
        mcp_note="Project and global configs are merged; project entries win.",
        docs=["https://cursor.com/docs/rules", "https://cursor.com/docs/skills", "https://cursor.com/docs/mcp"],
        notes=[]),
    "claude": dict(
        label="Claude Code",
        rules="CLAUDE.md contains `@AGENTS.md` (Claude Code reads CLAUDE.md, not AGENTS.md); glob rules in .claude/rules/*.md (`paths:`).",
        skills=".claude/skills/",
        mcp_global="~/.claude.json (or `claude mcp add --scope user`)",
        mcp_note="Claude Code asks once to approve servers in the project .mcp.json. The key is `mcpServers`, at the project root (not inside .claude/).",
        docs=["https://code.claude.com/docs/en/memory", "https://code.claude.com/docs/en/skills", "https://code.claude.com/docs/en/claude-directory"],
        notes=[]),
    "codex": dict(
        label="OpenAI Codex CLI",
        rules="AGENTS.md (Codex has no glob rules, so conditional rules go into the `Conditional` sections of AGENTS.md).",
        skills=".agents/skills/",
        mcp_global="~/.codex/config.toml",
        mcp_note="The project `.codex/config.toml` is read only when Codex trusts the project. Otherwise put the same tables in ~/.codex/config.toml.",
        docs=["https://learn.chatgpt.com/docs/customization/overview", "https://learn.chatgpt.com/docs/config-file/config-reference.md"],
        notes=[]),
    "gemini": dict(
        label="Gemini CLI",
        rules="GEMINI.md contains `@./AGENTS.md` (official import); Gemini CLI has no glob rules, conditional rules go into AGENTS.md.",
        skills=".agents/skills/ (official alias of .gemini/skills/, higher priority)",
        mcp_global="~/.gemini/settings.json",
        mcp_note="Use server aliases without underscores (`_`). Remote servers use `httpUrl`.",
        docs=["https://geminicli.com/docs/cli/gemini-md/", "https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/skills.md",
              "https://geminicli.com/docs/reference/configuration/"],
        notes=[]),
    "antigravity": dict(
        label="Google Antigravity",
        rules="AGENTS.md (always on); glob rules in .agents/rules/*.md (`trigger` frontmatter required).",
        skills=".agents/skills/<name>/SKILL.md (one level only; nested SKILL.md is not scanned)",
        mcp_global="see the Antigravity docs (global location differs per version)",
        mcp_note="Local servers: `command`/`args`; remote: `serverUrl`.",
        docs=["https://antigravity.google/docs/rules/", "https://antigravity.google/docs/skills/", "https://antigravity.google/docs/customization-discovery/"],
        notes=[]),
    "copilot": dict(
        label="GitHub Copilot (VS Code, CLI, cloud agent)",
        rules="AGENTS.md (read by Copilot); glob rules in .github/instructions/*.instructions.md (`applyTo`).",
        skills=".agents/skills/ (also read: .github/skills, .claude/skills)",
        mcp_global="~/.copilot/mcp-config.json (`mcpServers`; VS Code Copilot harness and Copilot CLI)",
        mcp_note="`.vscode/mcp.json` (key `servers`) is read by the deprecated VS Code Local harness (removal February 2027). The Copilot harness reads `~/.copilot/mcp-config.json` (key `mcpServers`).",
        docs=["https://docs.github.com/en/copilot/concepts/prompting-and-context/custom-instructions",
              "https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills",
              "https://code.visualstudio.com/docs/agents/reference/agent-skills-reference",
              "https://code.visualstudio.com/docs/agents/reference/mcp-configuration"],
        notes=["The Copilot harness and CLI read MCP from ~/.copilot/mcp-config.json, which callrules does not write (it never touches your home folder): paste the snippet there by hand."]),
    "generic": dict(
        label="Generic (AGENTS.md + .agents/skills)",
        rules="AGENTS.md (cross-agent standard: opencode, Windsurf, Zed, Aider, etc.). Conditional rules go into AGENTS.md.",
        skills=".agents/skills/ (Agent Skills standard; check that your agent reads this folder)",
        mcp_global="depends on the agent",
        mcp_note="No MCP file in this kit because the format differs per agent; use the snippet below as a starting point.",
        docs=["https://agents.md", "https://agentskills.io"],
        notes=[]),
}


def render_tree(fdir):
    tree = {}
    for f in sorted(fdir.rglob("*")):
        if not f.is_file():
            continue
        parts = f.relative_to(fdir).parts
        if len(parts) > 3 and parts[1] == "skills":
            node = tree
            for x in parts[:2]:
                node = node.setdefault(x + "/", {})
            key = parts[2] + "/"
            node[key] = node.get(key, 0) + 1 if isinstance(node.get(key, 0), int) else 1
            continue
        node = tree
        for x in parts[:-1]:
            node = node.setdefault(x + "/", {})
        node[parts[-1]] = None
    lines = []

    def walk(node, prefix):
        items = sorted(node.items(), key=lambda kv: (not kv[0].endswith("/"), kv[0]))
        for n, (k, v) in enumerate(items):
            last = n == len(items) - 1
            label = k + (f"  ({v} file)" if isinstance(v, int) and v > 1 else "")
            lines.append(f"{prefix}{'└── ' if last else '├── '}{label}")
            if isinstance(v, dict):
                walk(v, prefix + ("    " if last else "│   "))

    walk(tree, "")
    return "\n".join(lines)


def du(path):
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def mb(n):
    return f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{n / 1e3:.0f} KB"


def mcp_snippet(m, sel, agent):
    if not sel["mcp"]:
        return None
    if agent == "codex":
        return "toml", toml_servers({n: mcp_entry(m["mcp"][n], "codex", portable=True) for n in sel["mcp"]}).rstrip() + "\n"
    key = MCP_FILES.get(agent, (None, "mcpServers"))[1]
    ag = agent if agent in MCP_FILES else "cursor"
    return "json", json.dumps({key: {n: mcp_entry(m["mcp"][n], ag, portable=True) for n in sel["mcp"]}}, indent=2) + "\n"


def kit_readme(m, agent, kitdir, profile, title):
    info = AGENT_INFO[agent]
    fdir = kitdir / "files"
    sel = resolve(m, profile)
    snip = mcp_snippet(m, sel, agent)
    mcpfile = MCP_FILES.get(agent, (".codex/config.toml" if agent == "codex" else None, None))[0]
    heavy = [s for s in sel["skills"] if m["skills"][s].get("heavy")]
    L = [f"# Kit {info['label']}: {title}", "",
         f"Ready to copy. `files/` mirrors the project root exactly ({mb(du(fdir))}, no symlinks). "
         "This README sits outside `files/` so it is not copied.", "",
         "## Install", "", "```bash", "cd /path/to/project", 'cp -rLn "/path/to/kit/files/." .', "```", "",
         "- `-n`: existing files are not overwritten. `-L`: follow symlinks (the kit already holds real copies; this kit folder can be moved to another machine).",
         "- `.callrules.lock` is copied too, so `callrules migrate` and `callrules status` recognize this project (agents, profile, files you have not edited).",
         f"- One-command alternative from the project folder: `callrules install {agent} {profile} -y`. Same result, plus automatic MCP/`AGENTS.md` merging and a lockfile for updates (`callrules migrate -y`); no build needed.", "",
         "## Result in the project", "", "```", ".", render_tree(fdir), "```", "",
         f"Rules: {info['rules']}", f"Skills: {info['skills']}", ""]
    if (fdir / "AGENTS.md").exists():
        L += ["If the project already has `AGENTS.md`, `cp -n` keeps it. Paste the `<!-- callrules:begin ... -->` to `<!-- callrules:end -->` block from "
              "`files/AGENTS.md` into your file (once; never in two places).", ""]
    L += ["## MCP", ""]
    if snip and mcpfile:
        L += [f"Project: `{mcpfile}` (included in the kit). Global: `{info['mcp_global']}`. {info['mcp_note']}", "",
              f"If `{mcpfile}` already exists in the project, `cp -n` will not merge it. Paste by hand:", "",
              f"```{snip[0]}", snip[1].rstrip(), "```", ""]
    elif snip:
        L += [info["mcp_note"], "", f"```{snip[0]}", snip[1].rstrip(), "```", ""]
    else:
        L += ["No MCP in this kit.", ""]
    L += ["MCP command paths (and the Playwright browser) were resolved on the machine that ran `callrules build`; on another machine use `callrules install <agent> <profile> -y` to resolve them again.", ""]
    L += ["## Notes", ""]
    L += [f"- {n}" for n in info["notes"]]
    if heavy:
        L += [f"- `{', '.join(heavy)}` is copied in full ({mb(du(fdir / ('.claude/skills' if agent == 'claude' else '.agents/skills') / heavy[0]))}, many image assets) so the kit is self-contained. "
              "Only for landing/company pages; delete the folder after copying if you do not need it."]
    L += ["- Do not edit files in `kits/` (generated by `callrules kit build`); change the sources in the callrules checkout and rebuild.",
          "- Core rules (`00-main`, `10-dynamic-access`) are always on; token overhead: see `callrules doctor`.", ""]
    L += ["## Setup", "", "Rules " + ", ".join(sel["rules"]) + "; skills " + (", ".join(sel["skills"]) or "-") + "; MCP " + (", ".join(sel["mcp"]) or "-") + ".", "",
          "## Official docs", ""]
    L += [f"- {u}" for u in info["docs"]]
    (kitdir / "README.md").write_text(encoding="utf-8", newline="\n", data="\n".join(L) + "\n")


def build(merge_local=False, agents=None, names=None, write=True):
    """Render kits/<profile>/<agent>/ for the given agents x profiles (default: all of both); other kits stay.
    merge_local=True also applies local/ (config, overlays, personal profiles)."""
    import callruleslib.manifest as mf
    prev = mf.merge_local
    mf.merge_local = merge_local
    try:
        return _build(agents or list(AGENTS), names, write)
    finally:
        mf.merge_local = prev


def _build(agents, names, write=True):
    m = manifest()
    errs = check_sources(m)[0]
    if errs:
        die("build aborted, source errors (see `callrules doctor`):\n  " + "\n  ".join(errs))
    allp = profiles()
    names = names or list(allp)
    for p in names:
        if p not in allp:
            unknown("profile", p, list(allp))
    final = ROOT / "kits"
    if not write:
        print(f"build -> {final}  ({len(names)} profile x {len(agents)} agent)")
        for p in names:
            for a in agents:
                print(f"  {'~' if (final / p / a).exists() else '+'} kits/{p}/{a}")
        return
    tmp = ROOT / "kits.tmp"
    if tmp.exists():
        shutil.rmtree(tmp)
    for p in names:
        title = label(p, allp[p]) + (" (personal kit)" if personal(allp[p]) else "")
        for a in agents:
            kd = tmp / p / a
            (kd / "files").mkdir(parents=True)
            run(kd / "files", [a], [], False, "install", False, quiet=True, kit=True, profile=p)
            kit_readme(m, a, kd, p, title)
    final.mkdir(exist_ok=True)
    for p in names:
        for a in agents:
            dst = final / p / a
            if dst.exists():
                shutil.rmtree(dst)
            dst.parent.mkdir(exist_ok=True)
            (tmp / p / a).rename(dst)
    shutil.rmtree(tmp)
    write_index(m, allp, final)
    n = sum(1 for p in names for a in agents for f in (final / p / a).rglob("*") if f.is_file())
    print(f"build -> {final}  ({len(names)} profile x {len(agents)} agent, {n} file, {mb(sum(du(final / p / a) for p in names for a in agents))})")
    stale = sorted(d.name for d in final.iterdir() if d.is_dir() and d.name not in allp)
    if stale:
        print(f"  info: kits/{{{','.join(stale)}}}/ match no profile (removed, personal without --local, or the 0.3 layout); delete them by hand if unused")


def kits_on_disk(final=None):
    """-> [(profile, agent, path)] for every built kit."""
    final = final or ROOT / "kits"
    return [(f.parent.parent.name, f.parent.name, f.parent) for f in sorted(final.glob("*/*/files")) if f.is_dir()] if final.is_dir() else []


def write_index(m, allp, final):
    L = ["# kits (generated by `callrules kit build`, do not edit)", "",
         "One kit per profile and agent. Layout: `kits/<profile>/<agent>/{README.md, files/}`. `files/` = what you copy into the "
         "project root; `README.md` = result tree, copy command, MCP, notes.", "",
         "```bash", "cd /path/to/project", 'cp -rLn "/path/to/callrules/kits/<profile>/<agent>/files/." .', "```", "",
         "Kits are self-contained: real copies only (no symlinks), so `kits/` can be zipped or moved to another machine.", ""]
    built = kits_on_disk(final)
    for p, dirs in allp.items():
        rows = [(a, d) for q, a, d in built if q == p]
        if not rows:
            continue
        sel = resolve(m, p)
        L += [f"## {label(p, dirs)}{' (personal kit)' if personal(dirs) else ''}: `{p}`", "",
              "Rules " + ", ".join(sel["rules"]) + "; skills " + (", ".join(sel["skills"]) or "-") + "; MCP " + (", ".join(sel["mcp"]) or "-") + ".", "",
              "| Agent | Rules | Skills | Project MCP | size |", "|---|---|---|---|---|"]
        for a, d in rows:
            info = AGENT_INFO[a]
            mf = MCP_FILES.get(a, (".codex/config.toml" if a == "codex" else "-", None))[0]
            rl = info["rules"].split(". ")[0].split(" (")[0]
            L.append(f"| [{a}]({p}/{a}/README.md) | {rl} | {info['skills'].split(' (')[0]} | `{mf}` | {mb(du(d / 'files'))} |")
        L.append("")
    L += ["Why is the heavy skill (`design-taste-frontend`, ~40 MB) copied in full? So the kit is truly self-contained and does not "
          "depend on symlinks to the callrules checkout. It only costs disk (kits/ is gitignored and can be rebuilt); tokens are unaffected because agents only "
          "read name + description until a skill is used.", "",
          "One command from the project folder (same result, plus MCP/`AGENTS.md` merging and a lockfile for `callrules migrate`, no build): "
          "`callrules install <agent> <profile> -y`. Full docs: `../README.md`; per-agent conventions: `../docs/agents.md`.", ""]
    (final / "README.md").write_text(encoding="utf-8", newline="\n", data="\n".join(L))


def kit_list(as_json=False):
    rows = [{"profile": p, "agent": a, "path": str(d.relative_to(ROOT)), "size": du(d / "files")} for p, a, d in kits_on_disk()]
    if as_json:
        return dump(rows)
    if not rows:
        print("no kits yet: callrules kit build all -y")
    for r in rows:
        print(f"  {r['profile']:20} {r['agent']:12} {mb(r['size']):>9}  {r['path']}/")
