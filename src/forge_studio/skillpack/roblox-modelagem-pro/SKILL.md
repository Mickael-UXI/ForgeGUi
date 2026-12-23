---
name: roblox-modelagem-pro
description: Modela em 3D profissional para Roblox com Blender (Python/bpy), em vez de empilhar cubos, esferas e cilindros. Espadas, espadões, katanas com bainha, armas de fogo, escudos, baús, pets, dragões, criaturas e props com perfis desenhados, chanfros, topologia limpa, textura assada, exportação FBX/GLB, script que monta tudo no Studio e auditoria que reprova primitiva crua e peça flutuando. Use sempre que pedirem modelo 3D, malha, mesh, arma, item, pet, personagem, criatura ou asset para Roblox ou Blender, ou reclamarem que o modelo está feio, genérico, simples, quadrado, "só cubos", mesmo sem citar Blender.
metadata:
  version: "1.1.0"
  area: "models"
---

# Modelagem profissional para Roblox

Primitivas empilhadas parecem amadoras porque ninguém decidiu o contorno: o cubo decidiu. Aqui toda forma
nasce de um **perfil desenhado** (contorno, seção ou curva) e termina com chanfro, textura assada e um render
que você olha antes de entregar.

O padrão mínimo está em `references/qualidade.jpg`. Abra essa imagem antes de começar.

## Escolha a técnica antes de escrever código

| O que é | Função de `scripts/forge3d.py` | Exemplo |
|---|---|---|
| Lâmina, asa de avião, casco: seção que muda ao longo do comprimento | `loft` | lâmina em `katana.py` |
| Guarda, placa de armadura, corpo de arma, emblema: silhueta com espessura | `plate` | `pistola.py` |
| Cano, vaso, cabo torneado, engrenagem lisa | `lathe` | cano em `pistola.py` |
| Chifre, cauda, garra, cabo, alça, tira enrolada | `tube`, `sweep` | cabo em `katana.py` |
| Corpo de bicho, rosto, músculo, qualquer coisa viva | `fuse` + `paint` + `decimate` | `dragaozinho.py` |
| Furo, fresta, encaixe | `cut` | ventilação em `pistola.py` |
| Cristal, gema | `gem` | joia em `bau.py` |
| Tábuas, cintas, rebites, montes de moedas: peças repetidas com variação | `plate` + sorteio com semente | `bau.py` |
| Outra cor do mesmo modelo (skin, raridade) | `recolor` na textura pronta | |

`soft_box` existe para peças pequenas ou escondidas. Se a peça aparece na silhueta, desenhe um contorno.

## Fluxo

1. **Referência em palavras.** Escreva de 5 a 8 traços que, se faltarem, o objeto deixa de ser ele. Com imagem do
   usuário, tire dela proporções, 3 a 5 cores e o traço mais marcante. Não copie personagem ou arma de marca.
2. **Escala.** 1 unidade = 1 stud; personagem R15 tem cerca de 5. Tamanhos usuais em `references/roblox-tecnico.md`.
3. **Silhueta primeiro.** Monte só as massas grandes e rode `silhouette(objetos, "s.png")`: sai na hora, em preto, grande e
   em 64 px. Se a forma não for reconhecível ali, detalhe não salva.
4. **Três níveis de detalhe:** 70% formas grandes, 25% médias, 5% pequenas, concentradas onde o olho deve ir.
5. **Materiais** com `mat(...)`: cor base, `edge` (borda clara), `ao` (sujeira nas frestas), `top` (degradê).
6. **`bake`** junta tudo em um material e uma textura. O Roblox aceita um material por malha.
7. **`audit`** e **`sheet`**. Abra a imagem, liste os 3 piores defeitos, corrija e renderize de novo. Duas voltas
   no mínimo: a primeira versão quase sempre tem proporção errada.
8. **`export`** gera `.fbx`, `.glb` e `Nome_studio.luau`, que o usuário cola na Command Bar para acertar tamanho, pivô e Model.

## Rodar

```bash
pip install bpy numpy pillow          # o pacote bpy pede a versão de Python indicada no PyPI
python assets/exemplos/katana.py build/katana
```

Sem `pip`, funciona no Blender instalado: `blender -b -P meu_modelo.py -- build`. Comece copiando o exemplo mais
próximo e troque os perfis. Se `bpy` não instalar no ambiente, entregue o script completo e diga que não foi renderizado.

## Dentro do Forge Studio

Os agentes do aplicativo não têm terminal, então `forge3d.py` não roda ali. As mesmas ideias valem com as ferramentas:

| Aqui | No Forge |
|---|---|
| `plate`, `lathe`, `tube`, `gem` | `forge_build_model`: chapa com contorno e fio, perfil torneado, tubo por um caminho, bola de detalhe 1 |
| peças repetidas | `mirror`, `around` e `repeat` de cada parte |
| `cut` | `forge_boolean_operation` |
| `fuse` e `decimate` | `forge_apply_modifier` com remesh e depois decimate |
| `audit` | os avisos de `forge_build_model` e `forge_validate_asset` |
| `sheet` | `forge_render_preview` de frente, lado e costas |
| `export` | `forge_export_asset` em FBX ou GLB |

Escreva primeiro os 5 a 8 traços da referência, monte as massas grandes, olhe o render, e só então chame de novo com `replace` e os
detalhes. Quando o usuário tiver Python ou Blender e quiser textura assada como nos exemplos, copie `scripts` e `assets/exemplos` com
`skill_copy_files` e dê o comando.

## Leia quando precisar

- `references/tecnicas.md`: cada função com o porquê, receitas e números (chanfro, seções, curvas).
- `references/arte.md`: silhueta, proporção, ritmo, cor, e como consertar um modelo sem graça.
- `references/organico.md`: pets e criaturas, rosto, olhos, pintura, partes separadas para animar.
- `references/roblox-tecnico.md`: limites, orçamento, escala, importação, pivô, texturas.
- `references/receitas.md`: medidas e passos para espadas, armas, escudo, cajado, baú, árvore, pet.
- `references/erros.md`: sintoma, causa e conserto.

## Skills que combinam

`roblox-animacao-pro` anima estes modelos (katana, espadão e pistola já saem no encaixe certo) e `roblox-vfx-pro` faz os efeitos.
Para mapas, ilhas, brainrots em voxel e criaturas facetadas com studs, use `roblox-super-mundos` se ela existir.

## Antes de entregar

- [ ] `audit` sem problemas. Ele reprova caixa, cilindro, cone e esfera crus, peça solta no ar, malha aberta, mais de um
      material, falta de UV e excesso de triângulos. Não contorne o aviso: redesenhe a peça.
- [ ] Render de frente, lado e costas olhado por você; nada atravessando.
- [ ] Reconhecível em 64 px (`silhouette`).
- [ ] Origem no lugar útil: centro do punho em armas, pés no chão em criaturas, ombro em asas.
- [ ] Peças que se mexem (asa, ferrolho, bainha) em malhas separadas.
- [ ] Dito ao usuário o que foi renderizado aqui e o que só o Studio confirma.
