# Into Roblox

[Em português](pt/README.md#mandar-para-o-roblox)

The area **Roblox** of the app has two ways into a game, and they are independent of each other:

| Way | What it is for | What it needs |
|---|---|---|
| The cable | Maps, scripts, screens and parts go straight into the game that is open in Roblox Studio | Our free plugin, Windows or macOS |
| Your account | Models, pictures and sounds are uploaded and get an id that works in all of your games | A sign-in with Roblox, or an API key of your own |

A 3D model takes both: it is uploaded first and then put in front of the camera, because Roblox takes meshes only through an account.

> Tested against stand-ins only, because the project has neither Roblox Studio nor a Roblox account to test with. The plugin's code runs in
> [Lune](https://github.com/lune-org/lune) in the tests. If something behaves differently in the real Studio, please open an issue.

## The cable: a plugin of our own

1. Open the area **Roblox** and choose **Install the plugin**. It is one file, `ForgeStudio.rbxmx`, in the folder where Roblox Studio looks
   for plugins (`%LOCALAPPDATA%\Roblox\Plugins` on Windows, `~/Documents/Roblox/Plugins` on macOS).
2. Close Roblox Studio if it is open, and open it and your game again.
3. The first time, Studio asks whether the plugin may reach `127.0.0.1`, which is this computer. Allow it. To write scripts it can ask for
   the permission to change scripts as well.
4. The two plugs on the page meet when the game is connected. In Studio, the tab **Plugins** has a button **Forge Studio** with the same
   state.

Now these go in with one click, or because you ask an agent for it:

| What | Where it goes |
|---|---|
| A map of `forge_create_game_map` | `Workspace`, as parts with names, tags and attributes for scripts, with the light of its theme. A map of the same name makes room |
| A screen of the area Interface | Its module in `ReplicatedStorage`, and a small script that shows it |
| The scripts of the open code folder | Where `default.project.json` says, by the rules of [Rojo](https://rojo.space/docs/v7/sync-details/). The same ones stay untouched |
| The list of your uploads | A module `ForgeAssets` with the id of each |
| The 3D scene, an uploaded sound | In front of the camera; the sound in `SoundService` |

**Ctrl+Z in Roblox Studio takes a step back.** With several games open, choose the one you mean at the top of the page.

The plugin asks the app for work; nothing can reach into your computer from outside. It speaks only to `127.0.0.1`, on one of the ports
38917, 38918 and 38919, and only with the app that installed it: the file holds a secret of its own, so do not pass it on. **Remove the
plugin** deletes the file.

Agents have these tools while a game is connected: look at the game, read and change scripts, add parts, insert a model or a map, and take
something out. What deletes or rewrites something asks you first.

## Your account

**With an API key of your own.** This works for everybody.

1. Choose **Open Roblox's page for keys**, sign in there and choose *Create API key*.
2. Add the API system **assets** with the operations **read** and **write**, for yourself or for your group.
3. Copy the key and paste it into the app. It is tried out at once, so a key that may not upload is refused with the reason, and it is kept
   in the password store of your computer.

**With "Sign in with Roblox".** The button appears in builds that are registered at Roblox. You allow it in your browser, choose which
accounts and groups it may upload to, and can end it at Roblox at any time. Forge Studio never sees your password.

### What Roblox allows

Roblox's own limits, as its [guide for assets](https://create.roblox.com/docs/cloud/guides/usage-assets) gave them in December 2026:

- At most 20 MB for each file; pictures smaller than 8000 × 8000 pixels; sounds of at most 7 minutes.
- Sounds: 100 a month for accounts with a verified ID, 10 for others.
- **Every upload is checked by Roblox's moderation.** Send only what is yours. A refusal counts for your account, not for the app.

A file is sent once: the app knows by its content what you uploaded already. When an answer gets lost on the way, nothing is sent a second
time by itself; the list says so and leads to the Creator Hub, where you can see whether it arrived.

## When something does not work

| What you see | What helps |
|---|---|
| **Waiting for Roblox Studio** stays | Close Studio completely and open it again after the installation. Look in *Plugins, Manage Plugins* whether Forge Studio is there and switched on |
| Studio asks about `127.0.0.1` | Allow it. Without it the plugin cannot reach the app. It can be changed later in *Manage Plugins*, the pen beside the plugin |
| Scripts do not arrive | Allow the plugin to change scripts, in the same place |
| **The plugin there is an older one** | The app was updated. Choose **Update the plugin** and open Studio again |
| **This key may not upload anything** | The key lacks **write** for *assets*. Change it in the Creator Hub and choose **Check again** |
| A model is **being checked** | It works for you meanwhile; others see it when Roblox has approved it |

## For the owner of a build: "Sign in with Roblox"

People who download your build can sign in with Roblox when the app is registered there. It takes no secret: the app uses OAuth 2.0 with
PKCE, so the id of the app is public.

1. In the [Creator Hub, OAuth 2.0 apps](https://create.roblox.com/dashboard/credentials?activeTab=OAuthTab), create an app.
2. Permissions: `openid`, `profile`, `asset:read`, `asset:write`.
3. Redirect addresses, all three: `http://localhost:38917/auth/roblox`, `http://localhost:38918/auth/roblox`,
   `http://localhost:38919/auth/roblox`.
4. Take its **client id** (never the secret) and add it on GitHub as the variable `FORGE_ROBLOX_CLIENT`, under *Settings, Secrets and
   variables, Actions, Variables*. The next Windows build has the button.

Until Roblox has reviewed the app, only a few people can use it; keys of their own work for everybody all the time. To try it from the
source, set `FORGE_STUDIO__ROBLOX_CLIENT` before you start `forge studio`.
