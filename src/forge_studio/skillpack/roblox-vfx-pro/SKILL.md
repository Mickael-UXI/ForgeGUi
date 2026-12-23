---
name: roblox-vfx-pro
description: Cria VFX profissionais para Roblox em Luau - círculos mágicos com runas girando, cortes em lua crescente, raios, auras de chama, pilares de luz, lanças, prisões, impactos com onda de choque, rochas, tremor e rastro de dash, sem precisar enviar texturas. Traz 5 habilidades e aura contínua, 6 paletas de elemento, servidor com validação e prévia em imagem, HTML e GIF que audita tempo do dano e quantidade de objetos. Use sempre que pedirem efeito, VFX, partículas, magia, círculo mágico, ataque, skill, ultimate, aura, slash, explosão, raio ou impacto no Roblox, estilo anime ou TikTok, ou reclamarem que o ataque está fraco, sem impacto ou parece só bola e cubo neon.
metadata:
  version: "1.1.0"
  area: "2d"
---

# VFX profissional para Roblox

Efeito fraco costuma ser uma esfera neon crescendo. Efeito forte é uma **história de um segundo** com formas que terminam em ponta,
escuro ao lado do claro e um instante de silêncio antes da pancada.

Padrão mínimo em `references/qualidade.jpg`.

## Fluxo

1. **Diga o golpe em uma frase com verbo:** "o céu abre e uma coluna de fogo desce". Cada substantivo vira uma camada.
2. **Cinco batidas**, com tempos: anuncia → junta → silêncio → pancada → eco. Ver `references/composicao.md`.
3. **Paleta** de `VfxConfig`: núcleo quase branco, cor principal, cor funda, escuro. Uma paleta por habilidade.
4. **Monte em `Abilities.luau`** combinando blocos de `Effects` e `MagicCircle`. Círculo novo é só dados (`references/circulos.md`).
5. **Veja:** `lune run scripts/preview_vfx.luau build meteoro` e `python3 scripts/render_vfx.py build`. Com `--play`, sai animação em
   HTML e GIF; `--view=side` e `--view=behind` mudam a câmera. Liste os três piores defeitos e corrija. Congele o quadro da pancada: a silhueta diz o que aconteceu?
6. **Ligue ao resto:** marcador `Cast` ou `Hit` da animação, dano no servidor no tempo `hit`, som, câmera.

A prévia roda o código real das habilidades e audita cada uma: o clarão maior acontece no tempo `hit` do dano? Quantos objetos existem ao
mesmo tempo (máximo 2.200)? Sobrou algo no fim? Zere a lista. Precisa de
[Lune](https://github.com/lune-org/lune); as imagens precisam de Chrome. Rode da raiz da skill, copiada para uma pasta de trabalho.
Ela aproxima brilho e neblina: não é o Studio.

## O que vem pronto

| Habilidade | Paleta | O que acontece |
|---|---|---|
| `meteoro` | fogo | selo no chão, três selos no céu, coluna de fogo atravessa todos |
| `arsenal` | sagrado | leque de sete selos atrás do conjurador, cada um atira uma lança |
| `corte_vazio` | trevas | três cortes, linhas paradas no ar, tudo explode depois de um tempo |
| `prisao` | gelo | relógio no chão, oito estacas, anel desce e fecha |
| `tempestade` | arcano | raios caem cada vez mais rápido em volta, o último no centro |
| `Aura.attach(root, paleta, força)` | qualquer | selo calmo e chamas em volta do personagem até chamar a função que ela devolve |

Trocar `palette` e `circle` em `VfxConfig.abilities` já dá variações.

Blocos: `slash`, `pillar`, `helix`, `shockwave`, `flare`, `sparks`, `debris`, `light`, `impact`, `streak`, `lightning`,
`flame`, `gather`, `afterimage`. Detalhes em `references/blocos.md`.

## Regras que mudam tudo

- **Ponta em toda forma.** Faixa que acaba reta parece caixa.
- **Núcleo branco, borda colorida, sombra escura.** Só cor saturada fica chapada.
- **Ataca rápido, sai devagar.** Aparece em 0,05 a 0,15 s, some em 0,3 a 0,6 s.
- **Três velocidades de giro** em sentidos opostos no círculo.
- **Silêncio de 0,1 a 0,3 s** antes da pancada.
- **Um dono do olhar.** Só uma coisa enorme por vez; o resto apoia.
- **O chão participa:** luz, poeira, rocha, onda. Sem isso o efeito flutua.
- **O jogador precisa ver o inimigo.** Depois de 0,6 s, metade da tela limpa.

## Segurança do jogador

Clarões e tremor respeitam `VfxConfig.flashes` e `VfxConfig.shake`; ligue os dois a opções no menu. No máximo 3 clarões por segundo.

## Dentro do Forge Studio

Os agentes do aplicativo não têm terminal. Ali, faça assim:

1. **Copie o kit** com `skill_copy_files` (`files="assets/luau"`) para a pasta de código aberta.
2. **Mude dados antes de código:** paleta e círculo em `VfxConfig.luau` com `code_edit_file`. Habilidade nova entra em `Abilities.luau`.
3. **Textura de apoio** (fumaça, faísca, clarão em quadros) sai de `forge_create_vfx`; o som, de `forge_create_sound`.
4. **Diga o que não foi visto.** A prévia roda no computador do usuário: `lune run scripts/preview_vfx.luau build nome` e
   `python3 scripts/render_vfx.py build`. Com `--view=side` ou `--view=behind` ela mostra de lado e de trás.

## Leia quando precisar

- `references/composicao.md`: batidas, silhueta, cor, contraste, receitas por elemento.
- `references/circulos.md`: camadas do círculo, desenhar um novo, onde colocar.
- `references/blocos.md`: cada função, parâmetros e quando usar partículas e texturas.
- `references/integracao.md`: servidor, animação, som, câmera, celular, teste no Studio.

## Antes de entregar

- [ ] Prévia vista por você: anúncio, pancada e eco têm silhuetas diferentes.
- [ ] Auditoria da prévia com 0 problemas (tempo do dano, objetos, limpeza).
- [ ] Duração menor que a recarga.
- [ ] Área do efeito igual à área do dano.
