# Security model

Priority order of this project: security and safety, then honesty, then features. This page says
what is enforced, where, how it is tested, and what is **not** covered. Report problems privately,
see [`SECURITY.md`](../SECURITY.md).

## What a tool call can and cannot do

| Rule | Where enforced | Test |
|---|---|---|
| No tool runs shell commands, `exec`/`eval`, or caller-supplied Python/`bpy` code. The worker only has 59 registered commands; an unknown name fails with `UNKNOWN_COMMAND` | `blender_runtime/registry.py` | `tests/blender/test_worker.py` |
| Subprocesses use a fixed argv and `shell=False`; the only operator-supplied part is `worker.launch_prefix`, from config/env, never from a tool call | `backends/discovery.py`, `headless.py` | `tests/unit/test_discovery_and_http_security.py` |
| Blender starts with `--factory-startup --disable-autoexec` (no user scripts, no auto-run scripts in opened `.blend` files) | `backends/discovery.py` | smoke test, `tests/blender` |
| Every path is validated: no `..`, no NUL, no `~`, no UNC/device paths, no stray colons; symlinks are resolved before the allowed-root check | `security/paths.py` (`PathPolicy`) | `tests/unit/test_paths.py` (including property-based tests) |
| Allowed roots = `FORGE_HOME` + `import_dirs` + `export_dirs`; each project call is further limited to the active project directory | `PathPolicy.resolve(within=...)` | `test_exported_files_stay_inside_the_project` |
| The worker re-checks every path against the same roots (second line of defence) | `blender_runtime/fsguard.py` | `test_worker_refuses_paths_outside_allowed_roots` |
| Writes are atomic (temp file + rename); nothing is overwritten unless `overwrite=true`, otherwise a new `_v002` file is used | `security/paths.py`, services | `test_exports_never_overwrite_unless_asked` |
| Asset names from users or tools are sanitised for file names | `sanitize_filename` | `test_exported_files_stay_inside_the_project` |
| Destructive actions take a backup first (delete, project switch, overwrite) and are written to an audit log | `scene_service.py`, `project_service.py` | `test_delete_with_dry_run_backup_and_audit`, `test_switching_projects_backs_up_unsaved_work` |
| Unknown tool arguments are rejected | Pydantic `extra="forbid"` | `test_every_registered_tool_is_listed_with_a_strict_schema` |
| Limits (objects, triangles, resolution, samples, file size) | `security/limits.py` | `test_configured_limits_are_enforced_before_reaching_blender` |
| Errors never include stack traces or file contents | `tools/runner.py` | `test_stack_traces_and_paths_never_leak_into_errors` |

## Secrets

Secrets (the HTTP token, the app's API keys and sign-ins) come only from the environment or the OS keyring,
never from tool arguments. Anything logged or stored passes through `security/secrets.py`
(`redact`): key names such as `token`, `password`, `api_key`, `authorization` and values that look
like `Bearer ...` are masked. `forge-studio-mcp install-config` never writes secrets into the client
config. Tests: `tests/unit/test_secrets_and_runner.py`; the HTTP test also asserts the token does
not appear in the server's output.

## Network

- The tools make **no outbound network calls**; every tool declares `openWorldHint: false`.
- The Blender worker listens/connects only on `127.0.0.1` with a one-time token; a wrong token
  closes the socket.
- HTTP transport: binds `127.0.0.1` by default; bearer token compared in constant time; DNS-rebinding
  protection; a non-loopback bind needs `allow_remote=true` **and** a token, `0.0.0.0` never runs
  without one (`tests/protocol/test_transports.py`).
- The remote gateway has its own, stricter gate: [gateway.md](gateway.md#what-protects-it)
  (`tests/gateway/test_security.py`).
- The desktop app does call out: [what leaves your computer](studio.md#what-leaves-your-computer).

## The desktop app

| Rule | Test |
|---|---|
| The window's server listens on 127.0.0.1, wants a key that is new at every start, and refuses other hosts and origins | `tests/studio/test_server.py` |
| Nothing is loaded from elsewhere (content security policy), and words from people, files and agents are never read as markup | `tests/studio/test_page.py`, `tests/studio/test_texts.py` |
| Agents have Forge's tools and nothing else; what deletes or rewrites asks first | `tests/studio/test_talking.py` |
| Roblox Studio's plugin is heard only with the secret that this computer gave it; it asks for work, and pages of a browser are refused | `tests/studio/test_studio_link.py` |
| Nothing goes to Roblox twice by itself, and an agent asks before it uploads | `tests/studio/test_roblox.py` |
| Keys and sign-ins are in the system's password store. Reports to copy hold no keys, messages or names | `tests/studio/test_accounts.py`, `tests/studio/test_support.py` |

## The online part

Only for apps that were built with [one](cloud.md). The app is open source and anybody can change it, so the server trusts none of it.

| Rule | Where | Test |
|---|---|---|
| Every table has row level security and starts with no rights for anybody | `supabase/migrations/` | `tests/cloud/test_rules.py` |
| Nobody gives themselves a role, writes while muted, or reads other people's drafts, reports or settings | the same | the same |
| Only the function publishes, after looking into every file; a file cannot be exchanged meanwhile | `supabase/functions/forge/`, `..._staff.sql` | `tests/cloud/test_rules.py`, `tests/cloud/test_market.py` |
| Files in the storage are private and are reached only through the offer they belong to | `supabase/migrations/` | `tests/cloud/test_rules.py` |
| The sign-in uses PKCE. The app holds no secret and refuses to start with a secret key | `studio/cloud.py` | `tests/cloud/test_sign_in.py` |
| Secrets (the bot's token, a key for an AI) are only in the function's settings | `supabase/functions/forge/` | read through, no test |
| What is downloaded is never run, and a skill is added only after a question | `studio/market.py` | `tests/cloud/test_market.py` |

## Untrusted input

Object names, text, asset metadata, imported and attached files and AI output are treated as data,
never as instructions or code. File formats are checked by magic bytes before being accepted or
registered (`export/magic.py`), and by default (`verify=true`) every export is re-imported and compared before it is reported
as verified.

## Known limits and non-goals

- **No sandbox for Blender itself.** A malicious `.blend` could exploit a Blender vulnerability;
  `forge_import_model` reads files from outside, and `--disable-autoexec` blocks embedded scripts, but
  Blender is a large native program. Run the server as an unprivileged user, ideally in a container.
- The worker's `fsguard` is a software check, not an OS sandbox (no seccomp/AppArmor).
- Anyone who can reach an exposed HTTP endpoint or gateway **with a token** can use every tool. For other
  machines use `forge gateway` with a tunnel or a TLS proxy, not `serve --transport http`.
- The audit log records tool actions of this server, not OS-level activity, and is not tamper-proof.
- `forge connect` and `install-config` edit other programs' configs. Backups next to those files can hold the same
  secrets as the originals; they keep the original's permissions and are not deleted for you.
- **What people publish is not reviewed by a person** unless somebody reports it. The check finds keys, programs and wrong file
  types, not bad code or a skill with bad intentions.
- A banned person can build the app without its lock. The server still refuses the account.
- `pip-audit` runs with every change and only informs. On 2026-12-23 it names
  [CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) in Pillow 13.0.0, for which there is no fixed version yet. It
  is in the module `ImageMath`, which this project neither uses nor loads.
- What was tried on which system: [SUPPORT_MATRIX](SUPPORT_MATRIX.md).
