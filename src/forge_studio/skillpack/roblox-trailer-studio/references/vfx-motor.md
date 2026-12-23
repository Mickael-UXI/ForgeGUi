# Motor e efeitos

## Como um quadro nasce

`make.py` → `build.mjs` (esbuild) → `render.cjs` (Playwright) → `render(f)` no navegador. Cada plano é função pura do tempo: nada depende do
quadro anterior. Por isso dá para renderizar fora de ordem, em paralelo, e retomar depois.

Cada quadro soma N subquadros com a câmera deslocada menos de um pixel e o tempo avançado dentro do obturador. Isso dá, de uma vez,
serrilhado suave, borrão de movimento, sombra macia e desfoque de lente. Depois vêm brilho, risco anamórfico, ACES, aberração cromática,
granulação e texto. Em 1920 a cena é desenhada a 2/3 e ampliada, o que não se nota com o borrão e corta o tempo pela metade.

Consequência prática: qualquer aleatório precisa vir de `hash(i)` ou `rng(semente)`. `Math.random()` muda a cada subquadro e vira chuvisco.

## O que `draw` pode devolver

| Campo | Efeito | Faixa usual |
|---|---|---|
| `dof`, `focus` | desfoque e distância em foco | .03 a .07 |
| `exp0` | exposição | 1.1 a 1.25 |
| `bloom` | brilho | .13 a .2 no escuro, .06 a .11 de dia |
| `flash`, `flashC` | clarão e cor | até .9, com `cut()` |
| `fade` | escurecer | 0 a 1 |
| `zoomB:[x,y,k]` | borrão radial a partir de um ponto | k até .35 |
| `vig sat con ca grain tint lift` | vinheta, saturação, contraste, etc. | ajuste fino |
| `text(g,W,H)` | desenho 2D por cima (canvas) | `word`, `button`, `smallPrint` |

## Palco (`stage.js`)

- `mood(nome,{at,k,power,from,fog,disc})` luz, céu e neblina. `at` é o centro da sombra: apontar para o assunto.
- `show(ator,posição,rotaçãoY,pose,escala)`. Quem não é mostrado some no próximo quadro.
- `look(posição,alvo,fov,inclinação,tremor,t)`. No vertical a lente abre sozinha.
- `pt(posição,cor,força,alcance)`: até 5 por quadro. `spot(de,para,cor,força,ângulo,suavidade)`: até 2, com sombra.
- `S.H[id]` heróis, `S.Z[i]` inimigos, `S.A[id]` pets, `S.B` chefe, `S.prop(nome,i)` objetos (gerador barricada torreta bau totem portal
  cristal podio fusca kombi viatura).
- `tip(a)`, `mid(a)`, `muzzle(a)`, `wpos(objeto,x,y,z)`: posição no mundo, para prender efeito na arma ou na boca.

## Primitivas (`S.vfx`)

| Chamada | Uso |
|---|---|
| `burst(t0,{n,pos,spd,up,grav,life,size,cols,kind,seed,spread,dir,cone,drag})` | partículas. `kind`: lit (estilhaço), neon, spark, smoke |
| `bolt(a,b,largura,cor,semente,amplitude,partes,alfa)` | raio elétrico |
| `streak(a,b,largura,cor,alfa)` | risco de luz, tiro, velocidade |
| `arc(posição,quaternion,tamanho,início,comprimento,cor,alfa,espessura)` | rastro de lâmina (até 8) |
| `ring(posição,raio,cor,alfa)`, `pool(...)` | onda no chão, luz no chão |
| `flare(posição,tamanho,cor,alfa,rotação)`, `soft(...)` | brilho pontual, halo |
| `smokeP(posição,tamanho,rotação,cor,alfa)` | fumaça |
| `cone(de,direção,comprimento,raio,cor)` | feixe de lanterna |
| `dome` | domo de energia (ver `construcao`) |
| `lit.add(...)`, `neon.add(...)` | blocos soltos, sólidos ou acesos |

## Efeitos prontos (`fx.js`)

`impact` (onda, estilhaço, poeira), `pop` (inimigo vira blocos), `aura` e `elemBurst` (por elemento), `horde`, `embers`, `dust`, `confetti`, `rays`,
`halos`, `lampLights`, `boss`, `bossEyes`. Um impacto convincente junta cinco coisas no mesmo instante: anel no chão, estilhaço, clarão curto,
tremor que some rápido e som grave. Faltando uma, parece leve.

Cor acesa é multiplicada: `mul(cor,2.5)` brilha, `mul(cor,1)` só pinta. Acima de 4 vira branco.

## Animação

`kf(t,[[tempo,valor,curva],...])` interpola número, vetor ou pose inteira. Curvas: `lin`, `eo` (sai rápido), `ei` (chega rápido), `eio`, `back` (passa e volta).
`P` tem ciclos (idle walk run zwalk zrun), `ST` tem poses, `PP` tem os pets. Golpe com peso: antecipação de 0,2 s para trás, ação em 0,1 s,
parada longa na pose final. É a parada que vende a força.
