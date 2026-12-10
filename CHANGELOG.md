# Changelog

## Unreleased

## 0.2.1 — 2026-12-10

- Added a code of conduct, contributing guide, security policy, and issue and pull request templates.
- A pull request that only changes the README, changelog, license, or `docs/` still runs the required checks, and those checks finish without the test suite.

## 0.2.0 — 2026-12-10

The first install into a project now previews until `--apply`. A project that
already has `.callrules.lock` still updates when you run `callrules` again.
Switching agents removes unedited managed files and keeps your edits.

- Added `uninstall` (dry-run until `--apply`): removes unedited managed files
  and tracked MCP servers, keeps edits, and deletes the lock.
- `vendor add` writes paths into `manifest.toml` as escaped TOML, so a Windows path does not break the file.
- `vendor update` replaces a skill folder only after the new copy is complete.
  `vendor remove` and `new remove` drop a pack, rule, or skill and its manifest
  or `local.toml` entry.
- `migrate` dry-run prints a short unified diff for text updates.
- `build` ignores `local.toml` so kits stay generic. `build --local` keeps
  personal overrides on your machine.
- A bare agent name is never treated as the project folder, even when a folder
  with that name exists.
- Rule `40-versioning` applies only in this checkout and is not installed into
  other projects. UI rules no longer load on plain `.ts` or `.js` files.
- Always-on rules can read the files a question needs, show the changed section
  of a code edit, and put validation or risk on the evidence line.
- The generator lives in `bin/callruleslib/`. Tests are split by area under `tests/`.
- CI runs once for a pull request. macOS is not part of that run; it runs on `master` or a manual workflow run and does not fail the build.
- README examples use this repository's `callrules` directory. The CLI still
  finds that checkout when the command is a symlink.

## 0.1.0 — 2026-12-09

First versioned release. Includes the CLI for installing, inspecting, and
migrating rules, skills, and MCP configuration across supported agents, as
well as starter kits and commands for maintaining local and vendored skills.

- Added `callrules --version`.
- Codex MCP migrations preserve adjacent TOML tables, including indented
  headers. If an edit cannot be applied safely, the file is left untouched.
- Switching from a shared Cursor and Claude installation to Claude alone
  replaces managed skill links with local copies.
- Cleanup preserves user directories and directory symlinks.
- Remote MCP servers work with `--agents all` and kit builds. The Generic
  agent skips MCP configuration.
