--!strict
-- Every word that the plugin shows, in the language of Roblox Studio.

local StudioService = game:GetService("StudioService")

local ENGLISH = {
	title = "Forge Studio",
	tip = "Connects this game with Forge Studio",
	off = "Not connected",
	looking = "Looking for Forge Studio…",
	on = "Connected with Forge Studio",
	blocked = "Not allowed",
	offHint = "Press Connect while Forge Studio is open.",
	lookingHint = "Open Forge Studio on this computer. If Roblox Studio asks, allow the plugin to reach 127.0.0.1.",
	onHint = "What you send from the app arrives here. Ctrl+Z takes it back.",
	blockedHint = "Install the plugin again in Forge Studio, area Roblox, then open Roblox Studio again. In Manage Plugins it also needs the permission for 127.0.0.1.",
	connect = "Connect",
	disconnect = "Disconnect",
	done = "Done",
	failed = "Failed",
	nothing = "Nothing has arrived yet.",
}

local PORTUGUESE: typeof(ENGLISH) = {
	title = "Forge Studio",
	tip = "Liga este jogo ao Forge Studio",
	off = "Desligado",
	looking = "Procurando o Forge Studio…",
	on = "Ligado ao Forge Studio",
	blocked = "Sem permissão",
	offHint = "Aperte Conectar com o Forge Studio aberto.",
	lookingHint = "Abra o Forge Studio neste computador. Se o Roblox Studio perguntar, permita que o plugin acesse 127.0.0.1.",
	onHint = "O que você envia pelo app chega aqui. Ctrl+Z desfaz.",
	blockedHint = "Instale o plugin de novo no Forge Studio, área Roblox, e reabra o Roblox Studio. Em Gerenciar plugins ele também precisa da permissão para 127.0.0.1.",
	connect = "Conectar",
	disconnect = "Desconectar",
	done = "Feito",
	failed = "Falhou",
	nothing = "Nada chegou ainda.",
}

local portuguese = StudioService.StudioLocaleId:lower():sub(1, 2) == "pt"

return if portuguese then PORTUGUESE else ENGLISH
