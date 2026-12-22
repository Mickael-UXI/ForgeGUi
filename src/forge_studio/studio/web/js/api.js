// Talks to the local server. Every failure has a message made for people.

export class Problem extends Error {
  constructor({ code, message, hint, action }) {
    super(message);
    this.code = code;
    this.hint = hint;
    this.action = action;
  }
}

export async function call(method, path, body) {
  let answer;
  const raw = body instanceof Blob;
  try {
    answer = await fetch(path, {
      method,
      headers: body === undefined || raw ? {} : { "Content-Type": "application/json" },
      body: body === undefined || raw ? body : JSON.stringify(body),
    });
  } catch {
    throw new Problem({ code: "OFFLINE", message: "Forge Studio is not running.", hint: "Open it again." });
  }
  const type = answer.headers.get("content-type") ?? "";
  if (answer.ok) return type.includes("json") ? answer.json() : null;
  if (type.includes("json")) throw new Problem((await answer.json()).error);
  throw new Problem({ code: "REFUSED", message: "This window lost its connection to Forge Studio.", hint: "Open it again." });
}

export const get = (path) => call("GET", path);
export const post = (path, body = {}) => call("POST", path, body);

/** Run one of Forge's tools as the user. */
export async function tool(name, args = {}) {
  const result = await post(`/api/tools/${name}`, { arguments: args });
  if (!result.ok) {
    const error = result.error ?? {};
    throw new Problem({ code: error.code, message: error.message ?? result.summary, hint: error.hint });
  }
  return result;
}
