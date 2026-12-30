# Forge Studio, the desktop app

[Em português](pt/README.md)

A window with your 3D scene on the left and a conversation with Claude and ChatGPT on the right. They build with
the same tools every other client uses; you see each step in the scene and decide about the risky ones.

![A village built by two agents, with the conversation beside it](images/studio.jpg)

*Real app, real Blender. The agents' replies in this picture were scripted.*

## Start

```bash
pip install -e ".[studio]"
forge studio               # a window of its own
forge studio --browser     # the web browser instead
forge studio --no-open     # only print the address
```

The first start shows a tour; Settings, Help and updates shows it again.

The app builds in Blender, which is free. If it does not find one, open **3D studio**: on 64-bit Windows and Linux a click
installs Blender 4.5.0 from blender.org (about 400 MB), after comparing it with the checksum published there. It needs no
administrator rights and goes to the folder `blender` in [Forge's home](configuration.md); delete that folder to remove it.
You can also install it yourself (<https://www.blender.org/download/>) or say where it is. Without a system web view the app opens in your browser. It speaks English and Portuguese.

## Sign in

An app that was built for a community asks for a [sign-in with Discord](cloud.md) first. Your picture at the lower left has the
menu to sign out. The app from the source has no sign-in unless you set one up.

With a sign-in comes the [marketplace](market.md), where people offer each other models, sounds, code and skills, and the area
**Moderation** for those who keep it in order.

## Connect your accounts

Open **Accounts**. You can use one, both, or an API key for either.

| Account | How | What it uses |
|---|---|---|
| Claude, your plan | Install [Claude Code](https://code.claude.com/docs/en/overview), run `claude auth login` once, choose **Check again** | Your Claude plan, through Anthropic's own program |
| Claude, an API key | Paste a key from the Claude Console | Billed by use |
| ChatGPT, your plan | **Continue with ChatGPT**, then allow it in the browser | What your ChatGPT plan includes; **Manage usage** opens OpenAI's page |
| ChatGPT, an API key | Paste a key from the OpenAI platform | Billed by use |

**Why Claude needs its own program.** Anthropic [does not let other apps offer a claude.ai login](https://code.claude.com/docs/en/legal-and-compliance).
You sign in to the unmodified Claude Code on your computer and Forge Studio runs it. Forge Studio never sees that sign-in.
The same page has the terms that apply to products that run Claude Code; read it if you distribute your own version of
this app.

The app never changes how you pay by itself: when a plan reaches its limit it stops and says so.

The default Claude model for API keys, `claude-opus-5-6`, needs 30-day data retention in your Anthropic organisation.
Choose another model under Accounts if yours does not allow that.

### When an account does not connect

The card of the account shows how far the way goes: program, sign-in, connection, answer. Being signed in says nothing about
the connection; Claude Code stays signed in while its address points to a program that is switched off.

| What it says | Cause | What to do |
|---|---|---|
| should use the address ... / should go through the proxy ..., but nothing answers there (`ECONNREFUSED`) | A program that routes the requests was installed once and is closed or gone, but its setting is still there. The line below names the variable or the file | **Ignore this setting here** (only inside the app), or open that program, or remove the setting |
| The connection to ... is refused | A firewall, an antivirus or a VPN | Allow Forge Studio, and for Claude also the program Claude Code |
| The address ... was not found | No internet, or a DNS filter | Check the connection |
| The certificate of ... is not accepted | An antivirus or a company network opens the connection | Exclude the address from its HTTPS inspection; check the computer's date |

Claude Code reads its address from `ANTHROPIC_BASE_URL` and the proxies from `HTTPS_PROXY`, `HTTP_PROXY` and `ALL_PROXY`, first
in `~/.claude/settings.json` under `env`, then in the variables of the computer (tried with version 2.1.357).

**Settings, Help and updates** has a report to copy for whoever helps you.

## Who answers

- **Claude** or **ChatGPT**: one agent.
- **Both**: Claude first, then ChatGPT, who sees what Claude did.
- **Team**: one plans, one builds, one reviews. The reviewer looks at renders and either approves or asks for changes; then
  the builder has another round, up to the number you set. **Change the team** decides who does what. If only one account
  is connected, it can have all three roles.
- **Duel**: two to four of your accounts do the same request, one after the other, each from the same start and without seeing what
  the others make. Look at each result, choose **Compare** to see two side by side in 3D, and say who wins: the conversation goes on
  with that result, and the others stay for another look. Journey keeps the score. A duel uses as many answers as it has rivals, and
  each of them gets an equal part of your token limit.

The strip between the scene and the conversation shows the turns: straw for Claude, blue for ChatGPT, violet while it waits
for you.

## How they work

| | What happens |
|---|---|
| **Direct** | They answer once |
| **Ask first** | You get up to four questions with ready answers, then a plan, and nothing is built before your yes. At the end they ask what could be better |
| **Ultra Code** | One divides the work, several do it at the same time, two others check it |
| **Persistent** | You confirm what has to be true, and they work and check until it is. Nobody asks you anything on the way |

**Ask first** and **Persistent** are for one wish: after you send it, the box goes back to **Direct**, because what you write next is
mostly a remark about it. A greeting or a thank you gets one short answer in every way of working, without questions, criteria or tools,
and a question that wants nothing made is only answered.

**Long work goes on by itself.** There is no highest number of steps unless you set one in Settings, Limits; then **Go on** continues
from where it stopped. When a conversation gets too long for a model, a fresh request goes on with the short of it. An agent that does the
same thing again and again is told so, and stopped when that does not help.

**You need not wait for them.** What you send while they work goes in line above the message box, up to 20 requests, and each one begins
when the one before is done, whatever conversation it belongs to. The cross takes one out. When you stop the agents, when one of them
fails, or when the app was closed, the line waits until you choose **Go on**: the next request often builds on the one before.

**An agent sees only the tools that fit.** Forge has 88, and a long list makes a model slow and choose worse. The app picks about 25 by
what your message, the criteria or the task is about, such as those for maps and creatures, and the agent can open more when it needs
them. For a service of your own choice you can give it a few in Settings, Accounts, which suits small models.

Agents may also ask in Direct and Ultra Code when something only you can know would change the result. **Decide for me** leaves it to them,
and so does an answer that you leave empty.

**The wand** beside the send button improves your prompt before anybody works on it. You get a longer text in parts, what was added, and
questions. Edit it, answer, choose **More detail** or write what should be different, as often as you like. Nothing is sent to the
conversation until you choose **Use this one** and send it yourself. Each try is one question to the service that you chose, and counts there.

## ForgeInfinity

Here the services that you connected take turns. When one reaches its limit or does not answer, the next one goes on with the same work:
it reads the conversation and looks at what was already built. The conversation shows who stopped, why, and who went on.

- **How to begin.** Everybody can use it. Choose **ForgeInfinity** at the message box, or **Talk here** in the area.
- **The order.** Drag the services, or use the arrows. The switch takes one out.
- **Money.** Services that are paid by use are off at first. An answer from them costs what they charge.
- **A rest.** A service that ran out is left alone until its limit ends, or for a while when it does not say when. **Try it now** ends the
  rest.
- **No is no.** When a service declines a request because of what it is about, the next one is not asked.

**It uses one account of your own for each service.** Signing in with several accounts of the same service to add up their free limits is
not offered: it goes around the limits, which the terms of [Anthropic](https://www.anthropic.com/legal/aup) and
[OpenAI](https://openai.com/policies/terms-of-use/) forbid, and people can lose the accounts. More services do the same job within the
rules. The limits themselves stay: when all have run out, the area says who is back first.

A service that is not in the list can be added under **Accounts, Your own server** when it speaks OpenAI's format.

## Give them files

Use the **+** at the message box, drop files or a folder on the window, or paste a picture. Up to 60 files go with a message, each
up to 200 MB, up to 2 GB in a conversation. What is in a file decides what it is, not its name.

| File | What the agents get |
|---|---|
| Pictures (PNG, JPEG, WebP, GIF, BMP, TIFF) | The picture itself, at most 1568 pixels wide or high. A moving GIF becomes a sheet of nine moments |
| Videos (MP4, MOV, WebM, MKV, AVI) | Length and size; nine moments on one sheet, or closer ones between two seconds |
| Sounds (WAV, MP3, OGG, FLAC) | Length and, for WAV, how loud it is. **No agent hears it** |
| Text and code | The text, long ones piece by piece |
| Roblox (`.rbxm`, `.rbxl`, `.rbxmx`, `.rbxlx`) | The tree of what is inside, and every script |
| 3D (GLB, glTF, FBX, OBJ, STL, PLY, `.blend`) | Its path; `forge_import_model` brings it into the scene |
| Anything else, PDF included | Only its name and size |

A picture goes along with the three newest messages; after that an agent asks for it again when it needs it. A model that takes no
pictures is told so and works with the words. An agent can also take an attached picture, sound or video into the project.

Choose a file in the conversation to see it, to show it in its folder, to open it with its own program (never programs and scripts)
or to put a 3D model into the scene. The files lie in `FORGE_HOME/studio/files` and go away with the conversation.

## Into Roblox

The area **Roblox** puts maps, scripts, screens and models into the game that is open in Roblox Studio, through a free plugin of our own,
and uploads models, pictures and sounds to your Roblox account. [How to connect both](roblox.md).

## What agents may do

- They have Forge's tools and nothing else: no shell, no files outside Forge's folders and the files you attach, no web.
- Edits that delete or rewrite something ask first. **Allow all edits** lasts for that one message.
- A turn has a limit of tool calls and a run has a limit of tokens; **Stop** ends it at once.
- **Undo** goes back one edit.

## What leaves your computer

Your messages, the files you attach to them, the scene's details and the previews go to the accounts you chose, and only while an agent works. There is no
telemetry. The app also opens a connection to the services of your accounts to see whether they can be reached, and asks GitHub
at each start whether there is a newer version (Settings, Help and updates turns that off). To Roblox goes only what you upload or
let an agent upload, after asking you. Keys and the ChatGPT sign-in are kept in the system's password store (Windows Credential Manager, macOS
Keychain, Secret Service), never in a file. Conversations are stored in `FORGE_HOME/studio`.

The window is served at `127.0.0.1` with a new key at every start, so other computers and other web pages cannot use it.

## Look, and slow computers

**Settings, Look and language** has the themes and these switches:

- **Movement**: the characters at work, the sparks, the glow, and how messages, tabs, areas and new 3D objects arrive. Your system's
  setting for less movement is followed too.
- **Names of the areas**: beside the pictures at the left, in windows at least 1360 pixels wide.
- **Low-power mode**: nothing moves, no glow, and the 3D view has no shadows and fewer pixels. On a computer without a graphics
  card, turning a sphere went from 6 to 60 pictures a second.

## Settings

`[studio]` in `forge.toml`; every setting is also an environment variable ([list](env-vars.md)).

| Setting | Default | Meaning |
|---|---|---|
| `port` | `0` | Port on 127.0.0.1; 0 takes a free one |
| `profile` | | Always the same tools for the agents ([profiles](tool-profiles.md)); empty: those that fit the request |
| `max_steps` | | Tool calls in one turn; empty: no limit |
| `max_tokens_per_run` | `2000000` | Tokens after which a run stops |
| `claude_path` | | The `claude` program, when it is not found |
| `roblox_client` | | The public id for ["Sign in with Roblox"](roblox.md#for-the-owner-of-a-build-sign-in-with-roblox); empty: only keys |
| `cloud_url`, `cloud_key` | | The Supabase project for the [sign-in with Discord](cloud.md); empty: no sign-in |

## Not tried

The app was tested against stand-ins of the AI services, Supabase and Discord, because the project has no accounts to test with: see the
[support matrix](SUPPORT_MATRIX.md#forge-studio).
