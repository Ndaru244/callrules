# AgentRules + callrules

A token-efficient set of rules, skills, and MCP config for AI coding agents, plus `callrules`, a small installer that puts the same setup into any project for Cursor, Claude Code, Codex, Gemini CLI, Antigravity, GitHub Copilot, or any agent that reads `AGENTS.md`.

- **Rules say what/when, skills say how, MCP is per project.** Each instruction lives in one place.
- **Token budget first.** About 1.8K tokens are always loaded; coding rules load only when code files are touched; heavy skills load only for the tasks that need them. `callrules doctor` measures it.
- **Safe updates.** Files you edit are never overwritten; outdated files you did not edit are updated or removed; MCP servers are tracked one by one.
- **No dependencies.** One Python 3.11+ file, standard library only.

## Requirements

| | What | Needed for |
|---|---|---|
| **Required** | Python 3.11+ | running `callrules` (standard library only) |
| **Required** | Git | cloning this repo, `callrules vendor add/update` |
| Recommended | Node.js 18+ (`node`, `npx`) | the `playwright` MCP server, `playwright-cli`, `ast-grep`, JS/TS validation |
| Recommended | `rg` (ripgrep), `fd`, `jq` | fast code search the rules ask agents to use |
| Optional | [`codebase-memory-mcp`](https://github.com/DeusData/codebase-memory-mcp) | code graph MCP server (callers, cross-file flow) |
| Optional | [`playwright-cli`](https://github.com/microsoft/playwright-cli), a Chromium-based browser (Brave, Chrome, Chromium) | browser checks; without a browser, Playwright downloads its own Chromium |
| Optional | `ast-grep`, `shellcheck`, [`graphify`](https://pypi.org/project/graphifyy/) | structural search, shell linting, alternative code index |

Nothing optional is required: `callrules doctor` lists what is missing, and the rules tell agents to skip a step when its tool is not installed.

## Install callrules

`callrules` looks for the repo in `~/AgentRules`. Somewhere else? Set `AGENTRULES_HOME` to its path.

### Linux

```bash
python3 --version                                    # 3.11 or newer
git clone https://github.com/Ndaru244/callrules ~/AgentRules
mkdir -p ~/.local/bin && ln -s ~/AgentRules/bin/callrules ~/.local/bin/callrules
callrules doctor
```

If `callrules` is not found, add `export PATH="$HOME/.local/bin:$PATH"` to `~/.bashrc` (or `~/.zshrc`). Optional tools:

```bash
sudo apt install git nodejs npm ripgrep fd-find jq shellcheck      # Debian/Ubuntu (fd is installed as `fdfind`)
sudo dnf install git nodejs ripgrep fd-find jq ShellCheck          # Fedora
sudo pacman -S git nodejs npm ripgrep fd jq shellcheck             # Arch
npm install -g @ast-grep/cli @playwright/cli@latest
```

On distributions that ship an older Python (e.g. Ubuntu 22.04 has 3.10), install a newer one (`sudo apt install python3.12`, pyenv, or uv) and run `python3.12 ~/AgentRules/bin/callrules`, or change the first line of `bin/callrules` to point to it.

### macOS

```bash
brew install python git node ripgrep fd jq shellcheck ast-grep    # Homebrew; python gives 3.12+
git clone https://github.com/Ndaru244/callrules ~/AgentRules
mkdir -p ~/.local/bin && ln -s ~/AgentRules/bin/callrules ~/.local/bin/callrules
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc
callrules doctor
npm install -g @playwright/cli@latest                              # optional
```

The system `/usr/bin/python3` on macOS can be older than 3.11; `callrules` uses the first `python3` on `PATH`, which is Homebrew's after `brew install python`. Brave, Chrome, or Chromium in `/Applications` is detected for the `playwright` MCP server.

### Windows

In PowerShell:

```powershell
winget install Python.Python.3.13 Git.Git OpenJS.NodeJS.LTS BurntSushi.ripgrep.MSVC sharkdp.fd jqlang.jq koalaman.shellcheck
# open a new terminal so PATH picks up the new tools
git clone https://github.com/Ndaru244/callrules $HOME\AgentRules
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$HOME\AgentRules\bin", "User")
# open a new terminal again, then:
callrules doctor
npm install -g @ast-grep/cli @playwright/cli@latest                 # optional
```

`bin\callrules.cmd` runs the script with the `py` launcher (or `python`), so `callrules` works in cmd and PowerShell. Without the shim: `py -3 $HOME\AgentRules\bin\callrules doctor`.

Windows notes: skill folders shared by Cursor and Claude are copied instead of symlinked (symlinks need admin rights or Developer Mode); Brave and Chrome are detected in `Program Files` and `%LOCALAPPDATA%`. CI runs the full test suite on Linux and macOS and a smoke test on Windows (install, migrate, build, the `.cmd` shim); please report issues.

## Use it in a project

Two ways, same result. Run from the project root.

```bash
# 1. Copy a prebuilt kit
callrules build                                     # once, after the sources change
cp -rLn ~/AgentRules/kits/claude/files/. .          # Linux/macOS; pick any agent folder

# 2. One command, straight from the sources
callrules -a claude                                 # or -a cursor,claude / -a all
```

On Windows, copy a kit without overwriting existing files with `robocopy "$HOME\AgentRules\kits\claude\files" . /E /XC /XN /XO`, or simply use `callrules -a claude`.

| | Copy a kit | `callrules -a <agent>` |
|---|---|---|
| Needs a build first | yes | no |
| Existing files | kept (`cp -n`) | kept |
| Existing MCP config / `AGENTS.md` | paste by hand (snippet in `kits/<agent>/README.md`) | merged automatically |
| Later updates | `callrules migrate . --apply` (the kit ships a lockfile) | `callrules migrate . --apply` |
| Works on another machine | yes, zip `kits/<agent>/` | needs this repo |

Other commands:

```bash
callrules -a claude -n          # dry run
callrules migrate . [--apply]   # update files you have not edited (dry run by default)
callrules status                # managed files: ok / edited / missing
callrules doctor [--mcp]        # sources, token overhead, tools, MCP (--mcp starts each server)
callrules list                  # what the setup contains
```

Options: `-a/--agents` (`cursor` by default; `claude`, `codex`, `gemini`, `antigravity`, `copilot`, `generic`, or `all`), `-w/--with` adds optional skills/MCP (`test-quality`, `accessibility`, `ponytail`, `context7`), `-x/--without` drops skills/MCP (e.g. `-x design-taste-frontend,playwright`), `--no-mcp`, `-n`, `-v`. `-a`, `-w`, and `-x` are remembered in `.callrules.lock`; `-w none` / `-x none` clears them.

## What gets installed

| Kind | Content | When it is loaded |
|---|---|---|
| Always-on rules | `00-main` (behavior, output, precedence), `10-dynamic-access` (when to load skills/MCP, code search, limits) | every conversation |
| Glob rules | `20-coding` (scope, smallest change, one test, validation per stack), `30-frontend` (UI work) | when matching files are touched |
| Skills | `find-skills`, `systematic-debugging`, `git-commit`, `antislop` (+ `-ui`, `-layoutmobile`, `-human`, `-copywriting`, `-pixel`), `design-taste-frontend`, `playwright-cli` | when the task matches the skill description |
| MCP | `codebase-memory-mcp`, `playwright` | per project config |
| Index ignore | `.cbmignore`, `.graphifyignore` | used by code indexers |

Optional (`-w`): `test-quality`, `accessibility` (overlaps `antislop-human`), `ponytail` (full version of `20-coding`), `context7` (cloud).

Who does what, without overlap:

| Topic | Where | Cost |
|---|---|---|
| Language, output format, when to ask, precedence | `00-main` | always |
| When to load skills/MCP, code search, limits (sudo, commits, secrets) | `10-dynamic-access` | always |
| How to change code, validation per stack | `20-coding` | code files touched |
| UI: when to use antislop (not for small edits), which sub-skill, `DESIGN.md`, viewports | `30-frontend` | UI files touched |
| Debugging method | skill `systematic-debugging` | on bugs |
| UI, copy, a11y quality | skills `antislop*` (landing pages: `design-taste-frontend`) | new screens, redesigns, UI reviews |

### Token budget

Measured with `callrules doctor` (chars/4, Cursor):

| Session | Tokens |
|---|---|
| Question, planning | 1.8K |
| Coding | 2.3K |
| Small UI edit | 2.7K |
| Debugging | 3.2K |
| Commit | 3.9K |
| Browser check | 6.8K |
| Landing page | 10.3K |
| New screen (`antislop` + `antislop-ui`) | 24.5K |

Target: under 5K for normal sessions, at most 10K for one task at full use. Heavy skills (`antislop*`, `design-taste-frontend`, `playwright-cli`) may exceed that when read once per task; the rules forbid re-reading files and skills already in context.

### Output per agent

| Agent | Rules | Skills | Project MCP |
|---|---|---|---|
| cursor | `.cursor/rules/*.mdc` | `.agents/skills/` | `.cursor/mcp.json` |
| claude | `CLAUDE.md` (`@AGENTS.md`) + `.claude/rules/*.md` (`paths:`) | `.claude/skills/` | `.mcp.json` |
| codex | `AGENTS.md` | `.agents/skills/` | `.codex/config.toml` (project must be trusted) |
| gemini | `GEMINI.md` (`@./AGENTS.md`) | `.agents/skills/` | `.gemini/settings.json` |
| antigravity | `AGENTS.md` + `.agents/rules/*.md` (`trigger`) | `.agents/skills/` | `.agents/mcp_config.json` |
| copilot | `AGENTS.md` + `.github/instructions/*.instructions.md` (`applyTo`) | `.agents/skills/` | `.vscode/mcp.json` (key `servers`) |
| generic | `AGENTS.md` | `.agents/skills/` | - |

With more than one agent, always-on rules live only in the `AGENTS.md` block (Cursor, Copilot, and Antigravity read it; Claude and Gemini import it). Glob rules are written natively for agents that support globs. If any selected agent lacks globs (codex, gemini, generic), the glob rules go into `AGENTS.md` as "Conditional" sections instead, so nothing is read twice. Per-agent conventions and sources: [`docs/agents.md`](docs/agents.md).

## Customize

All personal and per-machine settings go in `local.toml` at the repo root (copy [`local.example.toml`](local.example.toml); it is gitignored). It overrides `manifest.toml`: tables merge per key, lists are replaced whole. Upstream updates to `manifest.toml` therefore never conflict with your choices.

| Scope | How |
|---|---|
| One project | `-x` / `-w` on install or migrate, or edit the installed files (your edits are kept) |
| Every project on this machine | `local.toml` |
| Defaults for everyone using the repo | `manifest.toml` |

### Your profile

```toml
# local.toml
[user]
name = "Ndaru"                              # rules say "unless Ndaru asks" instead of "the user"
language = "Indonesian"                     # "Respond in Indonesian." (default: the language the user writes in)
private_paths = ["finance/", ".vault/"]     # never read or indexed; added to .cbmignore/.graphifyignore
```

Rules, local skills, and templates use `{{user}}`, `{{User}}`, `{{language}}`, `{{private_paths_inline}}`, and `{{private_paths_lines}}`; they are rendered at install and build time.

### Skills

```bash
callrules -a claude -x design-taste-frontend,antislop-pixel     # drop skills in one project
callrules migrate . --apply -w test-quality                      # add an optional skill
```

```toml
# local.toml: change the defaults for every project without copying the lists
[setup]
skills_add = ["test-quality"]                                   # also: rules_add, mcp_add
skills_drop = ["design-taste-frontend", "antislop-pixel"]       # also: rules_drop, mcp_drop
# skills = [...]                                                # or replace the whole list

# shorter description = fewer tokens in every conversation; the vendor copy is not edited
[skills.design-taste-frontend]
description = "Marketing websites only: landing and company pages."
```

`*_add` and `*_drop` follow upstream changes to the default lists automatically; a full `skills = [...]` list freezes your selection.

Rules stay safe when a skill is dropped: `10-dynamic-access` tells agents to skip steps that name a missing skill or MCP server, and `callrules doctor` reports which rule mentions a skill that is not installed.

### MCP

```toml
# local.toml
# Change a built-in server (only the keys that change)
[mcp.playwright]
args = ["-y", "@playwright/mcp@latest", "--browser", "chromium", "--headless", "--executable-path", "{browser}"]

# Machine-specific binary (a command without `/` is looked up on PATH at install)
[mcp.codebase-memory-mcp]
command = "/opt/codebase-memory-mcp/bin/codebase-memory-mcp"

# New stdio server (graphify-mcp needs `pip install --user "graphifyy[mcp]"`
# and graphify-out/graph.json in the project: `graphify extract . --code-only`)
[mcp.graphify]
command = "graphify-mcp"
args = []

# Remote server; cloud = true makes doctor/install warn
[mcp.docs-remote]
url = "https://example.com/mcp"
cloud = true
```

```bash
callrules -a cursor -w graphify              # use the new server in one project
callrules migrate . --apply -x playwright    # drop a server from one project
callrules doctor --mcp                       # path, browser, and an initialize handshake per server
```

For every project, add it in `local.toml`: `[setup]` then `mcp_add = ["graphify"]` (or `mcp_drop = ["playwright"]`).

Result in `.cursor/mcp.json` (other agents use their own format; Codex uses `.codex/config.toml`):

```json
{
  "mcpServers": {
    "codebase-memory-mcp": { "command": "/home/<user>/.local/bin/codebase-memory-mcp", "args": [] },
    "playwright": { "command": "/usr/bin/npx", "args": ["-y", "@playwright/mcp@latest", "--browser", "chromium", "--executable-path", "/usr/bin/brave-browser"] },
    "graphify": { "command": "/home/<user>/.local/bin/graphify-mcp", "args": [] }
  }
}
```

`{browser}` resolves to an installed Brave, Chrome, or Chromium; without one, the flag is dropped and Playwright uses its own Chromium. Every server is recorded in `.callrules.lock`: when a definition changes, `callrules migrate . --apply` updates the servers you did not edit, removes dropped ones, and leaves your edits and your own servers alone.

## Add rules and skills

You only write the content. Registration, the precedence list in `00-main`, and `kits/` are handled by the commands below.

### Your own (recommended for users of this repo)

`--local` writes to `local/` (gitignored) and registers in `local.toml`, so `manifest.toml` and `rules/` stay untouched and `git pull` never conflicts. Your rules are not in the 00-main precedence list, so **they win over the default rules** on conflict; this is also how you change the default style without editing `00-main`.

```bash
callrules new rule 90-my-style -d "My answer style" --always --local
#   -> local/rules/90-my-style.mdc, local.toml [setup] rules_add; e.g. "- Answers may use up to 6 bullets."
callrules new rule 55-gnome -d "When editing GNOME Shell extensions" -g '**/extension.js,**/prefs.js' --local
callrules new skill my-release -d "Use when preparing a release of my apps." --local
#   -> local/skills/my-release/SKILL.md, local.toml [skills.my-release] + skills_add
callrules build    # or callrules migrate . --apply in a project
```

Any number works with `--local` (00-19 always on, 20+ glob; `--always` forces always-on). Skills you add are picked automatically when their description matches the task; `10-dynamic-access` tells agents to prefer a project or user skill over a default one when it fits the task better.

### Defaults in this repo (for contributors)

```bash
# New rule: the number picks the template (00-19 always on, 20-49 glob; 50+ belongs to a project or --local)
callrules new rule 35-api -d "When editing API handlers" -g '**/api/**,**/routes/**'
#   -> rules/35-api.mdc + [setup] rules + 00-main precedence; write the content, then: callrules build

# New skill shipped with the repo
callrules new skill release-notes -d "Use when writing release notes or a changelog." [--optional]

# Third-party skill: pinned copy + LICENSE, without running their installer
callrules vendor add https://github.com/anthropics/skills                # several skills: lists them and stops
callrules vendor add https://github.com/anthropics/skills -s frontend-design --pack anthropic-skills
callrules vendor add https://github.com/owner/repo -s skill-name --ref v1.2.0 --optional -n   # pin, optional, dry run
callrules vendor update -n         # which packs have a newer commit
callrules vendor update [pack]     # update, then doctor + build automatically
```

`vendor add` writes:

```
skills/vendor/anthropic-skills/
├── LICENSE                    copy of the upstream license
└── frontend-design/SKILL.md   the skill folder as is
```

```toml
# manifest.toml (written for you)
[vendor.anthropic-skills]
repo = "https://github.com/anthropics/skills"
commit = "<pinned sha>"
license = "<detected: MIT, Apache-2.0, CC-BY-4.0, ..., or unknown>"

[skills.frontend-design]
path = "skills/vendor/anthropic-skills/frontend-design"
vendor = "anthropic-skills"
when = "<first sentence of the description>"
```

- New rules and skills contain a `TODO(callrules)` placeholder; `doctor` warns until you replace it. `build` refuses to run when the sources have errors, and `doctor` tells you when `kits/` is older than the sources.
- `vendor add` warns about repos without a LICENSE (do not republish them) and descriptions over 45 words.
- To remove a vendored skill: delete `skills/vendor/<pack>/<skill>/`, its `[skills.<skill>]` block, and `[vendor.<pack>]` if it was the last one; then `callrules doctor` and `callrules build`.
- Manual edits work too: a rule is `rules/NN-name.mdc` + `[setup] rules` + the 00-main precedence list (`doctor` warns if you forget); a skill is a folder + `[skills.<name>]`.
- MCP servers: `[mcp.<name>]` with `command`/`args` or `url`, at most 2 in `[setup]`. Write `command` as a name, not a path, and `{browser}` for the browser path.
- New agent: `AGENTS`, `AGENT_INFO`, and `plan()` in `bin/callrules`, plus `docs/agents.md`.

### Rule numbers and skill names

Numbers are a convention for people (folder order, ownership). **Agents do not interpret them.** Precedence is set by `00-main`: every instruction outside the callrules set (`00-main`, `10-dynamic-access`, `20-coding`, `30-frontend`, and the callrules block in `AGENTS.md`) counts as project-specific and wins on conflict, whatever its number.

| Number | Purpose | Loaded | Owner | Examples |
|---|---|---|---|---|
| 00–09 | Core: language, output, when to ask, precedence | always | AgentRules | `00-main` |
| 10–19 | Access: skills/MCP, code search, limits | always | AgentRules | `10-dynamic-access` |
| 20–29 | Dev workflow: changing code, validation, tests | code-file glob | AgentRules | `20-coding` |
| 30–49 | Domain per file type (UI, API, database, mobile) | glob | AgentRules | `30-frontend`; free: `35-api`, `40-database`, `45-flutter` |
| 50–79 | One project: design system, business domain, architecture | glob (or always if needed) | project | `50-design-system`, `60-billing` |
| 90–99 | Local or temporary overrides | always | project | `90-local` |

- File name `NN-short-name` (lowercase, `-`), one topic per file. Keep rules short (under ~40 lines); long how-tos belong in a skill.
- Use `alwaysApply: true` only for what every conversation needs; each always-on line is paid in every conversation.
- Skills have no numbers. Folder name = `name` in the frontmatter. The `description` decides when a skill is read: state the trigger ("Use when ...") in 40 words or fewer, because descriptions are loaded in every conversation and the SKILL.md body only when used.

### Project-specific rules and skills

Put them in the project, not in this repo:

| Agent | Project rule | Project skill |
|---|---|---|
| Cursor | `.cursor/rules/NN-name.mdc` | `.agents/skills/<name>/SKILL.md` |
| Claude Code | `.claude/rules/NN-name.md` | `.claude/skills/<name>/SKILL.md` |
| Copilot | `.github/instructions/NN-name.instructions.md` | `.agents/skills/<name>/SKILL.md` |
| Antigravity | `.agents/rules/NN-name.md` | `.agents/skills/<name>/SKILL.md` |
| Codex, Gemini, generic | a new section in `AGENTS.md`, **outside** the `callrules:begin … end` block | `.agents/skills/<name>/SKILL.md` |

```md
---
description: This project's design system
globs: **/*.tsx,**/*.css
alwaysApply: false
---

- Tokens live in `src/styles/tokens.css`; never hardcode colors or spacing.
- Base components live in `src/components/ui/`; use them before creating new ones.
```

The Claude Code version (`.claude/rules/50-design-system.md`) has the same body with `paths:` frontmatter. Design tokens belong in the files `DESIGN.md` names; `30-frontend` lets agents add missing spacing/size/state tokens to that source (never hardcoded) and makes them ask before adding brand tokens (colors, fonts). callrules never touches files it did not install.

## Safety rules

- Existing files are **never overwritten**; skipped files are reported. A rerun changes nothing.
- `callrules migrate` replaces only files that still match the installed version (sha256 in `.callrules.lock`). Files that existed before the install are treated as yours.
- Generated files that are no longer used (after changing `-a`, `-x`, or the setup) are removed only if unedited; edited ones are reported (`?`).
- MCP servers are tracked per server: unedited servers are updated or removed, your edits and your own servers are kept, and the rest of the file (e.g. `model` in `.codex/config.toml`) stays intact. Invalid JSON/TOML (e.g. JSONC with comments) is left untouched.
- A user-owned `AGENTS.md` (no callrules block) is never touched; core rules then go to each agent's rules folder.
- Refuses to install into `/`, `~`, or this repo (except `kits/`).
- Kits ship a `.callrules.lock`, so copied kits can be updated with `callrules migrate`. Without a lockfile, `migrate` asks for `-a <agent>` instead of guessing.

## Repository layout

```
AgentRules/
├── manifest.toml          setup, [user] defaults, overlaps, vendor pins (repo + commit)
├── local.example.toml     template for local.toml (your profile, skills, MCP, paths; gitignored)
├── local/                 your own rules/ and skills/ from `callrules new ... --local` (gitignored)
├── bin/callrules          the installer (Python 3.11+, standard library only)
├── bin/callrules.cmd      Windows shim (runs bin/callrules with py/python)
├── rules/                 source rules (.mdc): 00-main, 10-dynamic-access, 20-coding, 30-frontend
├── skills/local/          adapted skills (upstream license in each folder): find-skills, git-commit, systematic-debugging
├── skills/vendor/<pack>/  pinned third-party skills + LICENSE: ponytail, anti-slop, taste-skill, playwright-cli, awesome-agent-skills
├── templates/indexignore  becomes .cbmignore and .graphifyignore
├── docs/agents.md         per-agent conventions and sources
├── tests/                 end-to-end tests (python3 -m unittest discover -s tests)
└── kits/                  output of `callrules build` (gitignored)
```

Users edit `local.toml` and `local/`; contributors edit `rules/`, `skills/`, `manifest.toml`, and `templates/`. `kits/` is always regenerated.

## Project extras (not installed automatically)

| Need | Command | Notes |
|---|---|---|
| Biome (TS/JS lint + format) | `npm install -D --save-exact @biomejs/biome && npx biome init` | validated with `npx biome check` |
| PHPStan | `composer require --dev phpstan/phpstan` | `vendor/bin/phpstan analyse` |
| Playwright tests | `npm init playwright@latest` | reuse an installed Chromium browser via `launchOptions.executablePath` |
| `antislop-pixel` scripts | `pip install --user playwright pillow numpy scipy` | only if you clone UIs pixel by pixel |
| graphify index | `graphify extract . --code-only` (the agent runs it when needed) | output in `graphify-out/`; other modes call cloud LLMs |
| Codex | mark the project as trusted | otherwise `.codex/config.toml` in the project is ignored |
| Claude Code | approve the `.mcp.json` servers once | per project |

## Development

```bash
callrules doctor                          # must print OK
callrules build
python3 -m unittest discover -s tests     # end-to-end tests in temp folders (needs git)
```

CI (`.github/workflows/ci.yml`) runs ruff, `doctor`, `build`, and the tests on Linux (Python 3.11–3.13) and macOS, plus a non-blocking Windows smoke test. New generator behavior gets a test in `tests/test_callrules.py`.

## License

[MIT](LICENSE) for callrules, the rules, templates, tests, and docs. Skills keep their upstream licenses; see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
