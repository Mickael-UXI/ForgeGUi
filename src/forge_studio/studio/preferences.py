"""What the user chose in the app. No secrets: those are in the accounts' own places."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from forge_studio.gateway.files import read_private_json, write_private_json
from forge_studio.logging_setup import get_logger
from forge_studio.studio.conversations import Agent

log = get_logger("studio.preferences")
Connection = Literal["account", "key"]


class _Section(BaseModel):
    model_config = ConfigDict(extra="ignore")  # a file of a newer version still opens


class AgentPreferences(_Section):
    via: Connection = "account"  # the plan (Claude Code, ChatGPT), or an API key
    model: str | None = Field(None, max_length=120)


class TeamPreferences(_Section):
    planner: Agent | None = "claude"
    builder: Agent = "chatgpt"
    reviewer: Agent | None = "claude"
    rounds: int = Field(2, ge=1, le=5)


class Preferences(_Section):
    claude: AgentPreferences = Field(default_factory=AgentPreferences)
    chatgpt: AgentPreferences = Field(default_factory=AgentPreferences)
    team: TeamPreferences = Field(default_factory=TeamPreferences)
    language: Literal["auto", "en", "pt"] = "auto"

    def of(self, agent: Agent) -> AgentPreferences:
        return self.claude if agent == "claude" else self.chatgpt

    def model_of(self, agent: Agent) -> str | None:
        return self.of(agent).model


class PreferenceFile:
    def __init__(self, path: Path) -> None:
        self._path = path
        self.value = Preferences()
        try:
            self.value = Preferences.model_validate(read_private_json(path) or {})
        except ValidationError:
            log.warning("%s is damaged; the defaults are used", path)

    def replace(self, value: Preferences) -> None:
        write_private_json(self._path, value.model_dump(mode="json"))
        self.value = value
