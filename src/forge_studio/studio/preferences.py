"""What the user chose in the app. No secrets: those are in the accounts' own places."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from forge_studio.gateway.files import write_private_json
from forge_studio.studio.conversations import Agent
from forge_studio.studio.kept import read_kept
from forge_studio.studio.reasoning import Level

Connection = Literal["account", "key"]
ToolAmount = Literal["few", "auto"]  # to begin with; an agent reaches the others too


class _Section(BaseModel):
    model_config = ConfigDict(extra="ignore")  # a file of a newer version still opens


class AgentPreferences(_Section):
    via: Connection = "account"  # the plan (Claude Code, ChatGPT), or an API key
    model: str | None = Field(None, max_length=120)


class ProviderPreferences(_Section):
    """A provider of :mod:`forge_studio.studio.providers`. Without a model it is not used."""

    model: str | None = Field(None, max_length=200)
    address: str | None = Field(None, max_length=500)  # of a server on this computer, or an own one
    tools: ToolAmount = "few"

    @field_validator("tools", mode="before")
    @classmethod
    def _of_0_1(cls, value: object) -> object:
        return "auto" if value in ("core", "all") else value


class LimitPreferences(_Section):
    """What the user allows. Empty: the settings of the app decide."""

    steps: int | None = Field(None, ge=1, le=500)
    run_tokens: int | None = Field(None, ge=1_000, le=100_000_000)
    day_tokens: int | None = Field(None, ge=1_000, le=1_000_000_000)


class LookPreferences(_Section):
    theme: Literal["white", "black", "purple", "blue", "cyan", "custom"] = "black"
    color: str = Field("#c09fd2", pattern=r"^#[0-9a-fA-F]{6}$")  # of the theme "custom"
    light: bool = False  # whether the theme "custom" has a light background
    dots: bool = True
    motion: bool = True
    names: bool = True  # the rail shows the names of the areas
    lean: bool = False  # for slow computers: no glow, no shadows, nothing moves

    @property
    def is_light(self) -> bool:
        return self.theme == "white" or (self.theme == "custom" and self.light)


class FolderPreferences(_Section):
    """A folder of the user that is open in the app."""

    path: str | None = Field(None, max_length=4000)
    agents: bool = True  # whether the agents may use it too


class TeamPreferences(_Section):
    planner: Agent | None = "claude"
    builder: Agent = "chatgpt"
    reviewer: Agent | None = "claude"
    rounds: int = Field(2, ge=1, le=5)


class UltraPreferences(_Section):
    parallel: int = Field(2, ge=1, le=4)  # how many agents work at the same time


class DuelPreferences(_Section):
    rivals: list[Agent] = Field(default_factory=lambda: ["claude", "chatgpt"], max_length=4)


class InfinityPreferences(_Section):
    """The chain of :mod:`forge_studio.studio.infinity`: who comes after whom, and who may take
    part. Without a choice those take part that cannot cost money."""

    order: list[str] = Field(default_factory=list, max_length=60)
    use: dict[str, bool] = Field(default_factory=dict)


class JourneyPreferences(_Section):
    zone: str = Field("auto", max_length=60, pattern=r"^[A-Za-z0-9_+\-/]+$")  # as "Europe/Lisbon"
    minutes: int = Field(30, ge=5, le=600)  # the goal of a day
    days: int = Field(4, ge=1, le=7)  # and of a week


def _joined(old: dict[str, Any], part: dict[str, Any]) -> dict[str, Any]:
    new = dict(old)
    for key, value in part.items():
        was = old.get(key)
        new[key] = _joined(was, value) if isinstance(was, dict) and isinstance(value, dict) else value  # fmt: skip
    return new


class Preferences(_Section):
    claude: AgentPreferences = Field(default_factory=AgentPreferences)
    chatgpt: AgentPreferences = Field(default_factory=AgentPreferences)
    providers: dict[str, ProviderPreferences] = Field(default_factory=dict)
    team: TeamPreferences = Field(default_factory=TeamPreferences)
    ultra: UltraPreferences = Field(default_factory=UltraPreferences)
    duel: DuelPreferences = Field(default_factory=DuelPreferences)
    infinity: InfinityPreferences = Field(default_factory=InfinityPreferences)
    limits: LimitPreferences = Field(default_factory=LimitPreferences)
    look: LookPreferences = Field(default_factory=LookPreferences)
    journey: JourneyPreferences = Field(default_factory=JourneyPreferences)
    vault: FolderPreferences = Field(default_factory=FolderPreferences)
    code: FolderPreferences = Field(default_factory=FolderPreferences)
    level: Level = "medium"  # how hard the models think
    skills_off: list[str] = Field(default_factory=list)
    language: Literal["auto", "en", "pt"] = "auto"
    direct: bool = False  # ignore the proxies and addresses that are set on this computer
    updates: bool = True  # ask GitHub at each start whether there is a newer version
    toured: bool = False  # the tour was finished or skipped
    tabs: list[str] = Field(default_factory=list, max_length=40)  # the open conversations

    def with_part(self, part: dict[str, Any]) -> Preferences:
        """These, with some of them changed. What ``part`` does not name stays as it is now."""
        return Preferences.model_validate(_joined(self.model_dump(), part))

    def of(self, agent: Agent) -> AgentPreferences:
        """The connection of Claude or ChatGPT; every other agent only knows a key."""
        if agent == "claude":
            return self.claude
        if agent == "chatgpt":
            return self.chatgpt
        return AgentPreferences(via="key", model=self.provider(agent).model)

    def provider(self, agent: Agent) -> ProviderPreferences:
        return self.providers.get(agent) or ProviderPreferences()

    def model_of(self, agent: Agent) -> str | None:
        return self.of(agent).model


class PreferenceFile:
    def __init__(self, path: Path) -> None:
        self._path = path
        self.value = read_kept(path, Preferences)

    def replace(self, value: Preferences) -> None:
        write_private_json(self._path, value.model_dump(mode="json"))
        self.value = value
