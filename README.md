# callrules

Install the same **rules, agent skills, and MCP configuration** into your AI coding agents, project after project. Updates keep your local edits.

Supports **Cursor, Claude Code, Codex, Gemini CLI, Antigravity, GitHub Copilot**, and any agent that reads `AGENTS.md`. Needs Python 3.11+ and Git; no packages to install.

[Latest release](https://github.com/Ndaru244/callrules/releases/latest) · [Changelog](CHANGELOG.md)

## Quick start

```bash
git clone https://github.com/Ndaru244/callrules ~/callrules
cd /path/to/your-project
python3 ~/callrules/bin/callrules install codex,claude          # preview
python3 ~/callrules/bin/callrules install codex,claude -y       # write
```

Later, after updating the checkout, run `callrules migrate` (preview) and `callrules migrate -y` in the project. Files you edited are kept (tracked by sha256 in `.callrules.lock`).

Want an AI agent to run callrules for you? Give it [skills/SKILL.md](skills/SKILL.md); see [skills/README.md](skills/README.md).

## Contents

[Requirements](#requirements) · [Install](#install) · [Use in a project](#use-in-a-project) · [What you get](#what-you-get) · [Customize](#customize) · [Add rules, skills, MCP](#add-rules-skills-and-mcp) · [Safety](#how-it-stays-safe) · [Reference](#reference) · [License](#license)

## Requirements

| | Tool | Used for |
|---|---|---|
| Required | Python 3.11+, Git | running callrules, cloning, `vendor` |
| Recommended | Node.js 18+, `rg`, `fd`, `jq` | the `playwright` MCP, JS/TS checks, code search |
| Optional | [`codebase-memory-mcp`](https://github.com/DeusData/codebase-memory-mcp), [`playwright-cli`](https://github.com/microsoft/playwright-cli) + Chromium, `ast-grep`, `shellcheck`, [`graphify`](https://pypi.org/project/graphifyy/) | code graph, browser checks, structural search, shell lint |

`callrules doctor` lists what is missing; agents skip steps whose tool is not installed.

## Install

`callrules` finds its checkout from the script location (also through a symlink). Set `AGENTRULES_HOME` to use another checkout.

<details>
<summary><b>Linux</b></summary>

```bash
git clone https://github.com/Ndaru244/callrules ~/callrules
mkdir -p ~/.local/bin && ln -s ~/callrules/bin/callrules ~/.local/bin/callrules
callrules doctor
```

If `callrules` is not found, add `export PATH="$HOME/.local/bin:$PATH"` to `~/.bashrc` or `~/.zshrc`. Python older than 3.11 (Ubuntu 22.04 has 3.10): install a newer one and run `python3.12 ~/callrules/bin/callrules`.

Optional tools:

```bash
sudo apt install nodejs npm ripgrep fd-find jq shellcheck      # Debian/Ubuntu (fd is `fdfind`)
sudo dnf install nodejs ripgrep fd-find jq ShellCheck          # Fedora
sudo pacman -S nodejs npm ripgrep fd jq shellcheck             # Arch
npm install -g @ast-grep/cli @playwright/cli@latest
```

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

The system `/usr/bin/python3` can be older than 3.11; Homebrew's comes first on `PATH`. Brave, Chrome, or Chromium in `/Applications` is detected.

</details>

<details>
<summary><b>Windows</b></summary>

In PowerShell:

```powershell
winget install Python.Python.3.13 Git.Git OpenJS.NodeJS.LTS BurntSushi.ripgrep.MSVC sharkdp.fd jqlang.jq koalaman.shellcheck
# new terminal:
git clone https://github.com/Ndaru244/callrules $HOME\callrules
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$HOME\callrules\bin", "User")
# new terminal:
callrules doctor
npm install -g @ast-grep/cli @playwright/cli@latest     # optional
```

`bin\callrules.cmd` runs the script with `py` or `python`. Skill folders shared by Cursor and Claude are copied, not symlinked. CI runs a Windows smoke test.

</details>

## Use in a project

Run from the project root, or pass `-C DIR` (before or after the command).

```bash
callrules                                       # terminal: pick agent and profile, preview, confirm
callrules install claude -y                     # several agents: cursor,claude
callrules install claude frontend-template -y   # with a profile (default: the lock's, else `default`)
callrules status [--json]                       # managed files: ok / edited / missing
callrules migrate -y                            # update what you have not edited
callrules uninstall -y                          # remove unedited managed files; edited ones stay
callrules doctor [profile] [--mcp]              # sources, profiles, tokens, tools
callrules profile list | show <profile>
```

Every command that writes previews first; `-y` (or `--apply`) writes. Without a terminal, or with `CI` or `--no-input`, nothing prompts: a missing agent or a typo exits 2 with ready-to-run commands or "did you mean". Exit codes: 0 ok, 1 failed check, 2 invalid or missing input.

<details>
<summary>All options</summary>

| Option | Meaning |
|---|---|
| `<agent,...>` | `cursor`, `claude`, `codex`, `gemini`, `antigravity`, `copilot`, `generic`, `all` |
| `[profile,...]` | `default`, `frontend-template`, `backend-template`, or your own; several are united. Switching removes the old profile's unedited files |
| `-C, --dir` | project folder (default: current) |
| `-w, --with` | add a registered skill or MCP the profile lacks: `test-quality`, `accessibility`, `ponytail`, `context7`, or your own |
| `-x, --without` | drop skills or MCP, e.g. `-x design-taste-frontend,playwright` |
| `--no-mcp` | no MCP config |
| `-y, --yes` | write; without it: preview (`migrate` also shows a short diff) |
| `--no-input` | never prompt |
| `-v, --verbose` | list every file |

Agents, profile, `-w`, and `-x` are remembered in `.callrules.lock`; `-w none` or `-x none` clears them. A 0.3 lock (no profile) is read as `frontend-template`.

</details>

<details>
<summary>Copy a prebuilt kit instead (nothing to install in the project)</summary>

```bash
callrules kit build all                         # kits/<profile>/<agent>/ (ignores local/)
callrules kit build claude frontend-template    # one combination; no agents = [defaults] agents
callrules kit build all --local                 # personal kits: applies local/ and your own profiles
callrules kit list
cp -rLn ~/callrules/kits/default/claude/files/. .                          # Linux/macOS
robocopy "$HOME\callrules\kits\default\claude\files" . /E /XC /XN /XO      # Windows
```

| | Copy a kit | `callrules install` |
|---|---|---|
| Existing files | kept | kept |
| Existing MCP config | paste by hand (snippet in the kit's `README.md`) | merged per server |
| Existing `AGENTS.md` | add rules by hand | kept; add rules by hand |
| Updates | `callrules migrate -y` (the kit ships a lock) | `callrules migrate -y` |
| Another machine | yes, zip the kit | needs this repo |

</details>

## What you get

Every profile inherits `default`. `frontend-template` adds the *frontend* rows; `backend-template` is an empty start for API and service projects.

| Kind | Content | Loaded |
|---|---|---|
| Always-on rules | `00-main` (output, decisions, recovery), `10-dynamic-access` (skills/MCP/CLI routing, limits) | every conversation |
| Glob rules | `20-coding` (smallest change, validation); *frontend*: `30-frontend` | when matching files are touched |
| Checkout only | `40-versioning` | not installed elsewhere |
| Skills | `find-skills`, `systematic-debugging`, `git-commit`; *frontend*: `antislop*`, `design-taste-frontend`, `playwright-cli` | when the task matches the description |
| MCP | `codebase-memory-mcp`; *frontend*: `playwright` | per project |
| Index ignore | `.cbmignore`, `.graphifyignore` | by code indexers |

In no profile, available with `-w`: `test-quality`, `accessibility`, `ponytail`, `context7` (cloud).

<details>
<summary>Token budget</summary>

`callrules doctor` (chars/4, Cursor). Always-on: 1.58K (`default`), 1.96K (`frontend-template`); the limit is 2K per profile.

| Session | Tokens (`frontend-template`) |
|---|---|
| Coding | 2.4K |
| Small UI edit | 2.8K |
| Debugging | 3.3K |
| Commit | 3.8K |
| Browser check | 6.7K |
| Landing page | 10.2K |
| New screen (`antislop` + `antislop-ui`) | 24.4K |

Rows after the first add the skills read for that task (estimates). Target: under 5K normally, at most 10K per task; heavy skills may exceed it when read once. Codex, Gemini, and generic also inline `20-coding` and `30-frontend` into `AGENTS.md`, so their always-read text is larger.

</details>

<details>
<summary>Files written per agent</summary>

| Agent | Rules | Skills | Project MCP |
|---|---|---|---|
| cursor | `.cursor/rules/*.mdc` | `.agents/skills/` | `.cursor/mcp.json` |
| claude | `CLAUDE.md` (`@AGENTS.md`) + `.claude/rules/*.md` | `.claude/skills/` | `.mcp.json` |
| codex | `AGENTS.md` | `.agents/skills/` | `.codex/config.toml` (trusted projects) |
| gemini | `GEMINI.md` (`@./AGENTS.md`) | `.agents/skills/` | `.gemini/settings.json` |
| antigravity | `AGENTS.md` + `.agents/rules/*.md` | `.agents/skills/` | `.agents/mcp_config.json` |
| copilot | `AGENTS.md` + `.github/instructions/*.instructions.md` | `.agents/skills/` | `.vscode/mcp.json` (Copilot CLI: paste into `~/.copilot`) |
| generic | `AGENTS.md` | `.agents/skills/` | - |

With several agents, always-on rules live only in the `AGENTS.md` block, so nothing is read twice. Windsurf and opencode: use `generic` and check the agent reads `.agents/skills`. Conventions and sources: [docs/agents.md](docs/agents.md).

</details>

## Customize

Personal settings go in `local/` (gitignored), so `git pull` never conflicts. `local/config.toml` overrides `manifest.toml` per key; the CLI creates it on the first personal write.

| Scope | How |
|---|---|
| One project | `-w` / `-x`, or edit the installed files (edits are kept) |
| Every project on this machine | `local/config.toml` (settings, MCP definitions); `local/profiles/default/profile.toml` (add or drop items in every profile) |
| Your own stack | `local/profiles/<name>/`: a new profile, or an overlay on a shared profile of the same name |
| Defaults for everyone | `templates/` and `manifest.toml` ([templates/README.md](templates/README.md)) |

Upgrading from 0.3: `callrules migrate -y` in the checkout moves `local.toml` to `local/config.toml` and its `[setup]` lists to `local/profiles/default/profile.toml`.

<details>
<summary><b>Your profile</b>: name, language, private paths</summary>

```toml
# local/config.toml
[user]
name = "Ndaru"                              # rules say "unless Ndaru asks"
language = "Indonesian"                     # default: the language the user writes in
private_paths = ["finance/", ".vault/"]     # never read or indexed
```

Rules and templates use `{{user}}`, `{{User}}`, `{{language}}`, `{{private_paths_inline}}`, `{{private_paths_lines}}`, filled in at install and build time.

</details>

<details>
<summary><b>Profiles</b>: add, drop, extend, shorten</summary>

```toml
# local/profiles/default/profile.toml   (every profile)
skills = ["test-quality"]                                   # added; also: rules, mcp
drop   = ["design-taste-frontend", "antislop-pixel"]        # removed, any kind

# local/profiles/web-shop/profile.toml  (your own profile)
extends = ["frontend-template"]         # default/ is always included
mcp     = ["context7"]
```

```toml
# local/config.toml: fewer tokens, vendor copy untouched
[skills.design-taste-frontend]
description = "Marketing websites only: landing and company pages."
```

- A profile is a folder: everything in its `rules/`, `skills/`, `mcp/` is included; `profile.toml` adds registered items by name. `00-main` and `10-dynamic-access` cannot be dropped.
- A folder in `local/profiles/` named like a shared profile merges onto it; any other name is a profile of your own: `callrules install claude web-shop -y`.
- A dropped skill named in a rule makes agents skip that step; `doctor` says which rule. `doctor` also checks every profile: unknown names, `extends` cycles, the 2K budget.

</details>

<details>
<summary><b>MCP servers</b>: change, add, remove</summary>

```toml
# local/config.toml
[mcp.playwright]                       # change a built-in server (only the keys that change)
args = ["-y", "@playwright/mcp@latest", "--browser", "chromium", "--headless", "--executable-path", "{browser}"]

[mcp.codebase-memory-mcp]              # machine-specific binary
command = "/opt/codebase-memory-mcp/bin/codebase-memory-mcp"

[mcp.docs-remote]                      # remote server; cloud = true: doctor/install warn, off unless -w
url = "https://example.com/mcp"
cloud = true
```

`callrules mcp add graphify --command graphify-mcp --to default -y` defines a server and adds it to profiles in one step; or use `callrules install cursor -w graphify -y` per project.

- A command without `/` is looked up on `PATH` at install and written as a full path. `{browser}` becomes an installed Brave, Chrome, or Chromium, else Playwright's own.
- Servers are tracked in `.callrules.lock`: `migrate -y` updates unedited ones, removes dropped ones, keeps your edits and your own servers.
- `callrules mcp check [name]` (or `doctor --mcp`) runs the `initialize` handshake. `callrules mcp list` shows where each server is defined and used.

</details>

## Add rules, skills, and MCP

`--local` puts files in `local/` (gitignored) and adds them to `local/profiles/default/profile.toml`; upstream files stay untouched.

```bash
callrules rule new 90-my-style -d "My answer style" --always --local -y
callrules rule new 55-gnome -d "When editing GNOME Shell extensions" -g '**/extension.js,**/prefs.js' --local -y
callrules skill new my-release -d "Use when preparing a release of my apps." --local -y
callrules migrate -y      # in each project; or: callrules kit build all --local

callrules profile new web-shop -e frontend-template -y     # your own profile
callrules profile add web-shop ponytail,context7 -y        # rule, skill, or MCP is inferred from the name
callrules profile drop web-shop antislop-pixel -y
callrules rule new 56-shop -d "Checkout code" -g '**/checkout/**' --local --to web-shop -y
```

- **Your rules win.** They are outside the default precedence list, so they override default rules on conflict. Where rules merge into `AGENTS.md`, they get a `User rules` section. Example `--local` rule that changes the default style:

  ```md
  - Explain your reasoning; no bullet limit.
  - Offer alternatives when there is a real trade-off.
  ```
- **Your skills load automatically** when their description matches the task.
- New files contain a `TODO(callrules)` placeholder; `doctor` warns until you replace it.
- Rules for one project only: write them in that project (see [docs/agents.md](docs/agents.md#project-only-rules-and-skills)); callrules never touches files it did not install.

Contributing shared defaults (`rule new --to`, `profile new --global`, `vendor add`, `mcp add --global`), rule numbering, and the folder layout: [templates/README.md](templates/README.md).

## How it stays safe

- Existing files are never overwritten. The same agents on a later run change nothing. Switching agents removes the old agent's unedited files and keeps edited ones.
- A skill folder holding your own skill with the same name is left alone.
- `migrate` replaces only files that still match what was installed (sha256 in `.callrules.lock`).
- MCP config is merged per server; your servers, your edits, and the rest of the file are kept. Invalid JSON/TOML is left untouched.
- An existing `AGENTS.md` without a callrules block is kept as-is. To get the rules into it, copy the block from `kits/<profile>/<agent>/files/AGENTS.md` after `callrules kit build`.
- Installing into `/`, `~`, or this repo is refused.
- `uninstall` removes only unedited managed files and callrules MCP servers, and deletes `.callrules.lock`; edited paths stay yours.

## Reference

<details>
<summary>Repository layout</summary>

```
callrules/
├── manifest.toml          registries: skills, vendor pins; [user] defaults, overlaps
├── local/                 yours (gitignored): config.toml, rules/, skills/, profiles/
├── bin/callrules          entry point (Python 3.11+, standard library)
├── bin/callruleslib/      engine; commands/ = one module per CLI group
├── bin/callrules.cmd      Windows shim
├── templates/             rules, skills, MCP: default/, profiles/<p>/, extras/ (see its README)
├── skills/                SKILL.md + README: teach an AI agent to run callrules
├── docs/agents.md         per-agent conventions and sources
├── tests/                 end-to-end tests
└── kits/                  `callrules kit build` output (gitignored)
```

</details>

<details>
<summary>Project extras (not installed automatically)</summary>

| Need | Command |
|---|---|
| Biome (TS/JS lint + format) | `npm install -D --save-exact @biomejs/biome && npx biome init` |
| PHPStan | `composer require --dev phpstan/phpstan` |
| Playwright tests | `npm init playwright@latest` (reuse Chromium via `launchOptions.executablePath`) |
| `antislop-pixel` scripts | `pip install --user playwright pillow numpy scipy` |
| graphify index | `graphify extract . --code-only` (other modes call cloud LLMs) |
| Codex | mark the project as trusted, or `.codex/config.toml` is ignored |
| Claude Code | approve the `.mcp.json` servers once per project |

</details>

Development and releases: [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) for callrules, the rules, templates, tests, and docs. Skills keep their upstream licenses: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Contributions follow [CONTRIBUTING.md](CONTRIBUTING.md) and the [code of conduct](.github/CODE_OF_CONDUCT.md); report vulnerabilities through [SECURITY.md](.github/SECURITY.md).
