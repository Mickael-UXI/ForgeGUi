# The marketplace, and keeping it in order

People who sign in to the same community can offer each other models, sounds, effects, code, skills, prompts, notes, MCP servers and
addresses of services. Everything is free; the app handles no money. It needs the [online part](cloud.md); without it the area only
says so.

![The marketplace](images/market.jpg)

*Real app and database with invented people. The models were made with Forge's tools.*

## Find and take

Choose a kind at the left, search by words, or click a tag. Every card shows its licence. On the page of an offer:

| Button | What it does |
|---|---|
| **Download** | Puts the files, the text and a note with author and licence into a folder of `FORGE_HOME/downloads`. Nothing is run |
| **Put it into the scene** | Downloads a 3D model and imports it |
| **Put it into the message** | Writes a prompt into the message box, where you can read it before you send it |
| **Add to my skills** | Shows who wrote the skill, asks, and adds it. A skill tells your agents what to do, so read it first |
| **Like**, **Save**, **Report** | Saved offers stand under **Saved by you** |

What other people offer was not checked by anybody unless a moderator looked at it. The check below finds keys, programs and wrong
file types; it does not find bad code.

## Offer something

**Offer something** asks for a name, a sentence, a licence and files or a text. A draft is seen by you alone.

| Kind | Files |
|---|---|
| 3D model | `.glb .gltf .fbx .obj .stl .zip`. Textures belong inside the GLB or into a zip |
| Sound | `.wav .mp3 .ogg .flac` |
| Sprites and effects | `.png .webp .gif .mp4 .webm .json .zip` |
| Code | `.lua .luau .py .js .ts .cs .gd .glsl .txt .md .json .zip`, or a text |
| Skill | A text, `.md`, `.skill` or `.zip` |
| Prompt, notes | A text, `.md`, `.txt` or `.zip` |
| MCP server | A text, `.json`, `.md` or `.zip`, and an address |
| Service with an API | Only its `https` address |

Pictures and videos for the page can be added to every kind.

**Publish** lets the server look into every file. It refuses:

- a file that is not what its name says, or did not arrive completely;
- keys, passwords and tokens, in texts and in the texts inside a zip;
- zips with programs, other archives, dangerous paths, a password, more than 2,000 files or more text than it can check.

The draft then says what to change. A service with an API waits until a moderator has opened its address. **Take it offline** makes
a draft again.

Licences: CC0, CC BY, CC BY-SA, CC BY-NC, MIT, Apache 2.0, GPL 3.0, or all rights reserved. Offer only what is yours to give.

## Moderators and administrators

The area **Moderation** appears for people with one of these roles:

| | Moderator | Administrator |
|---|---|---|
| Decide about reports, waiting and hidden offers, comments | yes | yes |
| Mute and ban members | yes | yes |
| Mute and ban moderators | no | yes |
| Give and take roles | no | yes |
| Let people use [ForgeInfinity](studio.md#forgeinfinity) | no | yes |
| Change the limits, end old versions of the app | no | yes |

Nobody can mute or ban an administrator or themselves. The first administrator is made by hand
([how](cloud.md#set-it-up-once), step 7).

![The reports, as a moderator sees them](images/moderation.jpg)

- **Muted**: can look, download, like and report, but not publish or comment.
- **Banned**: is signed out and cannot use the app; the offers and comments are not shown.
- Both last a day, a week, a month or until somebody ends them, and the person reads the reason.
- An offer that three people report is hidden until a moderator has decided. The number is one of the limits.
- **What was decided** lists who did what and why. Nobody can change it in the app.

The server applies a decision at once. The app of the person learns it at its next start or within ten minutes; so does somebody who
was made a moderator.

## Limits

Administrators change them in **Moderation, Limits**; they apply to everybody at once.

| Limit | At first |
|---|---|
| Largest file | 25 MB (never more than 50 MB) |
| Files in an offer | 12 |
| Space of a person | 200 MB |
| Reports that hide an offer | 3 |
| Tokens of a person in a day, of everybody in a day, in an answer; questions in a minute | 100,000; 2,000,000; 8,000; 6 |

The last row is about an AI that the owner of the server pays for. It is off until its secrets are set:
`AI_BASE_URL`, `AI_API_KEY` and `AI_MODELS` (names with commas between them) for a service that speaks OpenAI's format.

## Old versions

Under the limits, **Old versions** says which version of the app is the oldest that still works. At first every version works.

1. Publish the new version on GitHub, install it yourself, and see that it works.
2. Choose **Only the newest**, or write a version such as `0.2.0` and choose **Require this version**.
3. An older app that is open says that it works until it is closed. At its next start it shows only a page that asks for the update, with a
   button to the download. Projects, conversations and settings stay on the computer.

The app looks at each start and every ten minutes, and remembers the answer, so going offline does not bring an old version back. It
refuses a version that is newer than your own or that is not published, because then nobody could get in. **Let every version work** takes
it back. Both stand in **What was decided**.

What it cannot do: stop a version that was built without a sign-in, `forge serve`, or a copy whose code somebody changed. The app is open
source, and the check stands in the app. What people do online is guarded by the server in any version.

## What guards it

Whoever has the app can change it, so nothing depends on it. The rules stand in the database (row level security on every table and on the
storage) and in the function on the server. `tests/cloud` tries to break them: reading other people's drafts, publishing without the
check, exchanging a file while it is checked, giving oneself a role, writing while muted.
