# Mapas em studs

O mapa é um corredor de biomas entre dois barrancos, com lobby na frente e troféu no fim: bom para corrida, obby, colecionar e simulador de força. Três arquivos:

- `luau/shared/MapConfig.luau`: biomas, medidas, o que cresce onde.
- `luau/shared/MapPlan.luau`: puro; transforma a config em lista de peças. A mesma semente dá o mesmo mapa.
- `blender/props/world.py`: as peças (107), pintadas célula a célula.

```bash
python3 scripts/map.py shot out.png --view lane --at 300      # corredor, a 300 studs do início
python3 scripts/map.py shot out.png --view aerial --at 60     # também: lobby, side, walk
python3 scripts/map.py shot out.png --eye 0,40,60 --target 0,5,-80 --look dusk
python3 scripts/map.py sheet out.png Samauma Moinho CasaAzul  # peças
python3 scripts/map.py export build/                          # MapProps.glb + textura + MapProps.luau
```

## Medidas

Corredor de 64 studs, 40 deles livres; linha branca a cada 64; degrau 1 a 20 de altura, degrau 2 a 32; 256 studs por bioma. Todo stud tem 1 stud: célula 1 com um stud, célula 2 com 2×2, célula 4 (montanha) com 2×2. Misturar tamanhos quebra a ilusão de brinquedo.

## Composição

1. **Chão xadrez de dois tons próximos.** Mostra velocidade. Alguns quadrados soltos de outra cor viram flor vista de longe.
2. **Faixa central limpa.** Dentro dela só planta até o joelho. O teste automático reprova o resto.
3. **Árvore no pé do barranco**, uma por vez, alternando os lados.
4. **Barranco com vida:** nervuras, manchas de tom em blocos de 3 células, pedra enterrada, grama que escorre em pontas de 1 a 4 células, cipó.
5. **Degrau 1 é a história:** cerca com falhas, casa, poço, feno; flores em tufos de 1 a 3 do mesmo tipo, depois grama vazia.
6. **Degrau 2 é a massa:** copas que se tocam. Depois serra perto e serra longe em meio passo, para o horizonte não ter buraco.
7. **Um marco por bioma**, em lados alternados, alto o bastante para ser visto do bioma anterior.
8. **Mastros listrados e bandeirinhas** repetem a cada estágio e dão escala.
9. **Transição quebrada:** a primeira fileira mistura 45% do chão anterior.
10. **Longe é mais grosso.** No degrau 2 e no fundo entram as versões `...Longe` (célula 2, um quarto dos triângulos). Ninguém chega perto o bastante para notar.
11. Só giros de 90°: stud torto denuncia peça solta.

## Bioma novo

1. `BIOMES` em `world.py`: dois tons de chão, salpico, três tons de rocha, grama do lábio, cipó, serra (`mesa=True` para chapada).
2. Entrada em `biomes` de `MapConfig` com árvores, plantas, `stories`, `landmark`, `mood`, portal.
3. `Moods.luau`: luz do bioma. `Strings.Zones`: nome no portal. `MapBuilder.FALLBACK`: cor sem malha.
4. `map.py export`, `map.py shot`, `test_luau.luau`.

Cores: o chão é a cor mais saturada, a serra a menos. Biomas vizinhos devem diferir no **matiz do chão**, não só na árvore.

## Peça nova

```python
def Coreto(seed=80):
    v = Vox(seed=seed)
    disc(v, (0, 0, 0), 7, 2, STONE)
    for i in range(6): ...
    return v
```

Coloque em `PROPS`. Se ela aparece em massa no degrau 2, acrescente o nome em `FAR` e a versão de longe nasce sozinha (`Vox.coarse`). Peça pequena demais para ter stud vai em `TINY`: faces lisas e juntas. Se o jogador não deve atravessar, em `MapConfig.solid`; se só o tronco bloqueia, em `TRUNK`. Se se move, em `MapConfig.moves` (`Spin`, `Bob`, `Drift`, `Wave`).

Primitivas: `box`, `ball(power=4)` para almofada, `disc` para copa em camadas, `line` para tronco e galho, `recolor` para fruta e mancha, `mirror`. Cor em lista varia por célula.

## No jogo

Na barra de comandos do Studio, depois de importar o GLB em `ReplicatedStorage.ForgeAssets.Map`:

```lua
require(game.ReplicatedStorage.Forge.MapBuilder).build(workspace, game.ReplicatedStorage.ForgeAssets.Map)
```

Salve o lugar com o mapa pronto e ligue `Workspace.StreamingEnabled`. Sem as malhas, ele monta blocos lisos na cor de cada bioma, já jogáveis. `MapLife.start()` no cliente gira pás, balança balão, move nuvem e troca a luz por bioma. `MapPlan.stageAt(plan, z)` diz o estágio pela posição: use no servidor em vez de `Touched`.

São cerca de 2.600 peças e 1,4 milhão de triângulos somados, uns 480 mil nos primeiros 500 studs. O streaming mostra só o que está perto; no celular, reduza `crowd` e `biomes` e meça o FPS antes de publicar.

## Outros formatos

- Bicho-ilha com névoa: `blender/creatures/ilha_jacare.py` e o mood `StormTeal` (névoa azul-esverdeada, nuvem prateada, lanterna como única cor quente).
- Bases com esteira, simulador com zonas, tycoon, obby ou arena de dois times: uma chamada de `forge_create_game_map` faz o mapa inteiro. Leia a skill `forge-game-maps`.
