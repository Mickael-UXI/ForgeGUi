# GUI

Interface 100% em código, em `Scale`, com 6 temas trocáveis. As telas nunca citam cor: pedem `Gold` ou `Green` e o tema decide.

## Peças

| Arquivo | Papel |
|---|---|
| `Themes.luau` | cores, linhas, cantos, textura, letra, enfeite de cada tema |
| `Ui.luau` | motor: janela, botão, cartão, barra, chave, controle, brilho, comemoração |
| `Decor.luau` | enfeites vivos: neve, luzes, aranha no fio, morcegos, argolas |
| `Assets.luau` | ids das imagens; vazio = camada some e a tela continua funcionando |
| `ScreenConfig.luau`, `Strings.luau` | o que aparece, em que ordem, com que texto |
| `HudScreen`, `StoreScreen`, `SelectScreen`, `SettingsScreen`, `SkillTreeScreen`, `RewardPanel` | telas prontas |

```lua
local gui = Ui.screen(playerGui, "Janelas", 10)
StoreScreen.open(gui, "Studs", aoComprar)                      -- devolve função que fecha
StoreScreen.openEvent(gui, "Assombrado", aoComprar)            -- com abertura Ui.reveal
SelectScreen.open(gui, "Arena", aoEscolher, "TejuJagua")
SettingsScreen.open(gui, "Papel", valores, aoMudar)
RewardPanel.open(gui, "Natal", { status = ..., claim = ... })
SkillTreeScreen.open(playerGui, "Studs", { levels = ..., money = ..., buy = ... })
HudScreen.open(playerGui, "Studs", aoTocar).setCash(1284000)
```

## Temas

| Tema | Marca | Bom para |
|---|---|---|
| `Studs` | tijolinho, canto reto, linha dupla | simulador, tycoon |
| `Natal` | tábuas, bengala doce, neve, luzes | dezembro |
| `Assombrado` | violeta, itálico, verde doente, aranha | outubro, evento limitado |
| `Tinta` | papel rasgado, carvão, uma cor em brasa | terror, luta |
| `Papel` | caderno, sem contorno, sombra suave | escola, jogo calmo |
| `Arena` | vidro violeta, canto cortado, um botão lima | competitivo |

**Tema novo:** copie uma entrada de `Themes`, mude nesta ordem: `title`/`text` (a letra dá 70% da personalidade), `window`, `header`, `paints`, `corner`/`lip`/`line`, `decor`. Depois `ui_shot.py out.png store NomeDoTema`. Um tema só com cores trocadas continua sendo o anterior.

## Anatomia do botão (medida em kits de referência)

De baixo para cima, em um botão de 94×94:

1. Base escura (lábio) com 6 px aparecendo embaixo. Ao apertar, o botão desce.
2. Contorno externo de 3 px quase preto.
3. Face com degradê vertical, claro em cima.
4. Textura (stud) com 45 a 50% de transparência.
5. Duas faixas de brilho a 18°, dentro de um `CanvasGroup` para cortar o que gira.
6. Contorno interno de 3 px, da cor saturada embaixo ao branco em cima.
7. Ícone com 66% da largura, centro a 40% da altura.
8. Texto grosso com contorno de 2,5 px; título com cópia escura 4 px abaixo.

Janela: corpo `#323241`, linhas `#34435b`, borda `#52526b`, contorno externo de 8 px `#151515`.

## Movimento

| Ação | Tempo |
|---|---|
| Passar o dedo ou mouse | cresce 7% em 0,18 s, ícone inclina −12° |
| Apertar | 93% em 0,08 s |
| Janela abre | 0,6 → 1 em 0,3 s com `Back`, fundo escurece junto |
| Janela fecha | 0,18 s, `Back` para dentro |
| Cartões entram | um a cada 0,05 s |
| Número sobe | 0,5 s |
| Oferta no HUD | raios 35°/s, flutua 4 px |
| Prêmio pego | clarão, anel e papel picado em 0,55 s, carimbo no cartão |

**Abertura de evento** (`Ui.reveal`, 0,95 s): ícone cai do topo em 0,3 s → escurece no impacto → linha de luz cruza → ícone cresce e estoura → janela surge e os cartões entram em cascata. Use só no que abre raramente; a loja do dia a dia abre na hora.

**Compra confirmada** (`Ui.gain`): cópias do ícone saltam do botão e o ganho aparece grande. Chame **depois** da resposta do servidor, nunca no toque.

**Seleção** (`SelectScreen`): cartões inclinados dormem como silhueta; o focado ganha cor, cresce 10% e um anel quebrado gira atrás. O primeiro toque acorda, o botão confirma: no celular não existe passar o mouse.

## Regras de tela

- Um botão verde (ou a cor de ação do tema) por cartão. O cartão em si não é botão.
- Preço dentro do botão. Melhor oferta com um selo, não três.
- Toque mínimo de 44 px em tela de celular: confira com `--size 844x390`.
- Enfeite nunca cobre preço, saldo ou o X.
- Estados de carregando, erro e vazio existem: `ui_shot.py out.png loading+hud`, `failed`, `claimed`.
- Texto sempre em `Strings`. `Ui.upper` respeita acento, `string.upper` não.
- Janela em cima do HUD deve continuar legível: teste `hud+store`.

## Ícones e texturas

`python3 scripts/icons.py pasta Gem Potion --size 512` renderiza ícones 3D próprios; novo ícone é uma função em `blender/props/icons.py`. Retrato de criatura: `forge.py nome --icon assets/ui/icons/Nome.png`. Texturas: `python3 scripts/ui_textures.py assets/ui`. As imagens brancas são tingidas por `ImageColor3`.

Bom ícone: um objeto, grosso, saturado, contorno escuro, legível em 48 px.

## Subir as imagens

1. Suba `assets/ui/*.png` e `assets/ui/icons/*.png`: no Studio, **Asset Manager → Bulk Import**; ou pelo ForgeGUI, `image_upload_authorize` → envio → `image_upload_register` → `artifact_publish` com `asset_type = "Image"` (peça confirmação, publica na conta da pessoa).
2. Use o id da **imagem**, não o do decal.
3. `python3 scripts/set_ids.py studs=123 Cash=456 ...` grava em `Assets.luau`; `--missing` mostra o que falta.

Até lá, emoji e formas simples ocupam o lugar.

## Tela nova

Copie a mais parecida, monte com `Ui.window`, `Ui.face`, `Ui.action`, `Ui.text`, tudo em pixels de projeto (760 de altura), acrescente em `scripts/ui_preview.luau` e olhe em pelo menos três temas. Se algo fica bom só em um, a tela está citando cor em vez de pedir ao tema.

## Estudar um kit `.rbxm`

`python3 -I scripts/read_rbxm.py kit.rbxm --tree Janela --depth 4` lê medidas, cores e contornos sem abrir o Studio e sem executar nada. Copie proporções e tempos, não a arte. Leia o código antes de aceitar um kit no jogo: `loadstring`, `require` por id e atributos de teste que dão moeda são motivos para recusar.
