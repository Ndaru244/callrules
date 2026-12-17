# Per-agent conventions (verified against the official docs, 2026-12-18)

Kits and `callrules install` follow this table. On a convention change, update `AGENT_INFO` in `bin/callruleslib/kits.py` and `plan()` in `bin/callruleslib/install.py`, then run `callrules kit build all`. New agent: see [templates/README.md](../templates/README.md#new-agent).

| Agent | Instructions | Glob rules | Skills (project) | MCP (project) | MCP (global) |
|---|---|---|---|---|---|
| Cursor | `.cursor/rules/**/*.mdc` (must be `.mdc`; `.md` is ignored), also `AGENTS.md` (nested too) | `globs:` in `.mdc` (`alwaysApply: true` ignores globs) | `.agents/skills/` or `.cursor/skills/`, any folder in the repo (also reads `.claude/skills`, `.codex/skills`) | `.cursor/mcp.json` (`mcpServers`) | `~/.cursor/mcp.json` |
| Claude Code | `CLAUDE.md` (imports `@file`, max 4 hops). `AGENTS.md` is read natively (v2.1.277+) only when no `CLAUDE.md`/`.claude/CLAUDE.md`/`CLAUDE.local.md` exists in the working folder or above; so `CLAUDE.md` = `@AGENTS.md` | `.claude/rules/*.md` + `paths:` (no `paths:` = loaded at launch) | `.claude/skills/<n>/SKILL.md` (`.agents/skills` not documented) | `.mcp.json` at the root (`mcpServers`) | `~/.claude.json` |
| Codex CLI | `AGENTS.md` (root down to the working folder, concatenated, nearest last; `AGENTS.override.md` wins per folder; 32 KiB total, `project_doc_max_bytes`) | none | `.agents/skills/` | `.codex/config.toml` → `[mcp_servers.<n>]` (trusted projects only) | `~/.codex/config.toml` |
| Gemini CLI | `GEMINI.md` (imports `@./file.md`). `AGENTS.md` only if listed in `context.fileName` | none | `.agents/skills/` (alias of `.gemini/skills/`, the alias wins) | `.gemini/settings.json` → `mcpServers` (`httpUrl` for HTTP) | `~/.gemini/settings.json` |
| Antigravity | `AGENTS.md`/`GEMINI.md` (also in `.agents/`; always on, no frontmatter) | `.agents/rules/*.md` (flat, frontmatter required) with `trigger: always_on\|model_decision\|glob`; glob field `globs:` | `.agents/skills/<n>/SKILL.md` (one level) | `.agents/mcp_config.json` (`mcpServers`, `serverUrl` for remote) | `~/.gemini/config/mcp_config.json` |
| GitHub Copilot | `.github/copilot-instructions.md`, `AGENTS.md` (VS Code, nested too); cloud agent and CLI also read `CLAUDE.md`/`GEMINI.md` | `.github/instructions/*.instructions.md` + `applyTo:` (`**` = all files) | `.github/skills`, `.claude/skills`, or `.agents/skills` | `~/.copilot/mcp-config.json` (`mcpServers`); `.vscode/mcp.json` (`servers`) only for the deprecated Local harness | `~/.copilot/mcp-config.json` |
| generic | `AGENTS.md` | - | `.agents/skills/` | - | - |

Skills: Codex, Gemini, Copilot, generic use `.agents/skills` (shared copy). Claude uses `.claude/skills`. Windsurf, opencode: `callrules install generic -y`; if the agent does not read `.agents/skills`, copy the folders to where it does.

## Imports and rule names

Rule names (`00-main`, `20-coding`) exist as file names only where the agent has a rules folder. Elsewhere rules are headings in one `AGENTS.md` (`# 00-main: ...`).

| Agent | One file per rule | Import another file |
|---|---|---|
| Cursor | yes (`.cursor/rules/NN-name.mdc`) | `@file` in a rule only tells the agent to read it; contents are not inlined |
| Claude Code | yes (`.claude/rules/*.md`) | `@path`, max 4 hops |
| Codex | no | not documented |
| Gemini CLI | no (only via `@./file.md` in `GEMINI.md`) | `@./file.md` |
| Antigravity | yes (`.agents/rules/*.md`, 24 KB per file, 20k-token budget for always-on rules) | `@[label](path)` inlines the file; plain `@name` only rewrites the path |
| Copilot | yes (`.github/instructions/*.instructions.md`) | Markdown links; not guaranteed to be included |
| generic | no | no |

Codex and generic cannot split rules: `AGENTS.md` must be complete.

## Notes (verified 2026-12-18)

- Claude Code: `AGENTS.md` is read natively only when no `CLAUDE.md` exists. `CLAUDE.md` = `@AGENTS.md` is kept. Setting `claude-md-and-agents-md` reads both.
- Gemini CLI: `AGENTS.md` is read only if listed in `context.fileName`. Docs state Gemini CLI was replaced by Antigravity CLI for unpaid and Google One users (2026-06-18). MCP in `settings.json`: from a summary, not verified verbatim (https://geminicli.com/docs/tools/mcp-server/).
- Copilot: new setups use `~/.copilot/mcp-config.json` (`mcpServers`). `.vscode/mcp.json` (`servers`) serves the deprecated Local harness, removal February 2027. callrules writes only the project file.
- Antigravity: a rule without a valid `trigger` is dropped silently. `manual` is unsupported in the CLI.
- Cursor: docs moved to `docs.grok.com/build/agents-window/` (product name "Grok Build"); paths unchanged. Agents Window reads `.mdc` in `.cursor/rules/`. Terminal UI reads `*.md` in `.grok/rules/`, `.cursor/rules/`, `.claude/rules/`, not `.mdc`; kits write `.mdc`, so Terminal UI does not load them. `AGENTS.md` is read in both. `CLAUDE.md` is not mentioned. `SKILL.md` accepts `paths:`.

## Project-only rules and skills

Place in the project. callrules never touches files it did not install.

| Agent | Project rule | Project skill |
|---|---|---|
| Cursor | `.cursor/rules/NN-name.mdc` | `.agents/skills/<name>/SKILL.md` |
| Claude Code | `.claude/rules/NN-name.md` (`paths:` frontmatter) | `.claude/skills/<name>/SKILL.md` |
| Copilot | `.github/instructions/NN-name.instructions.md` | `.agents/skills/<name>/SKILL.md` |
| Antigravity | `.agents/rules/NN-name.md` | `.agents/skills/<name>/SKILL.md` |
| Codex, Gemini, generic | a section in `AGENTS.md` outside the callrules block | `.agents/skills/<name>/SKILL.md` |

Cursor `.mdc` example (other agents: see the table above for the frontmatter):

```md
---
description: This project's design system
globs: **/*.tsx,**/*.css
alwaysApply: false
---

- Tokens live in `src/styles/tokens.css`; never hardcode colors or spacing.
- Base components live in `src/components/ui/`; use them before creating new ones.
```

## Sources

- Cursor / Grok Build: https://docs.grok.com/build/agents-window/rules · https://docs.grok.com/build/agents-window/skills · https://docs.grok.com/build/agents-window/mcp (old `cursor.com/docs/*` URLs redirect here)
- Claude Code: https://code.claude.com/docs/en/memory · https://code.claude.com/docs/en/skills · https://code.claude.com/docs/en/claude-directory
- Codex: https://learn.chatgpt.com/docs/customization/overview · https://learn.chatgpt.com/docs/config-file/config-reference.md · https://learn.chatgpt.com/codex/agent-configuration/agents-md
- Gemini CLI: https://geminicli.com/docs/cli/gemini-md/ · https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/skills.md · https://geminicli.com/docs/reference/configuration/
- Antigravity: https://antigravity.google/docs/rules/ · https://antigravity.google/docs/skills/ · https://antigravity.google/docs/customization-discovery/ · https://antigravity.google/docs/mcp/
- Copilot: https://docs.github.com/en/copilot/concepts/prompting-and-context/custom-instructions · https://docs.github.com/en/copilot/reference/custom-instructions-support · https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference · https://code.visualstudio.com/docs/agents/reference/agent-skills-reference · https://code.visualstudio.com/docs/agents/reference/mcp-configuration
- Standards: https://agents.md · https://agentskills.io
