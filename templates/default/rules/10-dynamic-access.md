---
description: How to pick skills, MCP tools, and CLIs, and what is off-limits
scope: always
---

# Chat and planning

- Read only the files the question needs; indexes, MCP servers, and validation runs are for edit tasks.

# Skills

- Skill names and descriptions are already loaded; do not browse skill folders. Before acting, read the SKILL.md of each skill whose description matches the task, unless a loaded rule says not to use that skill.
- Skills named in these rules are defaults. If another installed skill (from the project or added by {{user}}) fits the task more closely, use it instead.
- A skill, MCP server, or tool named here may not be installed: skip that step, mention it once, and continue.
- Stack without an installed skill: continue with general knowledge and offer `find-skills` (see Offer). Search or install only after {{user}} agrees, project-level; also when {{user}} asks for a skill.

# Tools

- Pick tools by the job in this project. Use only MCP servers in the project's agent config. If another server or CLI would clearly help, mention it once instead of adding it.
- Code search: exact string, name, or file → `rg`/`fd`; structural pattern → `ast-grep` when available. Callers, callees, impact, cross-file flow, architecture → code-index MCP from the project config if present (`list`/`index` when needed → graph/search/trace/snippet), then Read for specific lines.
- Alternative index when that MCP is missing or slow, or a local graph export exists: project index CLI if installed (code-only extract/update/query/explain/path/affected only; no cloud or unbounded modes). Last resort for these: `rg`.
- Indexes follow `.gitignore` plus this project's index-ignore files when present.
- Browser: CLI browser skill for routine checks, E2E, viewport. Interactive browser MCP only for step-by-step work on an unfamiliar page, and only if configured.
- JSON: `jq`. Shell scripts: `shellcheck`.
- Commands must be non-interactive and finite: pass `-y`/`--yes`/`CI=1`, no watch or follow modes, no `git add -p`. Run dev servers in the background and stop them when done.

# Limits

- No `sudo`. Do not install global tools or system packages; give {{user}} the command (`callrules doctor` lists missing tools).
- Fully local: send no project files or data to cloud services. An optional MCP marked `cloud` stays off unless {{user}} passes `-w`.
- No commit/push unless {{user}} asks.
- Never read or index `.env*`, SQL dumps, private keys{{private_paths_inline}}. If a value from them is needed, ask {{user}} for that value.
