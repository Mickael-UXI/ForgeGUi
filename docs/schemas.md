# Tools without MCP

Models that are called through an API need the tools as function definitions. Forge writes them from the same registry
the MCP server uses:

```bash
forge schema export --format openai --profile core --output tools.json
```

| `--format` | For | What is special |
|---|---|---|
| `openai` | OpenAI Responses API (`tools`) | `strict` is false; descriptions stay within 1024 characters |
| `openai-chat` | Chat Completions, and the local servers that copy it | the same definitions, nested under `function` |
| `gemini` | Gemini `functionDeclarations` | only the documented OpenAPI 3.0 subset; see below |
| `anthropic` | Anthropic Messages API (`tools`) | plain JSON Schema 2020-12 |
| `openapi` | anything that reads OpenAPI 3.1 | one operation per tool, for the gateway's REST door; `--server-url` sets the address |
| `jsonschema` | your own code | everything: input and output schema, category, risk |

Without `--output` only the document is printed, so it can be piped. An existing file is replaced only with
`--overwrite`. `--profile` picks a [tool profile](tool-profiles.md); the default is every tool.

## Running what the model asks for

The model answers with a tool name and arguments. Run it with the command line:

```bash
forge call forge_create_3d_object --args-json @arguments.json --project my-scene --json
```

Forge checks the arguments again with its own rules, so a definition that had to leave a limit out does no harm.

## What is changed for a vendor

- **OpenAI**: references are replaced by what they point to. Strict mode is off because it would force the model to send
  every argument. The limit on descriptions is not in the reference; its API has refused longer ones, so whole lines
  are dropped from the end (three tools are affected).
- **Gemini**: `parameters` is not JSON Schema. A fixed value becomes a one-item `enum`, "or null" becomes `nullable`, a map with
  known keys becomes named properties, and defaults and "greater than" are said in the description. A free-form object
  is asked for as JSON text, because the API has refused objects without named properties; Forge accepts that text.
  Tools without arguments have no `parameters`.
- **Anthropic**: only titles and an OpenAPI-specific keyword are removed.

## How this was checked

On 2026-12-21 every definition was loaded into the types of the vendors' own Python packages (openai 3.74.1, anthropic
2.24.0, google-genai 3.12.0), and the OpenAPI file passed `openapi-spec-validator`. **No request was sent to any vendor**, so a
rule that only their servers know could still refuse a definition. To repeat the check:

```bash
pip install -e ".[dev,vendor-check]" && pytest tests/nonmcp
```
