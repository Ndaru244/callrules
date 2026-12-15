# templates

Every rule, skill, and MCP server callrules installs lives here. Edit by hand or with `callrules` commands (same result), then run `callrules doctor`.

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

Where to put something:

| It applies to | Folder |
|---|---|
| every project | `default/` |
| one kind of project (frontend, a stack) | `profiles/<profile>/` |
| nobody by default, opt-in | `extras/` |

Store each item once; a second profile names it in its `profile.toml` instead of copying it.

## How a profile is built

`callrules install <agent> <profile> -y` installs `default/` plus the profile:

1. `default/`, then each profile in `extends`, then the profile itself.
2. From each folder: every `rules/*.mdc`, every registered skill under `skills/`, every `mcp/*.toml`.
3. `profile.toml` adds registered items from other folders by name (`rules`, `skills`, `mcp`).
4. `drop` removes items from the result; `00-main` and `10-dynamic-access` stay.

`callrules profile show <profile>` shows the result. Personal changes go in `local/profiles/<name>/` (gitignored): same layout, merged onto the shared profile of that name, or a profile of your own.

## Add a rule

1. Create `<folder>/rules/NN-name.mdc`:

   ```markdown
   ---
   description: When editing API handlers
   globs: **/api/**/*.ts
   alwaysApply: false
   ---

   # API

   - One instruction per line.
   ```

   Name it `NN-short-name`, one topic per file, under ~40 lines (long how-tos belong in a skill). Numbers order files and show ownership; agents do not interpret them. Pick by folder:

   | Folder | Numbers | Kind |
   |---|---|---|
   | `default/` | 00-29, 40 | 00-09 core (language, output, precedence), 10-19 access (skills, MCP, limits), 20-29 workflow (code, validation) |
   | `profiles/<p>/` | 30-49 | domain rules with `globs`: `30-frontend`, `35-api` |
   | none | 50+ | one project or your own, e.g. 50-79 domain, 90-99 overrides: put it in that project or `local/`; `rule new` refuses it without `--local`, `doctor` warns |

   Keep each number unique across all folders. Use `alwaysApply: true` without `globs` for an always-on rule; each always-on line costs tokens in every conversation.
2. Add the name to the Precedence list in `default/rules/00-main.mdc`, so agents treat it as a shipped rule.

The folder includes it in its profile. `callrules rule new NN-name -d "..." [-g 'glob,...'] [--to <profile>] -y` does both: no `--to` writes to `default/rules/`, one profile to its folder.

## Add a skill

Own skill:

1. Create `<folder>/skills/local/<name>/SKILL.md` with frontmatter `name: <name>` and `description: Use when ...`.
2. Register it in `manifest.toml`:

   ```toml
   [skills.<name>]
   path = "templates/<folder>/skills/local/<name>"
   when = "one-line summary for `callrules skill list`"
   ```

The folder includes it in its profile. `callrules skill new <name> -d "Use when ..." [--to <profile,...>] -y` does both: no `--to` writes to `default/skills/local/`, one profile to its folder, several to `extras/skills/local/` plus the name in each `profile.toml`. The folder name equals `name` in the frontmatter; the `description` ("Use when ...", 40 words or fewer) decides when agents read it.

Third-party skill:

```bash
callrules vendor list
callrules vendor add <repo-url>                          # lists the skills in the repo
callrules vendor add <repo-url> -s <skill> [--pack P] [--ref TAG] [--to <profile,...>] -y
callrules vendor update [pack] -y                        # no pack: shows which have a newer commit
callrules vendor remove <pack|skill> -y
```

- `add` copies the skill and its upstream LICENSE into `extras/skills/vendor/<pack>/`, records repo, commit, and license in `manifest.toml`, and never runs third-party installers. A new pack is in no profile until `--to` or a `profile.toml` names its skills. It warns about a missing LICENSE and descriptions over 45 words.
- To keep a pack inside a profile, `git mv` the folder and update `path` in `manifest.toml`; `update` and `remove` find it in either place.
- `update` copies each skill beside the old one, then swaps; a failed copy leaves the pinned skill. Run `doctor` and `kit build all` after.
- `remove` deletes the folder(s), `[skills.*]`, and the name in every `profile.toml`, and `[vendor.<pack>]` when the pack is empty.
- Never edit files under `vendor/`.

## Add an MCP server

1. Create `<folder>/mcp/<name>.toml`:

   ```toml
   command = "my-server"            # looked up on PATH at install
   args = []
   ```

   or, for a remote server:

   ```toml
   url = "https://example.com/mcp"
   cloud = true                     # doctor and install warn; stays off unless -w <name>
   ```

The folder includes it in its profile; keep at most 2 servers per profile. A cloud server is skipped at install unless named in `-w`. `callrules mcp add <name> (--command CMD | --url URL) --global [--to <profile,...>] -y` writes `extras/mcp/<name>.toml`; `callrules mcp check <name>` tests it. Write `command` as a bare name and `{browser}` for the browser path.

A server name must exist in only one folder. `[mcp.<name>]` in `local/config.toml` overrides it for your machine only.

## Add a profile

1. Copy `profiles/backend-template/` (empty) or `profiles/frontend-template/` (filled) to `profiles/<name>/` (lowercase, hyphens).
2. Replace its `rules/`, `skills/`, `mcp/` with what this kind of project needs.
3. Edit `profile.toml`: `extends` other profiles, list extra items from other folders by name, and `drop` items this profile does not want. `label` is optional; it is generated from the folder name.
4. Check with `callrules profile show <name>` and `callrules doctor`; install with `callrules install <agent> <name> -y`.

`callrules profile new <name> [-e parent] --global -y` writes the skeleton; `profile add|drop <name> <item,...> --global -y` edits the lists.

## Remove

```bash
callrules rule remove 35-api -y       # also removes the name from every profile.toml
callrules skill remove release-notes -y
callrules mcp remove docs --global -y
callrules profile remove go-api --global -y   # refused while another profile extends it or it holds more than profile.toml
```

## New agent

Add it to `AGENTS` in `bin/callruleslib/paths.py`, `plan()` in `bin/callruleslib/install.py`, and `AGENT_INFO` in `bin/callruleslib/kits.py`, then document it in `docs/agents.md`.

## Check

```bash
callrules doctor                              # sources, duplicates, token budget; must print OK
python3 -m unittest discover -s tests         # generator tests
callrules kit build all                       # rebuild kits/
```
