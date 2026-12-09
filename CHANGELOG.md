# Changelog

## Unreleased

- Updated the README with a multi-agent quick start, migration preview, and
  guidance for projects that already have an `AGENTS.md`.
- Use the repository's default `callrules` directory in examples. The CLI
  detects its checkout even when launched through a symlink.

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
