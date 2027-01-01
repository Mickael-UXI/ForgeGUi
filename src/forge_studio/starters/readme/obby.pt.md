# {name}

Um obby para começar: o percurso de 10 fases pronto, progresso salvo, moedas, trilhas, pular fase,
placar de tempos e vitórias, pedidos do jogador conferidos no servidor e telas para celular.

## Abrir

- Mais rápido: dê um duplo clique em `{place}` (abre no Roblox Studio) e aperte Play.
- Para mexer no código: rode `rojo serve` nesta pasta e conecte pelo plugin do Rojo no Studio.
  O arquivo `{place}` não muda sozinho quando você edita `src/`.

## Salvar o progresso

Publique o jogo e ligue em Game Settings > Security > Enable Studio Access to API Services.
Sem isso o jogo funciona, mas o progresso vale só até fechar (o Output avisa).

## Como funciona

- Cada checkpoint vale só em ordem e não antes do tempo em que um jogador muito rápido chegaria, então
  quem teleporta não avança mais depressa que isso. Lava, barras que giram e o buraco devolvem ao último
  checkpoint.
- Moedas: o checkpoint paga uma vez por volta (reiniciar não paga de novo), a chegada paga sempre.
  Elas compram trilhas e pulam fases. O recorde só conta uma volta sem pular e sem sair do jogo.
- Uma trilha é comprada uma vez. Depois de ter todas, as moedas servem para pular fases.

## Mudar o jogo

- `src/shared/Config.luau`: moedas, preço de pular, trilhas, alcance dos checkpoints.
- `src/shared/Texts.luau`: tudo o que o jogador lê.
- `map/Map.rbxmx`: o mapa. Os scripts usam os nomes e as tags dos modelos, então mantenha-os.

## O que conferir no Studio

- Subir numa plataforma que anda: ela precisa levar o personagem junto.
- A barra que gira: encostar devolve ao checkpoint; pular por cima não.
- Os vidros falsos deixam cair e os verdadeiros aguentam; a placa que some volta depois de 3 s.
- Test > Local Server com 2 jogadores: cada um tem a própria fase, moedas e trilha.
- Sair e entrar de novo: volta no último checkpoint (com o salvamento ligado).
- No emulador de celular: fase e moedas no canto de cima, três botões embaixo.
