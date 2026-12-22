---
name: animar-roblox-r6
description: Cria animações para personagens R6 no Roblox Studio gerando um KeyframeSequence editável via script Luau (idle, andar, correr, pular, aceno, soco, ataques, emotes, gestos, NPCs). Use sempre que o pedido envolver animar, mexer, posar ou dar movimento a um boneco/rig R6, corrigir uma animação R6 quebrada, dura, travando ou deslizando, ou tocar uma animação por script, mesmo que o usuário não diga "R6" mas o rig tenha Torso, Right Arm e Left Leg.
metadata:
  version: "1.0.0"
  area: animation
---

# Animar Roblox R6

Entregue um clipe que o usuário rode em um passo, abra no Animation Editor e ajuste. Em vez de descrever cliques, escreva as poses como dados e gere o `KeyframeSequence` com `scripts/build_clip.luau`.

## Fluxo

1. **Defina** ação, duração, se repete, quais juntas controla e o que toca junto (ex.: aceno enquanto anda). Assuma o razoável e diga a premissa em uma linha; pergunte só se a resposta mudar o clipe.
2. **Parta de uma receita** em `references/receitas.md` (idle, andar, correr, pular/cair/aterrissar, aceno, soco). Adapte em vez de começar do zero.
3. **Escreva a tabela `CLIP`** usando os eixos abaixo.
4. **Entregue o script completo**: `scripts/build_clip.luau` com a tabela `CLIP` do topo substituída. Nunca entregue só a tabela nem um trecho.
5. **Diga como rodar**: no Studio, selecionar o rig no Explorer, colar na Command Bar (View → Command Bar) e apertar Enter. Depois abrir Avatar → Animation Editor, selecionar o rig e carregar o clipe.
6. **Teste em jogo** com `scripts/preview.server.luau`, sem precisar publicar.

## Eixos

Os valores são em graus e studs, **nos eixos do torso**, do ponto de vista do personagem. O script converte para o espaço de cada Motor6D lendo o `C0` do rig, então não compense rotações de junta à mão.

| Campo | Positivo significa |
|---|---|
| `rx` | braço/perna vai **para frente**; cabeça olha para cima; torso inclina **para trás** |
| `ry` | vira para a **esquerda** do personagem |
| `rz` | braço/perna vai para a **direita** do personagem (abrir braço direito: `+`; abrir o esquerdo: `-`) |
| `x`, `y`, `z` | direita, cima, **para trás** |

Juntas: `torso`, `head`, `rightArm`, `leftArm`, `rightLeg`, `leftLeg`.

**Cabeça, braços e pernas são filhos do torso.** Se o torso inclina `rx = -15`, as pernas vão junto; para os pés ficarem no lugar, some `+15` nas pernas. O mesmo vale para `ry` (torção) e `y` (agachar).

## Limites do R6

- Não há cotovelo, joelho, pulso nem cintura. Passe a intenção com ombro, quadril e torso. Se a dobra for indispensável, diga que o pedido exige rig R15 ou personalizado.
- Perna rígida girada em `θ` levanta o pé `2 × (1 − cos θ)` studs. Desça o torso (`y`) nesse valor nas poses de contato.
- Velocidade de chão que não desliza: `8 × sin(θ) / duração_do_ciclo` studs/s. Depois ajuste com `track:AdjustSpeed(velocidadeReal / velocidadeNatural)`.

## O que separa uma animação boa de uma dura

- **Antecipação:** antes do movimento principal, vá um pouco no sentido contrário.
- **Tempo desigual:** preparação mais lenta, ataque em 2 a 4 quadros, recuperação mais longa. Chaves igualmente espaçadas parecem robô.
- **Passar do ponto:** ultrapasse 5 a 10 graus e assente.
- **Corpo inteiro:** torso e cabeça acompanham o braço, mesmo que pouco (exceto em clipes feitos para tocar sobre a caminhada).
- **Easing:** vale do keyframe atual até o próximo. `In` acelera, `Out` freia, `InOut` para nas duas pontas. `InOut` em uma pose de passagem cria engasgo. Use `Linear` para ciclos mecânicos e `Constant` para estalos.
- **Loop:** a última chave repete a primeira, e a velocidade dos dois lados da emenda combina.

## Prioridade e camadas

| Uso | Priority | Juntas |
|---|---|---|
| Parado | `Idle` | todas |
| Andar, correr, pular | `Movement` | todas |
| Aceno, apontar, segurar item | `Action` | só o que o gesto usa |
| Ataque, emote de corpo inteiro | `Action2` | o necessário |

Uma junta sem chave fica livre para a animação de baixo. Por isso um gesto sobre a caminhada não pode ter `rightLeg`, `leftLeg` nem `torso`.

## Integração

Para publicar: no Animation Editor, menu `⋯` → **Publish to Roblox**, sob o mesmo dono do jogo (usuário ou grupo). O ID não carrega se o dono for outro.

```lua
--!strict
local animator: Animator = script.Parent:WaitForChild("Humanoid"):WaitForChild("Animator") :: Animator
local animation = Instance.new("Animation")
animation.AnimationId = "rbxassetid://" .. tostring(script:GetAttribute("AnimationId"))
local track = animator:LoadAnimation(animation)
track:GetMarkerReachedSignal("footstep"):Connect(function(side: string)
	print("footstep", side)
end)
track:Play()
```

Em personagem de jogador, rode isso num `LocalScript` em `StarterCharacterScripts`; em NPC, num `Script` no servidor. Para trocar o andar/idle padrão, altere o `AnimationId` dentro do script `Animate` do personagem.

## Verificação antes de entregar

- O clipe tem chave em `t = 0` e no tempo final para cada junta usada (o script recusa caso contrário).
- Loop: primeira e última pose idênticas (o script também confere).
- Peça ao usuário para olhar de frente e de lado em velocidade normal.
- Diga o que foi de fato testado. Sem um Studio conectado, o visual está **pendente**; não afirme que ficou bom.

## Diagnóstico

| Sintoma | Causa provável | Correção |
|---|---|---|
| Só parte do boneco se move; trilhas `UpperTorso` | Clipe de R15 | Recrie as poses para R6 |
| Membro atravessa o corpo entre duas poses | Interpolação corta o arco | Adicione uma chave no meio, mais aberta |
| Gesto trava as pernas | Chaves de perna ou torso no gesto | Remova essas juntas |
| Pés deslizam | Velocidade diferente da passada | Use a fórmula e `AdjustSpeed` |
| Tranco no loop | Emenda diferente ou `InOut` na passagem | Iguale as pontas; use `In`/`Out` |
| Clipe não aparece no editor | Rig errado selecionado | Procure em `<rig>/AnimSaves` e rode de novo com o rig certo |
| Não toca no jogo | ID, dono, rig ou `HumanoidRootPart` ancorado | Veja o Output; confira nessa ordem |
| Som toca duas vezes | Conexões acumuladas | Conecte o marcador uma vez só por track |

## Rig incluído

`assets/R6_Blocky.fbx` é referência de proporções. Se a importação não gerar um Humanoid R6 com Motor6Ds, use **Avatar → Rig Builder → R6** (Block Rig) como destino.

## Contrato de entrega

Informe: nome, duração, loop, prioridade, juntas animadas, marcadores, como rodar e o que ainda está pendente de teste.
