---
name: forge-connect-any-ai
description: Connects Forge to another AI program and finds out why a connection fails. Use when someone wants Forge inside Claude Desktop, Claude Code, Codex, Gemini CLI, VS Code, Cursor or ChatGPT, mentions MCP, stdio, a gateway or a tunnel, or says that the tools do not show up. Do not use for the accounts inside Forge Studio or for modelling.
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: connect
---

# Connecting other AI programs

Programs on the same computer start Forge by themselves. Programs on the web need an address on the internet, and that is a decision with risks.

## Procedure

1. Where does the AI program run? On this computer: step 2. On the web, such as ChatGPT: step 5.
2. The person runs `forge clients` to see what was found, then `forge connect NAME`. It shows the change first, keeps a copy and asks.
3. Restart the program completely. Then ask it to run `forge_server_info`.
4. Too many tools for the program? `--profile core`, `modeling`, `game`, `scene` or `full`. Hidden tools stay reachable through `forge_search_tools`.
5. Web: `forge gateway start --oauth --tunnel NAME --expose` opens a public address. Say first what that means: whoever has the login code can
   use Forge on this computer while it runs. The person decides and types it.
6. End it with Ctrl-C or `forge gateway stop`. Say that too.

## Which way

| Program | Way |
|---|---|
| Claude Desktop, Claude Code, Codex, Gemini CLI, VS Code | `forge connect NAME` |
| Cursor, Windsurf | `forge connect NAME --allow-unverified`; nobody tried it with the real program |
| Another program with MCP | `forge connect generic --print`, paste by hand |
| ChatGPT | Gateway with login; not tried with ChatGPT itself |

## When it does not work

| Sign | Do |
|---|---|
| Tools missing | Quit the program fully, not only its window. Then `forge clients --verify` |
| "Command not found" | Forge moved. Run `forge connect` again |
| 401 | Token or login code is wrong or was renewed |
| 421 or 400 | Wrong address; the server accepts only the names it was started with |
| Tools show, but fail | `forge doctor`: usually Blender is missing |

## A run that works

What to call once the other program is connected, to prove that it works:

```json
[
  {"tool": "forge_server_info", "arguments": {}},
  {"tool": "forge_describe_capabilities", "arguments": {}},
  {"tool": "forge_search_tools", "arguments": {"query": "make a character"}}
]
```

## Done means

- The other program called `forge_server_info` and got an answer.
- The person knows which file was changed and how to undo it: `forge disconnect NAME`.
- An open gateway is closed, or the person wants it open and knows the command that closes it.

## Do not

- Do not edit configuration files by hand when `forge connect` can do it.
- Do not ask for tokens, codes or passwords, and do not repeat one that you see.
- Do not open a public address yourself. The person starts it.
- Do not say that a client works when only its format was checked.

## Examples

**"Use Forge in Claude Desktop."** `forge connect claude-desktop`, confirm, quit and open again, `forge_server_info`.

**"From ChatGPT."** Explain the public address, let the person decide, then the gateway with login. Say that it was not tried with ChatGPT.

**No tools after connecting.** The program was only minimised. Quit it from the system tray, open it, ask again.

## Changes

- 1.0.0: first version.
