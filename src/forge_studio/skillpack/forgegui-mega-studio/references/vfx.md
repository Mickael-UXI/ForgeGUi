# VFX

Um efeito é uma lista de camadas em `luau/shared/VfxConfig.luau`. O cálculo é puro (`VfxSampler`), então a prévia e o jogo desenham a mesma coisa.

```lua
Config.MeuEfeito = {
	duration = 3,
	marks = { { 0.6, "Strike" } },
	light = { "#ffd23f", 30, 5 }, -- cor, alcance, força
	layers = {
		{ shape = "Circle", motion = "still", from = 0, to = 0.7, size = { 11, 0.1, 11 }, at = { 0, 0.08, 0 }, colors = { "#ffd23f" }, spin = 0.35, appear = 0.1 },
	},
}
```

## A linha do tempo

| Tempo | Função | Camadas típicas |
|---|---|---|
| 0 a 0,1 s | **avisar** onde vai cair | selo no chão, moldura que fecha |
| 0,1 a 0,6 s | **tensão** fina e silenciosa | fio de luz, faíscas, estilhaços puxados para dentro |
| 1 a 3 quadros | **estouro** | estrela larga branca, coluna, anel que abre em `outExpo` |
| até 1,2 s | **pulsos** cada vez mais espaçados | anéis, veias elétricas no chão, 2º e 3º estouro |
| até o fim | **sobra** | fumaça escura, hexágonos subindo, brasas |

A tensão fina antes do estouro é o que dá tamanho a ele. No raio de referência, o fio tem 0,16 stud e a coluna 3,6: 20 vezes mais largo em um quadro.

Paleta: branco no centro, uma família de cor, **um** acento frio ou quente em 20% das peças. Um ou dois elementos foscos e escuros (fumaça, pedra) fazem o neon parecer mais claro.

## Movimentos

| `motion` | Faz | Campos principais |
|---|---|---|
| `still` | parado, gira | `size`, `spin`, `turn` |
| `place` | em círculo no chão ou em volta | `count`, `radius`, `height`, `tilt` |
| `expand` | anel que abre (ou fecha, com raios invertidos) | `radius = { de, até }`, `fade` |
| `vortex` | sobe girando | `radius`, `height`, `spin` |
| `burst` | explode com atrito | `speed`, `tilt`, `gravity` (negativa sobe) |
| `rain` | cai, ou sobe com `height` invertida | `radius`, `height` |
| `helix` | fita em espiral | `radius`, `height` |
| `slash` | lâmina que varre | `arc` |
| `fan` | leque, asas | `arc`, `flap` |
| `chain` | serpente | `head`, `tail`, `turns` |
| `gather` | puxado para o centro, acelerando | `radius`, `height`, `spin` |
| `orbit` | riscos finos em órbitas inclinadas | `radius`, `tilt`, `spin` |

Extras: `jump` sorteia tudo de novo N vezes por segundo (raio, faísca); `flicker = { vezes, quanto }` faz a largura tremer (coluna, chama); `stagger`, `jitter`, `appear`, `vanish`, `grow`, `face` (vira para a câmera), `matte`.

Formas: `Petal Star Ring Circle Helix Beam Shard Spike Drop Ember Chip Cloud LotusPetal Trunk Canopy* Crescent Burst TornRing Splat Bolt Serpent* HexRing Square Vein Arc Cloth Frog`. Forma nova: função em `blender/forgekit/vfx_shapes.py` com `@shape()`; `band(pontos, largura)` transforma qualquer silhueta em selo de neon. Depois `vfx.py export`.

## Exemplos

| Efeito | Ensina |
|---|---|
| `RaioTupa` | aviso, fio, coluna, três pulsos, sobra |
| `Muiraquita` | selo que se desenha atrás do personagem e segura o chão por 8 s |
| `IpeStorm`, `IaraLotus`, `BoitataCoil` | ultimate com objeto grande no centro |
| `CapaAbre`, `FogoRasga`, `ChaoTreme`, `ViraFagulha` | pedaços para montar uma invocação |
| `EstrelaCai`, `DominioAbre`, `AuraNoturna` | transformação |
| `HitLight`, `HitHeavy`, `SlashRed`, `RoarWave`, `Lightning` | golpes |

## Conferir

`python3 scripts/vfx.py preview Nome out.png 0.1 0.5 0.65 1.2 2.5` e de novo com `--look proto`, que tem céu claro: efeito que só funciona no escuro some ao meio-dia. Pergunte: dá para ver onde vai doer antes de doer? O personagem continua visível? Sem som, dá para sentir o impacto?

Orçamento: até 300 peças no pico, 80 no celular (o `Quality` reduz sozinho as camadas com mais de 8 itens). `VfxDirector` reaproveita peças e para em 900 no total.

Efeito é só imagem. Quem decide dano é o servidor, no mesmo segundo do marco.
