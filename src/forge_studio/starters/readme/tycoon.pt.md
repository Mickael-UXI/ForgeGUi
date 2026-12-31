# {name}

Um jogo de fábrica (tycoon) para começar: mapa, progresso salvo, loja, renascimento, pedidos do jogador
conferidos no servidor e telas para celular. Cada jogador pega uma fábrica, pisa nos botões para comprar
máquinas, recolhe o dinheiro no caixa e renasce quando tiver tudo.

## Abrir

- Mais rápido: dê um duplo clique em `{place}` (abre no Roblox Studio) e aperte Play.
- Para mexer no código: rode `rojo serve` nesta pasta e conecte pelo plugin do Rojo no Studio.
  O arquivo `{place}` não muda sozinho quando você edita `src/`.

## Salvar o progresso

Publique o jogo e ligue em Game Settings > Security > Enable Studio Access to API Services.
Sem isso o jogo funciona, mas o progresso vale só até fechar (o Output avisa).

## Jogadores por servidor

O mapa tem 6 fábricas. Limite o servidor a 6 jogadores nas configurações do lugar.

## Mudar o jogo

- `src/shared/Config.luau`: preços, o que cada máquina rende, melhorias, renascimento, tempo fora.
- `src/shared/Texts.luau`: tudo o que o jogador lê.
- `map/Map.rbxmx`: o mapa. Os scripts usam os nomes e as tags dos modelos, então mantenha-os.

## O que conferir no Studio

- Test > Local Server com 2 jogadores: cada um pega uma fábrica; compre, recolha e tente comprar sem dinheiro.
- Sair e entrar de novo: as máquinas voltam e o tempo fora rende no caixa (com o salvamento ligado).
- No emulador de celular: dinheiro no canto de cima, botões Loja e Renascer embaixo.
