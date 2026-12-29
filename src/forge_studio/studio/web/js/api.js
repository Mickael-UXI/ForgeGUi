// Talks to the local server. Every failure has a message made for people.

export class Problem extends Error {
  constructor({ code, message, hint, action }) {
    super(message);
    this.code = code;
    this.hint = hint;
    this.action = action;
  }
}

/** The answer as it is, for sounds and pictures. */
export async function ask(method, path, body, signal) {
  let answer;
  const raw = body instanceof Blob;
  try {
    answer = await fetch(path, {
      method,
      headers: body === undefined || raw ? {} : { "Content-Type": "application/json" },
      body: body === undefined || raw ? body : JSON.stringify(body),
      signal,
    });
  } catch {
    throw new Problem({ code: "OFFLINE", message: "Forge Studio is not running.", hint: "Open it again." });
  }
  if (answer.ok) return answer;
  if (isJson(answer)) throw new Problem((await answer.json()).error);
  throw new Problem({ code: "REFUSED", message: "This window lost its connection to Forge Studio.", hint: "Open it again." });
}

const isJson = (answer) => (answer.headers.get("content-type") ?? "").includes("json");

export async function call(method, path, body) {
  const answer = await ask(method, path, body);
  return isJson(answer) ? answer.json() : null;
}

export const get = (path) => call("GET", path);
export const post = (path, body = {}) => call("POST", path, body);

const MOST_TOOLS = 3; // the browser keeps six connections to the app: the news and the other pages need some
let working = 0;
const queue = [];

/** Run one of Forge's tools as the user. Some take minutes, and then the others wait here. */
export async function tool(name, args = {}) {
  if (working < MOST_TOOLS) working += 1;
  else await new Promise((go) => queue.push(go)); // the one that ends hands over its place
  let result;
  try {
    result = await post(`/api/tools/${name}`, { arguments: args });
  } finally {
    if (queue.length) queue.shift()();
    else working -= 1;
  }
  if (!result.ok) {
    const error = result.error ?? {};
    throw new Problem({ code: error.code, message: error.message ?? result.summary, hint: error.hint });
  }
  return result;
}

const trials = new WeakMap();

/** Make a sound, an effect or a picture without keeping it. Only the newest wish of a page counts: the one
 *  before is called off and gives null. */
export async function tryOut(page, wanted) {
  trials.get(page)?.abort();
  const trial = new AbortController();
  trials.set(page, trial);
  try {
    const answer = await ask("POST", "/api/media/try", wanted, trial.signal);
    return { data: await answer.arrayBuffer(), facts: JSON.parse(answer.headers.get("X-Forge-Facts")) };
  } catch (error) {
    if (trial.signal.aborted) return null;
    throw error;
  }
}
