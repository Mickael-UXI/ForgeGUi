"""Trees of Roblox instances: as a file that another program can open, and as data for the plugin."""

from __future__ import annotations

import json
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from forge_studio.roblox.tree import (
    Node,
    Value,
    color,
    double,
    enum,
    hex_color,
    script,
    to_json,
    to_xml,
    udim2,
    vector3,
)
from forge_studio.roblox.tree import cframe as at

SOURCE = 'print("<olá> & ]]>")\n\tlocal ok = 1 < 2'
LUNE = os.environ.get("FORGE_TEST_LUNE")


def place() -> list[Node]:
    part = Node(
        "Part", "Block",
        {"Size": vector3(4, 1, 2), "Color": color(255, 0, 10), "Anchored": True, "Transparency": 0.5,
         "CFrame": at((1, 2, 3), ((0, 0, 1), (0, 1, 0), (-1, 0, 0))),
         "Material": enum("Material", "Neon"), "Shape": enum("PartType", "Ball")},
        attributes={"Rarity": "Rare", "Weight": 3.5, "Tradable": True},
        tags=["Pet", "Shiny"], id="block",
    )  # fmt: skip
    sparks = Node(
        "ParticleEmitter", "Sparks",
        {"Lifetime": Value("NumberRange", (1, 2)), "Texture": "rbxassetid://1",
         "Size": Value("NumberSequence", ((0, 1), (1, 0))),
         "Color": Value("ColorSequence", ((0, (255, 0, 0)), (1, (0, 0, 255))))},
    )  # fmt: skip
    world = Node("Workspace", "Workspace").add(
        part, sparks,
        Node("WeldConstraint", "Weld", {"Part0": Value("Ref", ("block",))}),
        Node("NumberValue", "Price", {"Value": double(0.1)}),
        Node("IntValue", "Coins", {"Value": 40_000_000}),
        Node("Sound", "Song", {"SoundId": "rbxassetid://77", "Volume": 0.5}),
    )  # fmt: skip
    label = Node(
        "TextLabel", "Title",
        {"Size": udim2(0.5, 10, 1, -4), "Text": "Olá", "TextColor3": hex_color("#ff8000"),
         "AnchorPoint": Value("Vector2", (0.5, 0.5))},
    )  # fmt: skip
    screen = Node("ScreenGui", "Shop", {"ResetOnSpawn": False}).add(label)
    server = Node("ServerScriptService", "ServerScriptService")
    server.add(script("Script", "Main", SOURCE))
    return [world, Node("StarterGui", "StarterGui").add(screen), server]


@pytest.mark.skipif(LUNE is None, reason="needs FORGE_TEST_LUNE")
def test_another_program_reads_the_same_back(tmp_path: Path) -> None:
    file = tmp_path / "game.rbxlx"
    file.write_text(to_xml(place()), encoding="utf-8")
    wanted = {
        ("Workspace.Block", "Size"): "4, 1, 2",
        ("Workspace.Block", "Color"): "1, 0, 0.039215688",
        ("Workspace.Block", "CFrame"): "1, 2, 3, 0, 0, 1, 0, 1, 0, -1, 0, 0",
        ("Workspace.Block", "Material"): "Enum.Material.Neon",
        ("Workspace.Block", "Shape"): "Enum.PartType.Ball",
        ("Workspace.Block", "Anchored"): "true",
        ("Workspace.Block", "@Rarity"): "Rare",
        ("Workspace.Block", "@Weight"): "3.5",
        ("Workspace.Block", "@Tradable"): "true",
        ("Workspace.Block", "@tags"): "Pet,Shiny",
        ("Workspace.Weld", "Part0"): "Block",
        ("Workspace.Price", "Value"): "0.1",
        ("Workspace.Coins", "Value"): "40000000",
        ("Workspace.Song", "AudioContent"): "Content(Uri=rbxassetid://77)",
        ("Workspace.Sparks", "Texture"): "rbxassetid://1",
        ("Workspace.Sparks", "Lifetime"): "1, 2",
        ("Workspace.Sparks", "Size"): "0 > 1, 1 > 0",
        ("Workspace.Sparks", "Color"): "0 > 1, 0, 0, 1 > 0, 0, 1",
        ("StarterGui.Shop", "ResetOnSpawn"): "false",
        ("StarterGui.Shop.Title", "Size"): "0.5, 10, 1, -4",
        ("StarterGui.Shop.Title", "Text"): "Olá",
        ("StarterGui.Shop.Title", "AnchorPoint"): "0.5, 0.5",
        ("ServerScriptService.Main", "Source"): SOURCE,
    }
    reader = Path(__file__).parents[1] / "luau/read_place.luau"
    command = [str(LUNE), "run", str(reader), str(file), json.dumps(list(wanted))]
    done = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=60, check=False)
    assert done.returncode == 0, done.stderr
    assert dict(zip(wanted, json.loads(done.stdout), strict=True)) == wanted


def test_text_stays_text() -> None:
    """A name or a script cannot add a property or an object of its own."""
    bad = '"/></Properties></Item><Item class="Script"><Properties>\x00\x08'
    made = ET.fromstring(to_xml([Node("Folder", bad, tags=[bad]).add(script("Script", bad, bad))]))
    assert [i.get("class") for i in made.iter("Item")] == ["Folder", "Script"]
    source = made.find(".//ProtectedString")
    assert source is not None and source.text == bad.rstrip("\x00\x08")


def test_values_without_a_number_are_refused() -> None:
    with pytest.raises(ValueError, match=r"Material\.Cheese"):
        enum("Material", "Cheese")
    with pytest.raises(ValueError, match="attribute"):
        to_xml([Node("Folder", "x", attributes={"where": udim2(0, 0, 0, 0)})])


def test_the_plugin_gets_only_what_is_there() -> None:
    root = Node("Folder", "Pets")
    root.at("Shared/Config").add(script("ModuleScript", "Eggs", "return {}"))
    assert root.at("Shared/Config").children[0].name == "Eggs"
    assert len(root.children) == 1
    part = Node("Part", "P", {"Size": vector3(1, 2, 3), "Anchored": True})
    assert to_json(part) == {
        "class": "Part", "name": "P",
        "props": {"Size": {"t": "Vector3", "v": [1.0, 2.0, 3.0]}, "Anchored": True},
    }  # fmt: skip
    json.dumps([to_json(node) for node in place()])
