# Criar ou ajustar um clipe

```python
c = clip(
    "estocada", 0.55, note="estocada longa"
)  # storage="hip|back|holster", weapon="katana|greatsword|pistol|none"
c.key(0, **READY)  # começa na guarda, para encadear
c.key(
    0.16,
    "out",
    hip=(0, -0.45, 0.25),
    hiprot=(2, -34, 0),
    spine=(-4, -30, 0),
    RH=H((1.7, 0.1, 0.35), (0.05, 0.05, -1), (0, -1, 0)),
    LH=H((-1.2, 0.2, -1.6)),
)  # recolhe: lâmina já aponta o alvo
c.key(
    0.23,
    "lin",
    hip=(0, -0.6, -0.45),
    hiprot=(12, 14, 0),
    spine=(14, 18, 0),
    RH=H((0.6, 0.45, -2.2), (0, 0.05, -1), (0, -1, 0)),
    LH=H((-2.0, 0.0, 0.0)),
    RF=F(0.55, -1.4, -4),
    LF=F(-0.6, 0.9, 24, 0, 30),
)
c.key(0.34, "out", hip=(0, -0.63, -0.5), LH=H((-1.9, -0.2, 0.7)))  # sobra: ainda avança um pouco
c.key(
    0.42,
    "io",
    LH=H((-1.9, -0.2, -0.3)),
    RH=H((0.85, 0.0, -2.0), (-0.05, 0.35, -0.93), (0, -0.93, -0.35)),
)  # as mãos voltam por fora dos ombros
c.key(0.55, "io", **READY)
c.mark(0.16, "Whoosh").mark(0.21, "Hit").mark(0.28, "HitEnd").mark(0.38, "Cancel")
```

## Eixos e canais
X para a direita, Y para cima, **frente é -Z**. Origem no meio do HumanoidRootPart, chão em y = -3. Ombro em y ≈ 0,76; o braço
esticado alcança 1,85 do ombro.

| Canal | Valor |
|---|---|
| `hip` | deslocamento do quadril. Agachar = y negativo, até -1,3 |
| `hiprot`, `spine`, `look` | (inclinar para frente, girar para a esquerda, tombar para a direita) em graus. `look` é absoluto |
| `RH`, `LH` | `H(posição da palma, blade=direção da lâmina, edge=direção do fio, pole=lado do cotovelo)` |
| | `S(puxado)` mão no cabo guardado · `M(ao_longo)` mão segurando a boca da bainha · `G(ao_longo)` segunda mão no cabo da arma empunhada |
| `RF`, `LF` | `F(x, z, giro, altura, calcanhar)` |
| `spin` | giro da arma dentro da mão, em graus acumulados |
| `sheath` | rotação extra da bainha |

Em arma de fogo, `blade` é o topo da arma e `edge` é a direção do cano.

A chave só precisa dos canais que mudam: cada canal tem a própria curva. Desencontrar canais (cabeça chega antes, braço
esquerdo depois) é o que tira o ar de robô.

## Ritmo da chegada (`ease`)
`io` natural · `out` chega rápido e assenta · `in` acelera (quedas, puxões) · `lin` no meio de um golpe · `snap` pancada ·
`back` passa do ponto e volta · `hold` segura e troca.

## Sacar de qualquer lugar
1. Uma chave com `S()` **antes** do `Grab`, com o tronco girado o bastante para a mão chegar.
2. `S(0.7)`: puxa ao longo da bainha, ainda alinhado.
3. Uma chave de transição com a lâmina de lado (ponta saindo). Sem ela, a lâmina gira 180° pelo caminho errado.
4. O corte. A lâmina de 3,7 studs não sai inteira com um braço de 1,8: os dois quadros de transição escondem isso, como
   nos jogos de luta. Ligue o rastro em `Whoosh`.

Novo lugar de guardar: acrescente em `STORAGE` (`rig.py`) **e** em `Storage.luau`, com os mesmos números.

## O que o rig já resolve
O cotovelo é calculado ao longo do clipe inteiro, não quadro a quadro, e o braço nunca estica por completo: são as duas causas do
"estalo" de ombro em animação feita por código. Se quiser o cotovelo em outro lado, passe `pole` na mão.

## Laços
`loop=True`: a última pose volta sozinha para a primeira. Corrida: quatro poses por passo (contato, desce, passa, sobe), metade do
clipe espelhada; veja `correr_katana`.

## Mensagens da checagem
| Mensagem | Conserto |
|---|---|
| palm misses its target | alvo a mais de 1,85 ou a menos de 0,7 do ombro. Lembre que o ombro anda com o tronco |
| snaps N deg in 1/240 s | a mão passou rente ao ombro. Ponha uma chave intermediária por fora |
| weapon pops at Grab | `S()` tem de estar cumprido no tempo do marcador; gire mais o tronco |
| foot under the floor | quadril baixo demais ou `calcanhar` sem espaço |
| blade goes through the head | afaste a mão em x ou mude `blade` |
