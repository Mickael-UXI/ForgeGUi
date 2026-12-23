---
name: roblox-gui-pro
description: Cria interface (GUI/HUD) profissional para Roblox só com código Luau - HUD de combate, loja, inventário, missões, configurações, recompensa, confirmação, barras, habilidades com recarga, avisos, números de dano. Traz três temas (épico anime, doce simulador, limpo), ícones desenhados sem emoji, layout próprio para celular e prévia em imagem que audita texto cortado, contraste e tamanho de toque. Use sempre que pedirem GUI, UI, HUD, menu, loja, inventário, tela, botão, barra ou interface no Roblox, ou reclamarem que a tela está feia, genérica, desalinhada ou com cara de feita por IA, mesmo que só digam "deixa bonito".
metadata:
  version: "1.1.0"
  area: "2d"
---

# Interface profissional para Roblox

Tela amadora se reconhece por: cinco cores fortes juntas, emoji como ícone, tudo do mesmo tamanho, texto espremido
por `TextScaled` e botão que não responde ao toque. O kit resolve a base; o seu trabalho é decidir **o que é importante**.

Padrão mínimo em `references/qualidade.jpg`. Olhe antes de começar.

## Fluxo

1. **Uma frase por tela:** "o jogador abre isto para ___". O elemento que cumpre a frase é o maior, e só ele usa `kind = "primary"`.
2. **Tema.** Se o jogo já tem um visual, siga-o. Senão: luta, RPG, anime → `epico`; simulador e pets → `doce`;
   social, construção, vida real → `limpo`. Tema novo é uma entrada em `Theme.luau` (`references/temas.md`).
3. **Hierarquia em cinza:** tamanho e posição primeiro, cor depois.
4. **Monte com `Kit`** a partir da tela mais próxima em `Screens.luau`. Nada de cor, raio ou fonte escritos na tela.
5. **Quatro estados** em toda lista: carregando, vazia, erro, pronta (`grid.state`).
6. **Veja nos dois aparelhos:** `lune run scripts/preview_gui.luau build` e `python3 scripts/render_gui.py build`. Saem PC e celular
   (`--view=celular`, `--theme=epico` filtram). A auditoria acusa texto cortado, contraste fraco, alvo de toque pequeno e botão
   fora da tela: zere a lista. Depois abra os PNG, aponte os três piores problemas de gosto e corrija.

O passo 6 executa o código real do kit com instâncias de mentira e acusa propriedade que não existe. Precisa de
[Lune](https://github.com/lune-org/lune) e Chrome; sem Chrome, os `.html` abrem em qualquer navegador; sem Lune, entregue dizendo
que não foi visualizado. Rode a partir da raiz da skill (copie para uma pasta de trabalho se for só leitura) e registre a tela
nova na tabela `screens` do script, com o nome mais longo e o maior número que o jogo pode mostrar.

## Componentes

`screen` raiz que se adapta à tela · `panel` janela · `button` (primary, secondary, danger, ghost) · `wallet` moeda com contagem
animada · `tabs` · `card` item com raridade · `grid` lista com estados · `bar` vida com rastro do dano · `skill` com recarga ·
`damage` número flutuante · `toast` em pilha · `confirm` · `toggle` · `slider` · `text`, `worldText`, `icon` · `Kit.short` 12500 → 12,5 mil.

Assinaturas e exemplos em `references/componentes.md`.

## Regras que separam o profissional

- **Um destaque por tela.** Se tudo brilha, nada brilha.
- **Espaço em múltiplos de 4**, e mais espaço entre grupos do que dentro deles.
- **Três tamanhos de texto** por tela, no máximo quatro. Texto corrido nunca abaixo de 13 no quadro de 1280.
- **Ícone de um só estilo.** Os de `Icons.luau` têm o mesmo traço. Faltou um? Desenhe na mesma grade 24 x 24.
- **Raridade por cor e por número de pontos**, para daltônicos.
- **Botão diz o verbo e o custo:** "Comprar · 48 mil". Sem saldo: "Faltam 3.200".
- **Todo toque responde em 0,1 s**, mesmo que o servidor demore.
- **Nada importante sob o polegar** nem no canto dos botões do Roblox (`references/celular.md`).

## Dentro do Forge Studio

Os agentes do aplicativo não têm terminal. Ali, faça assim:

1. **Copie o kit** com `skill_copy_files` (`files="assets/luau"`) para a pasta de código aberta, em vez de digitar os arquivos de novo.
2. **Desenhe a tela antes** com `forge_create_ui_screen`, no celular e no computador: ela mostra a imagem e mede toque, contraste,
   sobreposição e área segura. É um esboço fiel de disposição; o visual final é o do `Kit`.
3. **Escreva a tela** com `code_add_file` a partir de `Screens.luau` e registre os textos em `Strings.luau`.
4. **Diga o que não foi visto.** A prévia do passo 6 do fluxo só roda no computador do usuário: dê os dois comandos e diga o que olhar.

Sem pasta de código aberta, peça para abrir uma na área Código antes de prometer arquivos.

## Leia quando precisar

- `references/componentes.md`: API do kit.
- `references/telas.md`: anatomia de HUD, loja, inventário, recompensa, missões, configurações. Prontas em `Screens.luau`: `combat`, `shop`, `quests`,
  `settings`, `reward`.
- `references/temas.md`: criar um tema, cor, fonte, a "assinatura" visual.
- `references/movimento.md`: tempos, o que animar, exageros.
- `references/celular.md`: escala, área segura, toque, controle, desempenho.

## Segurança

A tela pede, o servidor decide. Preço mostrado é enfeite: o servidor calcula de novo. `onBuy` dispara um Remote só com o
ID do item, mostra estado de espera e só diz "é sua!" depois da resposta.

## Antes de entregar

- [ ] Prévia vista por você no tema certo; nenhum texto cortado com nome longo e número grande.
- [ ] Um único botão primário. Quatro estados nas listas.
- [ ] Auditoria com 0 problemas em PC e celular.
- [ ] Textos do kit em `Strings.luau`; os da tela, no módulo de textos do projeto, se houver.
