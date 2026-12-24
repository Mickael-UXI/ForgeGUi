# The online part: sign-in with Discord

Without this, Forge Studio works on one computer and has no sign-in. With it, the desktop app opens only after a sign-in with
Discord, everybody who signs in joins your Discord server with a role, people can share their work in a
[marketplace](market.md), and moderators can mute or ban.

It needs a [Supabase](https://supabase.com) project and a [Discord application](https://discord.com/developers/applications).
Both have a free plan. The tables, their rules and the server function are in `supabase/`.

## Set it up once

**1. Discord, the application.** Under *OAuth2* add this redirect: `https://YOUR-PROJECT.supabase.co/auth/v1/callback`.
Note the *Client ID* and the *Client Secret*.

**2. Discord, the bot.** Under *Bot* make a token. Invite the bot to your server with the scope `bot` and the permissions
*Create Invite* and *Manage Roles*. In the server's settings, drag the bot's role **above** the role that it gives to people.

**3. Supabase, the sign-in.** *Authentication, Sign In / Providers, Discord*: switch it on and enter the Client ID and the
Client Secret. The secret belongs here and nowhere else.

**4. Supabase, tables and function.** With the [Supabase CLI](https://supabase.com/docs/guides/cli), in this repository:

```bash
supabase link --project-ref YOUR-PROJECT
supabase db push
supabase functions deploy forge
```

Run the last two again after an update of this repository that changes something in `supabase/`. `db push` applies only what is new.
**If you set this up before 25 December 2026, do it now**: the marketplace, the end of old versions and letting people into
ForgeInfinity need the newest files there, and the function goes with them.

**5. Supabase, the secrets of the function.** *Edge Functions, Secrets*:

| Name | Value |
|---|---|
| `DISCORD_BOT_TOKEN` | The token of the bot |
| `DISCORD_GUILD_ID` | The ID of your server |
| `DISCORD_ROLE_ID` | The ID of the role that everybody gets |

**6. The app.** It needs the address of the project and its *publishable* key. That key is made to be public: the rules of the
database decide what somebody may do. The app refuses to start with a secret key.

- To try it from the source: set `FORGE_STUDIO__CLOUD_URL` and `FORGE_STUDIO__CLOUD_KEY`, then `forge studio`.
- For the Windows files: on GitHub, *Settings, Secrets and variables, Actions, Variables*, add `FORGE_CLOUD_URL` and
  `FORGE_CLOUD_KEY`. The next build puts them into the app.
- For a build on your own computer: set the same two as environment variables before `python scripts/build_app.py`.

**7. The first administrator.** Sign in to the app once. Then, in Supabase's *SQL Editor*, with your own Discord name:

```sql
update public.standing set role = 'admin'
where id = (select id from public.profiles where name = 'YOUR NAME');
```

The app shows **Moderation** after its next start. Further roles are given there, under **People**
([who may do what](market.md#moderators-and-administrators)).

## What happens at a sign-in

The app opens the system's browser with an authorization code and PKCE, so it holds no secret. Supabase speaks to Discord and
sends the browser back to `127.0.0.1`. The app then keeps:

| What | Where |
|---|---|
| The token that renews the sign-in | The system's password store; where there is none, a file that only you can read |
| Access tokens | Only in memory |
| Discord's own token | Nowhere: it is used once, to join the server |
| Name, picture, role, ban and mute | `FORGE_HOME/studio`, until you sign out |

Discord gives Supabase the name, the picture and the e-mail address. The app never shows or stores the address.

- **Cancelled, or an error**: the app says which and offers another try.
- **No internet**: the app goes on working for five days after it last saw the account.
- **Banned**: the app locks within ten minutes, or at the next start.
- **Joining the server fails**: the app opens all the same and tells you why in the menu of your picture.

The lock is in the app, and whoever has a program can change it: somebody can make one without the lock. What counts is guarded on the server,
where the rules of the database refuse a banned account.

## Tested, and not

`tests/cloud` runs the app, the marketplace and the panel in a browser against a real PostgreSQL with these migrations, a real
PostgREST and the real function in Deno. Supabase Auth, Supabase's storage and Discord are stand-ins there. A sign-in with the real services has not been tried yet.
