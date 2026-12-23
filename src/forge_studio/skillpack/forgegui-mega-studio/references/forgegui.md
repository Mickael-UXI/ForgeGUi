# ForgeGUI

Leia o esquema da ferramenta antes de chamar; os nomes abaixo são do servidor MCP do ForgeGUI. As receitas de prompt foram escritas a partir das regras dos tipos de asset e **ainda não foram testadas com geração paga**: gere uma, olhe, ajuste, e só então peça o resto.

## Antes de gastar

1. `style_list`, `library_search`, `personal_assets_search`, `generation_list`: talvez já exista.
2. Diga à pessoa quantas gerações pagas e de que tipo. Espere o sim.
3. Um `request_id` estável por peça. Repetir com os mesmos parâmetros não cobra de novo; mudar parâmetro pede outro id.
4. `insufficient_credits`: pare, avise em uma frase, link https://forgegui.com/plans. Depois da recarga, id novo.
5. `outcome_unknown`: consulte `generation_status`. Nunca gere outra vez.

## Consistência: estilo antes de quantidade

`style_create(name, detailed_brief, reference_asset_ids até 4)` não cobra. O texto do estilo deve ter: proporção, contorno, luz, 5 cores com função, material, o que nunca aparece. Depois passe `style_id` + `style_version` em toda geração. Prévia deste kit como referência: suba com `image_upload_authorize` → envio do arquivo → `image_upload_register`.

`run_create` → `run_append` → `run_complete` guarda o conjunto de um projeto. Também não cobra.

## Qual ferramenta

| Quero | Chamada | Cuidado |
|---|---|---|
| Thumbnail, cena, banner | `generation_image` `thumbnail` | 16:9 opaca |
| Ícone do jogo | `icon_gfx` | quadrado, fundo pintado |
| Ícone, moldura ou botão recortado | `mixed`, ou `generation_gui` `gui_icon`/`gui_frame`/`gui_panel`/`gui_button` | não serve para textura nem fundo cheio |
| Passe, medalha, foto de perfil | `roblox_gamepass`, `roblox_badge`, `profile_icon` | |
| Roupa clássica | `clothing_shirt`, `clothing_pants` | molde 585×559 |
| Pixel art | `pixel_item`, `pixel_texture` | |
| Modelo | `generation_model_3d` | até 4 imagens de referência; `t-pose` se for receber rig |
| Reduzir malha | `generation_remesh_3d` | 100 a 100.000 polígonos; mire abaixo de 20.000 |
| Rig e animação | `generation_rig_3d`, `animation_actions`, `generation_animate_3d` | esqueleto próprio, não R15 |
| Escala, pivô, alfa, tamanho, céu, textura PBR, roupa R15 | `asset_prepare` | sem crédito de geração; veja `asset_capabilities` |
| Som | `generation_sound_effect` | até 450 caracteres, 0,5 a 30 s |
| Música | `generation_music` | para publicar, menos de 420 s |
| Publicar no Roblox | `artifact_publish` | só Model, Image ou Audio próprios; exige `connection_id` e confirmação |

Estilo com imagem vale para `thumbnail`, `icon_gfx`, `pixel_item`, `roblox_badge`, `roblox_gamepass`, `profile_icon`; nos outros use `style_application = "text_only"`.

GLB feito aqui não sobe pelo ForgeGUI: entra pelo Importer do Studio.

## Receitas

**Ícone de GUI**
```
Um [objeto] único, centralizado, inteiro no quadro. Forma grossa e arredondada de brinquedo, 3 tons por cor, luz de cima à esquerda, contorno escuro uniforme de 4% da largura. Cores: [principal], [apoio], [brilho]. Fundo transparente. Sem texto, sem sombra no chão, sem moldura.
```

**Painel**
```
Moldura vazia de janela para jogo Roblox, tema [tema], vista frontal, simétrica, centro liso e livre para texto, cantos [retos/redondos] iguais nos quatro lados para 9-slice, borda de [material], barra de título no alto sem escrita. Fundo transparente. Sem ícones, sem letras.
```

**Criatura (referência ou modelo)**
```
[Criatura] original, [ideia única]. Corpo low-poly orgânico coberto de studs pequenos, [camada: folhas/penas/placas] sobrepostas em [onde], [3 cores com função], brilho só em [onde]. Vista 3/4, corpo inteiro, pose neutra, fundo cinza liso, contorno preto grosso.
```
Para `generation_model_3d`, passe antes a prancha renderizada por `forge.py --sheet` (frente, lado, costas) como referência: a silhueta fica sob seu controle.

**Thumbnail**
```
16:9. Primeiro plano: [personagem] em [ação], ocupando 60% da altura, olhando para [lado]. Atrás: [ameaça/objetivo] 3 vezes maior, em silhueta com luz por trás. Fundo: [bioma] em 2 planos com névoa. Contraste [quente] contra [frio]. Área livre em [canto] para texto. Sem letras.
```

**Som de golpe**
```
Impacto curto e seco de [material] em [material], ataque imediato, grave cheio, cauda de 0,3 s, sem música, sem voz.
```
Peça três durações (leve, pesado, final) com a mesma descrição de material.

## Depois de gerar

Imagem: confira borda, texto indesejado e legibilidade em 48 px antes de usar. Modelo: confira triângulos, pivô nos pés, escala em studs, e se a textura tem 1024 px ou menos. Compare com o que o código daqui já faz: para GUI que muda de tamanho, a imagem gerada entra como **ícone ou textura dentro** do botão em código, não como o botão inteiro.
