# Componentes

```lua
local Kit = require(ReplicatedStorage.Gui.Kit)
local kit = Kit.new("epico")
local root = kit:screen(playerGui, "Inventario", 2) -- Frame do tamanho da tela, já em escala
```

| Chamada | Devolve |
|---|---|
| `kit:screen(parent, nome, ordem?)` | Frame raiz. Pense em 1280 x 720, com Offset; a escala é automática |
| `kit:panel(root, { title, icon?, size, position?, onClose? })` | `{ frame, body, header, open(), close() }` |
| `kit:button(parent, { text?, icon?, kind?, height?, size?, onClick?, props? })` | TextButton. Toque duplo já é ignorado |
| `kit:text(parent, texto, estilo, props?)` | estilos: display 40, title 26, number 22, heading 18, body 15, note 13, tag 12 |
| `kit:worldText(parent, texto, tamanho, cor, props?)` | texto com contorno, para ficar sobre o cenário |
| `kit:icon(parent, nome, tamanho, cor?, props?)` | nomes em `Icons.luau` |
| `kit:wallet(parent, icone, valor, cor, onAdd?)` | `frame, set(novo)`; o número sobe contando |
| `kit:tabs(parent, nomes, inicial, onSelect)` | Frame |
| `kit:card(parent, item, onClick?)` | `item = { id, name, icon, rarity, price?, currency?, count?, equipped?, locked? }` |
| `kit:grid(parent, size, position, textoVazio, onRetry?)` | `{ frame, fill(itens, onClick), state(nome, texto?) }`. Só existem os cartões visíveis: 3.000 itens custam como 30 |
| `kit:bar(parent, { size, position, anchor?, color, deep?, value, max, showText? })` | `{ frame, set(valor, max) }` |
| `kit:skill(parent, { icon, key, size, color, onUse? })` | `{ button, cooldown(segundos) }` |
| `kit:damage(parent, valor, critico, posicao)` | some sozinho |
| `kit:toast(root, texto, icone, cor, segundos?)` | empilha até três e some sozinho |
| `kit:confirm(root, { title, text, action, danger?, onConfirm })` | janela modal; o botão repete o verbo |
| `kit:slider(parent, { value, min, max, step?, size, format?, onChange, props? })` | arrasta na faixa inteira |
| `kit:toggle(parent, valor, onChange)` | TextButton |

`kit.compact` (celular), `kit.canvas` (espaço disponível em unidades do desenho) e `kit.scale` existem depois de `kit:screen`.
`Kit.readable(cor)` devolve texto claro ou escuro para aquela cor de fundo.

Blocos para compor: `kit:box`, `kit:round`, `kit:stroke`, `kit:shadow`, `kit:gradient`, `kit:pad`, `kit:row(parent, espaço, alinhamento?, vertical?)`.

## Compra com espera

```lua
local grid = kit:grid(panel.body, UDim2.fromScale(1, 1), UDim2.new(), "Nenhum item à venda.", load)
grid.state("loading")

local waiting = false
kit:button(panel.body, { text = "Comprar", kind = "primary", onClick = function()
	if waiting then return end
	waiting = true
	local called, bought = pcall(function() return buyRemote:InvokeServer(item.id) end) -- só o id
	waiting = false
	if called and bought then
		kit:toast(root, `{item.name} é sua!`, "check", kit.theme.good)
	else
		kit:toast(root, "A compra não foi concluída. Nada foi cobrado.", "close", kit.theme.bad)
	end
end })
```

## Ícone novo
Uma lista de traços em `Icons.luau`, coordenadas 0 a 24, "x y x y ...". Mantenha 3 de margem e poucos pontos. Para arte cheia
(fotos de pets), use ViewportFrame ou imagem com ID vindo do módulo de assets do projeto.

## Telas prontas
```lua
local hud = Screens.combat(kit, root, estado, touch)   -- hud.health.set, hud.setCoins, hud.setCombo, hud.slots[i].cooldown
Screens.shop(kit, root, { title, tabs, items, selected, coins, onBuy })
Screens.quests(kit, root, { title, quests, onClaim })          -- prontas para receber sobem sozinhas
Screens.settings(kit, root, { title, settings, onChange })     -- boolean vira chave, número vira slider
Screens.reward(kit, root, { item, onClaim })
```
Formatos em `Demo.luau`.

UICorner por canto e UIShadow são recentes. Se o cliente de alguém não tiver, a criação falha: confira em aparelho real.
