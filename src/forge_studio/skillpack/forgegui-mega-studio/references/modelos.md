# Modelos em studs

Índice: [ficha](#ficha) · [estilos e exemplos](#estilos) · [técnica por superfície](#superfície) · [API](#api) · [pet em blocos](#pet-em-blocos) · [roupa R6](#roupa-r6) · [ficha de conceito](#ficha-de-conceito) · [erros](#erros)

## Ficha

```
O que é:      lagarto guardião de caverna
Ideia única:  sete cabeças de vira-lata caramelo, nenhuma no mesmo ritmo
Paleta:       pele #1f8f78 · barriga #f0cf6a · pelo #d98a3d · brilho #5af0ff (só gema e cristais)
Técnica:      corpo fundido low-poly, stud .32, contorno preto .07
Movimento:    mordidas em onda; a do meio por último e mais forte
```

Uma cor de brilho por criatura. Se duas partes brilham com cores diferentes, uma delas deixa de ser importante.

## Estilos

Abra o exemplo, copie o arquivo e mude a forma. `molde.py` tem 40 linhas e ensina a estrutura.

| Quero | Exemplo | O que copiar dele |
|---|---|---|
| Bicho orgânico coberto de folhas, pelo ou penas | `mapinguari.py` | `fuse` + `shingles` + `scatter` |
| Guardião facetado com ouro e aura que vira ataque | `onca.py` | `chisel`, `plate`, `ring`, peças soltas do halo |
| Tijolos grossos com contorno | `boitata.py` | `brick`, `studs`, `outline` |
| Pet fofo de pele com stud | `dragao_vitoria.py` | cabeça grande, olho com luz |
| Muitas cabeças | `teju_jagua.py` | cabeça feita uma vez e repetida, `anims.chain` |
| Tentáculos, raízes, polvo | `raizame.py` | corrente de 3 peças por membro |
| Criatura elegante para invocar | `boi_bumba.py` | liso, bordado em neon, saia que balança |
| Pet em blocos | `lobo_guara.py` e mais cinco, [tabela](#pet-em-blocos) | `Vox.pillow`, `smooth_mesh`, `blockpet` |
| Herói de cordel, traço de quadrinho | `cordel.py` | `toon=True`, `dummy()` |
| Criatura do tamanho de uma ilha | `ilha_jacare.py` (ver com `--look storm --wide --yaw 38 --zoom 1.9 --target=6,13,-22`; de longe a névoa engole) | mapa como peças do rig |
| Roupa para R6 | `vaqueiro.py` | cascas por membro, dobras, cadarço |

Contorno (`outline`) é usado na prévia. No jogo ele vem de um `Highlight` com `FillTransparency = 1`; o motor limita quantos aparecem ao mesmo tempo, então reserve para chefe e pet perto da câmera.

## Superfície

O que faz um corpo deixar de parecer vazio, em ordem de efeito:

1. **Fundir** (`fuse`): tubos e bolhas viram uma pele só. Caixas encostadas mostram emenda.
2. **Stud pequeno**: `pitch` perto de 1/40 da altura. Stud grande demais faz o bicho parecer miniatura.
3. **Camadas** (`shingles`, `scatter`): fileiras sobrepostas de folhas, penas ou escamas com 2 ou 3 tons. Cubra pescoço, ombro e lombo; deixe barriga e rosto limpos.
4. **Pintura por posição**: barriga clara (`lambda t, a: BELLY if .33 < a < .67 else SKIN`), listras na cauda, manchas em anel quebrado, nunca em flor.
5. **Rachadura ou bordado que brilha** (`crack`, `ribbon`, `plate` com `kind="glow"`), sempre levando o olho para o rosto.
6. **Ouro ou osso** em pontas: garra, chifre, presa, tornozeleira.
7. `c.finish()` escurece o chão e clareia o topo.

Antes de fechar, olhe de longe (icone de 128 px) e de costas. Se não dá para dizer o que é, volte à silhueta.

## API

Espaço do Roblox: x direita, y cima, **−z frente**, 1 unidade = 1 stud, pés em y = 0. Modele o lado direito e use `c.mirror("RightArm")`.

```python
from forgekit import *
from forgekit import anims

def build():
    c = Creature("Nome", pitch=.3, outline=.07)       # smooth=0 deixa toda faceta visível
    body = tube([(0,2,2), (0,2.4,0), (0,2.8,-2)], [(1,1), (1.4,1.2), (1,1)], 12, 9, "#4a9")
    c.piece("Torso", (0,2.4,0), None, fuse([body], .1, 420, 4))      # nome, pivô = junta, pai, malhas
    c.piece("Head", (0,3,-2), "Torso", ...)
    c.finish()
    anims.quadruped(c)
    return c
```

| Grupo | Funções |
|---|---|
| Volume | `tube(path, radii, sides, rings, color)`, `blob(center, radii, detail)`, `box(center, size, bevel, taper)`, `lathe(profile, sides)` para chapéu, jarro, prato |
| Ponta | `crystal`, `horn`, `leaf(..., shape=LEAF_LOW)`, `claws`, `fangs`, `hand` |
| Chapa | `plate(contorno, centro, normal)`, `ngon(n, r)`, `ring`, `band(membro, t)`, `ribbon(pontos, normais, larguras)` |
| Superfície | `Skin(malha).outer/near/ray` acha ponto e normal para colar coisa em cima, `eye`, `crack`, `chisel`, `studs`, `brick`, `blockflame` |
| Malha | `join`, `m.move(offset, R, scale, pivot)`, `m.mirror()`, `m.paint(fn)`, `rot(rx, ry, rz)`, `spline` |

`kind`: `stud`, `plain`, `metal`, `glow` (vira peça Neon separada), `wing`. `tube` arredonda as pontas; `caps=(False, False)` deixa a ponta reta. `c.hide("Ball")` cria peça que só existe dentro de uma animação.

Orçamento: pet 3 a 7 mil triângulos, chefe 8 a 25 mil, no máximo 20 mil por peça. `--lite` reduz para celular.

## Pet em blocos

O que separa um pet de blocos bom de um amontoado de cubos, medido em pacotes de referência: célula **pequena** (.17 stud, uns 30 de altura), faces **lisas** em grandes áreas da mesma cor, **poucos** studs em relevo, quinas em degrau e rosto pintado no plano da cabeça. Um stud em cada célula vira ruído e some no celular.

```python
from forgekit import *
from forgekit import blockpet as bp, anims

v = Vox(bp.CELL)
v.pillow(-7, 0, -5, 14, 12, 10, "#ef7f33")        # caixa com quinas em degrau: x, y, z, largura, altura, fundo
bp.eyes(v, -6, 5, gap=4, iris="#8a4a22")          # z da frente do rosto, y do olho; íris pede moldura fechada
bp.snout(v, -5, 0, 6, 4, 3, "#fff4e4")            # focinho com nariz e boca
c.piece("Head", (0, 3.6, -.6), "Torso", v.smooth_mesh())
...
c.unstick().finish(floor=.86, top=1.05, grain=0)
```

- `smooth_mesh(bump, every, size, keep)` junta as faces da mesma cor e põe um relevo aqui e ali; `keep` protege rosto e barriga. Um pet fica em 2 a 5 mil triângulos.
- `bp.ear(v, x, y, z, larguras)`, `bp.both(v, fn)` faz os dois lados, `bp.paw` põe dedos.
- `c.unstick()` afasta por um fio as peças que dividem o mesmo plano, porque no jogo elas piscam. `forge.py` avisa quando sobra alguma (`flickers`).

| Pet | Postura | Exagero |
|---|---|---|
| `lobo_guara.py` | em pé | pernas pretas compridas e orelhas |
| `tatu_bola.py` | baixo, no chão | casco em faixas; vira bola em `Roll` |
| `arara.py` | ereta, duas patas | bico e máscara branca; voa |
| `mico_leao.py` | sentado | juba maior que o corpo, banana na mão |
| `boto_rosa.py` | flutuando | chapéu de festa |
| `tamandua.py` | andando | focinho em escada, cauda de leque, língua |

Num pacote, varie **postura** antes de variar cor, e dê **um** exagero a cada um.

## Roupa R6

Seis cascas com o nome exato do membro (`Head`, `Torso`, `Right Arm`, `Left Arm`, `Right Leg`, `Left Leg`), 5 a 15% maiores que o corpo. `c.mannequin` mostra o corpo na prévia sem exportar. No jogo, `OutfitRig.wear(personagem, dados, pasta)` no servidor.

O acabamento vem de: dobras escuras em cunha apontando para a junta que dobra, costura tracejada, bainha de cor mais clara, fivela, amarração em X com ilhós, e **uma cor de destaque repetida em cinco lugares** (no exemplo: lenço, cadarço, flor, fita do chapéu, bota).

Para roupa clássica (Shirt/Pants), a estampa é uma imagem 585×559: veja `forgegui.md`.

## Ficha de conceito

Ao receber uma prancha: anote os quadrados de cor com sua função, confira frente, lado e costas antes de modelar, meça proporção em "cabeças", copie os ângulos das ações pedidas. Ao criar uma: `forge.py nome --sheet out.png` gera frente, 3/4, lado, costas e duas ações.

## Erros

| Sintoma | Causa e saída |
|---|---|
| "Parece feito de caixas" | falta `fuse` e camada média |
| Mancha preta na prévia, superfície que pisca no jogo | duas faces no mesmo plano: `forge.py` diz quais peças; `c.unstick()` resolve |
| Pet de blocos com cara de ruído | célula grande demais ou stud em toda face: célula .17 e `smooth_mesh` |
| Olho flutua ou afunda | use `Skin(...).ray` ou `.outer` para achar o ponto |
| Muitas peças Neon | tons próximos já se juntam; reduza os matizes |
| Chapéu ou tampa vira cúpula | `lathe`, ou `tube` com `caps=(False, False)` |
