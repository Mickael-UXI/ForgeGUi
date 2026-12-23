# Cenas: invocação, golpe, transformação, chefe

Quatro módulos usam modelo + animação + VFX + câmera. Todos são dados.

## Invocação (`SummonConfig` + `Summon`)

A criatura chega, age e vai embora em 5 s. Exemplo `BoiBumba`: capa abre (0) → o boi espera atrás, visível (0,2 a 1,0) → corre (1,0) → rasga a capa em fogo (1,56) → para levantando poeira (2,05) → chifrada (2,54) → bufa (3,4) → vira fagulha (4,3).

- **Mostre o perigo antes de soltá-lo.** Os 0,8 s de espera fazem o jogador prever a corrida.
- `path`: onde ela está em cada segundo (z negativo é para a frente). `acts`: animação e o laço que vem depois. `effects`: efeitos com `offset`, ou `follow = true`. `hits`: caixas de dano, lidas **só pelo servidor**.
- Alinhe o marco `Hit` da animação com o `at` do efeito: início do ato + segundo do marco.
- Ver: `python3 scripts/summon.py BoiBumba boi_bumba out.png 0.35 0.9 1.55 1.65 2.1 2.55 4.6`.
- No jogo: cliente chama `Remotes.SummonCast`, `SummonService` valida dono e recarga, avisa todos por `SummonShow` e abre as caixas.

## Golpe estilo quadrinho (`ComicConfig` + `ComicCombat`)

| Peso | Congela | Quadros de impacto | Câmera |
|---|---|---|---|
| `Light` | 0,05 s | nenhum | leve |
| `Heavy` | 0,17 s | escuro, claro (0,08 s cada) | tremor .7, zoom 11° |
| `Final` | 0,34 s | claro, escuro, claro, escuro | tremor 1,1, zoom 16° |

Ordem de um golpe pesado: recuo 0,17 s, contato, 2 quadros de impacto, linhas de velocidade 0,3 s, anel rasgado 0,25 s, onomatopeia 0,8 s, inimigo no ar 0,9 s. Guarde `Final` para um por combo: quadro de impacto em todo golpe cansa. Quem é sensível a flashes pode desligá-los: o ajuste "Clarões fortes" (`Quality.set("Flashes", false)`) corta os quadros de impacto e suaviza o clarão das cenas. Mantenha essa opção no jogo.

Prévia em tirinha: `python3 scripts/comic.py cordel out.png --font assets/fonts/bangers.ttf`.

## Transformação (`AwakeningConfig` + `Awakening`)

12 s: tensão → aceleração → clarão → domínio → liberação. O que sustenta a cena:

- Palavras de riso (`word`) surgem em volta da cabeça, nunca no rosto, com intervalo cada vez menor.
- A luz escurece por 1,6 s **antes** de qualquer efeito grande (`tint`).
- Estrelas altas (`star`) caem dos dois lados alternando; nos 0,9 s finais vêm 6 seguidas.
- `burst` + tela branca escondem a troca para o `domain`, um `Mood` com neblina tão densa que o mapa some. Não precisa de cenário novo.
- `wipe`: faixa de energia inclinada cruza a tela e o corte de câmera acontece atrás dela.
- No domínio, a câmera olha de cima com a cabeça baixa, depois sobe de frente.
- `release` devolve a cor do mundo em 0,7 s com a aura ainda acesa.

`Awakening.play(nome, personagem, moodDeVolta, animate?)` prende o personagem e o devolve sempre, mesmo se a pessoa pular.

## Chegada de chefe (`BossConfig` + `BossIntro`)

11 s em cinco planos: lugar vazio com três raios → silhueta sobe contra a luz, por cima do ombro do jogador → corte seco nos olhos → de cima, jogador minúsculo → de baixo, rugido na lente e nome na tela. Posições em alturas da criatura, então o mesmo roteiro serve para qualquer tamanho.

## Cena própria

`Scene.play(roteiro, altura, chao, acoes, vivo, passo)` cuida de planos, deixas, barras, botão pular e devolução da câmera. Uma cena nova é uma tabela de `actions`. Mantenha o botão de pular e nunca trave quem já viu a cena.
