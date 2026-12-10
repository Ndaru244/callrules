# Security policy

callrules writes files into a project and records what it installed in `.callrules.lock`. It does not run a network service.

## Supported versions

| Version | Supported |
|---|---|
| 0.2.x | yes |
| older | no |

## Reporting a vulnerability

Report a vulnerability through [GitHub private security advisories](https://github.com/Ndaru244/callrules/security/advisories/new).

Please include the callrules version (`callrules --version`), the command you ran, and what was written that should not have been. Do not open a public issue for a report that includes secrets, private paths, or a way to overwrite files outside the project.
