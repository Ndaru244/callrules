# Contributing

Issues and pull requests are welcome. This repository is the source that `callrules` installs into other projects. Generated files and personal settings are not part of that source.

## What to change

- Default behavior lives in `rules/` and `manifest.toml`. Personal name, language, and private paths stay in `local.toml` (gitignored). See `local.example.toml`.
- Do not edit `skills/vendor/` or `kits/`. Change a vendored skill with `callrules vendor update`. Rebuild kits with `callrules build`.
- A new rule or skill in this repo goes through `callrules new`, not a hand-written manifest entry.
- `40-versioning` applies only to this checkout. Do not treat it as a rule for other projects.

## Pull requests

`master` accepts squash merges. Open a pull request. The required checks are Linux (Python 3.11, 3.12, and 3.13) and the Windows smoke test.

A pull request that only changes `README.md`, `CHANGELOG.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, or `docs/` still runs those checks, and they finish without the test suite. Any other file runs the suite.

Before you open the request, from a checkout with Python 3.11+:

```bash
callrules doctor
callrules build
python3 -m unittest discover -s tests
```

`callrules doctor` must print `OK`.

## Releases

Version bumps follow `rules/40-versioning.mdc`. `VERSION` in `bin/callruleslib/paths.py`, the changelog heading, and the git tag stay in step. Tag from `master` after the pull request is merged.
