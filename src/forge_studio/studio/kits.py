"""Tool kits: an agent is shown the tools for what was asked, and opens others when it needs them.

A model reads every tool's description again with each step of its work. All of them together are
longer than most conversations, and somebody with ninety tools in front of them picks worse than
with thirty. So the words of the request choose the kits. That is a guess, and a wrong one does no
harm: the agent sees the list of kits in ``forge_open_tools`` and opens what is missing.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache

from forge_studio.adapters_nonmcp.schemas import to_openai
from forge_studio.catalog import get_tool
from forge_studio.tools.registry import ToolDefinition

MOST_TOKENS = 20_000  # that the descriptions of what a request brings may take


def _names(short: str) -> tuple[str, ...]:
    return tuple(f"forge_{name}" for name in short.split())


# Look, build something simple, move it, check it, hand it over: no work goes without these.
ALWAYS = _names(
    "open_project create_project list_projects save_project get_workspace_state undo "
    "inspect_scene render_preview build_model create_3d_object transform_object duplicate_object "
    "delete_object validate_asset export_asset get_job_status search_tools call_tool"
)


@dataclass(frozen=True)
class Kit:
    name: str
    about: str  # one line, because an agent reads all of them in each request
    tools: tuple[str, ...]
    words: str  # Portuguese and English, without accents; a * stands for any ending


def _kit(name: str, about: str, tools: str, words: str) -> Kit:
    return Kit(name, about, _names(tools), words)


KITS: dict[str, Kit] = {
    kit.name: kit
    for kit in (
        _kit(
            "modeling", "Things made of parts, such as a weapon, a house or a car, with colours.",
            "build_model create_3d_object create_prop create_pbr_material apply_material",
            "objeto* object* model* prop props item itens items espada* sword* arma armas weapon* "
            "escudo* shield* machado* axe axes martelo* hammer* casa casas house* predio* "
            "building* torre* tower* ponte* bridge* porta portas door* cadeira* chair* mesa mesas "
            "table* cama camas bed beds movel moveis furniture carro* car cars veiculo* vehicle* "
            "barco* boat* aviao avioes plane* nave naves spaceship* foguete* rocket* bau baus "
            "chest* caixa* box boxes barril barris barrel* moeda* coin* gema* gem gems cristal "
            "cristais crystal* pocao pocoes potion* trofeu* trophy* arvore* tree* pedra* rock* "
            "flor flores flower* ovo ovos egg eggs comida* food fruta* fruit* lampada* lamp* "
            "estatua* statue* brinquedo* toy toys",
        ),
        _kit(
            "maps", "Whole places: game maps, islands, terrain, villages, many objects strewn.",
            "create_game_map create_map create_terrain scatter_objects create_prop create_block_prop "
            "build_model",
            "mapa* map maps mundo* world* cenario* scenery cena cenas scene scenes ilha* island* "
            "floresta* forest* selva* jungle* terreno* terrain* montanha* mountain* colina* hill "
            "hills vulcao vulcoes volcan* vila vilas vilarejo* village* cidade* city cities town* "
            "rua ruas street* estrada* road roads deserto* desert* praia* beach* oceano* ocean* "
            "mar sea rio rios river* lago* lake* caverna* cave caves dungeon* masmorra* castelo* "
            "castle* lobby lobbies spawn arena* obby obbies parkour tycoon* simulador* simulator* "
            "brainrot* roube roubar steal fase fases level levels nivel niveis pista* track* slop "
            "speedrun* speed_run* corrida* escape* "
            "campo* fazenda* farm* jardim jardins garden* parque* park parks praca* paisage* "
            "landscape* ambiente* environment* bioma* biome* zona* zone* regiao regioes region*",
        ),
        _kit(
            "starters", "A whole new game to start from: saving, shop and screens, ready for Studio.",
            "create_game_starter",
            "tycoon* fabrica* factory factories obby* parkour* starter* jogo_completo jogo_inteiro jogo_novo novo_jogo "
            "cria_um_jogo crie_um_jogo criar_um_jogo faz_um_jogo faca_um_jogo full_game whole_game "
            "new_game make_a_game create_a_game",
        ),
        _kit(
            "shapes", "Change a shape: holes and cuts, round edges, mirror, repeat, smooth, thicken.",
            "apply_modifier boolean_operation bevel_edges subdivide set_shading",
            "arredond* redond* round rounded chanfr* bevel* chamfer* boolean* furo* furar furad* "
            "buraco* hole* corte cortes cortar cortad* cut cuts recort* suaviz* smooth* liso lisa "
            "espelh* mirror* simetri* symmetr* array* subdiv* modificador* modifier* grossura "
            "espessura thick* entalh* carve*",
        ),
        _kit(
            "mesh", "Single faces and edges, fewer triangles, repair, join, split, pivot, import.",
            "edit_mesh cleanup_mesh join_objects separate_objects set_pivot apply_transforms "
            "inspect_mesh import_model",
            "malha* mesh* vertice* vertex vertices aresta* edge edges poligon* polygon* triangul* "
            "triangle* lowpoly poly decimat* reduz* reduc* reduce* otimiz* optimi* junta juntar "
            "junte join* merge* separa* separe* pivo* origem origin import* glb gltf fbx obj stl "
            "blend limpa limpar limpe clean* topolog*",
        ),
        _kit(
            "materials", "Colours, metal, glass, glow, and patterns such as wood, stone or rust.",
            "create_pbr_material create_procedural_material apply_material "
            "render_material_preview inspect_material material_library_save "
            "material_library_load material_library_list",
            "cor cores color* colour* pinta* pinte paint* material* materiais metal* dourad* ouro "
            "gold* prata prateado silver* bronze* ferro steel vidro* glass madeira* wood* marmore* "
            "marble* tijolo* brick* plastic* borracha* rubber* ferrugem rust* brilh* glow* shiny "
            "neon transparen* vermelh* red azul azuis blue verde* green amarel* yellow* roxo* "
            "roxa* purple laranja* orange pret* black branc* white cinza* gray grey rosa* pink "
            "marrom brown",
        ),
        _kit(
            "textures", "UV maps, image textures, baking materials into images, texture sizes.",
            "generate_uv inspect_uv manage_uv_textures bake_textures assign_texture "
            "set_texture_resolution",
            "textur* uv uvs unwrap* bake* baking pbr 512 1024 2048 4096 resoluc* resolution*",
        ),
        _kit(
            "characters", "People and animals with a skeleton, face, hair, clothes and gear.",
            "create_character animate_character add_rig export_roblox_clips",
            "personage* character* npc npcs avatar* pessoa* person people heroi* heroina* hero "
            "heroes vilao viloes villain* guerreir* warrior* cavaleir* knight* ninja* soldado* "
            "soldier* robo robos robot* humano* human* boneco* jogador* player* menin* garot* boy "
            "boys girl* homem homens mulher* man men woman women zumbi* zombie* vendedor* pirata* "
            "pirate* mago* bruxa* bruxo* witch* wizard* rei rainha* king queen princes* prince* "
            "roupa* outfit* clothes cabelo* hair rosto* face inimig* enem* villager* r6 r15",
        ),
        _kit(
            "creatures", "Pets, monsters, bosses and dragons, ready or from described pieces.",
            "create_creature build_creature animate_object export_roblox_clips",
            "pet pets criatura* creature* monstr* monster* animal animais animals bicho* fera "
            "feras beast* dragao dragoes dragon* chefao chefoes chefe* boss* mascot* guardia* "
            "guardian* cachorro* dog dogs gato* cat cats lobo* wolf wolves cavalo* horse* cobra* "
            "serpent* snake* hidra* hydra* passaro* bird* peixe* fish* tubarao shark* aranha* "
            "spider* unicorn* fenix phoenix* slime* dinossauro* dinosaur* urso* bear bears leao "
            "leoes lion* tigre* tiger* macaco* monkey* curupira* saci* iara* boitata* "
            "mapinguari* boto botos cuca mula",
        ),
        _kit(
            "animation", "Clips for characters and objects, own keyframes, rigs, Roblox clips.",
            "animate_character animate_object set_keyframes list_animations manage_animation "
            "add_rig export_roblox_clips",
            "anima animar anime animad* animac* animand* animat* corre correr correndo run runs "
            "running anda andar andando walk* pula pular pulando pulo* jump* danca* dance* "
            "dancing ataca* attack* golpe* movimento* motion* mexe mexer mexendo gira girar "
            "girando spin* flutuar flutuando hover* clip clips pose poses emote* idle rig rigs "
            "esqueleto* skeleton* keyframe*",
        ),
        _kit(
            "sound", "Sound effects, background sound of a place, music, songs note by note.",
            "create_sound create_ambience create_music compose_song list_media",
            "som sons sonor* sound* sfx audio* musica* music* cancao cancoes song* trilha* "
            "melodia* melody melodies batida* beat beats ritmo* barulho* noise* ambiencia* "
            "ambience rap funk samba lofi jingle*",
        ),
        _kit(
            "pictures", "Covers, thumbnails, icons, 2D sprites and effect sheets for particles.",
            "create_thumbnail create_sprite create_vfx list_media",
            "thumb* miniatura* icone* icon icons capa capas cover* imagem imagens image* foto* "
            "photo* picture* desenho* drawing* poster* banner* sprite* 2d pixelart logo logos "
            "logotipo* vfx particula* particle* efeito* effect* fumaca smoke explos* faisca* "
            "spark* decal* adesivo* emblema* badge* anuncio*",
        ),
        _kit(
            "interface", "Buttons, windows and icons of a game in one style, and its screens.",
            "create_ui_kit create_ui_screen create_sprite list_media",
            "tela telas screen* interface* ui gui guis hud menu* botao botoes button* loja* shop "
            "shops store* inventario* inventory inventories painel paineis panel* placar* "
            "scoreboard* leaderboard* ranking* dialogo* dialog* hotbar*",
        ),
        _kit(
            "video", "Film the scene with a moving camera; cut shots, titles and music together.",
            "render_video edit_video list_media",
            "trailer* video* teaser* filme* filma* movie* film films cutscene* cinematic* gravar "
            "gravac* camera* legenda* caption* montage* tiktok youtube reels",
        ),
        _kit(
            "checks", "Is it ready: quality report, sizes for an engine, what exported files hold.",
            "qc_report validate_scale inspect_asset inspect_mesh list_assets get_asset",
            "verific* confere confira cheque* checa* check* valid* teste testes testar test tests "
            "pronto pronta ready qualidade* quality problema* problem* medida* measure* tamanho* "
            "size sizes escala* scale*",
        ),
        _kit(
            "versions", "Save a state of the project and go back to one.",
            "snapshot list_snapshots restore_snapshot",
            "versao versoes version* snapshot* volta voltar volte desfaz* desfaca undo restaur* "
            "restore* anterior* previous* backup*",
        ),
        _kit(
            "workshop", "Blender itself, running jobs, and what Forge can do.",
            "check_blender server_info describe_capabilities recommend_pipeline explain_tool "
            "list_jobs cancel_job",
            "blender job jobs capacidade* capabilit* ferramentas tools",
        ),
    )
}  # fmt: skip


@cache
def pattern(words: str) -> re.Pattern[str]:
    """Finds any of the words in a plain text. A * is any ending, and _ stands between two words."""
    each = (w.replace("*", "[a-z0-9]*").replace("_", "[^a-z0-9]+") for w in words.split())
    return re.compile(rf"(?<![a-z0-9])(?:{'|'.join(each) or '(?!)'})(?![a-z0-9])")


def plain(text: str) -> str:
    """In small letters and without accents."""
    split = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in split if not unicodedata.combining(c))


def _kits_for(text: str) -> list[Kit]:
    """Those that the text has words of, the most words first."""
    said = plain(text)
    found = {name: len(set(pattern(kit.words).findall(said))) for name, kit in KITS.items()}
    return [KITS[name] for name in sorted(KITS, key=lambda name: -found[name]) if found[name]]


@cache
def _tokens(name: str) -> int:
    tool = get_tool(name)
    return tokens_of(tool) if tool else 0


def tokens_of(tool: ToolDefinition) -> int:
    """About what its description takes in a request."""
    return len(json.dumps(to_openai(tool))) // 4


def choose(about: Iterable[str]) -> list[ToolDefinition]:
    """The tools for a request. ``about``: the texts that say what it is, the most telling first."""
    names = dict.fromkeys(ALWAYS)
    room = MOST_TOKENS - sum(_tokens(name) for name in names)
    kits = list(dict.fromkeys(kit.name for text in about for kit in _kits_for(text)))
    for kit in kits or ["modeling"]:
        new = [name for name in KITS[kit].tools if name not in names]
        size = sum(_tokens(name) for name in new)
        if size <= room:
            room -= size
            names |= dict.fromkeys(new)
    return [tool for name in names if (tool := get_tool(name))]


def in_words() -> str:
    return "\n".join(f"{kit.name}: {kit.about}" for kit in KITS.values())
