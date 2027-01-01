"""What the prompt improver knows about kinds of Roblox games.

Without this it invents demands: a map of 800 studs with six lands and hundreds of trees, which an
agent then builds from bare discs. So it hears what such a game lives from, what the app really
makes in one step, and what is worth asking.
"""

from __future__ import annotations

from dataclasses import dataclass

from forge_studio.maps import GAMES, THEMES
from forge_studio.starters import KINDS as READY
from forge_studio.studio.kits import pattern, plain

MOST_GENRES = 2
_GAME = "jogo* game* roblox mapa* map maps lobby lobbies servidor* server*"
_PLACE = "mapa* map maps mundo* world* lobby lobbies cenario*"

INTRO = """\
The wish belongs to a Roblox game. What follows is true for such games and for what Forge Studio
makes. Take what fits, and let the user's own words win.
"""
BUILDER = f"""\
The map comes from the game map builder: one call makes the whole map in the scale of a player, with
ground, cliffs, plants, landmarks, start, shop, boards and every place that the game needs. Say so
under the technical part, as settings: {{kind}}, a theme, the title on the sign, places (2 to 12),
slots (4 to 12), size (compact, normal or large). Themes: {", ".join(THEMES)}.
The builder decides colours and the number of plants, so write none of them for the map, and never
ask for a map of single shapes. Write `studs` true when the user asks for a slop map or one with
studs; a lane has them anyway. What the user wants besides, such as creatures, a building or a
landmark, is a list of its own, made after the map and put where it belongs in it.
"""
WHOLE = """\
For {kinds} the app also writes the whole game, not only its map: `forge_create_game_starter`, with
saving, a shop, screens for phones and checks on the server. When the user wants a game to play and
not only a map, say so under the technical part, with game, theme and title, and list only what is
to change in it.
"""
UNKNOWN = f"""\
It is open which kind of game it is. The builder makes {", ".join(f"`{kind}`" for kind in GAMES)}.
Assume the one that is closest to the wish, and make the kind of game your first question.
"""


@dataclass(frozen=True)
class Genre:
    words: str  # that say it alone: without accents, a * for any ending, _ between two words
    weak: str  # that only count beside a word for a game or a map
    facts: str
    kind: str = ""  # of the map builder
    unless: str = ""  # words that say that another kind of game is meant


GENRES = (
    Genre(
        "roube_um roube_uma steal_a steal_an brainrot*", "roube roubar roubo steal stealing", """\
"Steal a ..." game: creatures come along a belt through the middle. Whoever pays for one takes it to a
pedestal in the own base, where it earns coins every second. Others can break in and carry it off, and
a pad locks the gate for a while. Places are the bases, one for each player (8); slots are the
pedestals in each (8).
People remember the creatures. Name three to six, each with a rarity, a height, a body of its own (on
four legs, a snake, sitting, a box) and one joke or odd trait. The same body in other colours looks
cheap. Two or three stand on pedestals as an example, the rest on the belt.
Ask what is stolen and how funny or scary it is, and how many play at once.""", "steal"),
    Genre(
        "simulador* simulator*", "", """\
Simulator: a start with shops, then zones behind gates that open one after the other. One breaks
things, sells what falls out, buys pets from eggs that make it faster, and opens the next zone, which
costs about ten times as much. Places are the zones (5); slots are the things to break in each (8). Each
zone has a theme of its own.
Say for each zone, in order: its theme, what is broken there and which egg stands there.
Ask what is collected, and which lands come in which order.""", "simulator"),
    Genre(
        "tycoon*", "fabrica* factory factories", """\
Tycoon: everybody builds a factory on a plot of their own. Droppers make goods, a belt carries them
through upgraders to the till, and pads on the ground sell the next part. Places are the plots (6);
slots are the things to buy on each (8).
Name the things to buy in order, from the first cheap dropper to the last proud piece that others see
from afar, with prices that grow by half or double each time.
Ask what the factory makes, and what the last piece is.""", "tycoon"),
    Genre(
        "obby obbies parkour", "pular pulo pulos jump jumps jumping", """\
Obby: stages of jumps over the sky, each with another obstacle and a checkpoint before it, harder from
stage to stage, up to the finish. Places are the stages (10); slots are the jumps in each (8). The
builder has twelve obstacles: rocks, crates, mushrooms, beams, lava, pillars, hoops, floors that
vanish, gates, moving floors, glass that breaks, and spinning bars.
Say how hard it begins and ends, and what one wins at the finish.
Ask for whom it is (small children, everybody, experts), and how many stages it has.""", "obby"),
    Genre(
        "speedrun* speed_run* 1_speed", "corrida* escape* fuga fugir fuja speed velocidade", """\
Speed run or escape run: everybody runs from a lobby down one long lane, through one land after
another, to the finish, and gets faster or stronger on the way. Places are the lands (6, up to 12);
slots are the places along each (8). The lane, the cliffs, the flags and the studs are the builder's.
Name the lands in order and what is collected in them.
Ask what one collects, what makes one faster, and what waits at the finish.""", "lane",
        unless="kart* carro* car cars moto* terror horror room sala salas"),
    Genre(
        "arena*", "batalha* battle* pvp times teams capturar capture captura", """\
Arena for two teams: two castles, three lanes with cover, zones to capture in between, a crowd, and a
lobby behind glass for those who wait. Places are the zones (3); slots are the hiding places of each
team (8). Both halves are the same, so neither team has the better one.
Say how a round goes: how long it is, what gives points, what happens at the end.
Ask what one fights with, and how many are in a team.""", "arena"),
    Genre(
        "rpg rpgs", "missao missoes quest quests aventura* adventure* masmorra* dungeon*", """\
RPG: a village where quests begin, three to five lands by level along one road, a dungeon with a boss at
the end. No builder makes it whole. Build the village first and show it, then one land after the
other, each with its own ground, plants, enemies and one landmark that is seen from the land before.
Say for each land: level, two or three enemies, what they drop. Order matters more than size.
Ask what the hero does best (sword, magic, bow, pets), and where the story takes place."""),
    Genre(
        "tower_defense tower_defence defesa_de_torre*", "", """\
Tower defense: one path without a crossing from where enemies come to what must be protected, with
at least four bends, so that a tower reaches the path twice. Free ground beside it for towers, and
nothing high between the path and the camera. No builder makes it whole: the ground and the path come
first, then the scenery outside of the path.
Name four to six towers with three levels each, which differ in outline, not only in colour, and three
to five enemies plus one boss.
Ask what attacks, what defends itself, and whether one plays alone or together."""),
    Genre(
        "", "terror horror assustador* scary medo creepy", """\
Horror: one place of five to nine rooms or clearings that one learns by heart, few warm lamps in much
dark, long views that end in something one cannot make out. Something to find (keys, fuses, pages),
three places to hide, one safe room, one way out. One monster with an outline of its own, and a sound
that tells how near it is. Nothing bloody: the game has to pass for young players.
Say in which order things are found and when the monster is seen for the first time.
Ask where it takes place, who hunts, and whether one plays alone or in a group."""),
    Genre(
        "roleplay brookhaven", "cidade* city cities town*", """\
Town for roleplay: a square with six to twelve houses that one can enter, shops, a school, a hospital,
streets for cars. Doorways and halls are at least ten studs wide and walls ten high, streets
twenty-four wide. No builder makes it whole: the streets come first, then one finished house, then the
others from the same parts in other colours and roofs.
Say which jobs and vehicles there are, and which house has a secret.
Ask which town it is like (beach, farm, city, medieval), and what one does there."""),
    Genre(
        "kart karts kartodromo*", "corrida* race races racing pista* carro* car cars", """\
Racing: a closed track at least forty studs wide with a start for eight, five to eight bends that
differ, two jumps, a short cut with a risk, and a landmark at each bend, so that one knows where one
is at full speed. No builder makes it whole: the course of the track comes first, seen from above,
then what stands beside it.
Say how long a lap takes (forty to seventy seconds) and what one picks up on the way.
Ask what one drives, and where the track lies."""),
    Genre(
        "grow_a_garden", "fazenda* farm farms farming jardim jardins garden* plantar plantacao*", """\
Farm or garden game: everybody has a plot with beds for plants. Seeds come from a shop that changes its
stock every few minutes, plants grow while one waits, rare ones shine or are huge, and one sells the
harvest. The closest kind of the builder is a tycoon with the theme meadow: plots are the gardens.
Name six to ten plants from cheap to rare, each with three steps of growth that differ in outline.
Ask what is grown, and whether others can steal it.""", "tycoon"),
)  # fmt: skip


def facts_for(wish: str) -> str:
    """For the instructions of the improver. Empty when the wish is about no game."""
    text = plain(wish)
    game = bool(pattern(_GAME).search(text))
    hits = {
        genre: len(set(pattern(genre.words).findall(text))) * 2
        + (len(set(pattern(genre.weak).findall(text))) if game else 0)
        for genre in GENRES
        if not pattern(genre.unless).search(text)
    }
    found = sorted((g for g in hits if hits[g]), key=lambda g: -hits[g])[:MOST_GENRES]
    if not found and not (game and pattern(_PLACE).search(text) and "roblox" in text):
        return ""
    kinds = " or ".join(dict.fromkeys(f"kind `{g.kind}`" for g in found if g.kind))
    parts = [INTRO]
    if kinds or not found:
        parts.append(BUILDER.format(kind=kinds or "the kind"))
    if ready := [g.kind for g in found if g.kind in READY]:
        parts.append(WHOLE.format(kinds=" or ".join(ready)))
    if not found:
        parts.append(UNKNOWN)
    return "\n".join([*parts, *(genre.facts for genre in found)])
