# callrules

Install the same **rules, agent skills, and Model Context Protocol (MCP) configuration** for your AI coding agents across projects. Update managed files while keeping your local edits.

callrules supports **Cursor, Claude Code, Codex, Gemini CLI, Antigravity, and GitHub Copilot**, plus other agents that read `AGENTS.md`.

- Start with a curated setup for coding, debugging, UI work, and browser checks.
- Keep personal defaults in `local.toml` and add rules or skills for individual projects.
- Run the installer with Python 3.11+ and Git. No Python packages to install.

[Latest release](https://github.com/Ndaru244/callrules/releases/latest) · [Changelog](CHANGELOG.md)

## Quick start

On Linux or macOS, clone callrules and preview a setup for Codex and Claude Code from your project directory. For Windows and a permanent `callrules` command, see [Install](#install).

```bash
git clone https://github.com/Ndaru244/callrules ~/callrules
cd /path/to/your-project
python3 ~/callrules/bin/callrules -a codex,claude
python3 ~/callrules/bin/callrules -a codex,claude --apply
```

### Update a project without losing local edits

After updating your callrules checkout, preview the migration from your project directory, then apply it:

```bash
python3 ~/callrules/bin/callrules migrate .
python3 ~/callrules/bin/callrules migrate . --apply
```

The installer tracks managed files in `.callrules.lock`, so migrations can skip files you edited. If your project already has its own `AGENTS.md`, see [how callrules handles existing files](#how-it-stays-safe).

## Contents

- [Requirements](#requirements)
- [Install](#install)
- [Use in a project](#use-in-a-project)
- [What you get](#what-you-get)
- [Customize](#customize)
- [Add your own rules and skills](#add-your-own-rules-and-skills)
- [How it stays safe](#how-it-stays-safe)
- [Reference](#reference)
- [Development](#development)
- [Releases](#releases)
- [License](#license)

## Requirements

| | Tool | Used for |
|---|---|---|
| **Required** | Python 3.11+, Git | running `callrules`, cloning, `vendor` commands |
| Recommended | Node.js 18+, `rg`, `fd`, `jq` | the `playwright` MCP server, JS/TS checks, fast code search |
| Optional | [`codebase-memory-mcp`](https://github.com/DeusData/codebase-memory-mcp), [`playwright-cli`](https://github.com/microsoft/playwright-cli) + a Chromium browser, `ast-grep`, `shellcheck`, [`graphify`](https://pypi.org/project/graphifyy/) | code graph, browser checks, structural search, shell linting, alternative code index |

Nothing optional is required: `callrules doctor` lists what is missing, and agents skip steps whose tool is not installed.

## Install

`callrules` finds its source checkout from the script location, including when launched through a symlink. The examples use `~/callrules`. Set `AGENTRULES_HOME` to use a different source checkout.

<details>
<summary><b>Linux</b></summary>

```bash
python3 --version                                     # 3.11 or newer
git clone https://github.com/Ndaru244/callrules ~/callrules
mkdir -p ~/.local/bin && ln -s ~/callrules/bin/callrules ~/.local/bin/callrules
callrules doctor
```

If `callrules` is not found, add `export PATH="$HOME/.local/bin:$PATH"` to `~/.bashrc` or `~/.zshrc`.

Git is required; install it with your package manager if `git --version` fails.

Optional tools:

```bash
sudo apt install nodejs npm ripgrep fd-find jq shellcheck      # Debian/Ubuntu (fd is `fdfind`)
sudo dnf install nodejs ripgrep fd-find jq ShellCheck          # Fedora
sudo pacman -S nodejs npm ripgrep fd jq shellcheck             # Arch
npm install -g @ast-grep/cli @playwright/cli@latest
```

Older Python (e.g. Ubuntu 22.04 ships 3.10)? Install a newer one (`python3.12`, pyenv, or uv) and run `python3.12 ~/callrules/bin/callrules`.

</details>

<details>
<summary><b>macOS</b></summary>

```bash
brew install python git node ripgrep fd jq shellcheck ast-grep
git clone https://github.com/Ndaru244/callrules ~/callrules
mkdir -p ~/.local/bin && ln -s ~/callrules/bin/callrules ~/.local/bin/callrules
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc
callrules doctor
npm install -g @playwright/cli@latest     # optional
```

The system `/usr/bin/python3` can be older than 3.11; after `brew install python`, Homebrew's `python3` comes first on `PATH`. Brave, Chrome, or Chromium in `/Applications` is detected automatically.

</details>

<details>
<summary><b>Windows</b></summary>

In PowerShell:

```powershell
winget install Python.Python.3.13 Git.Git OpenJS.NodeJS.LTS BurntSushi.ripgrep.MSVC sharkdp.fd jqlang.jq koalaman.shellcheck
# open a new terminal, then:
git clone https://github.com/Ndaru244/callrules $HOME\callrules
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$HOME\callrules\bin", "User")
# open a new terminal again, then:
callrules doctor
npm install -g @ast-grep/cli @playwright/cli@latest     # optional
```

`bin\callrules.cmd` runs the script with `py` (or `python`), so `callrules` works in cmd and PowerShell. Skill folders shared by Cursor and Claude are copied instead of symlinked. CI runs a smoke test on Windows.

</details>

## Use in a project

Run from the project root:

```bash
callrules -a claude              # preview (no lock yet)
callrules -a claude --apply      # install; several agents: -a cursor,claude
callrules -a claude -n           # preview, same as omitting --apply the first time
callrules status                 # managed files: ok / edited / missing
callrules migrate . --apply      # update what you have not edited (dry run without --apply)
callrules uninstall . --apply    # remove unedited managed files; edited paths stay (dry run without --apply)
callrules doctor [--mcp]         # checkout sources and tokens; with a project lock, also that project. --mcp starts each server
callrules list                   # what the setup contains
callrules --version              # installed callrules version
```

Flow: `callrules -a <agent> --apply` → `status` / `migrate` while you use it → `uninstall` when the project no longer needs callrules. The first install only prints a preview until `--apply`.

<details>
<summary>All options</summary>

| Option | Meaning |
|---|---|
| `-a, --agents` | `cursor` (default), `claude`, `codex`, `gemini`, `antigravity`, `copilot`, `generic`, or `all`; comma-separated |
| `-w, --with` | add optional skills/MCP: `test-quality`, `accessibility`, `ponytail`, `context7`, or your own |
| `-x, --without` | drop skills/MCP, e.g. `-x design-taste-frontend,playwright` |
| `--no-mcp` | no MCP config |
| `--apply` | write. Required the first time; also applies `migrate` and `uninstall` |
| `-n, --dry-run` | preview only; migrate also prints a short unified diff for text updates |
| `-v, --verbose` | list every file |

`-a`, `-w`, and `-x` are remembered in `.callrules.lock`; `-w none` / `-x none` clears them.

</details>

<details>
<summary>Copy a prebuilt kit instead (nothing to install in the project)</summary>

```bash
callrules build                                        # once, after the sources change (ignores local.toml)
callrules build --local                                # personal kits, includes local.toml
cp -rLn ~/callrules/kits/claude/files/. .             # Linux/macOS
robocopy "$HOME\callrules\kits\claude\files" . /E /XC /XN /XO     # Windows
```

| | Copy a kit | `callrules -a <agent> --apply` |
|---|---|---|
| Existing files | kept | kept |
| Existing MCP config | Paste by hand using the snippet in `kits/<agent>/README.md` | Merged per server |
| Existing user-owned `AGENTS.md` | Add rules by hand | Kept as-is. Add rules by hand for agents that need it. |
| Later updates | `callrules migrate . --apply` (the kit ships a lockfile) | `callrules migrate . --apply` |
| Works on another machine | yes, zip `kits/<agent>/` | needs this repo |

</details>

## What you get

| Kind | Content | Loaded |
|---|---|---|
| Always-on rules | `00-main` (decide, execute, recover, coordinate, meta, output), `10-dynamic-access` (adaptive skills/MCP/CLI routing, limits) | every conversation |
| Glob rules | `20-coding` (scope, smallest change, one test, validation), `30-frontend` (markup and styles, not plain `.ts`/`.js`) | when matching files are touched |
| Checkout only | `40-versioning` (when to bump `VERSION`, changelog, and tag) | not installed into other projects |
| Skills | `find-skills`, `systematic-debugging`, `git-commit`, `antislop` (+ `-ui`, `-layoutmobile`, `-human`, `-copywriting`, `-pixel`), `design-taste-frontend`, `playwright-cli` | when the task matches the skill description |
| MCP | `codebase-memory-mcp`, `playwright` | per project |
| Index ignore | `.cbmignore`, `.graphifyignore` | by code indexers |

Optional via `-w`: `test-quality`, `accessibility`, `ponytail`, `context7` (cloud).

<details>
<summary>Token budget per session</summary>

Measured with `callrules doctor` (chars/4, Cursor):

| Session | Tokens |
|---|---|
| Question, planning | 1.97K |
| Coding | 2.4K |
| Small UI edit | 2.8K |
| Debugging | 3.3K |
| Commit | 3.8K |
| Browser check | 6.7K |
| Landing page | 10.2K |
| New screen (`antislop` + `antislop-ui`) | 24.4K |

The first row is the Cursor always-on total from `callrules doctor` (chars/4, currently 1966). A setup that includes Codex, Gemini, or generic also inlines `20-coding` and `30-frontend` into `AGENTS.md`, so that block is larger than this row. Later rows add the skills read for that task and are estimates. Target: under 5K for normal sessions, at most 10K for one task. Heavy skills may exceed that when read once per task; the rules forbid re-reading files and skills already in context.

</details>

<details>
<summary>Which rule or skill handles what</summary>

| Topic | Where | Cost |
|---|---|---|
| Language, output format, when to ask, precedence | `00-main` | always |
| When to load skills/MCP, code search, limits (sudo, commits, secrets) | `10-dynamic-access` | always |
| How to change code, validation per stack | `20-coding` | code files touched |
| UI: when to use antislop (not for small edits), which sub-skill, `DESIGN.md`, viewports | `30-frontend` | markup and style files, not plain `.ts`/`.js` |
| Debugging method | skill `systematic-debugging` | on bugs |
| UI, copy, a11y quality | skills `antislop*`; landing pages: `design-taste-frontend` | new screens, redesigns, UI reviews |

</details>

<details>
<summary>Files written per agent</summary>

| Agent | Rules | Skills | Project MCP |
|---|---|---|---|
| cursor | `.cursor/rules/*.mdc` | `.agents/skills/` | `.cursor/mcp.json` |
| claude | `CLAUDE.md` (`@AGENTS.md`) + `.claude/rules/*.md` | `.claude/skills/` | `.mcp.json` |
| codex | `AGENTS.md` | `.agents/skills/` | `.codex/config.toml` (project must be trusted) |
| gemini | `GEMINI.md` (`@./AGENTS.md`) | `.agents/skills/` | `.gemini/settings.json` |
| antigravity | `AGENTS.md` + `.agents/rules/*.md` | `.agents/skills/` | `.agents/mcp_config.json` |
| copilot | `AGENTS.md` + `.github/instructions/*.instructions.md` | `.agents/skills/` | `.vscode/mcp.json` (VS Code). Copilot CLI reads `~/.copilot` and is pasted by hand |
| generic | `AGENTS.md` | `.agents/skills/` | - |

With several agents, always-on rules live only in the `AGENTS.md` block, so nothing is read twice. Agents without glob rules (codex, gemini, generic) also get the glob-rule bodies in that block, so the always-read text is larger than the Cursor always-on number above. `40-versioning` is checkout-only and is not copied into other projects. Windsurf and opencode have no kit of their own: use `-a generic --apply` and check that the agent reads `.agents/skills`. Conventions and sources: [`docs/agents.md`](docs/agents.md).

</details>

## Customize

Everything personal goes in `local.toml` at the repo root (copy [`local.example.toml`](local.example.toml); it is gitignored). It overrides `manifest.toml` without editing it, so `git pull` never conflicts.

| Scope | How |
|---|---|
| One project | `-w` / `-x`, or edit the installed files (your edits are kept) |
| Every project on this machine | `local.toml` |
| Defaults for everyone | `manifest.toml` (contributors) |

<details>
<summary><b>Your profile</b>: name, language, private paths</summary>

```toml
# local.toml
[user]
name = "Ndaru"                              # rules say "unless Ndaru asks" instead of "the user"
language = "Indonesian"                     # default: the language the user writes in
private_paths = ["finance/", ".vault/"]     # never read or indexed
```

Rules, local skills, and templates use `{{user}}`, `{{User}}`, `{{language}}`, `{{private_paths_inline}}`, and `{{private_paths_lines}}`, rendered at install and build time.

</details>

<details>
<summary><b>Skills</b>: add, drop, shorten</summary>

```toml
# local.toml
[setup]
skills_add = ["test-quality"]                                # also: rules_add, mcp_add
skills_drop = ["design-taste-frontend", "antislop-pixel"]    # also: rules_drop, mcp_drop

[skills.design-taste-frontend]
description = "Marketing websites only: landing and company pages."   # fewer tokens; vendor copy untouched
```

`*_add` / `*_drop` follow upstream changes to the default lists; a full `skills = [...]` list replaces them. If a dropped skill is named in a rule, agents skip that step, and `callrules doctor` tells you which rule mentions it.

</details>

<details>
<summary><b>MCP servers</b>: change, add, remove</summary>

```toml
# local.toml
[mcp.playwright]                       # change a built-in server (only the keys that change)
args = ["-y", "@playwright/mcp@latest", "--browser", "chromium", "--headless", "--executable-path", "{browser}"]

[mcp.codebase-memory-mcp]              # machine-specific binary
command = "/opt/codebase-memory-mcp/bin/codebase-memory-mcp"

[mcp.graphify]                         # new stdio server (needs: pip install --user "graphifyy[mcp]")
command = "graphify-mcp"
args = []

[mcp.docs-remote]                      # remote server; cloud = true makes doctor/install warn
url = "https://example.com/mcp"
cloud = true

[setup]
mcp_add = ["graphify"]                 # every project; or per project: callrules -a cursor -w graphify --apply
```

- A command without `/` is looked up on `PATH` at install and written as a full path. `{browser}` becomes an installed Brave, Chrome, or Chromium; without one, Playwright uses its own Chromium.
- Every server is tracked in `.callrules.lock`: `callrules migrate . --apply` updates servers you did not edit, removes dropped ones, and keeps your edits and your own servers.
- `callrules doctor --mcp` starts each server and checks the `initialize` handshake.

</details>

## Add your own rules and skills

Use `--local`: files go to `local/` (gitignored) and are registered in `local.toml`, so upstream files stay untouched.

```bash
callrules new rule 90-my-style -d "My answer style" --always --local
callrules new rule 55-gnome -d "When editing GNOME Shell extensions" -g '**/extension.js,**/prefs.js' --local
callrules new skill my-release -d "Use when preparing a release of my apps." --local
callrules build      # or, in a project: callrules migrate . --apply
```

- **Your rules win.** They are not in the default precedence list, so they override the default rules on conflict, in every agent. Where rules are merged into `AGENTS.md`, yours get their own `User rules` section. This is also how you change the default style without editing `00-main`. For example, in a `--local` rule:

  ```md
  - Explain your reasoning; no bullet limit.
  - Offer alternatives when there is a real trade-off.
  ```
- **Your skills are picked automatically** when their description matches the task, and agents prefer them over a default skill that fits less well.
- New files contain a `TODO(callrules)` placeholder; `callrules doctor` warns until you replace it.

<details>
<summary>Rule numbers and skill names</summary>

Numbers order the files and show ownership; agents do not interpret them. Precedence comes from `00-main`: anything outside the default set (`00-main`, `10-dynamic-access`, `20-coding`, `30-frontend`, `40-versioning`, and the callrules block in `AGENTS.md`) wins on conflict. `40-versioning` is part of that set but is not installed into other projects.

| Number | Purpose | Loaded |
|---|---|---|
| 00–09 | Core: language, output, precedence | always |
| 10–19 | Access: skills, MCP, code search, limits | always |
| 20–29 | Dev workflow: changing code, validation | code-file glob |
| 30–49 | Domain per file type (UI, API, database, mobile) | glob |
| 50–79 | One project or your own: design system, business domain | glob or always |
| 90–99 | Overrides | always |

- Name files `NN-short-name`, one topic each, under ~40 lines; long how-tos belong in a skill.
- Use always-on only for what every conversation needs; each always-on line is paid in every conversation.
- Skills have no numbers. The folder name equals `name` in the frontmatter, and the `description` ("Use when ...", 40 words or fewer) decides when the skill is read.

</details>

<details>
<summary>Rules and skills for one project only</summary>

Put them in the project; callrules never touches files it did not install.

| Agent | Project rule | Project skill |
|---|---|---|
| Cursor | `.cursor/rules/NN-name.mdc` | `.agents/skills/<name>/SKILL.md` |
| Claude Code | `.claude/rules/NN-name.md` (`paths:` frontmatter) | `.claude/skills/<name>/SKILL.md` |
| Copilot | `.github/instructions/NN-name.instructions.md` | `.agents/skills/<name>/SKILL.md` |
| Antigravity | `.agents/rules/NN-name.md` | `.agents/skills/<name>/SKILL.md` |
| Codex, Gemini, generic | a section in `AGENTS.md` outside the callrules block | `.agents/skills/<name>/SKILL.md` |

```md
---
description: This project's design system
globs: **/*.tsx,**/*.css
alwaysApply: false
---

- Tokens live in `src/styles/tokens.css`; never hardcode colors or spacing.
- Base components live in `src/components/ui/`; use them before creating new ones.
```

Design tokens belong in the files `DESIGN.md` names. Agents may add missing spacing/size/state tokens there (never hardcoded) and ask before adding brand colors or fonts.

</details>

<details>
<summary>Contributing defaults and vendored skills to this repo</summary>

```bash
callrules new rule 35-api -d "When editing API handlers" -g '**/api/**'    # 00-19 always, 20-49 glob
callrules new skill release-notes -d "Use when writing release notes." [--optional]
callrules new remove rule 35-api
callrules new remove skill release-notes

callrules vendor add https://github.com/anthropics/skills                  # several skills: lists them
callrules vendor add https://github.com/anthropics/skills -s frontend-design --pack anthropic-skills
callrules vendor add https://github.com/owner/repo -s name --ref v1.2.0 --optional -n
callrules vendor update -n           # which packs have a newer commit
callrules vendor update [pack]       # update, then doctor + build
callrules vendor remove demo         # pack or skill name: folder + manifest (+ [vendor] when empty)
```

- Without `--local`, `new` registers in `manifest.toml` and syncs the precedence list in `00-main`.
- `vendor add` copies the skill folder and the upstream LICENSE to `skills/vendor/<pack>/`, records repo, commit, and license in `manifest.toml`, and never runs third-party installers. It warns about repos without a LICENSE and descriptions over 45 words.
- `vendor update` copies each skill beside the old folder, then swaps; a failed copy leaves the pinned skill in place.
- `vendor remove <pack|skill>` deletes the skill folder(s), drops `[skills.*]` and setup/optional list entries, and removes `[vendor.<pack>]` plus `skills/vendor/<pack>/` when the pack is empty.
- MCP servers: `[mcp.<name>]` with `command`/`args` or `url`; at most 2 in `[setup]`; write `command` as a name and `{browser}` for the browser path.
- New agent: `AGENTS` in `bin/callruleslib/paths.py`, `plan()` in `install.py`, `AGENT_INFO` in `kits.py`, plus `docs/agents.md`.

</details>

## How it stays safe

- A skill folder that already holds your own skill with the same name is left as it is.
- Existing files are never overwritten. The same agents on a later run change nothing. Switching agents removes unedited files that agent no longer uses, and keeps edited ones.
- `migrate` replaces only files that still match what it installed (sha256 in `.callrules.lock`).
- Generated files that are no longer used are removed only if unedited; edited ones are reported.
- MCP config is merged per server; your servers, your edits, and the rest of the file are kept. Invalid JSON/TOML is left untouched.
- An existing `AGENTS.md` without a callrules block is kept as-is. For agents that need these rules in `AGENTS.md`, copy the block from `kits/<agent>/files/AGENTS.md` after running `callrules build`.
- Installing into `/`, `~`, or this repo is refused. Edit `rules/` here; do not reinstall callrules into this checkout (the live copy for your machine stays in other project folders).
- The first install only previews. `--apply` writes. A later run in a project that already has `.callrules.lock` writes again.
- `uninstall` removes only unedited managed files and callrules MCP servers; edited paths stay, and `.callrules.lock` is deleted. Those leftovers are yours on the next install and are not overwritten.

## Reference

<details>
<summary>Repository layout</summary>

```
callrules/
├── manifest.toml          setup, [user] defaults, overlaps, vendor pins
├── local.example.toml     template for your local.toml (gitignored)
├── local/                 your own rules/ and skills/ (gitignored)
├── bin/callrules          entry point (Python 3.11+, standard library only)
├── bin/callruleslib/      installer modules, one command area each
├── bin/callrules.cmd      Windows shim
├── rules/                 00-main, 10-dynamic-access, 20-coding, 30-frontend; 40-versioning is checkout-only
├── skills/local/          adapted skills (upstream license in each folder)
├── skills/vendor/<pack>/  pinned third-party skills + LICENSE
├── templates/indexignore  becomes .cbmignore and .graphifyignore
├── docs/agents.md         per-agent conventions and sources
├── tests/                 end-to-end tests
└── kits/                  output of `callrules build` (gitignored)
```

</details>

<details>
<summary>Project extras (not installed automatically)</summary>

| Need | Command |
|---|---|
| Biome (TS/JS lint + format) | `npm install -D --save-exact @biomejs/biome && npx biome init` |
| PHPStan | `composer require --dev phpstan/phpstan` |
| Playwright tests | `npm init playwright@latest` (reuse a Chromium browser via `launchOptions.executablePath`) |
| `antislop-pixel` scripts | `pip install --user playwright pillow numpy scipy` |
| graphify index | `graphify extract . --code-only` (agents run it when needed; other modes call cloud LLMs) |
| Codex | mark the project as trusted, or `.codex/config.toml` is ignored |
| Claude Code | approve the `.mcp.json` servers once per project |

</details>

## Development

```bash
callrules doctor                          # must print OK
callrules build
python3 -m unittest discover -s tests     # end-to-end tests in temp folders
```

CI runs ruff, `doctor`, `build`, and the tests on Linux (Python 3.11–3.13), plus a Windows smoke test. A pull request that only changes `README.md`, `CHANGELOG.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, or `docs/` still reports those checks, and they finish without running the suite. macOS is optional: it does not run on a pull request, and it runs on `master` or when the workflow is started by hand, without failing the run if the runner is unavailable. New generator behavior gets a test in `tests/`.

## Releases

Which number to ship, and when `VERSION` changes: rule `40-versioning`. Entries live in [CHANGELOG.md](CHANGELOG.md).

1. On `master`, update `VERSION` in [bin/callruleslib/paths.py](bin/callruleslib/paths.py) and add the
   matching version and date to the changelog.
2. Run the development checks above and confirm `callrules --version` reports
   the new version.
3. Commit the changes and tag that commit. For example, for version `0.2.1`:
   `git tag -a v0.2.1 -m "callrules 0.2.1"`.

## License

[MIT](LICENSE) for callrules, the rules, templates, tests, and docs. Skills keep their upstream licenses; see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

Contributions follow [CONTRIBUTING.md](CONTRIBUTING.md) and the [code of conduct](.github/CODE_OF_CONDUCT.md). Report vulnerabilities through [SECURITY.md](.github/SECURITY.md).
