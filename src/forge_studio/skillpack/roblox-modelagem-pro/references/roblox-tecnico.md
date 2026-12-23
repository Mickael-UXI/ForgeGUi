# Roblox: limites, escala e importação

Conferido na documentação em dezembro de 2026; se algo divergir, vale create.roblox.com/docs (Art > Modeling).

## Limites
- 20.000 triângulos por malha. É teto, não meta.
- Malha fechada, sem face solta nem espessura zero.
- Um material por malha. SurfaceAppearance usa mapas de cor, normal, metal e rugosidade.
- Texturas até 4096 px são aceitas, com guia de 256 px para objetos de 5 studs, 512 para 10 e 1024 para 20. A mesma
  página dá 1024 como máximo dos mapas de SurfaceAppearance: use até 1024.
- Osso: até 4 influências por vértice.

## Orçamento sugerido (meu, pensando em celular)
| Peça | Triângulos | Textura |
|---|---|---|
| Item de mão | 1.500–5.000 | 512–1024 |
| Pet equipado | 2.000–6.000 | 512 |
| Pet ou chefe de vitrine | 6.000–12.000 | 1024 |
| Prop de cenário repetido | 100–1.200 | 256, compartilhada |

## Escala
R15 clássico: 5 studs de altura, 4 de largura com braços, mão de 1 stud.
Katana 5,1 · adaga 1,8 · espadão 6,7 · pistola 1,7 · rifle 4 · escudo 3 · poção 0,9 · ovo 2 · baú 3,5 · porta 5 x 8.
Itens de mão ficam 10% a 20% maiores que o real para ler na câmera do jogo.

## Eixos
Blender: Z para cima, frente = +Y. No Roblox isso vira Y para cima, frente = -Z. Fio de espada e cano apontam para +Y aqui.

## Importar
1. Studio > aba Avatar ou Home > **Import 3D**, escolher o `.fbx` (ou `.glb`).
2. Selecionar o que entrou, abrir a **Command Bar** e colar o conteúdo de `Nome_studio.luau`. Ele corrige o tamanho (a troca de
   unidade costuma dar 100x), põe o **pivô** na origem do Blender (sem isso a espada gira pelo meio da lâmina) e junta as
   peças em um Model com PrimaryPart, no lugar certo umas das outras.
3. Se a textura não vier junto: SurfaceAppearance dentro da MeshPart com `_Color`, `_Normal`, `_Metalness`, `_Roughness`.
4. Arrastar o Model para `ReplicatedStorage` (armas do kit de animação: `ReplicatedStorage/Weapons`).
5. `CollisionFidelity`: Box para item de mão, Hull para props, Precise só quando se anda em cima.
6. `RenderFidelity` Automatic; `DoubleSided` desligado.

`_Emissive.png` marca o que brilha. Use-o onde o Studio aceitar máscara emissiva, ou separe a peça e aplique `Neon`.

## Enviar
Subir malha e textura exige que o usuário publique na conta dele. Não invente asset ID: deixe em `Shared/Config/Assets`.
