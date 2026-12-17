# callrules

Installs rules, agent skills, and MCP configuration into AI coding agents. Edited files are kept on update.

Agents: Cursor, Claude Code, Codex, Gemini CLI, Antigravity, GitHub Copilot, any agent that reads `AGENTS.md`. Requires Python 3.11+ and Git. No packages.

[Releases](https://github.com/Ndaru244/callrules/releases/latest) · [Changelog](CHANGELOG.md)

## Quick start

```bash
git clone https://github.com/Ndaru244/callrules ~/callrules
cd /path/to/project
python3 ~/callrules/bin/callrules install codex,claude          # preview
python3 ~/callrules/bin/callrules install codex,claude -y       # write
```

Update: `callrules migrate` (preview), `callrules migrate -y`. Edited files are detected by sha256 in `.callrules.lock`.

AI agent usage: [skills/SKILL.md](skills/SKILL.md), [skills/README.md](skills/README.md).

## Requirements

| Level | Tool | Use |
|---|---|---|
| Required | Python 3.11+, Git | run, clone, `vendor` |
| Recommended | Node.js 18+, `rg`, `fd`, `jq` | `playwright` MCP, JS/TS checks, search |
| Optional | [`codebase-memory-mcp`](https://github.com/DeusData/codebase-memory-mcp), [`playwright-cli`](https://github.com/microsoft/playwright-cli), `ast-grep`, `shellcheck`, [`graphify`](https://pypi.org/project/graphifyy/) | code graph, browser checks, structural search, shell lint |

`callrules doctor` lists missing tools. Agents skip steps whose tool is missing.

## Install

The checkout is found from the script location, also through a symlink. `AGENTRULES_HOME` selects another checkout.

<details>
<summary>Linux</summary>

```bash
git clone https://github.com/Ndaru244/callrules ~/callrules
mkdir -p ~/.local/bin && ln -s ~/callrules/bin/callrules ~/.local/bin/callrules
callrules doctor
```

- Command not found: add `export PATH="$HOME/.local/bin:$PATH"` to `~/.bashrc` or `~/.zshrc`.
- Python older than 3.11: run `python3.12 ~/callrules/bin/callrules`.

Optional tools:

```bash
sudo apt install nodejs npm ripgrep fd-find jq shellcheck      # Debian/Ubuntu (fd is `fdfind`)
sudo dnf install nodejs ripgrep fd-find jq ShellCheck          # Fedora
sudo pacman -S nodejs npm ripgrep fd jq shellcheck             # Arch
npm install -g @ast-grep/cli @playwright/cli@latest
```

</details>

<details>
<summary>macOS</summary>

```bash
brew install python git node ripgrep fd jq shellcheck ast-grep
git clone https://github.com/Ndaru244/callrules ~/callrules
mkdir -p ~/.local/bin && ln -s ~/callrules/bin/callrules ~/.local/bin/callrules
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc
callrules doctor
npm install -g @playwright/cli@latest     # optional
```

Homebrew Python must precede `/usr/bin/python3` on `PATH`. Brave, Chrome, Chromium in `/Applications` are detected.

</details>

<details>
<summary>Windows</summary>

```powershell
winget install Python.Python.3.13 Git.Git OpenJS.NodeJS.LTS BurntSushi.ripgrep.MSVC sharkdp.fd jqlang.jq koalaman.shellcheck
# new terminal:
git clone https://github.com/Ndaru244/callrules $HOME\callrules
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$HOME\callrules\bin", "User")
# new terminal:
callrules doctor
npm install -g @ast-grep/cli @playwright/cli@latest     # optional
```

`bin\callrules.cmd` runs the script with `py` or `python`. Shared skill folders are copied, not symlinked. CI runs a Windows smoke test.

</details>

## Commands

Run in the project root or pass `-C DIR`.

```bash
callrules                                       # terminal: pick agent and profile, preview, confirm
callrules install claude -y                     # several agents: cursor,claude
callrules install claude frontend-template -y  # profile (default: lock's, else `default`)
callrules status [--json]                       # managed files: ok / edited / missing
callrules migrate -y                            # update unedited files
callrules uninstall -y                          # remove unedited managed files
callrules doctor [profile] [--mcp]              # sources, profiles, tokens, tools, newer release
callrules profile list | show <profile>
```

- Writing commands preview first; `-y` (or `--apply`) writes.
- No terminal, `CI`, or `--no-input`: no prompts. Missing agent or typo: exit 2 with suggestions.
- Exit codes: 0 ok, 1 failed check, 2 invalid or missing input.

<details>
<summary>Options</summary>

| Option | Meaning |
|---|---|
| `<agent,...>` | `cursor`, `claude`, `codex`, `gemini`, `antigravity`, `copilot`, `generic`, `all` |
| `[profile,...]` | `default`, `frontend-template`, `backend-template`, or own; several are united. Switching removes the old profile's unedited files |
| `-C, --dir` | project folder (default: current) |
| `-w, --with` | add a registered skill or MCP: `test-quality`, `accessibility`, `ponytail`, `context7`, or own |
| `-x, --without` | drop skills or MCP, e.g. `-x design-taste-frontend,playwright` |
| `--no-mcp` | skip MCP config |
| `-y, --yes` | write |
| `--no-input` | never prompt |
| `-v, --verbose` | list every file |

Agents, profile, `-w`, `-x` are stored in `.callrules.lock`. `-w none` or `-x none` clears them. A 0.3 lock without a profile is read as `frontend-template`.

</details>

<details>
<summary>Prebuilt kits</summary>

```bash
callrules kit build all -y                      # kits/<profile>/<agent>/ (ignores local/)
callrules kit build claude frontend-template -y # one combination; no agents = [defaults] agents
callrules kit build all --local -y              # applies local/ and own profiles
callrules kit list
cp -rLn ~/callrules/kits/default/claude/files/. .                          # Linux/macOS
robocopy "$HOME\callrules\kits\default\claude\files" . /E /XC /XN /XO      # Windows
```

| | Copy kit | `callrules install` |
|---|---|---|
| Existing files | kept | kept |
| Existing MCP config | paste by hand (snippet in kit `README.md`) | merged per server |
| Existing `AGENTS.md` | add rules by hand | kept; add rules by hand |
| Updates | `callrules migrate -y` (kit includes a lock) | `callrules migrate -y` |
| Another machine | yes | needs this repo |

Kit MCP files hold bare commands and no machine paths. `install` writes full command paths.

</details>

## Contents

Every profile inherits `default`. `frontend-template` adds the *frontend* rows. `backend-template` is empty.

| Kind | Content | Loaded |
|---|---|---|
| Always-on rules | `00-main`, `10-dynamic-access` | every conversation |
| Glob rules | `20-coding`; *frontend*: `30-frontend` | when matching files are touched |
| Checkout only | `40-versioning` | not installed |
| Skills | `find-skills`, `systematic-debugging`, `git-commit`; *frontend*: `antislop*`, `design-taste-frontend`, `playwright-cli` | when the task matches the description |
| MCP | `codebase-memory-mcp`; *frontend*: `playwright` | per project |
| Index ignore | `.cbmignore`, `.graphifyignore` | code indexers |

In no profile, available with `-w`: `test-quality`, `accessibility`, `ponytail`, `context7` (cloud).

<details>
<summary>Token budget</summary>

Measured by `callrules doctor` (chars/4, Cursor). Always-on: 1.58K (`default`), 1.96K (`frontend-template`). Limit: 2K per profile.

| Session (`frontend-template`) | Tokens |
|---|---|
| Coding | 2.4K |
| Small UI edit | 2.8K |
| Debugging | 3.3K |
| Commit | 3.8K |
| Browser check | 6.7K |
| Landing page | 10.2K |
| New screen (`antislop` + `antislop-ui`) | 24.4K |

Rows after the first add the skills read for the task (estimates). Targets: under 5K typical, at most 10K per task; heavy skills may exceed once. Codex, Gemini, generic inline `20-coding` and `30-frontend` into `AGENTS.md`.

</details>

<details>
<summary>Files per agent</summary>

| Agent | Rules | Skills | Project MCP |
|---|---|---|---|
| cursor | `.cursor/rules/*.mdc` | `.agents/skills/` | `.cursor/mcp.json` |
| claude | `CLAUDE.md` (`@AGENTS.md`), `.claude/rules/*.md` | `.claude/skills/` | `.mcp.json` |
| codex | `AGENTS.md` | `.agents/skills/` | `.codex/config.toml` (trusted projects) |
| gemini | `GEMINI.md` (`@./AGENTS.md`) | `.agents/skills/` | `.gemini/settings.json` |
| antigravity | `AGENTS.md`, `.agents/rules/*.md` | `.agents/skills/` | `.agents/mcp_config.json` |
| copilot | `AGENTS.md`, `.github/instructions/*.instructions.md` | `.agents/skills/` | `.vscode/mcp.json` (deprecated Local harness); Copilot harness and CLI: `~/.copilot/mcp-config.json`, by hand |
| generic | `AGENTS.md` | `.agents/skills/` | none |

- With several agents, always-on rules are only in the `AGENTS.md` block.
- In `AGENTS.md`, each rule is a heading named after the rule (`# 00-main: ...`). Glob rules read `# 20-coding (conditional): ...` with the globs listed.
- Windsurf, opencode: use `generic`; confirm the agent reads `.agents/skills`.
- Conventions and sources: [docs/agents.md](docs/agents.md).

</details>

## Customize

Personal settings are in `local/` (gitignored). `local/config.toml` overrides `manifest.toml` per key. The CLI creates it on the first personal write.

| Scope | Method |
|---|---|
| One project | `-w` / `-x`, or edit installed files (edits are kept) |
| Every project on the machine | `local/config.toml` (settings, MCP definitions); `local/profiles/default/profile.toml` (add or drop items in every profile) |
| Own stack | `local/profiles/<name>/`: new profile, or overlay on a shared profile of the same name |
| Defaults for everyone | `templates/`, `manifest.toml` ([templates/README.md](templates/README.md)) |

0.3 upgrade: `callrules migrate -y` in the checkout moves `local.toml` to `local/config.toml` and `[setup]` lists to `local/profiles/default/profile.toml`.

<details>
<summary>User profile: name, language, private paths</summary>

```toml
# local/config.toml
[user]
name = "Ndaru"                              # rules say "unless Ndaru asks"
language = "Indonesian"                     # default: the language the user writes in
private_paths = ["finance/", ".vault/"]     # never read or indexed
```

Placeholders in rules and templates: `{{user}}`, `{{User}}`, `{{language}}`, `{{private_paths_inline}}`, `{{private_paths_lines}}`. Filled at install and build.

</details>

<details>
<summary>Profiles</summary>

```toml
# local/profiles/default/profile.toml   (every profile)
skills = ["test-quality"]                                   # added; also: rules, mcp
drop   = ["design-taste-frontend", "antislop-pixel"]        # removed, any kind

# local/profiles/web-shop/profile.toml  (own profile)
extends = ["frontend-template"]         # default/ is always included
mcp     = ["context7"]
```

```toml
# local/config.toml: shorter description, vendor copy unchanged
[skills.design-taste-frontend]
description = "Marketing websites only: landing and company pages."
```

- A profile is a folder: all items in `rules/`, `skills/`, `mcp/` are included. `profile.toml` adds registered items by name. `00-main` and `10-dynamic-access` cannot be dropped.
- A folder in `local/profiles/` named like a shared profile merges onto it. Other names are own profiles: `callrules install claude web-shop -y`.
- A dropped skill named in a rule makes agents skip that step; `doctor` names the rule. `doctor` also checks unknown names, `extends` cycles, the 2K budget.

</details>

<details>
<summary>MCP servers</summary>

```toml
# local/config.toml
[mcp.playwright]                       # change a built-in server (changed keys only)
args = ["-y", "@playwright/mcp@latest", "--browser", "chromium", "--headless", "--executable-path", "{browser}"]

[mcp.codebase-memory-mcp]              # machine-specific binary
command = "/opt/codebase-memory-mcp/bin/codebase-memory-mcp"

[mcp.docs-remote]                      # remote server; cloud = true: doctor/install warn, off unless -w
url = "https://example.com/mcp"
cloud = true
```

`callrules mcp add graphify --command graphify-mcp --to default -y` defines a server and adds it to profiles. Per project: `callrules install cursor -w graphify -y`.

- `install` resolves a command without `/` on `PATH` and writes the full path. `{browser}` becomes Brave, Chrome, or Chromium, else Playwright's own.
- Servers are tracked in `.callrules.lock`. `migrate -y` updates unedited servers, removes dropped ones, keeps edits and own servers.
- `callrules mcp check [name]` and `doctor --mcp` run the `initialize` handshake. `callrules mcp list` shows definitions and use.

</details>

## Add rules, skills, MCP

`--local` writes to `local/` (gitignored) and adds the item to `local/profiles/default/profile.toml`.

```bash
callrules rule new 90-my-style -d "My answer style" --always --local -y
callrules rule new 55-gnome -d "When editing GNOME Shell extensions" -g '**/extension.js,**/prefs.js' --local -y
callrules skill new my-release -d "Use when preparing a release of my apps." --local -y
callrules migrate -y      # per project; or: callrules kit build all --local -y

callrules profile new web-shop -e frontend-template -y
callrules profile add web-shop ponytail,context7 -y        # kind inferred from the name
callrules profile drop web-shop antislop-pixel -y
callrules rule new 56-shop -d "Checkout code" -g '**/checkout/**' --local --to web-shop -y
```

- Rule files: `NN-name.md` with `scope: always|glob` and `globs:` as a YAML list. Legacy `.mdc` with `alwaysApply` is still read. Format: [templates/README.md](templates/README.md).
- Own rules are outside the default precedence list and win on conflict. Merged into `AGENTS.md`, they form a `User rules` section.
- Own skills load when the description matches the task.
- New files contain a `TODO(callrules)` placeholder. `doctor` warns until it is replaced.
- Rules for one project only: write them in the project ([docs/agents.md](docs/agents.md#project-only-rules-and-skills)). Files callrules did not install are never touched.

Shared defaults (`rule new --to`, `profile new --global`, `vendor add`, `mcp add --global`), numbering, layout: [templates/README.md](templates/README.md).

## Safety

- Existing files are never overwritten. Repeating a run changes nothing. Switching agents removes the old agent's unedited files and keeps edited ones.
- A skill folder with the same name as an own skill is left alone.
- `migrate` replaces only files that still match the installed sha256 in `.callrules.lock`.
- MCP config is merged per server. Own servers, edits, and the rest of the file are kept. Invalid JSON/TOML is untouched.
- An `AGENTS.md` without a callrules block is kept. Copy the block from `kits/<profile>/<agent>/files/AGENTS.md` after `callrules kit build`.
- Install into `/`, `~`, or this repository is refused.
- `uninstall` removes unedited managed files and callrules MCP servers, and deletes `.callrules.lock`. Edited files stay.

## Reference

<details>
<summary>Repository layout</summary>

```
callrules/
├── manifest.toml          registries: skills, vendor pins; [user] defaults, overlaps
├── local/                 own (gitignored): config.toml, rules/, skills/, profiles/
├── bin/callrules          entry point (Python 3.11+, standard library)
├── bin/callruleslib/      engine; commands/ = one module per CLI group; cursor.py = Cursor output
├── bin/callrules.cmd      Windows shim
├── templates/             rules, skills, MCP: default/, profiles/<p>/, extras/
├── skills/                SKILL.md, README: run callrules from an AI agent
├── docs/agents.md         per-agent conventions and sources
├── tests/                 end-to-end tests
└── kits/                  `callrules kit build` output (gitignored)
```

</details>

<details>
<summary>Project extras (not installed)</summary>

| Need | Command |
|---|---|
| Biome (TS/JS) | `npm install -D --save-exact @biomejs/biome && npx biome init` |
| PHPStan | `composer require --dev phpstan/phpstan` |
| Playwright tests | `npm init playwright@latest` (reuse Chromium via `launchOptions.executablePath`) |
| `antislop-pixel` scripts | `pip install --user playwright pillow numpy scipy` |
| graphify index | `graphify extract . --code-only` (other modes call cloud LLMs) |
| Codex | trust the project, else `.codex/config.toml` is ignored |
| Claude Code | approve `.mcp.json` servers once per project |

</details>

Development and releases: [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE): callrules, rules, templates, tests, docs. Skills keep upstream licenses: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Contributions: [CONTRIBUTING.md](CONTRIBUTING.md), [code of conduct](.github/CODE_OF_CONDUCT.md). Vulnerabilities: [SECURITY.md](.github/SECURITY.md).
