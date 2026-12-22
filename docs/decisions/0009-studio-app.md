# ADR 0009: Forge Studio, a desktop app for two vendors' agents

- Status: accepted (2026-12-22)
- Deciders: project maintainers

## Context

People who do not use a terminal need a place to see the scene, talk to Claude and ChatGPT, use the plans they already
pay for, and let the two work together. The hub specification planned a terminal agent loop (section 5.5); this app
contains that loop and comes first.

## Decisions

1. **A local web page in a native window.** Python serves it on `127.0.0.1`; `pywebview` shows it with the system's web
   view, or the browser does. One code base, three systems, no Electron and no second runtime. The page has no build step
   and loads nothing from the internet; three.js and the typeface are in the package.
2. **Accounts follow each vendor's rules.** Claude plans go through the unmodified Claude Code program, because Anthropic does
   not allow other apps to offer claude.ai login. ChatGPT plans use OpenAI's "Sign in with ChatGPT" (authorization code with
   PKCE, a loopback address, verified ID token). API keys are the other way for both. A billing path is never changed
   without the user.
3. **Secrets only in the system's password store.** Where there is none, the app refuses to save instead of writing a file.
4. **One toolbox and one gate.** Every engine calls the same runner as MCP clients do. Tools marked destructive wait for
   the user, whichever agent or engine asks. Claude Code gets the tools through a loopback MCP door whose password lives for
   one turn; its own tools are off.
5. **Turns are stateless.** Each agent gets the conversation as text, including what the other agent did. That is what makes
   it possible to mix vendors: neither can read the other's internal state. The cost is more input tokens.
6. **A team is three roles, not a framework.** Plan, build, review; the reviewer ends with a fixed verdict line, and an
   unclear verdict stops the run rather than looping. Rounds, steps and tokens are bounded.
7. **One run at a time**, because there is one scene.

## Security

Every request needs the cookie that the one-time address sets; `Host` is checked, writes need our `Origin`, and the content
security policy allows only our own files. Text from models, tools and file names is inserted as text, never as HTML. The only
program a user can point the app to is one named `blender…` that answers as Blender.

## Design

The scene is the lit part of the room: a studio stage in pale steel, everything else in graphite. Colours are the temper
colours of steel and each has one meaning: straw is Claude, blue is ChatGPT, violet is a decision of the user, and a hot red is
a failure. One typeface, Archivo, makes the hierarchy with its width. The strip between stage and conversation, which shows
the turns of a run, is the only decorative idea, and it carries information. Vendor logos are not used, except the one
OpenAI requires on its sign-in button.

## Consequences

- `forge studio` needs the `studio` extra; the core stays small.
- The appearance depends on the system's web view; an old one may lack a feature the page uses.
- The vendors' services can only be verified by someone with accounts. Until then the matrix says so.
