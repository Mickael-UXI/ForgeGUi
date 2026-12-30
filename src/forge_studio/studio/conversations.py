"""Conversations: what was said, what the agents did, and the files that keep both."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, ValidationError

from forge_studio.errors import ForgeError, NotFound, StudioError
from forge_studio.gateway.files import read_private_json, write_private_json
from forge_studio.ids import new_ulid
from forge_studio.projects.store import now_iso
from forge_studio.studio.providers import PROVIDERS
from forge_studio.studio.reasoning import Level

VENDORS: tuple[str, ...] = ("claude", "chatgpt")  # those that a plan can pay for
AGENT_NAMES: dict[str, str] = {
    "claude": "Claude", "chatgpt": "ChatGPT", **{p.id: p.name for p in PROVIDERS.values()}
}  # fmt: skip


def _known(agent: str) -> str:
    if agent not in AGENT_NAMES:
        raise ValueError("there is no such agent")
    return agent


Agent = Annotated[str, AfterValidator(_known)]
Role = Literal["lead", "planner", "builder", "reviewer", "tester"]
FixReason = Literal["error", "not_asked", "looks", "incomplete", "other"]
TITLE_CHARS = 60
LEFT_TO_YOU = "(Left to you. Choose what fits best and say what you chose.)"
_LISTED = re.compile(r"^(?:[-*•]\s+|\d+[.)]\s+)")
_ID = re.compile(r"^[0-9A-Z]{26}$")


class TextPart(BaseModel):
    kind: Literal["text"] = "text"
    text: str = ""


class Question(BaseModel):
    """Something that only the user can know. They choose an option, or write their own words."""

    question: str
    options: list[str] = Field(default_factory=list)
    many: bool = False  # more than one option may be chosen


class ActionPart(BaseModel):
    """One tool call of an agent."""

    kind: Literal["action"] = "action"
    id: str
    tool: str
    title: str
    risk: str
    arguments: str = ""  # readable and shortened, secrets removed
    state: Literal["waiting", "running", "done", "failed", "refused"] = "running"
    summary: str = ""
    image: str | None = None  # id of a preview the tool made
    ms: int | None = None  # how long it took, without the wait for the user
    questions: list[Question] = Field(default_factory=list)  # that it asks the user
    answers: list[str] = Field(default_factory=list)  # one for each; empty: the agent decides

    @property
    def interview(self) -> str:
        """What was asked and answered, for an agent."""
        return "\n".join(f"- {q.question}\n  {a or LEFT_TO_YOU}" for q, a in
                         zip(self.questions, self.answers, strict=False))  # fmt: skip


Sort = Literal["picture", "video", "sound", "text", "model", "roblox", "other"]


class FilePart(BaseModel):
    """A file that the user attached. The conversation has a copy of it."""

    kind: Literal["file"] = "file"
    name: str  # its path in the conversation's folder, with / between the parts
    sort: Sort
    size: int
    facts: dict[str, float] = Field(default_factory=dict)  # width, height, seconds, lines


Part = Annotated[TextPart | ActionPart | FilePart, Field(discriminator="kind")]


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens


class Task(BaseModel):
    """A piece of work that the lead gave to one agent."""

    id: str
    title: str
    role: Role
    brief: str
    agent: str
    after: list[str] = Field(default_factory=list)
    status: Literal["waiting", "working", "done", "failed", "skipped"] = "waiting"
    message: str | None = None  # the turn that does it


class Problem(BaseModel):
    code: str
    message: str
    hint: str | None = None
    action: str | None = None
    agent: str | None = None
    next: str | None = None  # who goes on in its place, in ForgeInfinity


class Message(BaseModel):
    id: str = Field(default_factory=new_ulid)
    author: str  # "you" or an agent; files keep the names of agents that are gone
    to: str | None = None  # of the user's messages: an agent, both, team or infinity
    role: Role | None = None
    round: int | None = None
    model: str | None = None
    level: Level | None = None  # how hard it thought, when the model could be told
    fix_of: str | None = None  # the user's message whose result this one wants corrected
    reason: FixReason | None = None  # what was wrong with it
    duel_of: str | None = None  # the user's message that another agent answers here too
    winner: str | None = None  # of a duel: the agent whose result the user took
    ask_first: bool = False  # the user wants questions and a plan before anything is built
    small_talk: bool = False  # the user only greets or thanks
    task: str | None = None  # title of the task that this turn does
    tasks: list[Task] = Field(default_factory=list)  # of the lead
    parts: list[Part] = Field(default_factory=list)
    status: Literal["working", "done", "stopped", "failed"] = "done"
    verdict: Literal["approved", "changes"] | None = None  # of a reviewer
    usage: Usage = Field(default_factory=Usage)
    problem: Problem | None = None
    created_at: str = Field(default_factory=now_iso)

    @property
    def text(self) -> str:
        return "\n\n".join(p.text for p in self.parts if isinstance(p, TextPart) and p.text.strip())


class Criterion(BaseModel):
    text: str
    met: bool = False
    evidence: str = ""  # what the verifier saw


class GoalRound(BaseModel):
    number: int
    met: int
    check: bool | None = None  # whether the user's command passed; None: there is none
    check_said: str = ""
    tokens: int = 0


GoalStatus = Literal[
    "asking", "draft", "working", "paused", "question", "limit", "stuck", "met", "approved"
]


class Goal(BaseModel):
    """What has to be true before the agents may stop."""

    to: str  # who works on it
    status: GoalStatus = "asking"
    criteria: list[Criterion] = Field(default_factory=list)
    check: str | None = None  # a command that only the user can write
    max_rounds: int = 8
    max_tokens: int = 1_000_000
    used: int = 0
    rounds: list[GoalRound] = Field(default_factory=list)
    question: str | None = None
    reason: str | None = None  # why it stopped
    output: str = ""  # what the check printed last

    @property
    def met(self) -> int:
        return sum(c.met for c in self.criteria)


class Conversation(BaseModel):
    version: Literal[1] = 1
    id: str = Field(default_factory=new_ulid)
    title: str = ""
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)
    messages: list[Message] = Field(default_factory=list)
    goal: Goal | None = None
    project: str | None = None  # the slug of the project that the last work was done in
    # Of a request with several versions of its result: the one that counts. Both are ids of the
    # user's messages, of the request and of the correction that made the version.
    chosen: dict[str, str] = Field(default_factory=dict)

    def head(self) -> dict[str, str]:
        return {"id": self.id, "title": self.title, "updated_at": self.updated_at}


class ConversationStore:
    """One private JSON file per conversation."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._open: dict[str, Conversation] = {}

    def _path(self, id_: str) -> Path:
        if not _ID.match(id_):  # the id comes from a URL and becomes a file name
            raise NotFound("There is no such conversation.")
        return self._folder / f"{id_}.json"

    def create(self) -> Conversation:
        conversation = Conversation()
        self._open[conversation.id] = conversation
        return conversation  # written with its first message, so empty ones leave no file

    def get(self, id_: str) -> Conversation:
        path = self._path(id_)
        if id_ not in self._open:
            data = read_private_json(path)
            if data is None:
                raise NotFound("There is no such conversation.")
            self._open[id_] = _settle(Conversation.model_validate(data))
        return self._open[id_]

    def save(self, conversation: Conversation) -> None:
        conversation.updated_at = now_iso()
        try:
            write_private_json(self._path(conversation.id), conversation.model_dump(mode="json"))
        except OSError as exc:
            raise StudioError(
                "This conversation could not be saved.",
                hint="Is the disk full, or does another program hold the file? "
                f"The computer says: {exc.strerror or exc}",
            ) from exc

    def rename(self, id_: str, title: str) -> Conversation:
        conversation = self.get(id_)
        conversation.title = title.strip()[:TITLE_CHARS] or conversation.title
        self.save(conversation)
        return conversation

    def delete(self, id_: str) -> None:
        self._path(id_).unlink(missing_ok=True)
        self._open.pop(id_, None)

    def heads(self) -> list[dict[str, str]]:
        """Newest first. A damaged file is left out here and reported when it is opened."""
        heads = []
        for path in self._folder.glob("*.json"):
            try:
                heads.append(self.get(path.stem).head())
            except (ForgeError, ValidationError):  # one bad file must not hide the others
                continue
        return sorted(heads, key=lambda head: head["updated_at"], reverse=True)


def _settle(conversation: Conversation) -> Conversation:
    """After a crash nothing is running any more, whatever the file says."""
    for message in conversation.messages:
        if message.status == "working":
            message.status = "stopped"
        for task in message.tasks:
            if task.status in ("waiting", "working"):
                task.status = "skipped"
        for part in message.parts:
            if isinstance(part, ActionPart) and part.state in ("waiting", "running"):
                part.state = "failed"
                part.summary = "The app was closed before this finished."
    goal = conversation.goal
    if goal is not None and goal.status in ("asking", "working"):
        goal.status = "paused"
        goal.reason = "The app was closed while the agents worked."
    return conversation


def find_root(conversation: Conversation, id_: str) -> str:
    """The first request behind a correction of a correction, or behind a part of a duel."""
    before = {m.id: m.fix_of or m.duel_of for m in conversation.messages if m.author == "you"}
    seen = {id_}
    while (parent := before.get(id_)) and parent not in seen:
        id_ = parent
        seen.add(id_)
    return id_


def visible(conversation: Conversation) -> list[Message]:
    """The conversation as it counts: of several versions the chosen one and what led to it."""
    before = {m.id: m.fix_of for m in conversation.messages if m.author == "you"}
    rivals = {m.id for m in conversation.messages if m.duel_of}  # reached only by a choice
    shown: set[str] = set()
    for id_, parent in before.items():
        if parent is None and id_ not in rivals:
            at: str | None = conversation.chosen.get(id_, id_)
            while at and at not in shown:
                shown.add(at)
                at = before.get(at)
    found, head = [], None
    for message in conversation.messages:
        if message.author == "you":
            head = message.id
        if head is None or head in shown:
            found.append(message)
    return found


def title_from(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()] or ["New conversation"]
    # An improved prompt begins with a heading such as "Goal"; what it is about stands below.
    headed = len(lines) > 1 and (lines[0].startswith("#") or _LISTED.match(lines[1]))
    line = _LISTED.sub("", lines[1] if headed else lines[0])
    if len(line) <= TITLE_CHARS:
        return line
    return line[:TITLE_CHARS].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


def name_of(author: str) -> str:
    return "The user" if author == "you" else AGENT_NAMES.get(author, author)
