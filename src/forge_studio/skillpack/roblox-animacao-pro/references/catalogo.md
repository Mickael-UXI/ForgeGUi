# Catálogo

| Clipe | Duração | O que é | Marcadores |
|---|---|---|---|
| `katana_sacar` | 0,95 | polegar empurra a guarda, puxa, corta na horizontal, guarda alta | Hold, Grab, Whoosh |
| `katana_guardar` | 1,55 | sacode a lâmina, apoia o dorso, desliza devagar, pausa, clique | Whoosh, Slide, Store, Click |
| `iai_corte` | 1,35 | agacha e segura 0,34 s, corte de saque, pose final | Hold, Grab, Whoosh, Hit, HitEnd |
| `katana_idle` | 2,40 loop | guarda respirando | |
| `combo_1` | 0,50 | diagonal da direita para a esquerda | Whoosh, Hit, HitEnd, Cancel |
| `combo_2` | 0,48 | horizontal voltando, com passo | Whoosh, Hit, HitEnd, Cancel |
| `combo_3` | 0,80 | salto e corte de cima | Whoosh, Hit, Impact, HitEnd, Cancel |
| `bloquear` | 1,60 loop | lâmina atravessada, mão livre no dorso | |
| `aparar` | 0,55 | desvia para fora e abre o rival | Clash, Whoosh, Cancel |
| `atingido` | 0,45 | cabeça primeiro, tronco depois | Hurt, Cancel |
| `correr_katana` | 0,60 loop | corrida baixa, lâmina para trás | Step, Step |
| `esquiva` | 0,50 | salto curto para trás | DashStart, DashEnd, Cancel |
| `florear` | 1,10 | duas voltas da lâmina na mão | Whoosh, Whoosh, Catch |
| `costas_sacar` | 1,05 | espadão por cima do ombro, o peso cai | Hold, Grab, Whoosh, Impact |
| `costas_guardar` | 1,00 | volta por cima e encaixa | Whoosh, Store, Click |
| `espadao_idle` | 2,80 loop | duas mãos, o peso puxa para baixo | |
| `espadao_golpe_1` | 1,05 | varrida larga, o quadril puxa a lâmina | Whoosh, Hit, HitEnd, Cancel |
| `espadao_golpe_2` | 1,20 | ergue, segura e esmaga o chão | Whoosh, Hit, Impact, HitEnd, Cancel |
| `pistola_sacar` | 0,80 | coldre, giro no dedo, mira com as duas mãos | Hold, Grab, Whoosh, Click |
| `pistola_atirar` | 0,34 | coice e volta com sobra | Fire, Cancel |
| `pistola_idle` | 2,20 loop | mira respirando | |
| `pistola_recarregar` | 1,35 | solta o pente, bate o novo, puxa o ferrolho | MagOut, MagIn, SlideBack, Click, Cancel |
| `pistola_guardar` | 1,00 | dois giros para trás e coldre | Whoosh, Store, Click |
| `conjurar_circulo` | 1,50 | junta energia, abre os braços, empurra (1,10 s) | Charge, CircleOpen, Cast |
| `dash` | 0,42 | corpo inclinado, braços para trás | DashStart, DashEnd |
| `pouso_heroico` | 1,40 | cai, soco no chão, levanta a cabeça devagar | Impact, LookUp |
| `aura_flutuar` | 3,00 loop | flutua calmo, cabeça baixa | |

Encadeiam sem salto: `combo_1` → `combo_2` → `combo_3`; `espadao_golpe_1` → `espadao_golpe_2`; `bloquear` → `aparar`; tudo da katana volta
para `katana_idle`.

O que cada marcador deve disparar: **Whoosh** som de ar e rastro ligado · **Hit** abre a janela de dano · **HitEnd** fecha ·
**Impact** tremor, poeira, pausa · **Cancel** a partir daqui o próximo golpe pode entrar · **Click** som metálico curto · **MagIn** a munição volta ·
**CircleOpen/Cast** abre e dispara o círculo da skill de VFX.

Arquivos: `assets/clips/*.luau` (para `ClipPlayer`). O `.rbxmx` (KeyframeSequence) é gerado por `scripts/export_clip.py`.
