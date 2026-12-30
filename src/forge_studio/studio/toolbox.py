"""The one place where agents reach Forge's tools, whichever model they run on.

It decides three things a model has no say in: whether its role may use the tool, whether the
user has to be asked first, and what the page shows about the call.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from forge_studio.adapters_nonmcp.schemas import to_anthropic
from forge_studio.catalog import NEEDS_CONFIRMATION, Risk, all_tools, get_tool, risk_of
from forge_studio.errors import ForgeError, NotFound, ToolNotFound, ValidationFailed
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import get_logger
from forge_studio.models.common import ToolResult
from forge_studio.profiles import DISPATCHER, META, tools_in
from forge_studio.security.secrets import redact
from forge_studio.studio.conversations import ActionPart, Conversation, Question, Role
from forge_studio.studio.desk import OpenTools, Questions, opener
from forge_studio.studio.folders import by_agent
from forge_studio.studio.kits import KITS, choose
from forge_studio.studio.preferences import ToolAmount
from forge_studio.studio.turn import Image, ToolOutcome, Turn
from forge_studio.tools.registry import ToolDefinition
from forge_studio.tools.runner import parse_arguments, result_to_text, run_tool

if TYPE_CHECKING:
    from forge_studio.context import AppContext

log = get_logger("studio")

Decision = Literal["allow", "allow_edits", "refuse"]
MAX_ARGUMENT_CHARS = 2000
MAX_IMAGE_BYTES = 4_000_000
FEW = frozenset(META)
MAX_ANSWER_CHARS = 4000
USER = "studio"  # the name of the person's own calls in the logs
# Looking is all a planner and a reviewer may do. These write a file, but never touch the scene.
LOOKING = frozenset(
    ["forge_render_preview", "forge_render_material_preview", "forge_qc_report"]
)  # fmt: skip


def _may_use(role: Role | None, tool: ToolDefinition) -> bool:
    if role in (None, "builder"):
        return True
    if role in ("reviewer", "tester") and tool.input_model is Questions:
        return False  # they judge what is there, and nobody waits for them
    if role == "lead":  # it hands out the work and does none of it
        return risk_of(tool) == "read"
    return risk_of(tool) == "read" or tool.name in LOOKING


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _unwrap(name: str, arguments: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """A call through ``forge_call_tool`` is judged as the call it carries."""
    if name != DISPATCHER:
        return name, arguments
    inner = arguments.get("arguments", {})
    if isinstance(inner, str):
        try:
            inner = json.loads(inner)
        except ValueError:
            inner = None
    if not isinstance(arguments.get("name"), str) or not isinstance(inner, dict):
        raise ValidationFailed("Give the tool's name in `name` and its arguments in `arguments`.")
    return arguments["name"], inner


def _registered(name: str) -> ToolDefinition:
    definition = get_tool(name)
    if definition is None or definition.name == DISPATCHER:
        raise ToolNotFound(f"There is no tool {_shorten(name, 80)!r}.")
    return definition


def _open(turn: Turn, tools: list[ToolDefinition]) -> ToolOutcome:
    turn.open(tools)
    if turn.takes_more:
        names = ", ".join(tool.name for tool in tools)
        return ToolOutcome(f"Open now, and yours to call from your next answer on: {names}")
    about = "\n".join(json.dumps(to_anthropic(tool), ensure_ascii=False) for tool in tools)
    return ToolOutcome(
        f"Open now. Call them through {DISPATCHER}: the tool's name in `name`, and in `arguments` "
        f"what its input_schema asks for.\n{about}"
    )


class Toolbox:
    def __init__(self, app: AppContext, profile: str | None = None) -> None:
        self.app = app
        self._profile = tools_in(profile) if profile else None  # instead of what fits the request
        self._opener = opener()
        self._waiting: dict[str, asyncio.Future[Decision]] = {}
        self._asked: dict[str, tuple[int, asyncio.Future[list[str]]]] = {}  # number of questions
        self.on_change: Callable[[], None] = lambda: None  # the scene may look different now
        # The Studio's own tools, for what is open beside the scene.
        self.extra: Callable[[], list[ToolDefinition]] = list
        self.on_extra_change: Callable[[], None] = lambda: None
        self.on_export: Callable[[], None] = lambda: None
        self.on_media: Callable[[], None] = lambda: None  # a sound or a picture was made
        # How far a button's work is: the tool, a part from 0 to 1, and words.
        self.on_progress: Callable[[str, float, str], None] = lambda *_: None

    @property
    def _image_folder(self) -> Path:
        return self.app.home / "studio" / "images"

    # --- what an agent sees ---------------------------------------------------------------

    def tools_for(
        self, role: Role | None, amount: ToolAmount = "auto", about: Iterable[str] = ()
    ) -> list[ToolDefinition]:
        """Somebody who makes things gets those that fit the request, which ``about`` tells with
        its most telling text first, and can open more. Somebody who only looks gets them all.

        ``few`` is for small models: they look every other tool up."""
        makes = role in (None, "builder")
        if amount == "few":
            wanted = FEW if makes else {*FEW, *LOOKING, "forge_inspect_scene"}
            shown = [t for t in tools_in("core") if t.name in wanted]
        elif self._profile is not None:
            shown = self._profile
        else:
            shown = [*choose(about), self._opener] if makes else all_tools()
        return [t for t in [*shown, *self.extra()] if _may_use(role, t)]

    # --- a call of an agent ---------------------------------------------------------------

    def project(self) -> str | None:
        active = self.app.projects.active
        return active.slug if active is not None else None

    async def call(self, turn: Turn, name: str, arguments: dict[str, Any]) -> ToolOutcome:
        try:
            tool_name, values = _unwrap(name, arguments)
            own_tools = [*self.extra(), self._opener]
            extra = next((t for t in own_tools if t.name == tool_name), None)
            definition = extra or _registered(tool_name)
            if not self._allowed(turn, definition):
                raise ToolNotFound(
                    f"{definition.name} is not available in your role.",
                    hint="Leave changes to the builder and describe what should change.",
                )
            params = parse_arguments(definition, values)
            opened = self._found(params) if isinstance(params, OpenTools) else []
        except ForgeError as exc:  # the model's own mistake; it can read this and try again
            return ToolOutcome(f"{exc.message} {exc.hint or ''}".strip(), ok=False)

        risk = risk_of(definition)
        own = extra is not None and extra.group != "media"
        changed = self.on_extra_change if own else self._changed_by(definition)
        action = ActionPart(
            id=new_ulid(), tool=definition.name, title=definition.title, risk=risk,
            arguments=_shorten(
                json.dumps(redact(values), indent=2, ensure_ascii=False), MAX_ARGUMENT_CHARS
            ),
        )  # fmt: skip
        if isinstance(params, Questions):
            return await self._interview(turn, action, params)
        if isinstance(params, OpenTools):
            action.state, action.summary = "done", ", ".join([*params.kits, *params.tools])
            turn.show_action(action)
            return _open(turn, opened)
        if self._must_ask(turn, risk) and not await self._ask(turn, action):
            return ToolOutcome(
                "The user did not allow this call. Do not repeat it; ask what they want instead.",
                ok=False,
            )
        action.state = "running"
        turn.show_action(action)
        started = time.monotonic()
        mine = by_agent.set(True)  # so the files that it changes are kept for the way back
        try:
            result = await run_tool(
                definition, self.app, params, client=f"studio:{turn.message.author}"
            )
        except asyncio.CancelledError:
            action.state, action.summary = "failed", "Stopped."
            turn.show_action(action)
            changed()
            raise
        finally:
            by_agent.reset(mine)
        action.ms = round((time.monotonic() - started) * 1000)
        outcome = ToolOutcome(result_to_text(result), ok=result.ok)
        self._add_images(result, action, outcome)
        action.state = "done" if result.ok else "failed"
        action.summary = _shorten(
            result.error.message if result.error else result.summary, 300
        )  # fmt: skip
        turn.show_action(action)
        if risk != "read":
            changed()
        if result.ok and definition.name.startswith("forge_export"):
            self.on_export()
        return outcome

    def _changed_by(self, definition: ToolDefinition) -> Callable[[], None]:
        """Sounds and pictures are files; the scene stays as it is."""
        return self.on_media if definition.group == "media" else self.on_change

    @staticmethod
    def _allowed(turn: Turn, definition: ToolDefinition) -> bool:
        """The dispatcher reaches every tool, and only those who may change things have it. A call
        that names the tool itself, although it was not shown, means the same."""
        return definition.name in turn.tools or DISPATCHER in turn.tools

    @staticmethod
    def _found(wanted: OpenTools) -> list[ToolDefinition]:
        names = [name for kit in wanted.kits for name in KITS[kit].tools] + wanted.tools
        if not names:
            raise ValidationFailed("Name a kit or a tool.")
        return [_registered(name) for name in dict.fromkeys(names)]

    @staticmethod
    def _must_ask(turn: Turn, risk: Risk) -> bool:
        if risk not in NEEDS_CONFIRMATION:
            return False
        return risk != "destructive" or not turn.scope.allow_edits  # network and cost: every time

    async def _ask(self, turn: Turn, action: ActionPart) -> bool:
        answer: asyncio.Future[Decision] = asyncio.get_running_loop().create_future()
        self._waiting[action.id] = answer
        action.state = "waiting"
        turn.show_action(action)
        try:
            decision = await answer
        except asyncio.CancelledError:
            action.state, action.summary = "refused", "Stopped before you answered."
            turn.show_action(action)
            raise
        finally:
            del self._waiting[action.id]
        if decision == "refuse":
            action.state, action.summary = "refused", "You did not allow this."
            turn.show_action(action)
            return False
        if decision == "allow_edits":
            turn.scope.allow_edits = True
        return True

    def answer(self, action_id: str, decision: Decision) -> None:
        waiting = self._waiting.get(action_id)
        if waiting is None or waiting.done():
            raise NotFound("This question was already answered.")
        waiting.set_result(decision)

    async def _interview(self, turn: Turn, action: ActionPart, asked: Questions) -> ToolOutcome:
        """Show the questions in the conversation and wait for the user's words."""
        answer: asyncio.Future[list[str]] = asyncio.get_running_loop().create_future()
        self._asked[action.id] = len(asked.questions), answer
        action.questions = [Question(**q.model_dump()) for q in asked.questions]
        action.state = "waiting"
        turn.show_action(action)
        try:
            action.answers = await answer
        except asyncio.CancelledError:
            action.state, action.summary = "refused", "Stopped before you answered."
            turn.show_action(action)
            raise
        finally:
            del self._asked[action.id]
        action.state = "done"
        turn.show_action(action)
        return ToolOutcome(f"The user answered:\n{action.interview}", ok=True)

    def answer_questions(self, action_id: str, answers: list[str]) -> None:
        number, waiting = self._asked.get(action_id, (0, None))
        if waiting is None or waiting.done():
            raise NotFound("This question was already answered.")
        if len(answers) != number:
            raise ValidationFailed("Give one answer for each question. It may be empty.")
        waiting.set_result([_shorten(a.strip(), MAX_ANSWER_CHARS) for a in answers])

    # --- pictures -------------------------------------------------------------------------

    def _add_images(self, result: ToolResult[Any], action: ActionPart, out: ToolOutcome) -> None:
        for artifact in result.artifacts:
            path = Path(artifact.path)
            if not artifact.kind.endswith("_png") or path.suffix.lower() != ".png":
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            if action.image is None:
                try:
                    action.image = self.keep_image(data)
                except OSError as exc:  # a full disk: the work is done all the same
                    log.warning("the picture of an answer cannot be kept: %s", exc)
            if len(data) <= MAX_IMAGE_BYTES:
                out.images.append(Image("image/png", data))

    def keep_image(self, data: bytes) -> str:
        """A copy, because the next preview of the project replaces the file."""
        folder = self._image_folder
        folder.mkdir(parents=True, exist_ok=True)
        id_ = new_ulid()
        (folder / f"{id_}.png").write_bytes(data)
        return id_

    def image_path(self, id_: str) -> Path:
        path = self._image_folder / f"{id_}.png"
        if not id_.isalnum() or not path.is_file():
            raise NotFound("This picture is gone.")
        return path

    def forget_images(self, conversation: Conversation) -> None:
        for message in conversation.messages:
            for part in message.parts:
                if isinstance(part, ActionPart) and part.image and part.image.isalnum():
                    (self._image_folder / f"{part.image}.png").unlink(missing_ok=True)

    # --- a call of the person using the app -------------------------------------------------

    async def call_as_user(self, name: str, arguments: dict[str, Any]) -> ToolResult[Any]:
        """A button in the app. Pressing it is the permission."""
        definition = _registered(name)
        params = parse_arguments(definition, arguments)

        async def report(part: float, words: str) -> None:
            self.on_progress(name, part, words)

        result = await run_tool(definition, self.app, params, report, client=USER)
        if risk_of(definition) != "read":
            self._changed_by(definition)()
        if result.ok and definition.name.startswith("forge_export"):
            self.on_export()
        return result
