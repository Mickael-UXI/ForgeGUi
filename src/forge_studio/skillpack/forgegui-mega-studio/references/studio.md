# Roblox Studio

## Projeto

`luau/default.project.json` (Rojo): `shared` → `ReplicatedStorage.Forge`, `server` → `ServerScriptService.Forge`, `client` → `StarterPlayerScripts.Forge`, e as pastas `ReplicatedStorage.ForgeAssets.{Creatures, Vfx, Map}` para as malhas. Num jogo existente, copie só os módulos necessários e apague `Demo.client.luau`.

## Importar as malhas

**Studio → Importar 3D** (ou Avatar/Home → Import 3D), arquivo `.glb`:

| Opção | Valor | Por quê |
|---|---|---|
| Scale Unit | Studs | 1 unidade já é 1 stud |
| Merge Meshes | desligado | o rig acha cada peça pelo nome |
| Rig Type | nenhum | as juntas são Motor6D criadas em código |
| World Forward / World Up | padrão | o arquivo já sai com y para cima e frente em −z |

Depois:
- Criatura: mova o modelo para `ForgeAssets.Creatures`, com o nome da criatura, e ponha `<Nome>Rig.luau` na mesma pasta (com Rojo ou como ModuleScript).
- `VfxShapes.glb` → `ForgeAssets.Vfx`.
- `MapProps.glb` → `ForgeAssets.Map`.

Peça rosa-choque no jogo é malha não encontrada; o Output lista os nomes.

Fontes: [Importer](https://create.roblox.com/docs/en-us/studio/importer), [limites de malha](https://create.roblox.com/docs/art/modeling/specifications), [SurfaceAppearance](https://create.roblox.com/docs/art/modeling/surface-appearance). Os nomes de menu mudam: na dúvida, confira na documentação.

`--skinned` gera também `<Nome>_Skinned.glb` e um `<Nome>@Animacao.glb` por animação, para quem prefere osso e Animation Editor. O caminho padrão é o de peças: mais leve de ajustar e sincroniza com VFX.

## Usar

```lua
-- criatura
local rig = CreatureRig.build(require(pasta.TejuJaguaRig), pasta.TejuJagua, 1)
CreatureRig.place(rig, CFrame.new(0, 0, 0))
rig.model.Parent = workspace
local anim = AnimPlayer.new(rig)
anim:play("Idle")
anim:play("Frenzy", "Idle")
-- efeito, luz, mapa
VfxDirector.play("RaioTupa", CFrame.new(0, 0, -20))
Moods.apply("NightForest", 1)
MapBuilder.build(workspace, ReplicatedStorage.ForgeAssets.Map)
```

Criatura animada roda no **cliente**. No servidor fica uma peça invisível com colisão e vida; o cliente segue essa peça com `CreatureRig.place`.

## Teclas da Demo

1 a 5 efeitos · F G H golpes · C invocação · T transformação · V roupa (R6) · B chefe (depois, F G H tiram vida da barra) · M luz · L loja · E evento · P seleção · O ajustes · K árvore · R prêmios · I pets · J chocar ovo · N tema.

## Ligar no jogo real

- `ProfileAdapter.luau`: troque o corpo das funções pelo seu DataService (trava de sessão, `UpdateAsync`, migração). Devolva `nil` enquanto o perfil não carregou.
- Compra com Robux: `aoComprar(id)` só abre o prompt do `MarketplaceService`. A entrega acontece em `ProcessReceipt`, no servidor, uma vez por `PurchaseId`.
- Pets e ovos: `PetService` sorteia, cobra e grava no servidor; o cliente manda só o nome do ovo ou o `uid`. Mude chance, preço e sorte garantida em `PetConfig`. Sorte de evento ou passe entra em `LUCK`, no servidor. O tempo de incubação (`seconds`) está na config, mas quem conta esse tempo é o seu jogo.
- `owns` e `canHurt` decidem quem usa cada invocação e quem leva dano.
- Remote novo: só em `Remotes.luau`, com tipo, dono, estado e limite de pedidos conferidos no servidor.

## Roteiro de teste no Studio

1. Play: criaturas respiram, nenhuma peça rosa, Output sem erro.
2. Teclas 1 a 5 e C: aviso antes do dano, efeito some por inteiro.
3. T e B: câmera volta, inclusive com Pular no meio.
4. Emulador de celular (844×390): botões tocáveis, texto legível, nada embaixo do botão de pular nem do analógico.
5. J várias vezes: pet novo aparece em I; equipar, travar e soltar funcionam; com a equipe cheia o servidor recusa.
6. Mapa: correr do lobby ao troféu; não atravessa barranco; luz muda por bioma; **View → Stats** para FPS.
7. **Test → Local Server, 2 jogadores:** os dois veem a invocação; recarga respeitada; um não recebe o prêmio do outro.
8. Roupa em personagem R6: acompanha braço e perna ao correr.
