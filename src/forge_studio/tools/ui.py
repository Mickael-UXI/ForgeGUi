"""The interface of a game: kits of parts, and whole screens with their code."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.ui import CreateUiKitInput, CreateUiScreenInput, UiKitData, UiScreenData
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_create_ui_kit",
    title="Create an interface kit",
    group="media",
    what="Draws all parts of a game's interface in one style: buttons in four colours with normal, hover, pressed and disabled states, windows, headers, cards, slots, bars, tabs, switches, fields, badges and 50 icons. Parts are PNG files with their 9-slice borders in kit.json, so that an engine stretches the middle and not the corners. Styles: cartoon, fantasy, scifi, pixel, minimal, wood and spooky, each with your own colours if you like.",
    when="Once for a game, before its screens, so that they all look alike.",
    returns="An overview picture, the folder with the parts, and the contrast of text on them.",
    input_model=CreateUiKitInput,
    data_model=UiKitData,
    hints=ToolHints(),
    engine="procedural",
    example={"name": "forest_ui", "style": "cartoon", "colors": {"primary": "#7AC74F"}},
)
async def create_ui_kit(
    app: AppContext, params: CreateUiKitInput, ctx: ToolCallContext
) -> ToolOutput[UiKitData]:
    file, artifacts, warnings = await app.media.ui_kit(params)
    weak = {k: v for k, v in file.info["contrast"].items() if v < 4.5}
    if weak:
        warnings = [*warnings, f"Hard to read: {', '.join(f'{k} ({v:g} to 1)' for k, v in weak.items())}. Text needs 4.5; choose a lighter or darker colour there."]  # fmt: skip
    return ToolOutput(
        summary=f"Made the interface kit '{file.name}' in the style {params.style} with {file.info['parts']} parts.",
        data=UiKitData(file=file, contrast=file.info["contrast"]), artifacts=artifacts[:1], warnings=warnings,
        next_steps=["forge_create_ui_screen"],
    )  # fmt: skip


@forge_tool(
    name="forge_create_ui_screen",
    title="Create an interface screen",
    group="media",
    what="Lays out a whole screen for a phone, tablet or computer and draws it. Start from a template (main_menu, hud, inventory, shop, settings, quests, leaderboard, reward, dialog, loading) and change parts of it by their id, or describe all parts yourself. It measures what people stumble over: things too small for a finger, too close or on top of each other, off the safe area, text that is cut, too small or hard to read, more than one main action. It writes a Roblox module (Luau, builds everything with Instance.new and adapts to the screen), a web page, and screen.json with all parts.",
    when="For every screen of a game. Read the findings, change the parts and make it again until nothing is wrong.",
    returns="A preview, the findings with the id of each part, and the place and size of every part.",
    input_model=CreateUiScreenInput,
    data_model=UiScreenData,
    hints=ToolHints(),
    engine="procedural",
    example={
        "name": "egg_shop", "template": "shop", "style": "cartoon", "texts": {"window": "Egg shop"},
        "remove": ["ware_4"], "device": "phone_landscape",
    },
)  # fmt: skip
async def create_ui_screen(
    app: AppContext, params: CreateUiScreenInput, ctx: ToolCallContext
) -> ToolOutput[UiScreenData]:
    (file, artifacts, warnings), it = await app.media.ui_screen(params)
    findings, places = it.findings, it.places
    wrong = sum(f.level == "wrong" for f in findings)
    state = (
        f"{wrong} {'thing is' if wrong == 1 else 'things are'} wrong"
        if wrong
        else "nothing is wrong"
    )
    if len(findings) > wrong:
        state += f", {len(findings) - wrong} worth a look"
    return ToolOutput(
        summary=f"Made the screen '{file.name}' for {params.device} with {len(places)} parts; {state}.",
        data=UiScreenData(file=file, findings=findings, parts=places), artifacts=artifacts, warnings=warnings,
        next_steps=["forge_create_ui_screen", "forge_create_ui_kit"],
    )  # fmt: skip
