# Use callrules with an AI agent

[SKILL.md](SKILL.md) teaches an agent to run the `callrules` CLI: install into a project, change profiles, rules, skills, and MCP, and stay inside the safety contract. It is not installed by `callrules` itself, so it never counts toward a profile's token budget.

## As a skill

Copy it into your agent's skill folder under the name `callrules`:

```bash
mkdir -p ~/.claude/skills/callrules && cp skills/SKILL.md ~/.claude/skills/callrules/
```

| Agent | Folder (project or user) |
|---|---|
| Claude | `.claude/skills/callrules/` or `~/.claude/skills/callrules/` |
| Cursor | `.cursor/skills/callrules/` |
| Codex, Copilot, generic | `.agents/skills/callrules/` |
| Gemini | `.gemini/skills/callrules/` |

The skill loads when a task mentions callrules, a profile, or rules/skills/MCP setup.

## As a prompt

For an agent without skills, paste this and fill in the paths:

```text
Read <checkout>/skills/SKILL.md and follow it. The callrules checkout is <checkout>.
Task: install the claude and cursor agents with the frontend-template profile into <project>.
Show me the preview first; write only after I say yes.
```

## Check it works

```bash
<checkout>/bin/callrules --help
<checkout>/bin/callrules -C <project> status --json
```
