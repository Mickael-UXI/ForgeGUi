# Técnicas

Sumário: loft · plate · lathe · sweep e tube · fuse · cut · chanfro · materiais · render

## loft: pele sobre seções
Recebe uma lista de seções com o mesmo número de pontos. Serve quando a seção **muda** pelo caminho.

Lâmina de katana, por seção: fio (0 de espessura), linha da têmpera a 27% da largura, crista a 70%, dorso. São 8
pontos. `seg_mats` pinta cada faixa, e por isso a têmpera clara acompanha a curva sem textura à mão. A ponta não é um
triângulo: nas últimas seções o fio varre até o dorso com expoente 1,7.

- Mais seções onde a forma muda rápido (ponta), poucas no trecho reto.
- `smooth=12` em lâmina mantém a crista viva; `35` em casco; `180` em pele.

## plate: silhueta com espessura
Desenhe o contorno como quem traça um logotipo, no plano de lado (`"YZ"`: y para frente, z para cima).

- Alterne trechos longos e curtos. Contorno só com ângulos de 90° volta a parecer caixa.
- Incline 5° a 15° o que seria vertical: cabo de pistola, gavetas, pés de móvel.
- `bevel` entre 8% e 15% da espessura, 2 segmentos. Com `taper` a placa vira losango (ponta de lança, escama).

## lathe: perfil girado
Lista de (raio, altura). O que dá qualidade é o perfil ter **degraus, sulcos e lábios**: um cano é
fino → colar → sulco → boca chanfrada → furo que volta para dentro. 14 a 24 lados. `squash` achata para cabos ovais.

## sweep e tube: seção num caminho
`tube(pontos, raios)` para chifre, cauda, garra. `sweep` para seção própria e escala por ponto.

- Passe 4 a 6 pontos de controle; `spline` arredonda. Chifre reto é erro de iniciante: curve em dois planos.
- Raios que incham antes de afinar (0,17 → 0,14 → 0,09 → 0,015) têm peso; afinar em linha reta vira cone.
- `circle(k, rx, ry, power)`: `power` 2 é elipse, 3 a 4,5 é caixa macia. Quase todo produto industrial é isto.
- Tira enrolada: passe `normals` apontando para fora do cabo. Duas hélices opostas fazem o losango do punho.

## fuse: corpo contínuo
Volumes sobrepostos viram uma pele só, sem emenda de pescoço ou ombro. Depois `paint`, `decimate` e `bake(high=...)`.
Ver `organico.md`.

## cut: subtrair
Frestas e furos vendem função. Incline os cortes (10° a 25°) e repita com espaçamento regular. Rode `add_bevel`
pequeno depois. Se a malha abrir (audit acusa arestas), mude o cortador alguns milésimos para as faces não coincidirem.

## Chanfro
Nenhuma aresta real é infinita. O chanfro pega luz e desenha a forma. Regras: 0,01 a 0,03 stud em itens de mão,
0,05 a 0,1 em móveis, nunca mais de 45% da menor dimensão. Varie: aresta principal larga, detalhe fino.

## Materiais (`mat`)
| Parâmetro | Uso |
|---|---|
| `edge` 0,1–0,6 | borda clara de desgaste. Alto em metal e couro, baixo em pele e tecido |
| `ao` 0,4–0,75, `ao_dist` | escurece frestas. `ao_dist` ≈ 20% do tamanho da peça |
| `top` | cor para onde a peça deriva no alto. Use tom mais quente ou frio, não só mais claro |
| `metal`, `rough` | aço 0,9/0,28; ouro 0,85/0,3; plástico 0,1/0,35; borracha 0/0,8; laca 0,05/0,16 |
| `glow` | emissão: núcleo de energia, runas, brilho do olho |
| `vertex=True` | usa a pintura de `fuse(paint=...)` |

## Repetição com variação
Dez tábuas iguais parecem copiadas; dez aleatórias parecem lixo. Varie pouco e com semente fixa: largura 10%, inclinação 1°,
uma em cada três de outro tom, uma lascada. Em `bau.py`, `plank` faz isso com seno e semente.

## Skins (`recolor`)
`recolor("Saya_Color.png", "Saya_Azul.png", {"#8f1420": "#1b4fae"})` troca a cor pelo matiz e mantém luz, sujeira e bordas. Passe as
cores que você deu em `mat` (a base **e** a de `top`). Raridade alta pede também uma forma nova.

## Render
`silhouette` para a forma, `render` para um ângulo, `sheet` para quatro com malha aparente. Metal escuro no render é reflexo do ambiente;
confira o arquivo `_Color.png`, que é o que vai para o jogo.
