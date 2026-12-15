# Per-agent conventions (verified against the official docs, 2026-12-09)

Kits and `callrules install` follow this table. If an agent changes its conventions, update `AGENT_INFO` in `bin/callruleslib/kits.py` and `plan()` in `bin/callruleslib/install.py`, then run `callrules kit build all`.

| Agent | Instructions | Glob rules | Skills (project) | MCP (project) | MCP (global) |
|---|---|---|---|---|---|
| Cursor | `.cursor/rules/*.mdc`, also `AGENTS.md` | `globs:` in `.mdc` | `.agents/skills/` or `.cursor/skills/` (also reads `.claude/skills`, `.codex/skills`) | `.cursor/mcp.json` (`mcpServers`) | `~/.cursor/mcp.json` |
| Claude Code | `CLAUDE.md` (imports `@file`); `AGENTS.md` is read only when there is no CLAUDE.md, so `CLAUDE.md` = `@AGENTS.md` | `.claude/rules/*.md` + `paths:` | `.claude/skills/<n>/SKILL.md` | `.mcp.json` at the root (`mcpServers`) | `~/.claude.json` |
| Codex CLI | `AGENTS.md` (root down to the working folder; nearest wins) | none | `.agents/skills/` | `.codex/config.toml` → `[mcp_servers.<n>]` (trusted projects only) | `~/.codex/config.toml` |
| Gemini CLI | `GEMINI.md` (imports `@./file.md`); alternatively `context.fileName` in settings | none | `.agents/skills/` (alias of `.gemini/skills/`, the alias wins) | `.gemini/settings.json` → `mcpServers` (`httpUrl` for HTTP) | `~/.gemini/settings.json` |
| Antigravity | `AGENTS.md`/`GEMINI.md` (always on, no frontmatter) | `.agents/rules/*.md` with `trigger: always_on\|model_decision\|glob\|manual` | `.agents/skills/<n>/SKILL.md` (one level) | `.agents/mcp_config.json` (`mcpServers`, `serverUrl` for remote) | see docs |
| GitHub Copilot | `.github/copilot-instructions.md`, and `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` | `.github/instructions/*.instructions.md` + `applyTo:` | `.github/skills`, `.claude/skills`, or `.agents/skills` | `.vscode/mcp.json` → `servers` (VS Code) | user `mcp.json`; Copilot CLI: `~/.copilot` |
| generic | `AGENTS.md` | - | `.agents/skills/` | - | - |

Chosen for the kits: Codex/Gemini/Copilot/generic use `.agents/skills` (cross-agent standard, one copy), Claude uses `.claude/skills`. Windsurf and opencode have no kit of their own yet: both read `AGENTS.md`, so use the `generic` kit (check that your agent reads `.agents/skills`; if not, copy the skill folders to the location it uses).

## Sources

- Cursor: https://cursor.com/docs/rules · https://cursor.com/docs/skills · https://cursor.com/docs/mcp
- Claude Code: https://code.claude.com/docs/en/memory · https://code.claude.com/docs/en/skills · https://code.claude.com/docs/en/claude-directory
- Codex: https://learn.chatgpt.com/docs/customization/overview · https://learn.chatgpt.com/docs/config-file/config-reference.md
- Gemini CLI: https://geminicli.com/docs/cli/gemini-md/ · https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/skills.md · https://geminicli.com/docs/reference/configuration/
- Antigravity: https://antigravity.google/docs/rules/ · https://antigravity.google/docs/skills/ · https://antigravity.google/docs/customization-discovery/
- Copilot: https://docs.github.com/en/copilot/concepts/prompting-and-context/custom-instructions · https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills · https://code.visualstudio.com/docs/agents/reference/agent-skills-reference
- Standards: https://agents.md · https://agentskills.io
