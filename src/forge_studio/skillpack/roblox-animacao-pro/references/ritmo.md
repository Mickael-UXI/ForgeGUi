# Ritmo e peso

## Tempos (segundos)
| Golpe | Antecipação | Golpe | Pausa no impacto | Volta |
|---|---|---|---|---|
| Leve (adaga, jab) | 0,06–0,10 | 0,04–0,06 | 0,03 | 0,15–0,20 |
| Médio (katana) | 0,12–0,16 | 0,06–0,12 | 0,05–0,07 | 0,20–0,30 |
| Pesado (espadão) | 0,40–0,55 | 0,08–0,12 | 0,10–0,14 | 0,35–0,50 |
| Definitivo | 0,6–1,0 com pose parada | 0,03–0,06 | 0,15 | segurar pose 0,5+ |

O jogador deve sentir resposta em até 0,1 s: se a antecipação é longa, algo visível (som, brilho, passo) começa já no toque.

## Pausa no impacto
`clips:hitStop(0.06)` no atacante quando o servidor confirma o acerto (já ligado em `WeaponClient`). Congela o golpe, não o jogo. Junto: tremor pequeno,
faísca no ponto de contato e som grave. Pausa sem som parece travamento.

## Princípios, do jeito que contam aqui
- **Antecipação:** todo movimento começa para o lado contrário.
- **Linha de ação:** da ponta do pé de trás à ponta da lâmina deve passar uma curva só. Se a linha é reta, incline o quadril.
- **Peso:** o quadril desce no apoio e fica entre os pés, mais perto do pé que carrega. Espadão desce mais e demora a subir.
- **Sobreposição:** mão livre, cabeça e lâmina chegam 0,03 a 0,08 s depois do tronco.
- **Arcos:** olhe o rastro azul da prévia. Ele deve ser um leque limpo, sem quina.
- **Assimetria:** pés em profundidades e ângulos diferentes; ombros nunca paralelos à câmera.
- **Pose parada viva:** respiração de 2 a 3 s com 0,05 a 0,08 stud no quadril, braços atrasados em relação ao peito.

## Autocrítica
Rode a tira em 3 poses só (início, golpe, fim). Se as três silhuetas são parecidas, exagere 25% e repita.
