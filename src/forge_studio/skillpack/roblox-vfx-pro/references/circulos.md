# Círculos mágicos

Desenhados em SurfaceGui com Frames e UIStroke: nítidos em qualquer tamanho, sem textura e sem ID.

## Camadas (`VfxConfig.circles`)
| `kind` | O que é | Campos |
|---|---|---|
| `ring` | aro | `r`, `width` |
| `ticks` | marcas de régua, a sexta é maior | `count`, `size`, `width` |
| `runes` | alfabeto inventado | `count`, `size` |
| `star` | estrela | `count`, `step`, `width` |
| `polygon` | triângulo, quadrado... | `count`, `width` |
| `nodes` | pequenos aros nos vértices | `count`, `size`, `width` |
| `petals` | aros que se cruzam | `count`, `size`, `width` |
| `dash` | arco tracejado grosso | `count`, `size` (graus), `width` |

Todos: `r` 0–1, `color` (core, main, deep), `spin` graus por segundo, `delay` 0–1 da abertura. Larguras em um quadro de 1000.

## Receita
1. Aro externo duplo, grosso e fino. Define a silhueta.
2. Faixa de runas entre 0,8 e 0,9, girando devagar.
3. Régua por dentro, girando ao contrário.
4. Figura central: estrela ou polígonos opostos. `star` 8/3, 7/3, 5/2 e 12/5 são as mais bonitas.
5. Vazio. Deixe um terço do raio com pouca coisa.
6. Coração pequeno, giro rápido.

```lua
sol = {
	{ kind = "ring", r = 0.96, width = 10, color = "main", spin = 0, delay = 0 },
	{ kind = "ticks", r = 0.92, count = 36, size = 60, width = 5, color = "main", spin = 8, delay = 0.1 },
	{ kind = "star", r = 0.74, count = 12, step = 5, width = 5, color = "main", spin = -18, delay = 0.3 },
	{ kind = "ring", r = 0.34, width = 8, color = "core", spin = 0, delay = 0.4 },
},
```

`elapsed` guia o giro e `open` a construção; `fade` faz sair crescendo e afinando.

## Onde pôr
- Chão: `CFrame.new(ponto + (0, 0.1, 0))`. Chão irregular corta o círculo: levante mais ou faça raycast.
- Atrás ou à frente do personagem: `bothSides = true` e UpVector na direção do tiro.
- Pilha no céu: raios decrescentes e designs alternados.
- Pequeno na mão (2 a 3 studs) durante a conjuração.

O alfabeto é inventado de propósito: letras reais e símbolos religiosos têm significado que você pode não querer.

## Custo
Prontos: `selo`, `lua`, `relogio` (grandes), `mira` (conjuração rápida), `aura` (sob o personagem).
`selo` tem cerca de 280 objetos por face; `mira`, cerca de 30. Círculos terminados são guardados e reaproveitados, então o custo de
criação só pesa na primeira vez. Vários ao mesmo tempo: `mira`. Muitos jogadores: `selo` só no conjurador próximo.
