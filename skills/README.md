# callrules for AI agents

[SKILL.md](SKILL.md) instructs an agent to run the `callrules` CLI: install into a project, change profiles, rules, skills, MCP, within the safety contract. `callrules` does not install it, so it is outside every profile's token budget.

## As a skill

```bash
mkdir -p ~/.claude/skills/callrules && cp skills/SKILL.md ~/.claude/skills/callrules/
```

| Agent | Folder (project or user) |
|---|---|
| Claude | `.claude/skills/callrules/`, `~/.claude/skills/callrules/` |
| Cursor | `.cursor/skills/callrules/` |
| Codex, Copilot, generic | `.agents/skills/callrules/` |
| Gemini | `.gemini/skills/callrules/` |

Loads when a task mentions callrules, a profile, or rules/skills/MCP setup.

## As a prompt

For agents without skills:

```text
Read <checkout>/skills/SKILL.md and follow it. The callrules checkout is <checkout>.
Task: install the claude and cursor agents with the frontend-template profile into <project>.
Show the preview first; write only after confirmation.
```

## Verify

```bash
<checkout>/bin/callrules --help
<checkout>/bin/callrules -C <project> status --json
```
