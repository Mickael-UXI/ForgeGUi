# Security policy

## Reporting a vulnerability

Please **do not open a public issue** for a security problem. Use the private vulnerability reporting of the
[downloads page](https://github.com/Mickael-UXI/ForgeStudio/security) (Security tab, "Report a vulnerability"). Include the version
(`forge-studio-mcp --version`), the platform, the steps to reproduce and the impact you expect.

You can expect an acknowledgement within a few days and a fix or mitigation plan after triage. The
program carries no warranty (see `LICENSE`).

## Scope

In scope: path validation bypass, anything that lets a tool call run commands or code, secret
leakage in logs/errors/database, HTTP authentication or bind bypass, data loss from a tool that
promises backups.

Out of scope: vulnerabilities in Blender, Python or the MCP SDK themselves (report them upstream),
and attacks that need an attacker who already has your user account or the HTTP token.

## Supported versions

Only the latest release receives fixes while the project is in alpha.

## What the project already does and does not do

See [`docs/security.md`](docs/security.md) for the enforced rules, the tests that cover them and the
known limits (for example, there is no OS-level sandbox around Blender).
