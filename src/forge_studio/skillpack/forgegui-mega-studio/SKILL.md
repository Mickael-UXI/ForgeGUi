---
name: forgegui-mega-studio
description: Estúdio completo de assets para Roblox com ForgeGUI, Blender e Luau. Cria e melhora modelos em studs (criaturas, guardiões, chefes, pets em blocos, personagens, roupa R6), animações com rig, VFX, invocações, combate estilo quadrinho, cutscenes, mapas de biomas em studs e GUI temática (HUD, loja, evento, seleção de personagem, árvore de habilidades, prêmios, ajustes). Use sempre que o pedido citar ForgeGUI, modelo com studs, criatura, personagem, pet, boss, roupa, animação, VFX, habilidade, transformação, impact frame, cutscene, mapa, lobby, bioma, HUD, loja, botão, ícone ou interface de Roblox, ou quando a pessoa mandar imagem, vídeo ou arquivo .rbxm de referência e quiser "igual a isso", mesmo sem dizer a palavra skill. Para mapa tycoon com bases e brainrot em voxel por script, prefira roblox-super-mundos.
metadata:
  area: "models"
---

# ForgeGUI Mega Studio

Tudo aqui é **dado + gerador**: a peça nasce em código, é renderizada fora do Studio, comparada com a referência e só então exportada. O mesmo dado que desenha a prévia roda no jogo, então o que se aprova na imagem é o que o jogador vê.

Antes da primeira tarefa visual, olhe `references/galeria.jpg`: é o nível mínimo de acabamento.

## Escolha o caminho

| Pedido | Ler | Editar | Ver o resultado |
|---|---|---|---|
| Criatura, chefe, guardião, pet, personagem, roupa R6 | `references/modelos.md` | `blender/creatures/` | `scripts/forge.py` |
| Andar, atacar, rugir, tentáculos, várias cabeças | `references/animacao.md` | `anim()` da criatura | `forge.py --strip` |
| Habilidade, aura, raio, selo, explosão | `references/vfx.md` | `VfxConfig.luau` | `scripts/vfx.py` |
| Invocação de criatura, golpe em quadrinho, transformação, chegada de chefe | `references/cenas.md` | `SummonConfig`, `ComicConfig`, `AwakeningConfig`, `BossConfig` | `summon.py`, `comic.py` |
| Mapa, lobby, bioma, corredor, adereço, árvore, casa | `references/mapas.md` | `MapConfig.luau`, `blender/props/world.py` | `scripts/map.py` |
| HUD, loja, evento, seleção, ajustes, árvore, prêmios, pets, chocar ovo, vida do chefe, ícones, tema novo | `references/gui.md` | `Themes`, `ScreenConfig`, telas | `scripts/ui_shot.py` |
| Gerar com o app ForgeGUI (imagem, GUI, modelo, som, música, publicar) | `references/forgegui.md` | chamadas MCP | biblioteca do ForgeGUI |
| Importar e montar no Roblox Studio | `references/studio.md` | `luau/` | teste no Studio |
| Conferir antes de entregar | `references/qualidade.md` | | |

Pedido misto ("um chefe com ataque e barra de vida"): modelo → animação → VFX → cena → GUI, nessa ordem, porque cada etapa usa marcos da anterior.

## Fluxo

1. **Preparar** (uma vez por ambiente): copie a skill inteira para uma pasta de trabalho, pois a original pode ser só leitura, e rode `bash scripts/setup.sh` dentro dela. Instala `bpy` (Blender como módulo do Python) e o Lune (roda Luau fora do Studio).
2. **Ler a referência com método.** Imagem: silhueta, 3 a 5 cores com função, tamanho dos studs, onde brilha, o que é único. Vídeo: `ffmpeg -i v.mp4 -vf "fps=2,scale=480:-2,tile=4x4" folha.jpg` para a visão geral e depois `fps=12` no segundo que importa, porque os tempos de um golpe só aparecem quadro a quadro. `.rbxm`: `python3 -I scripts/read_rbxm.py kit.rbxm`.
3. **Escrever a ficha em 5 linhas** antes de modelar: o que é, a ideia única, paleta, técnica, movimento. Se a ideia única não cabe em uma frase, a peça vai sair genérica.
4. **Partir do exemplo mais próximo**, não do zero. A tabela de cada guia diz qual.
5. **Renderizar e olhar.** Compare com a referência lado a lado. Corrija silhueta primeiro, proporção depois, detalhe por último.
6. **Testar** com os comandos de `references/qualidade.md`, exportar e entregar com o roteiro do Studio.

Com tema claro, não pergunte: escolha, declare a suposição em uma linha e faça.

## Dentro do Forge Studio

Os agentes do aplicativo não têm terminal, então `forge.py`, `vfx.py`, `map.py` e `ui_shot.py` não rodam ali. O motor de criaturas e
de blocos desta skill está nas ferramentas:

| Aqui | No Forge |
|---|---|
| `forge.py teju_jagua` | `forge_create_creature`: as 17 criaturas prontas, com rig, clipes e marcos; `hue`, `saturation` e `brightness` mudam a paleta |
| `blender/creatures/minha.py` | `forge_build_creature`: suas peças, juntas e formas como dados; `motion` dá os movimentos de quatro ou duas patas |
| `blender/props/world.py` | `forge_create_block_prop`: os 107 adereços e pisos de bioma, com as versões de longe, todos com o mesmo tamanho de bloco |
| `--strip` | `forge_render_preview` com `clip` e `clip_time` em três ou quatro momentos |
| pose ou golpe próprio | `forge_set_keyframes`, com os ossos que a criatura devolveu |
| `--export` | `forge_export_asset` em FBX ou GLB, com um clipe por animação |
| `vfx.py`, `ui_shot.py` | `forge_create_vfx` e `forge_create_ui_screen` para ver a ideia; o Luau daqui para o jogo |
| `luau/` inteiro | `skill_copy_files` com `files="luau"`; as imagens dos temas com `files="assets/ui"` |

Ordem que funciona: escreva a ficha de 5 linhas, crie a criatura pronta mais próxima para ver o nível, monte a sua com
`forge_build_creature` só com as formas grandes, olhe de frente, lado e costas, e então some camadas e detalhes. Em blocos, um pet
tem de 10 a 24 blocos de altura. As ferramentas `generation_*` são do serviço ForgeGUI, outro produto, e só existem quando a pessoa
o conectou.

## ForgeGUI ou código?

| Precisa de | Use |
|---|---|
| Malha com nomes certos, rig, animação que sincroniza com VFX, variações baratas | Blender daqui |
| Botão, janela, barra, texto: qualquer coisa que muda de tamanho ou de idioma | GUI em código daqui |
| Arte pintada: thumbnail, ícone de jogo, banner, retrato, estampa de roupa clássica | `generation_image` |
| Objeto realista ou orgânico difícil de descrever em formas | `generation_model_3d` e depois remesh |
| Som, música | `generation_sound_effect`, `generation_music` |

Geração no ForgeGUI **gasta créditos da pessoa**. Diga antes quantas chamadas pagas pretende fazer e espere o sim; ferramentas de leitura, estilo, `run_*`, upload e `asset_prepare` não cobram crédito de geração. Detalhes em `references/forgegui.md`.

## O que separa o bom do genérico

Estas regras vieram de comparar, quadro a quadro, referências fortes com versões rejeitadas:

- **Silhueta conta a piada.** Sete cabeças de vira-lata caramelo, um toco que anda em oito raízes, um lobo que é só perna e orelha. Um exagero por criatura, não cinco.
- **Conjunto não é repintura.** Num pacote, cada peça muda o tipo de corpo e um traço do rosto. Três cores do mesmo dragão contam como um dragão.
- **Detalhe em camadas:** forma grande, forma média (placas, folhas, juba) e forma pequena (stud, costura, rachadura). Corpo liso com olho colado é o sinal mais comum de "feito por IA".
- **Uma cor quente por cena.** O brilho aponta o que importa: olho, gema, próximo passo, preço.
- **Movimento tem peso:** antecipa, segura, estoura em 1 a 3 quadros, demora a voltar. Pontas atrasam em relação à base.
- **Efeito tem história:** avisa, cresce, atinge, permanece, vai embora. Se todas as camadas começam em 0, é uma explosão, não uma habilidade.
- **Mapa tem ritmo:** corredor limpo no meio, plantas em tufos com grama vazia entre eles, um marco por bioma visível do bioma anterior.
- **GUI tem um botão óbvio.** Uma cor de ação por tela, preço no botão, resto é cenário. A maioria joga no celular: olhe em 844×390 antes de mostrar.

## Regras fixas

- **Original sempre.** Das referências sai a técnica, nunca o personagem, a arte, o código ou o id de asset de outra pessoa. Se pedirem um personagem existente, faça uma criação própria com outra silhueta e outro nome.
- **Kits de terceiros** (`.rbxm`) servem para estudar medidas. Só entram no jogo se a licença permitir, com o crédito pedido e sem revenda.
- **Servidor decide, cliente mostra.** Dano, preço, recompensa e tempo ficam no servidor. Os módulos visuais não dão nada ao jogador. `ProfileAdapter` é só memória: ligue no DataService do jogo antes de publicar.
- **Nada inventado:** id de asset vazio continua vazio e aparece como tal; o que não rodou no Studio é "implementado, falta validar no Studio".
- Luau `--!strict`, números em Config, textos em `Strings`, ids em `Assets`, sem `TODO`.
- Limites que quebram a importação: 20.000 triângulos por malha, textura de até 1024 px, no máximo 4 influências por vértice (fonte: create.roblox.com/docs/art/modeling/specifications).

## Comandos

Rode da raiz da cópia. Todos os scripts explicam seus parâmetros com `--help` ou no topo do arquivo.

```bash
python3 scripts/forge.py teju_jagua --shot out.png                 # criatura
python3 scripts/forge.py teju_jagua --strip out.png --anim Frenzy  # animação quadro a quadro
python3 scripts/forge.py teju_jagua --export build/                # GLB + textura + rig para o Studio
python3 scripts/vfx.py preview RaioTupa out.png 0.3 0.7 1.6 3      # efeito nesses segundos
python3 scripts/summon.py BoiBumba boi_bumba out.png 0.9 1.6 2.1   # criatura + efeitos
python3 scripts/map.py shot out.png --view lane --at 300           # mapa
python3 scripts/ui_shot.py out.png store --all                     # tela em todos os temas
python3 scripts/ui_shot.py --audit                                 # telas no celular: letra, toque e erro ao apertar
lune run scripts/test_luau.luau build && lune run scripts/smoke_luau.luau build
```

Render usa Cycles na CPU: 640 px com 16 amostras leva segundos, o mapa inteiro perto de 1 minuto. Suba `--samples` só na imagem final.

## Entrega

Responda no idioma da pessoa, curto: imagem primeiro, depois arquivos, como importar e o que falta validar no Studio. Mostre a prévia assim que ela existir, antes de escrever documentação.
