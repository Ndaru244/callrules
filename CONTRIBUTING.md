# Contributing

Issues and pull requests are accepted. This repository is the source installed into other projects. Generated files and personal settings are not part of it.

## Scope

- Default behavior: `templates/`, `manifest.toml`. Personal name, language, private paths, profile changes: `local/` (gitignored). Keys: README.
- Do not edit `templates/*/skills/vendor/` or `kits/`. Vendored skills: `callrules vendor update <pack> -y`. Kits: `callrules kit build all`.
- New rule, skill, profile, MCP server: `callrules rule new`, `skill new`, `profile new --global`, `mcp add --global` (preview, `-y` writes), or by hand per `templates/README.md`.
- `40-versioning` applies to this checkout only.

## Pull requests

- `master` accepts squash merges. Required checks: Linux (Python 3.11, 3.12, 3.13), Windows smoke test.
- Changes only to `README.md`, `CHANGELOG.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `docs/` run the checks without the test suite. Other files run the suite.
- CI runs ruff, `doctor`, `kit build`, tests (Linux), smoke test (Windows). macOS runs on `master` or manually; a missing runner does not fail the run.
- New generator behavior needs a test in `tests/`.

Before opening a pull request (Python 3.11+):

```bash
callrules doctor                          # must print OK
callrules kit build all -y
python3 -m unittest discover -s tests     # end-to-end tests in temp folders
```

## Releases

Version rules: `templates/default/rules/40-versioning.md`. `VERSION` in `bin/callruleslib/paths.py`, the changelog heading, and the git tag must match.

1. On `master`: set `VERSION`, add version and date to `CHANGELOG.md`.
2. Run the checks above. `callrules --version` must match the heading.
3. Commit, then tag: `git tag -a vX.Y.Z -m "callrules X.Y.Z"`.
