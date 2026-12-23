# Sintoma, causa, conserto

| Sintoma | Causa | Conserto |
|---|---|---|
| Parece feito de cubos | peças vindas de `soft_box`, tudo a 90° | redesenhar a silhueta em `plate`, inclinar, seção `power` 3 |
| Parece de plástico | sem `edge` e `ao`, um valor só | `ao` 0,6, `edge` 0,3, dois materiais com brilho diferente |
| Manchas pretas no sombreado | normais suavizadas sobre canto vivo | `shade(ob, 35)` ou chanfro |
| Linhas claras cruzando faces | `edge` alto em malha com quads torcidos | baixar `edge` ou `bevel` do material |
| Arestas abertas no `audit` | booleano com faces coincidentes | deslocar o cortador, aumentar para atravessar |
| Cor de uma peça vazou na outra | bake com `high` e peças muito juntas | afastar 0,02 ou diminuir `cage_extrusion` |
| Textura borrada | muitas ilhas pequenas | 1024, menos detalhes geométricos minúsculos |
| Muitos triângulos | esferas e tubos com segmentos demais | olho 16–20, chifre 9, garra 6–7 |
| `No module named bmesh` | `bmesh` importado antes de `bpy` | importar `bpy` primeiro |
| Item torto na mão no jogo | pivô no centro da caixa | rodar o `_studio.luau` na Command Bar |
| `a piece floats near` | peça sem contato, às vezes o conjunto inteiro | descer até encostar; em pilha, a base também precisa tocar |
| `cylinder or extrusion without bevel` | `lathe` de 2 alturas ou `plate` com `bevel=0` | dar perfil com degrau, ou `add_bevel` |
| Fresta de luz entre tábuas | peças encostadas sem sobrepor | sobrepor 0,01 a 0,02 |
| Metal preto no Studio | sem céu ou Lighting antigo | testar em lugar com céu; rugosidade ≥ 0,25 |
