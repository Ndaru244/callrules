# Changelog

## 0.4.1 — 2026-12-18

### Changed (breaking: rule sources)

- Rule sources in `templates/` are `NN-name.md` with agent-neutral frontmatter: `scope: always|glob`, `globs:` as a YAML list. `{a,b}` is allowed in a glob.
- Legacy `.mdc`, `alwaysApply:`, and comma-separated `globs:` are still read, so rules in `local/` keep working. `doctor` warns on a legacy `.mdc`.
- `rule new` writes the new format.
- Reason: `.mdc`, `alwaysApply`, and a comma-joined `globs` string are Cursor's format. A comma-joined string cannot hold `**/*.{ts,tsx}`. Each agent file is generated from the neutral source.
- Cursor output moved to `bin/callruleslib/cursor.py`. Agents that take a comma-separated glob string (Cursor, Antigravity, Copilot) get braces expanded. Claude receives braces unchanged in `paths:`.
- `AGENTS.md` rules are headings named after the rule: `# 00-main: ...`, `# 20-coding (conditional): ...` with the globs listed. Reason: the Precedence list in `00-main` names rules, and rules in `AGENTS.md` had no names. Cost: +297 characters (about +75 tokens).

### New

- `doctor` in a terminal runs `git ls-remote --tags origin` (3 s timeout) and prints an `info` line when a newer `vX.Y.Z` tag exists, with the `git pull` and `migrate -y` commands. Skipped without a terminal, in CI, or when the checkout has no `.git` or no remote. Nothing is fetched or written.

### Fixed

- `kit build` previews and writes only with `-y`, like every other writing command. Scripts and CI that ran `callrules kit build all` need `-y`.
- `AGENTS.md`: `User rules` is a top-level heading and each own rule a second-level heading. It was nested under the last default rule.
- Kit MCP files hold bare commands and no machine paths (no `/home/...`, no `--executable-path`). `callrules install` still writes full paths because GUI agents can have a different `PATH`.
- Copilot kit notes: the Copilot harness and CLI read MCP from `~/.copilot/mcp-config.json`. `.vscode/mcp.json` remains the project file for the deprecated Local harness (removal February 2027).

### Docs

- Shortened: `README.md`, `templates/README.md`, `docs/agents.md`, `CONTRIBUTING.md`, `skills/README.md`, `.github/`.
- `docs/agents.md` re-verified (2026-12-18). `.github/SECURITY.md`: supported version 0.4.x.

## 0.4.0 — 2026-12-15

- New: `skills/SKILL.md` and `skills/README.md` teach an AI agent to run callrules (copy as a skill or paste as a prompt). Not part of any profile.
- New command line (breaking; the old commands print their replacement and exit 2):
  - Project commands at the top level, everything else as noun-verb groups: `profile`, `rule`, `skill`, `vendor`, `mcp`, `kit`. `--help` lists them.
  - Every command that writes previews first and writes only with `-y` (`--apply` is accepted). `-C DIR` names the project.
  - `callrules` alone, in a terminal, asks for agent and profile with arrow keys (numbered fallback), previews, and asks before writing. Without a terminal, or with `CI` or `--no-input`, nothing prompts: a missing agent or a typo exits with code 2 and prints ready-to-run commands or "did you mean". Exit code 1 means a failed check.
  - New: `profile list|show|new|add|drop|remove` (`add` infers rule, skill, or MCP from the name; `local/profiles/` unless `--global`), `rule list`, `skill list`, `vendor list`, `mcp list|add|remove|check`, `kit list`, `--json` on `status` and every `list`/`show`, `--to <profile,...>` on `rule new`, `skill new`, `vendor add`, `mcp add`.
  - `kit build [agent,...|all] [profile,...]` rebuilds only those kits and keeps the rest; without agents it builds the `[defaults]` agents. `vendor add/update/remove` no longer build kits.

  | 0.3 | 0.4 |
  |---|---|
  | `callrules -a claude --apply` | `callrules install claude -y` |
  | `callrules -a claude -p frontend-template --apply` | `callrules install claude frontend-template -y` |
  | `callrules -a claude -w test-quality --apply` | `callrules install claude -w test-quality -y` |
  | `callrules DIR -a claude --apply` | `callrules install claude -C DIR -y` |
  | `callrules migrate DIR --apply` | `callrules migrate -C DIR -y` |
  | `callrules migrate . -a claude -x X --apply` | `callrules install claude -x X -y` |
  | `callrules uninstall DIR --apply` | `callrules uninstall -C DIR -y` |
  | `callrules build [--local]` | `callrules kit build all [--local]` |
  | `callrules list` | `callrules profile list`, `callrules profile show <profile>` |
  | `callrules new rule NN-name -d ...` | `callrules rule new NN-name -d ... [--to profile] -y` |
  | `callrules new skill name -d ... [--optional]` | `callrules skill new name -d ... [--to profile,...] -y` |
  | `callrules new remove rule\|skill NAME` | `callrules rule remove NAME -y`, `callrules skill remove NAME -y` |
  | `callrules vendor add ... [--optional] [-n]` | `callrules vendor add ... [--to profile] [-y]` |
  | `callrules vendor update\|remove ... [-n] [--no-build]` | same verbs; preview by default, write with `-y` |
  | `-n, --dry-run` | omit `-y` |
- Profiles (breaking). 0.2.0 dropped profiles for one setup chosen at every install; profiles return as folders you define once, then install by name or copy as kits:
  - `callrules install claude frontend-template -y`. The profile is stored in `.callrules.lock` (lock version 3), so later runs keep it; switching removes the old profile's unedited files.
  - `default` now holds only the core (`00-main`, `10-dynamic-access`, `20-coding`, 3 skills, `codebase-memory-mcp`). `frontend-template` equals the 0.3 setup, and a lock from 0.3 is read as `frontend-template`, so `migrate` changes no files there.
  - A profile is a folder in `templates/profiles/` or `local/profiles/`: its `rules/`, `skills/`, `mcp/` are included, and `profile.toml` adds items by name (`rules`, `skills`, `mcp`), removes them (`drop`), inherits (`extends`), and may set a `label`. `00-main` and `10-dynamic-access` cannot be dropped.
  - A folder in `local/profiles/` named like a shared profile merges onto it; `local/profiles/default/` changes every profile.
  - `callrules kit build` writes `kits/<profile>/<agent>/`; `--local` also builds your own profiles.
  - `doctor` checks every profile (unknown names, `extends` cycles, a dropped core rule, unknown keys, the 2K always-on budget) and prints the token overhead per profile.
  - A cloud MCP server in a profile is skipped at install unless named in `-w`.
- `[setup]` and `[optional]` were removed from `manifest.toml`. Any registered skill or MCP server can be added to one project with `-w`.
- Personal settings moved from `local.toml` to `local/config.toml`, and `local.example.toml` was removed (README lists the keys). `callrules migrate -y` in the checkout moves the file and turns `[setup] *_add` / `*_drop` into `local/profiles/default/profile.toml`. Until then `local.toml` is still read, and `doctor` reports the old keys.
- `rule new` no longer edits `manifest.toml`: without `--to` the rule is in every profile because it is in `templates/default/rules/`. `rule new --local` and `skill new --local` add the name to `local/profiles/default/profile.toml`. New vendor packs are in no profile until named in a `profile.toml` (`--to`), and `vendor remove`, `rule remove`, `skill remove`, `mcp remove` remove the name from every `profile.toml`.
- Sources moved under `templates/`, grouped by where they apply:
  - `templates/default/`: inherited by every profile. Rules `00-main`, `10-dynamic-access`, `20-coding`, `40-versioning`; local skills; MCP `codebase-memory-mcp`; `files/indexignore`.
  - `templates/profiles/frontend-template/`: rule `30-frontend`, vendor packs `anti-slop`, `taste-skill`, `playwright-cli`, MCP `playwright`.
  - `templates/profiles/backend-template/`: an empty starting point for API and service projects.
  - `templates/extras/`: available but not installed by default: `awesome-agent-skills`, `ponytail`, MCP `context7`.
  Skill paths in `manifest.toml` follow; a local config that sets a skill `path` must be updated.
- MCP server definitions moved from `[mcp.*]` in `manifest.toml` to one file per server in `templates/*/mcp/<name>.toml`. `[mcp.*]` in `local/config.toml` still overrides them.
- `vendor add` puts new packs in `templates/extras/skills/vendor/`; `vendor update` and `remove` find a pack wherever it lives.
- Rule `00-main` asks questions through the agent's question tool when it works, and falls back to numbered plain-text questions. Rules `00-main` and `10-dynamic-access` were shortened and now refer to each other instead of repeating.

## 0.3.0 — 2026-12-14

- `migrate` and `uninstall` ignore paths in `.callrules.lock` that point outside the project.
- Updating an existing file, such as an MCP config, keeps its permissions.
- An MCP config that is a symlink, sits in a symlinked folder, or has an unexpected layout is left untouched instead of being written through or ending in a traceback.
- A broken `AGENTS.md` symlink no longer stops the install.
- On Windows, piped output no longer crashes on a character the code page lacks, and a checkout keeps LF line endings.
- Your own rules now win over the defaults in agents that read `AGENTS.md`: they are listed by name in a `User rules` section. `00-main` states the order between your rules, the default rules, and skills.
- A skill folder that holds your own skill with the same name gets no files added to it.
- `doctor` warns about a local rule that has the name of a default rule.
- Install warns when an MCP server command is not found.
- `doctor` no longer lists the GNOME-only tools `gjs` and `journalctl`.

## 0.2.1 — 2026-12-10

- Added a code of conduct, contributing guide, security policy, and issue and pull request templates.
- A pull request that only changes the README, changelog, license, or `docs/` still runs the required checks, and those checks finish without the test suite.

## 0.2.0 — 2026-12-10

The first install into a project now previews until `--apply`. A project that
already has `.callrules.lock` still updates when you run `callrules` again.
Switching agents removes unedited managed files and keeps your edits.

- Added `uninstall` (dry-run until `--apply`): removes unedited managed files
  and tracked MCP servers, keeps edits, and deletes the lock.
- `vendor add` writes paths into `manifest.toml` as escaped TOML, so a Windows path does not break the file.
- `vendor update` replaces a skill folder only after the new copy is complete.
  `vendor remove` and `new remove` drop a pack, rule, or skill and its manifest
  or `local.toml` entry.
- `migrate` dry-run prints a short unified diff for text updates.
- `build` ignores `local.toml` so kits stay generic. `build --local` keeps
  personal overrides on your machine.
- A bare agent name is never treated as the project folder, even when a folder
  with that name exists.
- Rule `40-versioning` applies only in this checkout and is not installed into
  other projects. UI rules no longer load on plain `.ts` or `.js` files.
- Always-on rules can read the files a question needs, show the changed section
  of a code edit, and put validation or risk on the evidence line.
- The generator lives in `bin/callruleslib/`. Tests are split by area under `tests/`.
- CI runs once for a pull request. macOS is not part of that run; it runs on `master` or a manual workflow run and does not fail the build.
- README examples use this repository's `callrules` directory. The CLI still
  finds that checkout when the command is a symlink.

## 0.1.0 — 2026-12-09

First versioned release. Includes the CLI for installing, inspecting, and
migrating rules, skills, and MCP configuration across supported agents, as
well as starter kits and commands for maintaining local and vendored skills.

- Added `callrules --version`.
- Codex MCP migrations preserve adjacent TOML tables, including indented
  headers. If an edit cannot be applied safely, the file is left untouched.
- Switching from a shared Cursor and Claude installation to Claude alone
  replaces managed skill links with local copies.
- Cleanup preserves user directories and directory symlinks.
- Remote MCP servers work with `--agents all` and kit builds. The Generic
  agent skips MCP configuration.
