"""``forge tools`` (list, search, show) and ``forge call`` (run any tool from the shell)."""

from __future__ import annotations

import asyncio
import json
from difflib import get_close_matches
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any

import typer

from forge_studio.cli.commands.common import JsonOption, YesOption, require_consent
from forge_studio.cli.exitcodes import Exit, exit_for_error_code
from forge_studio.cli.runner import CliError, Outcome, command
from forge_studio.cli.runtime import CliState

if TYPE_CHECKING:
    from forge_studio.catalog import ToolInfo
    from forge_studio.context import AppContext
    from forge_studio.models.common import ToolResult
    from forge_studio.tools.registry import ReportFn, ToolDefinition

MAX_ARGS_FILE_BYTES = 1_000_000
ToolArgument = Annotated[
    str, typer.Argument(help="Tool name; the forge_ prefix may be left out.", metavar="TOOL")
]


def find_tool(name: str) -> ToolDefinition:
    from forge_studio.catalog import all_tools, get_tool

    definition = get_tool(name)
    if definition is None:
        names = [t.name for t in all_tools()]
        close = get_close_matches(f"forge_{name.removeprefix('forge_')}", names, n=3)
        raise CliError(
            "TOOL_NOT_FOUND",
            f"There is no tool called {name!r}.",
            hint=f"Did you mean {', '.join(close)}?" if close else "Try `forge tools search`.",
            exit_code=Exit.NOT_FOUND,
        )
    return definition


def _render_tools(tools: list[ToolInfo], title: str) -> Any:
    def human(state: CliState) -> None:
        from forge_studio.cli.ui.widgets import make_table

        cells = {
            "Tool": [t.name for t in tools],
            "Category": [t.category for t in tools],
            "Risk": [t.risk for t in tools],
            "Blender": ["yes" if t.needs_blender else "no" for t in tools],
            "What it does": [t.title for t in tools],
        }
        # `forge tools show NAME` has whatever a narrow terminal leaves out here.
        if state.console.width < 100:
            del cells["Category"], cells["Blender"]
        if state.console.width < 70:
            del cells["Risk"]
        rows = list(zip(*cells.values(), strict=True))
        columns = list(cells)
        state.console.print(make_table(state, columns, rows, title=title))

    return human


# --- arguments --------------------------------------------------------------------------------


def parse_arguments(args_json: str | None, pairs: list[str]) -> dict[str, Any]:
    """Merge ``--args-json`` (text or ``@file``) with ``--arg key=value`` pairs (pairs win).

    A value that starts with ``[`` or ``{`` is JSON; any other value stays text and the tool's own
    model converts it ("2.5", "true"), so a name such as ``007`` is never mangled.
    """
    merged: dict[str, Any] = {}
    if args_json is not None:
        text = _read_args_file(args_json[1:]) if args_json.startswith("@") else args_json
        merged = _json_object(text, "--args-json")
    for pair in pairs:
        key, separator, raw = pair.partition("=")
        if not separator or not key:
            raise _usage(f"--arg expects key=value, got {pair!r}.")
        merged[key] = raw
        if raw[:1] in ("[", "{"):
            try:
                merged[key] = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise _usage(f"--arg {key}: not valid JSON ({exc}).") from exc
    return merged


def _usage(message: str) -> CliError:
    return CliError(
        "INVALID_ARGUMENTS",
        message,
        hint="`forge tools show TOOL` lists the arguments and an example.",
        exit_code=Exit.USAGE,
    )


def _read_args_file(name: str) -> str:
    path = Path(name).expanduser()
    try:
        if path.stat().st_size > MAX_ARGS_FILE_BYTES:
            raise _usage(f"{path} is larger than {MAX_ARGS_FILE_BYTES} bytes.")
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise _usage(f"Cannot read {path}: {exc}") from exc


def _json_object(text: str, where: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise _usage(f"{where} is not valid JSON ({exc}).") from exc
    if not isinstance(value, dict):
        raise _usage(f"{where} must be a JSON object.")
    return value


# --- execution --------------------------------------------------------------------------------


async def execute(
    state: CliState,
    definition: ToolDefinition,
    arguments: dict[str, Any],
    project: str | None,
    report: ReportFn | None,
) -> tuple[ToolResult[Any], dict[str, Any] | None]:
    """Run one tool in a fresh core, exactly as the MCP server would, then shut down cleanly.

    With ``project`` the project is opened first and saved after a successful change, so a series
    of ``forge call`` commands can build one scene.
    """
    from pydantic import ValidationError

    from forge_studio.context import AppContext

    try:
        params = definition.input_model.model_validate(arguments)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e['loc']) or 'input'}: {e['msg']}" for e in exc.errors()
        )
        raise _usage(f"{definition.name}: {problems}") from exc

    from forge_studio.tools.runner import run_tool

    app = AppContext(state.load_config().settings)
    try:
        if project is not None:
            await _required(app, "forge_open_project", {"project": project})
        result = await run_tool(definition, app, params, report)
        job: dict[str, Any] | None = None
        if result.job_id:  # this process owns the job: leaving now would cancel it
            record = await app.jobs.wait(result.job_id)
            job = record.model_dump(mode="json", exclude={"params"})
        if project is not None and result.ok and not definition.hints.read_only:
            await _required(app, "forge_save_project", {})
        return result, job
    finally:
        await app.aclose()


async def _required(app: AppContext, tool: str, arguments: dict[str, Any]) -> None:
    from forge_studio.tools.runner import run_tool

    definition = find_tool(tool)
    result = await run_tool(definition, app, definition.input_model.model_validate(arguments))
    if not result.ok:
        raise _tool_error(result)


def _tool_error(result: ToolResult[Any]) -> CliError:
    error = result.error
    code = error.code if error else "INTERNAL_ERROR"
    return CliError(
        code,
        error.message if error else result.summary,
        hint=error.hint if error else None,
        exit_code=exit_for_error_code(code),
    )


def _run_with_progress(state: CliState, definition: ToolDefinition, run: Any) -> Any:
    if not state.can_prompt or state.quiet or state.caps.reduced_motion:
        return asyncio.run(run(None))
    from rich.progress import BarColumn, Progress, TextColumn, TimeElapsedColumn

    columns = (TextColumn("{task.description}", markup=False), BarColumn(), TimeElapsedColumn())
    with Progress(*columns, console=state.err, transient=True) as progress:
        task = progress.add_task(definition.title, total=1.0)

        async def report(fraction: float, message: str) -> None:
            progress.update(task, completed=fraction, description=message or definition.title)

        return asyncio.run(run(report))


# --- commands ---------------------------------------------------------------------------------


def register(app: typer.Typer) -> None:
    group = typer.Typer(help="Browse the tools an AI can use.", no_args_is_help=True)
    app.add_typer(group, name="tools")

    @group.command("list")
    @command("tools list")
    def list_(
        ctx: typer.Context,
        category: Annotated[str | None, typer.Option("--category", "-c", help="Filter.")] = None,
        json_out: JsonOption = False,
    ) -> Outcome:
        """List every tool."""
        from forge_studio.catalog import all_tools, categories, describe

        if category is not None and category not in categories():
            raise CliError(
                "CATEGORY_NOT_FOUND",
                f"There is no category {category!r}.",
                hint=f"Choose one of: {', '.join(categories())}.",
                exit_code=Exit.NOT_FOUND,
            )
        tools = [describe(t) for t in all_tools() if category in (None, t.group)]
        return Outcome(
            data={"count": len(tools), "tools": [t.as_dict() for t in tools]},
            human=_render_tools(tools, f"{len(tools)} tools"),
        )

    @group.command("search")
    @command("tools search")
    def search(
        ctx: typer.Context,
        query: Annotated[list[str], typer.Argument(help="Words, for example: cut a hole")],
        limit: Annotated[int, typer.Option(min=1, max=100)] = 10,
        json_out: JsonOption = False,
    ) -> Outcome:
        """Find tools by what they do."""
        from forge_studio.catalog import search_tools

        text = " ".join(query)
        hits = search_tools(text, limit)
        data = {"query": text, "matches": [t.as_dict() | {"score": s} for t, s in hits]}
        if not hits:
            return Outcome(
                data=data,
                human=lambda st: st.console.print(f"No tool matches {text!r}.", markup=False),
            )
        return Outcome(data=data, human=_render_tools([t for t, _ in hits], f"Matches for {text}"))

    @group.command("show")
    @command("tools show")
    def show(ctx: typer.Context, name: ToolArgument, json_out: JsonOption = False) -> Outcome:
        """Show what a tool does, its arguments and an example."""
        from forge_studio.catalog import describe

        definition = find_tool(name)
        schema = definition.input_model.model_json_schema()
        data = describe(definition).as_dict() | {
            "description": definition.description,
            "input_schema": schema,
            "example": definition.example,
        }

        def human(state: CliState) -> None:
            from rich.text import Text

            from forge_studio.cli.ui.widgets import make_table

            state.console.print(Text(definition.name, style="forge.heading"))
            state.console.print(definition.description, markup=False)
            required = set(schema.get("required", []))
            rows = [
                (
                    key,
                    _type_text(prop, schema.get("$defs", {})),
                    "required" if key in required else json.dumps(prop.get("default")),
                    prop.get("description", ""),
                )
                for key, prop in schema.get("properties", {}).items()
            ]
            if rows:
                columns = ("Argument", "Type", "Default", "Meaning")
                state.console.print(make_table(state, columns, rows))
            example = f"forge call {definition.name} --args-json '{json.dumps(definition.example)}'"
            state.console.print(f"Example: {example}", markup=False, soft_wrap=True)

        return Outcome(data=data, human=human)

    @app.command("call")
    @command("call")
    def call(
        ctx: typer.Context,
        tool: ToolArgument,
        args_json: Annotated[
            str | None, typer.Option("--args-json", help="A JSON object, or @file.json")
        ] = None,
        arg: Annotated[
            list[str] | None, typer.Option("--arg", "-a", help="key=value; repeatable.")
        ] = None,
        project: Annotated[
            str | None,
            typer.Option(
                "--project", "-p", help="Open this project first; save it after a change."
            ),
        ] = None,
        yes: YesOption = False,
        json_out: JsonOption = False,
    ) -> Outcome:
        """Run one tool. Tools that can overwrite or delete things ask first (--yes skips it)."""
        from forge_studio.catalog import NEEDS_CONFIRMATION, risk_of

        state: CliState = ctx.obj
        definition = find_tool(tool)
        arguments = parse_arguments(args_json, arg or [])
        if risk_of(definition) in NEEDS_CONFIRMATION:
            require_consent(
                state,
                f"{definition.name} is marked {risk_of(definition)}. Run it?",
                yes=yes,
                how=f"Add --yes to run {definition.name}.",
            )
        _quiet_logging(state)

        async def run(report: ReportFn | None) -> Any:
            return await execute(state, definition, arguments, project, report)

        result, job = _run_with_progress(state, definition, run)
        return _call_outcome(result, job)


def _call_outcome(result: ToolResult[Any], job: dict[str, Any] | None) -> Outcome:
    data = result.model_dump(mode="json")
    data["job"] = job
    if not result.ok:
        error = _tool_error(result)
        return Outcome(data=data, error=error, exit_code=error.exit_code)
    outcome = Outcome(data=data, warnings=list(result.warnings))
    data["warnings"] = []  # carried by the envelope; not repeated

    def human(state: CliState) -> None:
        from rich.syntax import Syntax

        state.console.print(f"{state.icon('ok')} {result.summary}", markup=False)
        body = json.dumps(data["data"], indent=2, ensure_ascii=not state.caps.unicode)
        if state.caps.color == "none":
            state.console.print(body, markup=False, soft_wrap=True)
        else:
            state.console.print(Syntax(body, "json", theme="ansi_dark", word_wrap=True))
        for artifact in data["artifacts"]:
            path = artifact.get("path")
            state.console.print(f"{state.icon('arrow')} {path}", markup=False, soft_wrap=True)
        for step in result.next_steps:
            state.console.print(f"{state.icon('bullet')} {step}", markup=False)

    outcome.human = human
    if job is not None and job["state"] != "succeeded":
        detail = (job.get("error") or {}).get("message", "")
        outcome.error = CliError("JOB_FAILED", f"The job ended as {job['state']}. {detail}".strip())
        outcome.exit_code = Exit.FAILED
    return outcome


def _quiet_logging(state: CliState) -> None:
    """Tool logs go to stderr, and only when they matter or were asked for."""
    from forge_studio.logging_setup import setup_logging

    settings = state.load_config().settings
    update: dict[str, Any] = {"json_logs": False}
    if "logging" not in state.overrides:
        update["level"] = "ERROR"
    setup_logging(settings.logging.model_copy(update=update), settings.resolved_home / "logs")


def _type_text(prop: dict[str, Any], defs: dict[str, Any]) -> str:
    """A short, readable type for a JSON-schema property; enums list their values."""
    if "$ref" in prop:
        name = str(prop["$ref"]).rsplit("/", 1)[-1]
        target = defs.get(name, {})
        return _type_text(target, defs) if "enum" in target else name
    if "enum" in prop:
        return " | ".join(map(str, prop["enum"]))
    if "const" in prop:
        return str(prop["const"])
    for key in ("anyOf", "oneOf"):
        if key in prop:
            return " | ".join(dict.fromkeys(_type_text(option, defs) for option in prop[key]))
    if prop.get("type") == "array":
        return f"list of {_type_text(prop.get('items', {}), defs)}"
    return str(prop.get("type", "any"))
