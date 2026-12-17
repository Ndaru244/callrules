---
name: callrules
description: "Use when running callrules to install, change, or check rules, skills, profiles, or MCP."
---

# callrules for agents

Run it non-interactively: no TTY means no prompts. Every writing command previews; add `-y` (or `--apply`) to write.

## Rules of use

- Preview first. Show the user the preview, then re-run with `-y` once they agree.
- Exit 0 = ok, 1 = `doctor` or `mcp check` failed, 2 = invalid or missing input. `status` exits 0 even when files are edited: read its output. On 2 read stderr: it lists ready-to-run commands or a "did you mean".
- Use `--json` on `status`, `profile list|show`, `rule|skill|mcp|vendor|kit list` instead of parsing text. `doctor` has no `--json`.
- Never edit `kits/`, generated files, or `.callrules.lock`. Never edit files that `status` reports as `edited`; the user owns those.
- Rules are written into the callrules block of `AGENTS.md`, plus native files where the agent has them (`.claude/rules/`, `.cursor/rules/`, `.agents/rules/`, `.github/instructions/`). Text outside the block is the user's.
- `callrules` is run from the callrules checkout: `<checkout>/bin/callrules`. `-C <project>` goes before or after the command. It refuses `/`, `~`, and the checkout (except `kits/`).

## Install into a project

```bash
callrules -C DIR install claude,cursor frontend-template      # preview
callrules -C DIR install claude,cursor frontend-template -y   # write
callrules -C DIR status --json                                # ok / edited / missing per file
callrules -C DIR migrate -y                                   # update files the user has not edited
callrules -C DIR uninstall -y                                 # remove unedited managed files
```

- Agents: `cursor claude codex gemini antigravity copilot generic all`. Profiles: `callrules profile list --json`. No profile = `default`; several profiles are a union.
- `-w ITEM` adds an optional skill or MCP the profile lacks (`test-quality`, `ponytail`, `context7`). `-x ITEM` leaves one out. An unknown item exits 2. `--no-mcp` skips MCP and removes callrules-managed servers from existing config. A `cloud` MCP server installs only with `-w`.
- Agents and profile are remembered in `.callrules.lock`. Switching removes the old agent's unedited files and keeps edited ones.
- Install never overwrites an edited file and merges MCP by adding servers only. An `AGENTS.md` without a callrules block is left alone; rules then go to the agent's own rules folder.
- Uninstall can leave empty folders (`.cursor/`, `.codex/`, `.vscode/`).

## Change the sources (the checkout)

| Task | Command |
| --- | --- |
| Add a rule | `callrules rule new NN-name -d "When ..." (-g 'glob,glob' \| --always) [--to profile \| --local]` |
| Add a skill | `callrules skill new name -d "Use when ..." [--to profile \| --local]` |
| Add a third-party skill | `callrules vendor add <repo> -s skill` (never edit `skills/vendor/`) |
| Add or drop an item in a profile | `callrules profile add\|drop <profile> <name,...>` |
| New profile | `callrules profile new <name> [-e parent]` |
| MCP server | `callrules mcp add <name> (--command CMD [--args "--port 3000"] \| --url URL) [--cloud] [--global] [--to profile,...]` |
| Remove | `callrules rule\|skill remove <name>`; `callrules mcp\|profile remove <name> [--global]` |

- `-d` is required. `--args` is one string. A glob rule needs `-g` or `--always`.
- Rule source: `NN-name.md` with frontmatter `scope: always|glob` and `globs:` as a YAML list (`{a,b}` allowed). Legacy `.mdc` with `alwaysApply:` is still read. New files contain `TODO(callrules)`; `doctor` warns until the body is written.
- Without `--to` a rule or skill goes to `templates/default/` (every profile). `--local` keeps it personal in `local/` (gitignored) and adds it to `local/profiles/default/profile.toml`, so every profile includes it. A rule for a personal profile needs `--local` too. `profile` and `mcp` write to `local/` unless `--global`.
- Rule numbers: `00-29` and `40` for `default/`, `30-49` for one profile (`--to`), `50+` only with `--local`. Names are `NN-name`; keep each number unique.
- After a source change: `callrules doctor` must print OK, then `callrules kit build all -y`. Do not hand-edit `manifest.toml` or `profile.toml` for what a command covers.

## Budget

Always-on tokens (rules + skill names and descriptions) must stay at or under 2000 per profile, and at most 2 MCP servers per profile. `callrules doctor <profile>` prints the number. Report the delta of every rule or skill change.
