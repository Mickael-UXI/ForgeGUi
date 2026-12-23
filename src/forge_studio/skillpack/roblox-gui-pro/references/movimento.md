# Movimento

Tudo sai de `Motion.luau`; não crie TweenInfo na tela.

| Momento | Preset | Tempo |
|---|---|---|
| apertar | `press` | 0,07 |
| soltar | `release` | 0,28 com sobra |
| passar o mouse | `hover` | 0,14 |
| janela entra | `enter` | 0,34 com sobra |
| janela sai | `exit` | 0,16 |
| barra enche | `fill` | 0,22 |
| rastro do dano | `ghost` | 0,5 depois de 0,28 |

- Entrar é mais lento que sair. Quem fecha já quer ir embora.
- Anime `UIScale`, posição e transparência. Animar `Size` de um item em UIListLayout refaz a lista a cada quadro.
- Cascata: até 8 itens, 0,035 s entre eles.
- Número que sobe conta (`Motion.count`); número que desce por gasto troca direto.
- Erro treme 5 vezes, poucos pixels, e diz o motivo em texto.
- Laço infinito (brilho, pulo) só em um elemento: o que está pronto para receber.
- `Motion.reduced = true` mantém trocas de cor e tira deslocamentos. Ofereça nas configurações.
