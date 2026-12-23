# Celular, controle e desempenho

**Escala.** `kit:screen` trabalha com dois quadros. Tela com 500 px ou mais de altura: desenho de 1280 x 720 em escala de 0,62 a 1,6.
Tela mais baixa (celular deitado): quadro de cerca de 930 x 430 em escala perto de 0,9 e `kit.compact = true`. Encolher o desenho de PC no
celular deixaria um botão de 48 com 30 px; assim ele fica com 43.

**No modo compacto** as janelas ocupam quase a tela toda, cabeçalho e cartões diminuem, e o que não decide nada some (descrição do item, segunda
moeda). Ao criar uma tela, pergunte `if kit.compact` antes de posicionar a coluna lateral, e use `kit.canvas` para medir.

**Polegares.** O canto de baixo à esquerda é do direcional; o de baixo à direita, do pulo. `Screens.combat(..., true)` põe as habilidades em arco em
volta do pulo, sem etiqueta de tecla. Detecte com `UserInputService.PreferredInput`.

**Área segura.** `ScreenInsets = DeviceSafeInsets` já desvia de recorte de câmera. Os botões do Roblox ocupam o topo à esquerda: comece em y = 64.

**Controle.** `panel.open()` já escolhe o primeiro botão quando há controle ligado. Confira se dá para chegar em tudo com o direcional.

**Textos.** Português ocupa cerca de 20% mais que inglês. Teste com o nome mais longo do jogo e com 999 milhões.

**Desempenho.**
- ScreenGui escondida: `Enabled = false`. Uma tela por ScreenGui.
- Lista grande: `kit:grid` cria só as linhas visíveis e guarda até 60 cartões. Não monte listas longas com UIGridLayout.
- ViewportFrame: um grande por vez. Nos cartões, imagem.
