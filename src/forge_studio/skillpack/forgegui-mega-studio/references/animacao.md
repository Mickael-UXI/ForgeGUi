# Animação

O dado é o mesmo no Blender, no GLB e no Luau: chaves com easing mais onda. A diferença medida entre a prévia e o rig em Luau foi menor que 0,0003 stud.

```python
c.anim("Bite", 1.2, {
    "Head": {"rx": keys((0, 0), (.4, 16, "outCubic"), (.5, 17, "linear"), (.58, -24, "inExpo"), (.8, -20, "linear"), (1.2, 0, "inOutCubic"))},
    "Tail": {"ry": wave(12, 1, -.1)},                      # amplitude, ciclos inteiros, fase, deslocamento
}, loop=False, marks={.5: "Windup", .58: "Hit", .8: "Recover"})
```

Canais: `rx ry rz` em graus, `x y z` em studs, `s` escala da peça (não passa para os filhos). Easings: `linear hold inQuad outQuad inOutQuad inCubic outCubic inOutSine inOutCubic inExpo outExpo inBack outBack outElastic`. Nome errado dá erro na hora.

Prontas: `anims.biped(c, heavy)`, `anims.quadruped(c, size)`, `anims.chain`, `anims.strike_chain`, `anims.merge`.

## Tempos que funcionam

Medidos em lutas e invocações de referência, a 60 quadros por segundo:

| Fase | Segundos | Easing |
|---|---|---|
| Antecipação leve | 0,15 a 0,20 | `outCubic` |
| Antecipação pesada | 0,40 a 0,55 | `outCubic` |
| Segurar no alto | 0,08 a 0,15 | `linear`, ainda subindo 5% |
| Golpe | 0,03 a 0,13 | `inExpo` |
| Parar no impacto | 0,15 a 0,25 | `linear` |
| Voltar | 0,35 a 0,70 | `inOutCubic` ou `outBack` |

O segurar é o que mais falta em animação amadora: sem ele o golpe parece escorregar.

## Princípios

- **Corrente:** base primeiro, ponta por último. Cada peça com 0,05 s de atraso e 35% mais amplitude.
- **Vários iguais, nenhum junto:** sete cabeças ou oito tentáculos recebem fases pela razão áurea, `(i * .618) % 1`. Mesma fase parece um boneco só.
- **Onda no grupo:** no ataque, dispare em ordem espacial com 0,17 s entre um e outro e guarde o mais forte para o fim, com 0,35 s de pausa antes.
- **Andar de muitas pernas:** nunca duas vizinhas no ar (`fase = i * 3 / n % 1`).
- **Galope:** duas da frente juntas, duas de trás juntas meio ciclo depois, coluna balança, uma fase no ar. Ciclo de 0,5 a 0,6 s.
- **O corpo participa:** torso recua antes do golpe e afunda depois. Braço que mexe sozinho parece porta.
- **Ataque que gasta o corpo:** na Onça, as lâminas do halo saem com 0,08 s de diferença, param 1,5 s no ar, caem, e o corpo fica sem elas até crescerem de novo.
- **Parado não é imóvel:** respirar (`y`, 1 ciclo), cabeça em outra fase, cauda ou folhas em 2 ciclos.

## Marcos

`marks` é o contrato com o resto do jogo. Nomes usados pelos módulos: `Step`, `Windup`, `Hit`, `Recover`, `Roar`. VFX, som, tremor e caixa de dano escutam o marco, não um `task.wait` solto:

```lua
player:onMark(function(mark)
    if mark == "Hit" then VfxDirector.play("ChaoTreme", feet) end
end)
```

## Conferir

`forge.py nome --strip out.png --anim X` mostra 12 quadros. Procure: pose de antecipação legível sozinha, pé que atravessa o chão, peça que descola da junta, volta que termina na pose inicial. Depois `lune run scripts/test_luau.luau build` compara com o Luau.

## Personagem do jogador

Animação de avatar R15/R6 é feita no Animation Editor ou publicada como `KeyframeSequence`. `Awakening.play` recebe `animate(pose)` para tocar as suas. O rig e as animações 3D do ForgeGUI usam esqueleto próprio, que não é R15.
