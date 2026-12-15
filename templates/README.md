# templates

Every rule, skill, and MCP server that callrules installs lives here. Edit these files by hand or with the `callrules` commands; both give the same result. Run `./bin/callrules doctor` after any change.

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

Store each item once. When a second profile needs it, reference it by name in that profile's `profile.toml` instead of copying it.

## How a profile is built

`callrules install <agent> <profile> -y` installs `default/` plus the profile:

1. `default/`, then each profile in `extends`, then the profile itself.
2. From each folder: every `rules/*.mdc`, every registered skill under `skills/`, every `mcp/*.toml`.
3. `profile.toml` adds registered items from other folders by name (`rules`, `skills`, `mcp`).
4. `drop` removes items from the result; `00-main` and `10-dynamic-access` stay.

`callrules profile show <profile>` shows the result; `callrules profile list` lists them. Personal changes go in `local/profiles/<name>/` (gitignored): the same layout, merged onto the shared profile with that name, or a profile of your own.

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

   Name it `NN-short-name`, one topic per file. Pick the number by folder (full table: "Rule numbers and skill names" in [`../README.md`](../README.md)):

   | Folder | Numbers | Kind |
   |---|---|---|
   | `default/` | 00-29, 40 | core, access, workflow; always-on or code-file glob |
   | `profiles/<p>/` | 30-49 | domain rules with `globs`, e.g. `30-frontend`, `35-api` |
   | none | 50+ | project-only: put it in that project or `local/`; `new rule` refuses it without `--local`, `doctor` warns |

   Keep each number unique across all folders. Use `alwaysApply: true` without `globs` for an always-on rule.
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

The folder includes it in its profile. `callrules skill new <name> -d "Use when ..." [--to <profile,...>] -y` does both: no `--to` writes to `default/skills/local/`, one profile to its folder, several to `extras/skills/local/` plus the name in each `profile.toml`.

Third-party skill: use `callrules vendor add <repo-url> -s <skill> [--to <profile,...>] -y`. It copies the skill and its LICENSE into `extras/skills/vendor/<pack>/`, pins the commit, and with `--to` names the skill in those `profile.toml` files. Move the pack folder into a profile with `git mv` and update its `path` in `manifest.toml` if it belongs there; `vendor update` and `vendor remove` find it in either place. Never edit files under a `vendor/` folder.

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

The folder includes it in its profile; keep at most 2 servers per profile. A cloud server in a profile is skipped at install unless named in `-w`. `callrules mcp add <name> (--command CMD | --url URL) --global [--to <profile,...>] -y` writes `extras/mcp/<name>.toml`; `callrules mcp check <name>` tests it.

A server name must exist in only one folder. `[mcp.<name>]` in `local/config.toml` overrides a definition for your machine only.

## Add a profile

1. Copy `profiles/backend-template/` (empty) or `profiles/frontend-template/` (filled) to `profiles/<name>/` (lowercase, hyphens).
2. Replace its `rules/`, `skills/`, `mcp/` with what this kind of project needs.
3. Edit `profile.toml`: `extends` other profiles, list extra items from other folders by name, and `drop` items this profile does not want. `label` is optional; it is generated from the folder name.
4. Check with `callrules profile show <name>` and `callrules doctor`; install with `callrules install <agent> <name> -y`.

`callrules profile new <name> [-e parent] --global -y` writes the skeleton; `profile add|drop <name> <item,...> --global -y` edits the lists.

## Check

```bash
./bin/callrules doctor                       # sources, duplicates, token budget
python3 -m unittest discover -s tests        # generator tests
./bin/callrules build                        # rebuild kits/
```
