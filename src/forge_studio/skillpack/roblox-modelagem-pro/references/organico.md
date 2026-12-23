# Pets e criaturas

Base: `assets/exemplos/dragaozinho.py`.

## Etapas
1. **Volumes** com `ball` e `tube`, bem sobrepostos (um terço). Volume que só encosta gera pescoço de boneco de neve.
2. **`fuse(voxel, relax)`**: `voxel` ≈ altura / 120. `relax` 10 a 20 amacia; mais que isso apaga nariz e sobrancelha.
3. **`paint(p, n)`** recebe posição e normal e devolve cor. Combine com `blend(a, b, t)` para borda suave.
4. **Peças duras separadas** (chifre, garra, olho, dente), sem fundir, para manter a aresta.
5. **`decimate`** para o orçamento; `join` do corpo leve com as peças; `bake(low, high=...)` projeta cor e relevo.

## Leitura de personalidade
| Quero | Fazer |
|---|---|
| Fofo | cabeça 40–50% da altura, olhos grandes e baixos no rosto, membros curtos, barriga para frente |
| Heroico | peito largo, cintura fina, cabeça 1/7, queixo para frente |
| Ameaçador | cabeça baixa entre os ombros, olhos pequenos fundos, garras longas, massa em cima |
| Misterioso | membros finos e longos, rosto parcialmente coberto, simetria perfeita quebrada por um detalhe |

## Rosto
- Olhos em camadas: branco → íris com degradê → pupila → brilho grande → brilho pequeno do lado oposto. Os dois brilhos
  ficam do mesmo lado nos dois olhos. Gire o olho 20° a 25° para fora, senão some de perfil.
- Sobrancelha caída para fora = triste. Para dentro = bravo ou determinado.
- Focinho é volume próprio, com lábio inferior mais curto que o superior.
- Bochecha rosada: ponto de cor abaixo e para fora do olho.

## Pintura que funciona
Dorso mais escuro, flanco médio, barriga clara com faixas, extremidades mais escuras. Rosto com o maior contraste.
Cuidado com regras que pegam a peça errada (mão na frente da barriga): exclua por região, como no exemplo.

## Partes que se mexem
Asa, mandíbula, cauda articulada e olhos em malhas próprias, com a **origem do objeto na articulação**
(`ob.location = ombro`, malha modelada em torno de 0). No Roblox, um Motor6D por parte.
Para deformar de verdade (cauda contínua) é preciso armature com pesos no Blender: 1 osso raiz em 0,0,0, no máximo 4
influências por vértice, transformações aplicadas. Este kit entrega malhas rígidas.

## Conjunto de pets
Varie o **tipo de corpo** (quadrúpede, bípede, serpente, esfera com pés, ave), não a cor. Compare as silhuetas lado a lado.
