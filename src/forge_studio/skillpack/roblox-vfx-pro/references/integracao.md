# Integração

## Rede
`CastService` valida nome, vida, recarga e distância, ajusta o alvo ao chão e avisa todos com uma semente: cada cliente desenha o mesmo efeito.
O dano sai no servidor em `ability.hit`, com o raio do config. O cliente nunca informa quem foi atingido.
NPCs sempre recebem dano; jogadores do mesmo time, não (`friendlyFire`). Zona segura e grupo entram em `mayHurt`.

## Animação
Com a skill `roblox-animacao-pro`, dispare no marcador, não em `task.wait`:
- `CircleOpen` abre o círculo · `Cast` solta a habilidade · `Whoosh` chama `slash` · `Hit`/`Impact` chamam `impact`.
- A conjuração `conjurar_circulo` solta em 1,10 s. Se a habilidade começa junto com ela, use `hit` maior que 1,10.
- `corte_vazio` casa com o `Click` de `katana_guardar`: comece a habilidade 0,85 s antes do clique.

## Câmera
`CameraFx.shake(força, segundos, posição)` perde força com a distância e não soma com outros. `impactFrame` muda o contraste por 0,1 s, no máximo
duas vezes por segundo. Só em golpes grandes; em todo golpe, cansa.

## Som
Anúncio (zumbido subindo) → corte total no silêncio → grave + estalo na pancada → chiado no eco. O som entra 0,02 s antes da imagem.

## Luz do jogo
Bloom com `Threshold` acima de 1 brilha só no que tem `Brightness` alto. Cenário muito claro apaga o neon: aumente a camada `dark` da paleta ou
escureça a cena 15% durante a definitiva.

## Celular
`VfxConfig.quality = 0.5` corta faíscas e rochas. Troque `selo` por `mira`, evite três definitivas ao mesmo tempo e meça no MicroProfiler com
o aparelho mais fraco que você quer atender.

## Teste no Studio
1. `rojo serve assets/luau/default.project.json`, Play, teclas **1 a 5**. Aura: `workspace.SeuNome:SetAttribute("Aura", "fogo")` na Command Bar do servidor.
2. Olhe de perto, de longe, de cima e contra o céu claro.
3. Em `Workspace`, a pasta `Vfx` deve sumir depois de cada golpe.
4. Local Server com 2 jogadores: os dois veem igual; o dano bate com a pancada.
5. Desligue `flashes` e `shake` e confirme que continua legível.
