---
description: When reading or editing code files
scope: glob
globs:
  - "**/*.{ts,tsx,js,jsx,mjs,cjs,vue,svelte,astro,html,css,scss,php,dart,py,go,rs,java,kt,swift,rb,c,h,cpp,cs,sh}"
---

# Change

- Scope = the code the task needs, plus the callers, tests, and fixtures the change breaks. Find them before editing. Bug fix: grep every caller, fix the root cause once in the shared code.
- Follow the existing architecture, style, and patterns. No refactoring, renaming, moving, or formatting outside scope. Problems found outside scope: report in one line, do not fix.
- Smallest complete change; take the first option that works: skip what nobody asked for → reuse code already in the project → standard library or platform → installed dependency → minimal new code. No abstraction, wrapper, option, or "for later" code.
- Never cut: validation at trust boundaries, error handling that prevents data loss, security, accessibility.
- Add imports only for code you add. No added comments, except `shortcut: <limit>, <when to upgrade>` for a known shortcut.
- New non-trivial logic (branch, loop, parser, money, security, new script) gets one small test or assert-based check. Trivial changes need none.

# Validation

- Validate before reporting done, and again after each fix. Use the project's script first (package.json scripts, Makefile, composer scripts, `scripts/`); do not retype its commands inline. No script: the stack's standard checker, if installed in the project, e.g. TS `npx tsc --noEmit`, `npx biome check`; PHP `vendor/bin/phpstan analyse`; Python `ruff check`, `pytest`; Go `go vet ./...`, `go test ./...`; Rust `cargo check`; Dart `dart analyze`, `flutter test`.
- Same failure after 3 fix attempts: stop, report the cause and the options.
- End the summary with one line: what you skipped or did not check (including validation that could not run), and any risk.
