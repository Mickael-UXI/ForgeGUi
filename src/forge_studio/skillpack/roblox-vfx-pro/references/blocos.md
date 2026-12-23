# Blocos

Todos recebem `stage` e o segundo em que começam. O `stage` apaga tudo no fim ou em `cancel()`.

```lua
Stage.play(1.2, function(stage)
	local p = Config.palettes.gelo
	Effects.slash(stage, 0, corte, p, { radius = 7, from = 100, to = -95, width = 2.4, time = 0.12, linger = 0.25 })
	Effects.impact(stage, 0.08, ponto, p, 4)
	stage.during(0.2, 0.6, function(alpha, elapsed) --[[ alpha vai de 0 a 1 ]] end)
end)
```

| Bloco | Parâmetros | Dicas |
|---|---|---|
| `slash` | cframe, paleta, `radius, from, to, width, time, linger` | UpVector do cframe = normal do corte. Incline com `CFrame.Angles(0, 0, rad)`. Arco de 180° a 210° |
| `pillar` | de, até, paleta, largura, tempo | 8 camadas translúcidas dão borda macia |
| `helix` | pé, altura, paleta, raio, fios, tempo | dá direção à coluna |
| `shockwave` | cframe, cor, diâmetro, tempo, espessura | sempre duas, com 0,07 s de diferença |
| `flare` | posição, paleta, tamanho, tempo | o "pá!" em dois quadros |
| `sparks` | posição, paleta, quantidade, velocidade, tempo | têm gravidade e apontam para onde vão |
| `debris` | posição, cor, quantidade, raio, tempo | use a cor do chão real |
| `light` | posição, cor, brilho, alcance, tempo | uma por golpe |
| `impact` | posição, paleta, tamanho | junta tudo acima; tamanho 3 leve, 6 médio, 10 definitiva |
| `lightning` | de, até, paleta, largura, tempo, ramos | muda de forma a cada 0,045 s e pisca em vez de sumir macio |
| `flame` | paleta → função `(raiz, ponta, inclinação, largura, alfa)` | uma língua de fogo; várias desencontradas fazem fogueira ou aura |
| `gather` | centro, paleta, raio, quantidade, espalhamento | a batida "junta" |
| `afterimage` | personagem, cor, tempo | cópias que somem; chame em 0, 0,05 e 0,1 s de um dash |
| `streak` | cor, luz, z → função `(de, até, largura, alfa)` | losango fino: lança, raio, linha de corte |

Beams usam `FaceCamera = true`: a faixa aparece de qualquer ângulo.

## Aura
No servidor: `character:SetAttribute("Aura", "fogo")` e, se quiser, `AuraPower` de 0,5 a 2. Todos os clientes desenham; `nil` desliga com
saída suave. Direto no cliente: `local stop = Aura.attach(root, "trevas", 1.5)`.

## Se algo quebrar
Erro dentro de um efeito encerra só aquele efeito, com aviso `[Vfx] effect stopped` no Output. Os outros continuam.

## Partículas e texturas
O kit dispensa texturas, mas fumaça, chama e névoa ficam melhores com elas. Quando o usuário tiver arte própria:
- Flipbook 4x4 ou 8x8 em `ParticleEmitter`, 1024 px, fundo transparente, brancas para tingir por código.
- `Emit(n)` em vez de `Rate` para golpes. Tamanho cresce rápido e assenta; transparência entra em 10% e sai em 50%.
- `LightEmission` 1 em fogo e energia, 0 a 0,3 em fumaça.
- IDs só no módulo de assets do projeto. Nunca invente um ID.
- Corte em malha: modele o crescente com `loft` na skill de modelagem e deslize a textura.
