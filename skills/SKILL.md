---
name: callrules
description: "Use when running callrules to install, change, or check rules, skills, profiles, or MCP."
---

# callrules for agents

Run it non-interactively: no TTY means no prompts. Every writing command previews; add `-y` to write.

## Rules of use

- Preview first. Show the user the preview, then re-run with `-y` once they agree.
- Exit 0 = ok, 1 = a check failed, 2 = invalid or missing input. On 2 read stderr: it lists ready-to-run commands or a "did you mean".
- Use `--json` on `status`, `profile list|show`, `rule|skill|mcp list`, `kit list` instead of parsing text.
- Never edit `kits/`, generated files, or `.callrules.lock`. Never edit files with the sha mismatch that `status` reports as `edited`; the user owns those.
- `callrules` is run from the callrules checkout: `<checkout>/bin/callrules`. Pass `-C <project>` for project commands. It refuses `/`, `~`, and the checkout itself.

## Install into a project

```bash
callrules -C DIR install claude,cursor frontend-template      # preview
callrules -C DIR install claude,cursor frontend-template -y   # write
callrules -C DIR status --json                                # ok / edited / missing per file
callrules -C DIR migrate -y                                   # update files the user has not edited
callrules -C DIR uninstall -y                                 # remove unedited managed files
```

- Agents: `cursor claude codex gemini antigravity copilot generic all`. Profiles: `callrules profile list --json`. No profile = `default`; several profiles are a union.
- `-w ITEM` adds an optional item, `-x ITEM` leaves one out, `--no-mcp` skips MCP. A `cloud` MCP server installs only with `-w`.
- Install never overwrites an edited file and merges MCP by adding servers only.

## Change the sources (the checkout)

| Task | Command |
| --- | --- |
| Add a rule | `callrules rule new 30-name -d "When ..." [-g 'glob,...'] [--to profile]` |
| Add a skill | `callrules skill new name -d "Use when ..." [--to profile]` |
| Add a third-party skill | `callrules vendor add <repo> -s skill` (never edit `skills/vendor/`) |
| Add or drop an item in a profile | `callrules profile add\|drop <profile> <name,...>` |
| New profile | `callrules profile new <name> [-e parent]` |
| MCP server | `callrules mcp add <name> --command CMD --args "a b"` or `--url URL` |
| Remove | `callrules rule\|skill\|mcp\|profile remove <name>` |

- Without `--to` a rule or skill goes to `templates/default/` (every profile). `--local` keeps it personal in `local/` (gitignored); a rule for a personal profile (made in `local/`) needs `--local` too; `profile` and `mcp` write to `local/` unless `--global`.
- Rule numbers: `00-29` and `40` for `default/`, `30-49` for one profile, `50+` only with `--local`. Keep each number unique.
- After a source change: `callrules doctor` must print OK, then `callrules kit build all`. Do not hand-edit `manifest.toml` or `profile.toml` for what a command covers.

## Budget

Always-on tokens (rules + skill names and descriptions) must stay at or under 2000 per profile. `callrules doctor <profile>` prints the number. Report the delta of every rule or skill change.
