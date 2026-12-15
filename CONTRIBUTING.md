# Contributing

Issues and pull requests are welcome. This repository is the source that `callrules` installs into other projects. Generated files and personal settings are not part of that source.

## What to change

- Default behavior lives in `templates/` and `manifest.toml`. Personal name, language, private paths, and profile changes stay in `local/` (gitignored): `local/config.toml` and `local/profiles/`. README lists the keys.
- Do not edit any `templates/*/skills/vendor/` folder or `kits/`. Change a vendored skill with `callrules vendor update <pack> -y`. Rebuild kits with `callrules kit build all`.
- A new rule, skill, profile, or MCP server in this repo goes through `callrules rule new`, `skill new`, `profile new --global`, or `mcp add --global` (each previews; `-y` writes), or by hand as `templates/README.md` describes.
- `40-versioning` applies only to this checkout. Do not treat it as a rule for other projects.

## Pull requests

`master` accepts squash merges. Open a pull request. The required checks are Linux (Python 3.11, 3.12, and 3.13) and the Windows smoke test.

A pull request that only changes `README.md`, `CHANGELOG.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, or `docs/` still runs those checks, and they finish without the test suite. Any other file runs the suite.

Before you open the request, with Python 3.11+:

```bash
callrules doctor                          # must print OK
callrules kit build all
python3 -m unittest discover -s tests     # end-to-end tests in temp folders
```

CI runs ruff, `doctor`, `kit build`, and the tests on Linux (Python 3.11-3.13), plus a Windows smoke test. macOS runs only on `master` or by hand, and does not fail the run if the runner is missing. New generator behavior gets a test in `tests/`.

## Releases

Version rules: `templates/default/rules/40-versioning.mdc`. `VERSION` in `bin/callruleslib/paths.py`, the changelog heading, and the git tag stay in step.

1. On `master`, set `VERSION` and add the version and date to `CHANGELOG.md`.
2. Run the checks above; `callrules --version` must match the heading.
3. Commit, then tag: `git tag -a v0.4.0 -m "callrules 0.4.0"`.
