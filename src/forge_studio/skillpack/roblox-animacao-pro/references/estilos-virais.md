# Cenas para vídeo curto

Claude não vê a sua página "Para você". Estas receitas são estilos recorrentes em vídeos de Roblox e anime de luta;
se tiver um vídeo de referência, mande-o e a cena é medida quadro a quadro.

Regra geral: gancho no primeiro segundo, uma surpresa de ritmo, e o último quadro parecido com o primeiro para o vídeo repetir.

| Cena | Montagem |
|---|---|
| **Corte com atraso** | `iai_corte` → 0,5 s de nada → `katana_guardar` a partir de 0,8 s → no `Click`, todos os cortes explodem atrás dele (VFX `corte_vazio`) |
| **Aura** | `aura_flutuar`, câmera baixa girando devagar, vento na roupa, música cai no momento em que os olhos levantam |
| **Pouso** | `pouso_heroico`, câmera no chão; poeira e tremor em `Impact`; silêncio até `LookUp` |
| **Saque de pistoleiro** | close no coldre (0,4 s parado) → `pistola_sacar` → 3x `pistola_atirar` → `pistola_guardar` de costas para o alvo |
| **Conjuração** | `conjurar_circulo` com o círculo abrindo em `CircleOpen` atrás do personagem; corte de câmera em `Cast` |
| **Combo com final** | `combo_1`, `combo_2`, pausa de 0,15 s, `combo_3` com câmera lenta (`speed = 0.35`) só entre 0,28 e 0,42 s |
| **Corrida e corte** | `correr_katana` de lado, câmera acompanha → tela preta 2 quadros → parado atrás do rival → `katana_guardar`, ele cai no `Click` |
| **Aparo** | rival ataca, `bloquear` → `aparar` com 0,1 s de pausa e faísca → `combo_3` |
| **Espadão** | `costas_sacar` visto de trás, a lâmina enche o quadro, corta para a frente no `Impact` |

## Câmera
- Golpe horizontal: câmera de lado. Golpe de cima: câmera baixa de frente. Saque: close na mão e depois aberto.
- Corte no quadro do golpe, não antes nem depois.
- Campo de visão de 70 → 58 na antecipação e volta seca no impacto.
- Tremor até 0,4 s. Mais que isso cansa.

## Som
Camadas: tecido (antecipação) → ar (`Whoosh`) → impacto grave + agudo → cauda. O silêncio de 0,1 s antes do golpe vale mais que volume.

Clarões fortes: no máximo 3 por segundo, com opção de desligar.
