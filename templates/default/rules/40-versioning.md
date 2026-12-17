---
description: When changing the callrules generator
scope: glob
globs:
  - "bin/callrules"
  - "bin/callruleslib/**/*.py"
checkoutOnly: true
---

# Versioning

- The callrules checkout only.
- Record behavior a user can see under `## Unreleased` in `CHANGELOG.md`. Skip a comment, a test, or generated `kits/`.
- Leave `VERSION` unchanged until a release. A release writes the same number in `bin/callruleslib/paths.py`, the heading `## X.Y.Z — YYYY-MM-DD`, and annotated tag `vX.Y.Z` on `master`.
- On 0.x, a feature or a breaking change bumps the minor number, a fix bumps the patch number.
- Tag after `doctor`, `build`, and the tests pass, and `callrules --version` matches the heading.
