# Receitas

Medidas em studs. "Origem" é o ponto 0,0,0 do objeto.

**Espada longa.** Origem no centro do punho. Punho 1,2; guarda 1,1 de largura em `plate` com pontas curvadas; lâmina 3,4 em
`loft` de losango (6 pontos), sulco central até 60%, ponta nos últimos 12%. Pomo em `lathe` com 3 degraus.

**Espadão de fantasia.** Pronto em `espadao.py`. O perfil da lâmina são duas listas (`front`, `back`): estreita na guarda, gancho,
alarga até a ponta pesada. Mude as listas e nasce outra arma. Canal em `cut`, runas com `glow` no fundo. Cabo para duas mãos.

**Katana com bainha.** Pronta em `katana.py`. Bainha segue a mesma função `bend(z)` da lâmina: se mudar a curva, mude nos dois.

**Adaga.** Lâmina 1,1 com curva para frente na ponta, cabo 0,7 mais grosso no meio, anel no fim.

**Pistola.** Pronta em `pistola.py`. Ferrolho separado para o coice. Cabo inclinado 12° a 18°.

**Rifle.** Trace de lado em um único `plate` a coronha e o corpo; cano e luneta em `lathe`; guarda-mão com `cut`
repetido; carregador curvo em `sweep`. Quebre a linha de cima (mira, trilho, alça).

**Escudo.** `plate` com contorno de brasão, depois empurre os vértices centrais para frente (curvatura). Aro em
`sweep` fechado ao longo do contorno. Emblema em relevo, rebites em `lathe` achatado.

**Cajado.** Haste em `tube` com nós irregulares. Topo: garra de 3 `tube` curvos segurando uma `gem` solta (peça à parte
para flutuar e girar).

**Baú.** Pronto em `bau.py`: tábuas desiguais, cantoneiras que alargam no pé, tampa em arco com cintas e rebites, monte de moedas
apoiadas. Tampa separada com origem na dobradiça: no Roblox, gire-a no eixo X.

**Árvore estilizada.** Tronco em `tube` com raízes; 4 a 6 massas de copa em `ball` achatado, fundidas com `fuse` de
voxel grande e `shade(None)` para facetar. Vazios entre as massas.

**Pedra.** `ball` de 10 segmentos, desloque os vértices por ruído, 3 ou 4 `cut` com blocos grandes inclinados, `shade(None)`.

**Ovo de pet.** `lathe` com raio máximo a 42% da altura. Desenho da raridade em relevo (`cut` ou `plate` curvado), rachadura
em segunda malha para a hora de chocar, base de ninho.

**Pet.** `dragaozinho.py`: troque volumes, pintura e um traço marcante.
