// The one Edge Function of Forge Studio. It holds every secret; the app holds none.
//
//   POST /forge/join                  takes the person into the Discord server, with the role
//   POST /forge/publish               looks into the files of a draft, then makes it public
//   POST /forge/delete-account        deletes the account and everything it uploaded
//   GET  /forge/ai/models             the models the owner of the server pays for
//   POST /forge/ai/chat/completions   an answer of one of them, counted and limited here
//
// Secrets (Edge Functions > Secrets): DISCORD_BOT_TOKEN, DISCORD_GUILD_ID, DISCORD_ROLE_ID, and, only
// for the AI of the server, AI_BASE_URL, AI_API_KEY and AI_MODELS (names with commas between them).
// It needs no packages, so that it can be pasted into the editor of the dashboard as it is.

const env = (name: string) => Deno.env.get(name)?.trim() ?? "";
const BASE = env("SUPABASE_URL").replace(/\/$/, "");
const DISCORD = env("DISCORD_API") || "https://discord.com/api/v10";

/** One of the project's keys: the new ones come as a JSON object, the old ones alone. */
function projectKey(many: string, old: string): string {
  try {
    const all = JSON.parse(env(many)) as Record<string, string>;
    const found = all.default ?? Object.values(all)[0];
    if (found) return found;
  } catch { /* not set */ }
  return env(old);
}
const SECRET = projectKey("SUPABASE_SECRET_KEYS", "SUPABASE_SERVICE_ROLE_KEY");
const PUBLIC = projectKey("SUPABASE_PUBLISHABLE_KEYS", "SUPABASE_ANON_KEY");

class Refusal extends Error {
  constructor(readonly status: number, readonly code: string, message: string) {
    super(message);
  }
}
const answer = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
const say = (status: number, code: string, message: string) => answer({ error: { code, message } }, status);

/** With every right: only after the caller was checked. A new key is no JWT, so it goes in `apikey` alone. */
function service(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("apikey", SECRET);
  if (SECRET.startsWith("eyJ")) headers.set("Authorization", `Bearer ${SECRET}`);
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  return fetch(BASE + path, { ...init, headers });
}

async function rpc(name: string, input: unknown): Promise<unknown> {
  const got = await service(`/rest/v1/rpc/${name}`, { method: "POST", body: JSON.stringify(input) });
  if (!got.ok) throw new Error(`${name} answered ${got.status}: ${(await got.text()).slice(0, 300)}`);
  const text = await got.text();
  return text ? JSON.parse(text) : null;
}

async function rows(query: string): Promise<Record<string, unknown>[]> {
  const got = await service(`/rest/v1/${query}`);
  if (!got.ok) throw new Error(`rows answered ${got.status}: ${(await got.text()).slice(0, 300)}`);
  return await got.json();
}

interface Person {
  id: string;
  identities?: { provider: string; id?: string; identity_data?: { sub?: string; provider_id?: string } }[];
}

/** Whose sign-in this is, as Supabase Auth says. */
async function whoIs(request: Request): Promise<Person> {
  const authorization = request.headers.get("Authorization") ?? "";
  if (!/^Bearer eyJ/.test(authorization)) throw new Refusal(401, "signed_out", "Sign in first.");
  const got = await fetch(`${BASE}/auth/v1/user`, { headers: { Authorization: authorization, apikey: PUBLIC } });
  if (!got.ok) throw new Refusal(401, "signed_out", "Your sign-in has ended. Sign in again.");
  return await got.json();
}

async function standing(person: Person): Promise<{ banned: boolean; muted: boolean }> {
  const [found] = await rows(`standing?id=eq.${person.id}&select=banned_until,muted_until`);
  if (!found) throw new Refusal(403, "no_profile", "This account has no profile.");
  const lasts = (until: unknown) => until === "infinity" || (typeof until === "string" && Date.parse(until) > Date.now());
  return { banned: lasts(found.banned_until), muted: lasts(found.muted_until) };
}

async function body(request: Request, most: number): Promise<Record<string, unknown>> {
  const text = await request.text();
  if (text.length > most) throw new Refusal(413, "too_large", "This request is too large.");
  try {
    const found = JSON.parse(text);
    if (found && typeof found === "object" && !Array.isArray(found)) return found;
  } catch { /* below */ }
  throw new Refusal(400, "bad_request", "This request could not be read.");
}

// --- the Discord server ------------------------------------------------------------------------------

async function join(request: Request, person: Person): Promise<Response> {
  const [bot, guild, role] = [env("DISCORD_BOT_TOKEN"), env("DISCORD_GUILD_ID"), env("DISCORD_ROLE_ID")];
  if (!bot || !guild || !role) return answer({ joined: false, why: "not_set_up" });
  if ((await standing(person)).banned) throw new Refusal(403, "banned", "This account is banned.");
  const identity = person.identities?.find((i) => i.provider === "discord");
  const member = identity?.identity_data?.provider_id ?? identity?.identity_data?.sub ?? identity?.id ?? "";
  if (!/^\d{15,22}$/.test(member)) throw new Refusal(400, "no_discord", "This account has no Discord sign-in.");
  const { provider_token: token } = await body(request, 4000);
  if (typeof token !== "string" || !token) throw new Refusal(400, "no_token", "Sign in with Discord again.");

  const headers = { Authorization: `Bot ${bot}`, "Content-Type": "application/json", "X-Audit-Log-Reason": "Forge Studio sign-in" };
  const place = `${DISCORD}/guilds/${guild}/members/${member}`;
  // 201: added, with the role. 204: was a member already, and then the role has to be given apart.
  let got = await fetch(place, { method: "PUT", headers, body: JSON.stringify({ access_token: token, roles: [role] }) });
  const already = got.status === 204;
  if (already) got = await fetch(`${place}/roles/${role}`, { method: "PUT", headers });
  if (got.ok) {
    await got.body?.cancel();
    return answer({ joined: true, already });
  }
  const { code } = await got.json().catch(() => ({ code: 0 }));
  console.error(`Discord answered ${got.status}, code ${code}`); // never the token
  const why = ({ 40007: "banned_there", 30001: "too_many_servers", 50025: "sign_in_again", 50013: "bot_rights", 50001: "bot_rights", 10004: "bot_rights", 10011: "bot_rights" } as Record<number, string>)[code]
    ?? (got.status === 401 ? "bot_token" : got.status === 429 ? "wait" : "discord");
  return answer({ joined: false, why });
}

// --- publishing ----------------------------------------------------------------------------------------

// The same patterns stand in the function private.has_key of the database.
const KEYS = [
  /sk-ant-[A-Za-z0-9_-]{16,}/, /(^|[^A-Za-z0-9])sk-[A-Za-z0-9_-]{20,}/, /AIza[0-9A-Za-z_-]{30,}/,
  /(gsk|xai|hf|r8|pplx|nvapi|csk)[_-][A-Za-z0-9_-]{20,}/, /(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}/,
  /github_pat_[A-Za-z0-9_]{30,}/, /sb_secret_[A-Za-z0-9_-]{16,}/, /(AKIA|ASIA)[0-9A-Z]{16}/,
  /xox[abprs]-[A-Za-z0-9-]{16,}/, /[MNO][A-Za-z0-9_-]{23,27}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,}/,
  /discord(app)?\.com\/api\/(v[0-9]+\/)?webhooks\/[0-9]+\/[A-Za-z0-9_-]{20,}/,
  /eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}/, /-----BEGIN [A-Z ]*PRIVATE KEY-----/,
  /_\|WARNING:-DO-NOT-SHARE-THIS/,
];
const hasKey = (words: string) => KEYS.some((key) => key.test(words));

const TEXT = ["md", "txt", "lua", "luau", "py", "js", "ts", "cs", "gd", "glsl", "json", "gltf", "obj"];
const RUNS = /\.(exe|dll|msi|scr|com|bat|cmd|ps1|vbs|jar|apk|dmg|pkg|deb|rpm|so|dylib|lnk|hta|reg|sh|app)$/i;
const MOST_TEXT = 2_000_000; // so much of a text is searched for keys; longer ones are refused
const ascii = (bytes: Uint8Array, from: number, to: number) => String.fromCharCode(...bytes.subarray(from, to));

/** Whether the first bytes are what the name of the file says. */
function isWhatItSays(ending: string, b: Uint8Array): boolean {
  const at = (from: number, text: string) => ascii(b, from, from + text.length) === text;
  switch (ending) {
    case "png": return b[0] === 0x89 && at(1, "PNG\r\n");
    case "jpg": return b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff;
    case "gif": return at(0, "GIF87a") || at(0, "GIF89a");
    case "webp": return at(0, "RIFF") && at(8, "WEBP");
    case "wav": return at(0, "RIFF") && at(8, "WAVE");
    case "mp3": return at(0, "ID3") || (b[0] === 0xff && (b[1] & 0xe0) === 0xe0);
    case "ogg": return at(0, "OggS");
    case "flac": return at(0, "fLaC");
    case "mp4": return at(4, "ftyp");
    case "webm": return b[0] === 0x1a && b[1] === 0x45 && b[2] === 0xdf && b[3] === 0xa3;
    case "glb": return at(0, "glTF") && b[4] === 2;
    case "zip": return at(0, "PK\x03\x04");
    case "fbx": return at(0, "Kaydara FBX Binary") || at(0, "; FBX");
    case "stl": return b.length >= 84;
    default: return TEXT.includes(ending);
  }
}

/** A text, or null when the bytes are none. */
function asText(bytes: Uint8Array): string | null {
  try {
    const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    return text.includes("\0") ? null : text;
  } catch {
    return null;
  }
}

/** Says what is wrong with a zip, or null. Nothing of it is written anywhere. */
async function lookIntoZip(bytes: Uint8Array): Promise<string | null> {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let end = bytes.length - 22;
  const least = Math.max(0, end - 65535);
  while (end >= least && view.getUint32(end, true) !== 0x06054b50) end -= 1;
  if (end < least) return "is no complete zip file";
  const count = view.getUint16(end + 10, true);
  let at = view.getUint32(end + 16, true);
  if (count > 2000) return "holds too many files";
  let read = 0;
  for (let n = 0; n < count; n += 1) {
    if (at + 46 > bytes.length || view.getUint32(at, true) !== 0x02014b50) return "is a damaged zip file";
    const [flags, method, packed, size] = [view.getUint16(at + 8, true), view.getUint16(at + 10, true), view.getUint32(at + 20, true), view.getUint32(at + 24, true)];
    const [nameLong, extraLong, noteLong, local] = [view.getUint16(at + 28, true), view.getUint16(at + 30, true), view.getUint16(at + 32, true), view.getUint32(at + 42, true)];
    const name = new TextDecoder().decode(bytes.subarray(at + 46, at + 46 + nameLong));
    at += 46 + nameLong + extraLong + noteLong;
    if (flags & 1) return "is locked with a password";
    if (/^[/\\]|^[A-Za-z]:|(^|[/\\])\.\.([/\\]|$)/.test(name)) return "holds a file with a dangerous path";
    if (RUNS.test(name)) return `holds a program: ${name.slice(-60)}`;
    if (/\.(zip|rar|7z|gz|tar)$/i.test(name)) return "holds another archive";
    const ending = name.split(".").pop()?.toLowerCase() ?? "";
    if (name.endsWith("/") || !(TEXT.includes(ending) || /(^|\/)\.env/.test(name) || ["cfg", "ini", "toml", "yaml", "yml"].includes(ending))) continue;
    if (size > MOST_TEXT || (read += size) > 4 * MOST_TEXT) return "holds more text than can be checked";
    if (local + 30 > bytes.length) return "is a damaged zip file";
    const start = local + 30 + view.getUint16(local + 26, true) + view.getUint16(local + 28, true);
    const part = bytes.slice(start, start + packed);
    let plain: Uint8Array = part;
    if (method === 8) {
      const reader = new Blob([part]).stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader();
      const parts: Uint8Array[] = [];
      let long = 0;
      try {
        for (let next = await reader.read(); !next.done; next = await reader.read()) {
          parts.push(next.value);
          long += next.value.length;
          if (long > size) return "is a damaged zip file"; // it says less than it holds
        }
      } catch {
        return "is a damaged zip file";
      } finally {
        await reader.cancel().catch(() => {});
      }
      plain = new Uint8Array(await new Blob(parts as BlobPart[]).arrayBuffer());
    } else if (method !== 0) return "is packed in a way that cannot be checked";
    if (hasKey(new TextDecoder().decode(plain))) return `holds a key or a password: ${name.slice(-60)}`;
  }
  return null;
}

async function whatIsWrong(file: Record<string, unknown>): Promise<string | null> {
  const name = String(file.name);
  const ending = name.split(".").pop()!.toLowerCase();
  const whole = TEXT.includes(ending) || ending === "zip";
  const got = await service(`/storage/v1/object/market/${file.path}`, whole ? {} : { headers: { Range: "bytes=0-127" } });
  if (!got.ok) return `${name} was not uploaded completely.`;
  const size = Number(got.headers.get("Content-Range")?.split("/")[1] ?? got.headers.get("Content-Length") ?? -1);
  if (size !== Number(file.size)) {
    await got.body?.cancel();
    return `${name} was not uploaded completely.`;
  }
  const bytes = new Uint8Array(await got.arrayBuffer());
  if (!isWhatItSays(ending, bytes)) return `${name} is not the kind of file its name says.`;
  if (ending === "zip") {
    const wrong = await lookIntoZip(bytes);
    return wrong && `${name} ${wrong}.`;
  }
  if (!whole) return null;
  if (bytes.length > MOST_TEXT && ending !== "obj" && ending !== "gltf") return `${name} is too long to be checked.`;
  const text = asText(bytes);
  if (text === null) return `${name} is not a text.`;
  return hasKey(text) ? `${name} holds a key or a password. Remove it.` : null;
}

async function publish(request: Request, person: Person): Promise<Response> {
  const { banned, muted } = await standing(person);
  if (banned || muted) throw new Refusal(403, banned ? "banned" : "muted", "This account cannot publish now.");
  const { item: id } = await body(request, 1000);
  if (typeof id !== "string" || !/^[0-9a-f-]{36}$/.test(id)) throw new Refusal(400, "bad_request", "This request could not be read.");
  const proof = await rpc("begin_publication", { which: id, whose: person.id }); // from here on no file changes
  if (!proof) throw new Refusal(409, "no_draft", "This draft does not exist, or it is being checked already.");
  try {
    return await check(id, String(proof));
  } catch (error) {
    await rpc("finish_publication", { which: id, proof, fine: false, says: "" }).catch(() => {}); // a draft again
    throw error;
  }
}

async function check(id: string, proof: string): Promise<Response> {
  const [item] = await rows(`items?id=eq.${id}&select=id,kind,content,item_files(name,path,size,role)&item_files.order=position`);
  const files = item.item_files as Record<string, unknown>[];
  const real = files.filter((f) => f.role === "file");
  const wrong: string[] = [];
  if (!real.length && !String(item.content).trim() && !["api", "mcp"].includes(String(item.kind))) wrong.push("There is nothing to download yet. Add a file or a text.");
  for (const file of files) { // one after the other: they can be large
    const problem = await whatIsWrong(file);
    if (problem) wrong.push(problem);
  }
  const status = await rpc("finish_publication", { which: id, proof, fine: !wrong.length, says: wrong.join("\n").slice(0, 500) });
  if (!status) throw new Refusal(409, "changed", "The draft was changed meanwhile. Try again.");
  return answer({ status, problems: wrong });
}

// --- leaving ---------------------------------------------------------------------------------------------

async function deleteAccount(request: Request, person: Person): Promise<Response> {
  const { sure } = await body(request, 200);
  if (sure !== true) throw new Refusal(400, "bad_request", "This request could not be read.");
  const files = await rows(`item_files?owner=eq.${person.id}&select=path`);
  if (files.length) {
    const gone = await service("/storage/v1/object/market", { method: "DELETE", body: JSON.stringify({ prefixes: files.map((f) => f.path) }) });
    if (!gone.ok) throw new Error(`the storage answered ${gone.status}`);
  }
  const got = await service(`/auth/v1/admin/users/${person.id}`, { method: "DELETE" });
  if (!got.ok) throw new Error(`auth answered ${got.status}`);
  return answer({ deleted: true });
}

// --- the AI of the server ----------------------------------------------------------------------------------

const models = () => env("AI_MODELS").split(",").map((m) => m.trim()).filter(Boolean);
const aiIsSetUp = () => Boolean(env("AI_BASE_URL") && env("AI_API_KEY") && models().length);
const PASSED_ON = ["messages", "tools", "tool_choice", "temperature", "top_p", "stop", "reasoning_effort", "response_format", "parallel_tool_calls"];
const about = (text: string) => Math.ceil(text.length / 3); // tokens, rather too many than too few

async function chat(request: Request, person: Person): Promise<Response> {
  if (!aiIsSetUp()) throw new Refusal(404, "not_set_up", "This server offers no AI.");
  const asked = await body(request, 2_000_000);
  if (!models().includes(String(asked.model))) throw new Refusal(400, "model_not_found", "This server does not offer this model.");
  const [limits] = await rows("app_limits?select=answer_tokens");
  const wanted = Number(asked.max_completion_tokens ?? asked.max_tokens ?? Infinity);
  const most = Math.min(wanted > 0 ? wanted : Infinity, Number(limits.answer_tokens));
  const guess = about(JSON.stringify([asked.messages, asked.tools ?? []]));

  const taken = await rpc("reserve_tokens", { whose: person.id, wanted: guess + most }) as { refused?: string; reservation?: string };
  if (taken.refused === "banned") throw new Refusal(403, "banned", "This account is banned.");
  if (taken.refused === "minute") throw new Refusal(429, "rate_limit", "Too many requests in a minute. Wait a little.");
  if (taken.refused) throw new Refusal(429, "insufficient_quota", "Your tokens of today on this server are used up.");
  const settle = (input: number, output: number) =>
    rpc("settle_tokens", { reservation: taken.reservation, input: Math.round(input), output: Math.round(output) }).catch((error) => console.error("not settled:", error.message));

  const stream = asked.stream === true;
  const send: Record<string, unknown> = { model: asked.model, max_tokens: most, stream };
  for (const name of PASSED_ON) if (asked[name] !== undefined) send[name] = asked[name];
  if (stream) send.stream_options = { include_usage: true };
  const cut = new AbortController();
  let got: Response;
  try {
    got = await fetch(`${env("AI_BASE_URL").replace(/\/$/, "")}/chat/completions`, {
      method: "POST", signal: cut.signal, body: JSON.stringify(send),
      headers: { Authorization: `Bearer ${env("AI_API_KEY")}`, "Content-Type": "application/json" },
    });
  } catch {
    await settle(0, 0);
    throw new Refusal(502, "upstream", "The AI of this server cannot be reached.");
  }
  if (!got.ok) {
    await settle(0, 0);
    console.error(`the AI answered ${got.status}: ${(await got.text()).slice(0, 300)}`);
    if (got.status === 429) throw new Refusal(429, "rate_limit", "The AI of this server is busy. Wait a little.");
    throw new Refusal(502, "upstream", "The AI of this server could not answer.");
  }
  if (!stream) {
    const said = await got.json();
    await settle(said.usage?.prompt_tokens ?? guess, said.usage?.completion_tokens ?? about(JSON.stringify(said.choices ?? "")));
    return answer(said);
  }

  // The stream goes through; the numbers in it are read on the way. When the caller leaves before the
  // end, what was already written counts.
  let [input, output, written, rest, done] = [-1, -1, 0, "", false];
  const decoder = new TextDecoder();
  const read = (chunk: Uint8Array) => {
    const lines = (rest + decoder.decode(chunk, { stream: true })).split("\n");
    rest = lines.pop()!;
    for (const line of lines) {
      if (!line.startsWith("data:") || line.includes("[DONE]")) continue;
      try {
        const piece = JSON.parse(line.slice(5));
        if (piece.usage) [input, output] = [Number(piece.usage.prompt_tokens ?? -1), Number(piece.usage.completion_tokens ?? -1)];
        for (const choice of piece.choices ?? []) written += JSON.stringify(choice.delta ?? "").length;
      } catch { /* not for us */ }
    }
  };
  const finish = () => {
    if (done) return Promise.resolve();
    done = true;
    return settle(input >= 0 ? input : guess, output >= 0 ? output : Math.ceil(written / 6));
  };
  const reader = got.body!.getReader();
  const through = new ReadableStream<Uint8Array>({
    async pull(control) {
      try {
        const next = await reader.read();
        if (next.done) {
          await finish();
          control.close();
        } else {
          read(next.value);
          control.enqueue(next.value);
        }
      } catch (error) {
        await finish();
        control.error(error);
      }
    },
    async cancel() {
      cut.abort();
      await finish();
    },
  });
  return new Response(through, { headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-store" } });
}

// --- the doors -----------------------------------------------------------------------------------------------

async function handle(request: Request): Promise<Response> {
  try {
    const door = `${request.method} ${new URL(request.url).pathname.replace(/^\/(functions\/v1\/)?forge/, "")}`;
    const person = await whoIs(request);
    switch (door) {
      case "POST /join": return await join(request, person);
      case "POST /publish": return await publish(request, person);
      case "POST /delete-account": return await deleteAccount(request, person);
      case "GET /ai/models": return answer({ object: "list", data: aiIsSetUp() ? models().map((id) => ({ id, object: "model" })) : [] });
      case "POST /ai/chat/completions": return await chat(request, person);
      default: return say(404, "not_found", "This door does not exist.");
    }
  } catch (error) {
    if (error instanceof Refusal) return say(error.status, error.code, error.message);
    console.error(error instanceof Error ? error.message : "unknown error");
    return say(500, "internal", "The server had a problem. Try again.");
  }
}

Deno.serve(handle);
