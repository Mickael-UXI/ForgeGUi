---
name: roblox-animacao-pro
description: Cria animações profissionais de personagem R15 no Roblox - sacar e guardar espada na bainha, espadão das costas, sacar, girar e guardar arma, tiro com coice, iai, combos, florear, conjurar magia, dash, pouso heroico, aura flutuando, idle. Traz 27 clipes prontos (também bloqueio, aparo, recarga, corrida, esquiva e espadão de duas mãos), cinemática inversa, prévia em imagem e GIF, checagem automática, combate no servidor e exportação para KeyframeSequence e Luau. Use sempre que pedirem animação, animar personagem, ataque, combo, emote, sacar, embainhar, equipar arma, golpe, pose, estilo TikTok ou anime no Roblox, Moon Animator ou Animation Editor, ou reclamarem que a animação está dura, robótica ou sem impacto.
metadata:
  version: "1.1.0"
  area: "animation"
---

# Animação profissional para Roblox (R15)

Animação dura vem de girar juntas uma a uma. Aqui você desenha **poses por intenção** (onde está a mão, para onde
aponta a lâmina, para onde o personagem olha) e o rig resolve ombro, cotovelo e joelho. O ritmo faz o resto.

## Fluxo

1. **Veja se já existe** em `references/catalogo.md`. Ajustar um clipe pronto é melhor que começar do zero.
2. **Escreva as batidas antes do código:** antecipação → ação → impacto → sobra → repouso, com o tempo de cada uma.
   Tabela de tempos em `references/ritmo.md`.
3. **Poses-chave** em `scripts/clips.py`. Só as que contam a história; de 4 a 8 bastam. Formato em `references/criar-clipe.md`.
4. **Olhe:** `python scripts/render_clip.py build meu_clipe --gif`. Abra a tira de quadros e pergunte de cada pose:
   dá para entender a ação só por ela? O peso está em qual pé? A linha do corpo tem curva?
5. **Cheque:** `python scripts/check_clip.py meu_clipe`. Pega mão longe do cabo, pé no chão, junta que vira, lâmina na
   cabeça, loop aberto. Passar na checagem não significa que ficou bonito: o passo 4 continua valendo.
6. **Exporte:** `python scripts/export_clip.py build meu_clipe`. Sai `.rbxmx` (para publicar) e `.luau` (toca sem publicar).
   Os 27 prontos já vêm em `.luau` em `assets/clips`; o mesmo comando, sem nome de clipe, gera os `.rbxmx` de todos.

Precisa de Python com numpy e Pillow. Os scripts rodam de dentro de `scripts/` ou de qualquer pasta.

## Usar no jogo

Copie `assets/luau/shared`, `client`, `server` e `assets/clips` (projeto Rojo em `assets/luau/default.project.json`).

- `WeaponRig` monta duas cópias da arma: na bainha e na mão. Nos marcadores `Grab` e `Store` elas coincidem, e a troca
  de visibilidade não aparece. Não troque `Part0` de Motor6D no meio da animação: dá um salto de um quadro.
- `ClipPlayer` toca os clipes direto nas juntas em dois canais: um laço de base (parado, correndo, defendendo) e uma ação por cima.
  Tem câmera lenta (`speed`), `hitStop` e `upperBody` (sacar correndo).
- `WeaponService` decide tudo no servidor: tempo de cada ação, combo com tecla antecipada, janela de dano, bloqueio, munição e times.
- `WeaponConfig` é o único lugar para mexer em armas: clipes, dano, alcance, cor do rastro.
- Teste sem Studio: `python scripts/verify_runtime.py <lune>` roda o tocador e as regras do servidor.
- Para publicar como animação comum, veja `references/producao.md`.

## Regras que mais mudam o resultado

- **Contraste de velocidade.** Antecipação longa, golpe em 2 a 4 quadros, pose final segurada. Velocidade constante mata tudo.
- **O corpo começa, a arma chega depois.** Quadril → tronco → braço → lâmina.
- **Ninguém para seco.** Depois do golpe, a pose ainda anda 5% durante a sobra.
- **O olhar fica no alvo** (`look`) enquanto o corpo gira. É o que dá intenção.
- **Mão em arco**, nunca em linha reta.
- **Arma pesada, duas mãos** (`LH=G()`): a segunda mão segue o cabo sozinha.
- **Primeira pose de um clipe = última do anterior**, para encadear sem salto.

## Dentro do Forge Studio

Os agentes do aplicativo não têm terminal. Ali, faça assim:

1. **Mostre o clipe** em um personagem: `forge_create_character` com a arma em `right_hand` (`katana`, `greatsword` ou `pistol`), depois
   `forge_animate_character` com o nome do catálogo. O usuário vê tocar no palco; você olha com `forge_render_preview` em
   três ou quatro momentos (`clip`, `clip_time`).
2. **Leve ao Roblox** com `forge_export_roblox_clips`. Sai um `.rbxmx` por clipe, com os marcadores. Com `kit`, vai junto o código que toca
   sem publicar e o projeto Rojo.
3. **Código aberto no aplicativo:** `skill_copy_files` copia `assets/luau` e `assets/clips` para a pasta. Mantenha as duas lado a lado,
   porque o projeto Rojo aponta para `../clips`.
4. **Clipe novo** precisa dos scripts em Python no computador do usuário. Entregue a pose escrita em `clips.py` e os comandos, e diga
   que a prévia ainda não foi vista. Movimento simples de um personagem do Forge pode sair de `forge_set_keyframes`.

## Leia quando precisar

- `references/catalogo.md`: os 27 clipes, marcadores e quando usar cada um.
- `references/criar-clipe.md`: canais, alvos de mão, exemplo comentado, consertos comuns.
- `references/ritmo.md`: tempos por tipo de golpe, 12 princípios aplicados, pausa no impacto.
- `references/estilos-virais.md`: receitas de cenas que rendem em vídeo curto, com câmera, som e efeito.
- `references/producao.md`: publicar, juntas novas (AnimationConstraint), outros avatares, rede, dano.

## Skills que combinam

Armas: `roblox-modelagem-pro` (katana, espadão e pistola já no encaixe). Efeitos: com `roblox-vfx-pro` no jogo, o cliente solta
faíscas nos acertos sem configurar nada. Como juntar os três em um projeto: fim de `references/producao.md`.

## Antes de entregar

- [ ] `check_clip.py` ok e tira de quadros olhada por você.
- [ ] Marcadores no lugar: `Grab`, `Store`, `Whoosh`, `Hit`, `Impact`, `Cancel`.
- [ ] Dito com clareza: a prévia usa um boneco R15 clássico; no Studio falta testar com avatares de outras proporções.
