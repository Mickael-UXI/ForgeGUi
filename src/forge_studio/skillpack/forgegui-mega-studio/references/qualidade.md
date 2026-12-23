# Conferir antes de entregar

## Testes automáticos

```bash
for c in boitata boi_bumba vaqueiro teju_jagua mico_leao; do python3 scripts/forge.py $c --export build/; done
python3 scripts/vfx.py export build/ && python3 scripts/map.py export build/
lune run scripts/test_luau.luau build     # contas, temas, textos, ícones, mapa, rig comparado com o Blender
lune run scripts/smoke_luau.luau build    # roda mapa, efeitos, golpe, invocação, transformação e chefe num motor simulado
python3 scripts/ui_shot.py --audit        # telas no celular: letra pequena, toque pequeno, erro ao apertar cada botão
```

`smoke_luau` precisa de `BoitataRig`, `BoiBumbaRig` e `VaqueiroRig` em `build/`. Ele acha erro de execução e vazamento; não mostra aparência e não substitui o Studio.

Com `rojo` e `luau-lsp` disponíveis, confira os tipos:

```bash
cd luau && rojo sourcemap default.project.json -o sourcemap.json
luau-lsp analyze --definitions=@roblox=globalTypes.d.luau --sourcemap=sourcemap.json shared server client
```

## Olho

**Modelo:** `forge.py` sem aviso de `flickers`? reconhecível em 128 px e de costas? uma ideia única? três tamanhos de detalhe? rosto é o ponto mais claro ou brilhante? pés no chão?

**Animação:** a pose de antecipação se lê parada? pontas atrasam? o corpo participa? o fim emenda no começo?

**VFX:** avisa antes? sobrevive ao céu claro? o personagem aparece? uma cor + um acento? some por inteiro?

**Cena:** cada plano mostra uma informação nova? dá para pular? a câmera volta?

**Mapa:** corredor limpo? marco visível do bioma anterior? tufos com vazio entre eles? horizonte sem buraco? todo stud do mesmo tamanho?

**GUI:** um botão óbvio? `--audit` com zero problemas? carregando e erro prontos? acentos certos? nada cobre preço ou X?

## Contra o genérico

Se duas ou mais forem verdade, refaça antes de mostrar:

- A peça descreve uma categoria ("dragão de gelo") e não uma ideia ("dragão que usa o próprio rabo de cachecol").
- Trocar as cores daria outro item do pacote.
- Decoração espalhada em distância igual.
- Todas as camadas do efeito começam em 0.
- Brilho em mais de três lugares.
- A tela funciona igual sem o tema.

Se duas rodadas de ajuste não aproximam da referência, a **técnica** está errada: troque (tubo por voxel, bloco por malha curva, peça por folha), não insista em números.

## Honestidade

Diga o que rodou (testes, prévias) e o que não rodou (Studio, FPS, geração paga). Id vazio, som ausente e malha não importada aparecem na entrega como pendência, com o passo para resolver.
