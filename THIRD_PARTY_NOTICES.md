# Third-party notices

The MIT license in [`LICENSE`](LICENSE) covers `bin/`, `templates/` (except the `skills/` folders listed below), `tests/`, `docs/`, and the documentation. The skills below come from other projects and keep their own licenses; each folder contains the upstream license text.

## Adapted skills (`templates/default/skills/local/`)

| Skill | Upstream | License | Changes |
|---|---|---|---|
| `systematic-debugging` | [obra/superpowers](https://github.com/obra/superpowers) (`skills/systematic-debugging`) | MIT, Copyright (c) 2025 Jesse Vincent | Condensed; references to other superpowers skills removed |
| `find-skills` | [vercel-labs/skills](https://github.com/vercel-labs/skills) (`skills/find-skills`) | MIT, Copyright (c) 2026 Vercel, Inc. | Narrower trigger; installs project-level only after approval |
| `git-commit` | [github/awesome-copilot](https://github.com/github/awesome-copilot) (`skills/git-commit`) | MIT, Copyright GitHub, Inc. | Shorter description |

## Vendored skills (`templates/*/skills/vendor/` and `templates/profiles/<profile>/skills/vendor/`, unmodified, pinned in `manifest.toml`)

| Pack | Upstream | License |
|---|---|---|
| `ponytail` | [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) | MIT |
| `anti-slop` | [miqdadbadjuber/anti-slop](https://github.com/miqdadbadjuber/anti-slop) | MIT (parts: see `LICENSE-web-quality-skills`) |
| `taste-skill` | [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | MIT |
| `playwright-cli` | [microsoft/playwright-cli](https://github.com/microsoft/playwright-cli) | Apache-2.0 |
| `awesome-agent-skills` | [danielteles/awesome-agent-skills](https://github.com/danielteles/awesome-agent-skills) | CC-BY-4.0 |

Vendored skills may have their `description` shortened at install time through `manifest.toml`; the files under those `vendor/` folders are not edited. `callrules vendor add` copies the upstream license into the pack folder and records the commit.
