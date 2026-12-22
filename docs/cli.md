# The `forge` command

`forge` (alias `forgegui`) runs on your own machine: it sets things up, checks the installation,
browses and runs the same tools an AI sees, and starts the MCP server. The older `forge-studio-mcp`
command still works and is what existing client configs call.

```bash
pip install forge-studio-mcp
```

```bash
forge init
```

```bash
forge doctor
```

## Commands

| Command | What it does |
|---|---|
| `forge` | status summary and the suggested next step (with a banner on a colour terminal) |
| `forge init` | first-run setup: data folder, Blender, theme. Shows the plan and asks; `--dry-run`, `--yes` |
| `forge doctor` | checks Python, the MCP SDK, storage, configuration, Blender, a real worker start, PATH and the HTTP port. `--no-worker` is quicker; `--fix` repairs stale settings |
| `forge version` | version; `--verbose` adds libraries, platform and Blender |
| `forge clients` | AI clients: found here, connected, and how well each format is known. `--verify` starts every connected entry |
| `forge connect [CLIENT]...` | adds Forge to a client's configuration ([details](clients/README.md)): `--dry-run`, `--yes`, `--project`, `--print`, `--restore-backup`, `--profile`, `--allow-unverified`, `--no-verify`. `generic` prints snippets |
| `forge disconnect CLIENT` | removes only Forge's entry |
| `forge schema export` | the tools as definitions for APIs without MCP: `--format openai`, `openai-chat`, `gemini`, `anthropic`, `openapi` or `jsonschema`, `--profile`, `--output` ([details](schemas.md)) |
| `forge serve` | runs the MCP server: `--transport stdio` (default) or `http`, `--host`, `--port`, `--profile` ([tool profiles](tool-profiles.md)) |
| `forge studio` | the [desktop app](studio.md): a 3D scene and a conversation with Claude and ChatGPT: `--browser`, `--no-open`, `--port` |
| `forge gateway start` | a URL for clients that need one ([details](gateway.md)): `--expose`, `--tunnel`, `--public-url`, `--host`, `--port`, `--profile`, `--oauth`, `--yes` |
| `forge gateway stop` | stops it and its tunnel |
| `forge gateway status` | whether it runs, where, and which tunnel programs are installed |
| `forge gateway login-code` | a new one-time code for the OAuth login page |
| `forge gateway list-clients` | who has access, and their last call |
| `forge gateway add-client NAME` | a token for one more client |
| `forge gateway rotate-token [NAME]` | a new token; the old one stops working at once |
| `forge gateway remove-client NAME` | takes a client's access away |
| `forge tools list` | every tool with its category and risk; `--category modeling` filters |
| `forge tools search WORDS` | finds tools by what they do |
| `forge tools show TOOL` | description, arguments, defaults and an example |
| `forge call TOOL` | runs one tool (see below) |
| `forge config list` | every setting in effect, secrets hidden, and the layers it came from |
| `forge config get KEY` | one setting |
| `forge config set KEY VALUE` | validates, backs up and writes your config file |
| `forge config unset KEY` | removes a setting, so the default applies again |
| `forge config path` | where your config file is |
| `forge config edit` | opens it in `$VISUAL` / `$EDITOR` and checks it afterwards |
| `forge theme list` | built-in themes and your own |
| `forge theme preview NAME` | shows a theme without choosing it |
| `forge theme set NAME` | makes a theme the default |
| `forge completion show [SHELL]` | prints the completion script (bash, zsh, fish, powershell) |
| `forge completion install [SHELL]` | writes it under `FORGE_HOME/completions` and prints the line to add; your shell startup files are never edited |

### Global options

They go before the command: `forge --plain tools list`.

| Option | Effect |
|---|---|
| `--json` | one JSON document on stdout; also accepted after any command except `serve` and `config edit` |
| `--quiet`, `-q` | only warnings and errors |
| `--plain` | words only: no colour, symbols, boxes or movement (screen readers, logs) |
| `--no-color` | no colour |
| `--no-input` | never ask a question |
| `--theme NAME` | theme for this run |
| `--home DIR`, `--blender-path FILE`, `--log-level LEVEL` | override a setting for this run |

### Running a tool

```bash
forge call create_3d_object -a primitive=cube -a name=Crate --project Demo
```

- Arguments: `-a key=value` (repeatable) or `--args-json '{"key": 1}'` or `--args-json @file.json`.
  A value starting with `[` or `{` is read as JSON; anything else is text that the tool converts.
- **Each call is a separate process with an empty scene.** With `--project NAME` the project is
  opened first and saved after a successful change, so calls can build on each other. Create it once
  with `forge call create_project -a name=Demo`.
- Tools marked `destructive` ask for confirmation. In a script add `--yes`; without it the command
  stops with exit code 4 and nothing happens.
- A tool that starts a background job is waited for, because the job ends with the process.

## JSON output

```json
{"schema": 1, "ok": true, "command": "tools list", "data": {}, "warnings": [], "error": null}
```

`error` is `null` or `{"code", "message", "hint", "details"}`. `schema` changes only when a field
is removed or changes meaning. Nothing else is written to stdout; logs go to stderr. Values that look
like secrets are replaced by `***redacted***`, except in the `forge gateway` commands that show a new token or login code once.

## Exit codes

| Code | Name | Meaning |
|---|---|---|
| 0 | `ok` | The command did what was asked. |
| 1 | `failed` | The operation ran and failed (see the error message). |
| 2 | `usage` | Invalid arguments or options. |
| 3 | `unavailable` | A required program or optional extra is missing. |
| 4 | `refused` | A confirmation or opt-in flag was needed and was not given. |
| 5 | `not-found` | The named tool, client, theme or file does not exist. |
| 130 | `interrupted` | Stopped with Ctrl-C. |

## Terminal behaviour

- Colour follows the terminal, `NO_COLOR` (always wins), `FORCE_COLOR` and `TERM=dumb`.
- Symbols fall back to words (`OK`, `WARN`, `FAIL`) when the terminal cannot show them. Set
  `forge config set cli.unicode never` or `always` to decide yourself.
- The banner appears only on an interactive colour terminal, never in CI. Turn it off with
  `forge config set cli.banner false`.
- `FORGE_REDUCED_MOTION=1` disables progress animation.
- `forge` never asks a question when stdin or stdout is not a terminal.

## Themes

Built in: `forge-dark` (default), `forge-light`, `high-contrast`, `colorblind-safe`, `mono`. Text
colours are tested against each theme's background for a contrast of at least 4.5:1 (7:1 for
`high-contrast`). Add your own as `FORGE_HOME/themes/my-theme.toml`:

```toml
name = "my-theme"
description = "Mine"
background = "#101010"                # the terminal background you designed it for
gradient = ["#00c2ff", "#7a5cff"]     # banner colours, may be empty

[styles]                              # all eight are required; Rich style syntax
accent = "bold #00c2ff"
ok = "#4cd98f"
warn = "#ffcc4d"
error = "bold #ff6b6b"
muted = "#98a0ae"
heading = "bold #ffffff"
border = "#6b7486"
key = "#7cc4ff"
```

`forge theme list` explains why a file could not be loaded.

## Files the command writes

| File | When |
|---|---|
| your `forge.toml` (`forge config path`) | `init`, `config set/unset/edit`, `theme set`, `doctor --fix`. A `forge.toml.bak-<time>` copy is made first; comments in the file are not kept |
| `FORGE_HOME/...` | tools, projects, `completion install`, `connect` (`clients.json`, a list of what was connected) |
| an AI client's configuration | `connect` and `disconnect`, after showing the difference ([details](clients/README.md)) |

Secrets are refused by `config set`; use `FORGE_HTTP_TOKEN` in the environment.
