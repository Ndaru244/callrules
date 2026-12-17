# templates

Rules, skills, and MCP servers installed by callrules. Edit by hand or with `callrules` commands (same result), then run `callrules doctor`.

## Layout

```
templates/
├── default/                     inherited by every profile
│   ├── rules/                   00-main, 10-dynamic-access, 20-coding, 40-versioning
│   ├── skills/local/            find-skills, systematic-debugging, git-commit
│   ├── mcp/                     codebase-memory-mcp.toml
│   └── files/indexignore        installed as .cbmignore and .graphifyignore
├── profiles/
│   ├── frontend-template/       web UI work
│   │   ├── profile.toml
│   │   ├── rules/               30-frontend
│   │   ├── skills/vendor/       anti-slop, taste-skill, playwright-cli
│   │   └── mcp/                 playwright.toml
│   └── backend-template/        APIs, services, databases (profile.toml only; add your own items)
└── extras/                      available, installed only on request (-w)
    ├── skills/vendor/           awesome-agent-skills (test-quality, accessibility), ponytail
    └── mcp/                     context7.toml (cloud)
```

Placement:

| It applies to | Folder |
|---|---|
| every project | `default/` |
| one kind of project (frontend, a stack) | `profiles/<profile>/` |
| nobody by default, opt-in | `extras/` |

Store each item once. Another profile names it in its `profile.toml`.

## Profile resolution

`callrules install <agent> <profile> -y` installs `default/` plus the profile:

1. `default/`, then each profile in `extends`, then the profile.
2. From each folder: every `rules/*.md` (legacy `*.mdc` is read), every registered skill under `skills/`, every `mcp/*.toml`.
3. `profile.toml` adds registered items from other folders by name (`rules`, `skills`, `mcp`).
4. `drop` removes items from the result. `00-main` and `10-dynamic-access` stay.

`callrules profile show <profile>` prints the result. Personal changes: `local/profiles/<name>/` (gitignored), same layout, merged onto the shared profile of that name or a profile of your own.

## Add a rule

1. Create `<folder>/rules/NN-name.md`:

   ```markdown
   ---
   description: When editing API handlers
   scope: glob
   globs:
     - "**/api/**/*.{ts,tsx}"
   ---

   # API

   - One instruction per line.
   ```

   | Field | Value |
   |---|---|
   | `description` | one line, plain text |
   | `scope` | `always` or `glob`; `always` takes no `globs` |
   | `globs` | YAML list; `{a,b}` allowed |

   The source format is agent-neutral. Each agent file is generated from it:

   | Agent | Output |
   |---|---|
   | Cursor | `.cursor/rules/NN-name.mdc`: `globs:` comma-joined (braces expanded), `alwaysApply:` |
   | Claude | `.claude/rules/NN-name.md`: `paths:` list |
   | Antigravity | `.agents/rules/NN-name.md`: `trigger: glob`, `globs:` |
   | Copilot | `.github/instructions/NN-name.instructions.md`: `applyTo:` |
   | Codex, Gemini, generic, or any multi-agent install | section in `AGENTS.md`, heading `# NN-name (conditional): ...` with globs |

   Legacy `.mdc` files with `alwaysApply:` and comma-separated `globs:` are still read; `doctor` warns.

   Naming: `NN-short-name`, one topic per file, under about 40 lines. Long how-tos belong in a skill. Numbers order files and show ownership; agents do not interpret them.

   | Folder | Numbers | Kind |
   |---|---|---|
   | `default/` | 00-29, 40 | 00-09 core (language, output, precedence), 10-19 access (skills, MCP, limits), 20-29 workflow (code, validation) |
   | `profiles/<p>/` | 30-49 | domain rules with `globs`: `30-frontend`, `35-api` |
   | none | 50+ | one project or own setup (50-79 domain, 90-99 overrides): create in that project or `local/`. `rule new` refuses without `--local`; `doctor` warns |

   Numbers are unique across folders. Always-on lines cost tokens in every conversation.
2. Add the name to the Precedence list in `default/rules/00-main.md`. `rule new` does this.

`callrules rule new NN-name -d "..." [-g 'glob,...'] [--to <profile>] -y` does both: no `--to` writes to `default/rules/`, one profile to its folder.

## Add a skill

Own skill:

1. Create `<folder>/skills/local/<name>/SKILL.md` with `name: <name>` and `description: Use when ...`.
2. Register it in `manifest.toml`:

   ```toml
   [skills.<name>]
   path = "templates/<folder>/skills/local/<name>"
   when = "one-line summary for `callrules skill list`"
   ```

`callrules skill new <name> -d "Use when ..." [--to <profile,...>] -y` does both: no `--to` writes to `default/skills/local/`, one profile to its folder, several to `extras/skills/local/` plus the name in each `profile.toml`. Folder name equals `name`. `description` ("Use when ...", at most 40 words) decides when agents read the skill.

Third-party skill:

```bash
callrules vendor list
callrules vendor add <repo-url>                          # lists skills in the repo
callrules vendor add <repo-url> -s <skill> [--pack P] [--ref TAG] [--to <profile,...>] -y
callrules vendor update [pack] -y                        # no pack: shows packs with a newer commit
callrules vendor remove <pack|skill> -y
```

- `add` copies the skill and upstream LICENSE to `extras/skills/vendor/<pack>/`, records repo, commit, license in `manifest.toml`, and runs no third-party installer. A new pack is in no profile until `--to` or a `profile.toml` names its skills. Warns on a missing LICENSE and descriptions over 45 words.
- To keep a pack inside a profile: `git mv` the folder and update `path` in `manifest.toml`.
- `update` copies each skill beside the old one, then swaps. A failed copy keeps the pinned skill. Run `doctor` and `kit build all -y` after.
- `remove` deletes the folders, `[skills.*]`, the name in every `profile.toml`, and `[vendor.<pack>]` when the pack is empty.
- Never edit files under `vendor/`.

## Add an MCP server

Create `<folder>/mcp/<name>.toml`:

```toml
command = "my-server"            # looked up on PATH at install
args = []
```

Remote server:

```toml
url = "https://example.com/mcp"
cloud = true                     # doctor and install warn; off unless -w <name>
```

- At most 2 servers per profile. A cloud server is skipped unless named in `-w`.
- `callrules mcp add <name> (--command CMD | --url URL) --global [--to <profile,...>] -y` writes `extras/mcp/<name>.toml`. `callrules mcp check <name>` tests it.
- Write `command` as a bare name and `{browser}` for the browser path.
- A server name exists in one folder only. `[mcp.<name>]` in `local/config.toml` overrides it on one machine.

## Add a profile

1. Copy `profiles/backend-template/` (empty) or `profiles/frontend-template/` (filled) to `profiles/<name>/` (lowercase, hyphens).
2. Replace its `rules/`, `skills/`, `mcp/` with the items the project type needs.
3. Edit `profile.toml`: `extends` other profiles, list items from other folders by name, `drop` unwanted items. `label` is optional.
4. Check: `callrules profile show <name>`, `callrules doctor`. Install: `callrules install <agent> <name> -y`.

`callrules profile new <name> [-e parent] --global -y` writes the skeleton. `profile add|drop <name> <item,...> --global -y` edits the lists.

## Remove

```bash
callrules rule remove 35-api -y               # also removes the name from every profile.toml
callrules skill remove release-notes -y
callrules mcp remove docs --global -y
callrules profile remove go-api --global -y   # refused while another profile extends it or it holds more than profile.toml
```

## New agent

Add it to `AGENTS` in `bin/callruleslib/paths.py`, `plan()` in `bin/callruleslib/install.py`, `AGENT_INFO` in `bin/callruleslib/kits.py`. Document it in `docs/agents.md`. Agent-specific rule output belongs in its own module (see `bin/callruleslib/cursor.py`).

## Check

```bash
callrules doctor                              # sources, duplicates, token budget; must print OK
python3 -m unittest discover -s tests         # generator tests
callrules kit build all -y                    # rebuild kits/
```
