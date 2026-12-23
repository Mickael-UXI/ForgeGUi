# Produção no Roblox

## Dois caminhos
**A. `ClipPlayer` (padrão).** Lê `assets/clips/*.luau` e escreve em `Transform` depois do Animator, em `PreSimulation`. Não precisa
publicar nada. `Transform` não replica, então cada cliente toca: o servidor anuncia o clipe por RemoteEvent (já feito).

**B. Animação publicada.** Gere o `.rbxmx` (`python scripts/export_clip.py build X` ou, no Forge, `forge_export_roblox_clips`) e arraste para dentro de um rig R15 (na pasta `AnimSaves` do rig, que o
Animation Editor cria), abra no Animation Editor, publique e use o ID. O dono da animação tem de ser o mesmo dono da
experiência (usuário ou grupo). Toque com `Animator:LoadAnimation` e ouça `GetMarkerReachedSignal("Grab")`.
A pose da arma está sob `RightHand`, com o nome da peça: `Katana`, `Greatsword`, `Pistol` (`--weapon=Nome` para mudar).

Não invente IDs: quem publica é o usuário.

## Juntas novas
O Avatar Joint Upgrade troca Motor6D por AnimationConstraint nos avatares, e desde a fase 2 vale para jogos com a opção em Default.
Por isso:
- procure juntas com `IsA("Motor6D") or IsA("AnimationConstraint")`, como em `ClipPlayer`;
- escreva em `Transform`, não em `C0` (nas novas, `C0` é só leitura);
- se quiser somar movimento por cima de uma animação, multiplique `Transform` em `PreSimulation`.
O punho da arma continua Motor6D criado pelo kit.

## Outros avatares
As rotações servem para qualquer R15. As **posições de contato** (mão no cabo) foram feitas no boneco clássico; em avatar alto ou de
braço curto a mão erra alguns centímetros. Mitigação: `WeaponRig` escala o encaixe pelo tamanho do corpo; o golpe é rápido;
para clipes lentos (`katana_guardar`), dá para acrescentar `IKControl` na mão esquerda apontando para a bainha.
R6 não é suportado: tem 6 peças, sem cotovelo. Refaça as poses se o jogo for R6.

## Modelo da arma
Model em `ReplicatedStorage/Weapons`, com PrimaryPart e pivô no centro do punho; lâmina +Y, fio -Z (cano -Z nas armas de fogo).
Os modelos da skill `roblox-modelagem-pro` já saem assim: aplique o `PivotOffset` que o exportador imprime.
Rastro: criado sozinho com a cor `trail` do config, se o modelo não trouxer um. Liga em `Whoosh`, desliga em `HitEnd`.

## Dano (já feito em `WeaponService`)
- Corpo a corpo: caixa `reach` na frente do personagem durante toda a janela `Hit`–`HitEnd`; cada alvo conta uma vez por golpe.
- Pistola: o cliente manda só a direção; o servidor recusa direção inválida ou para trás e faz o raio.
- Bloqueio: vale dentro de `blockArc` graus à frente e tira `blockReduction` do dano.
- Mesmo time não se fere (`friendlyFire`). Zona segura e grupo entram em `mayHurt`.
- O personagem só fica livre depois do último `Grab` ou `Store`: sem isso, apertar rápido deixa a arma na mão e na bainha.
O que não faz: recompensa, morte com estilo, compensação de atraso de rede. Para jogo competitivo, guarde posições dos últimos 0,3 s.

## Teste no Studio
1. `rojo serve assets/luau/default.project.json`, Play. **F** saca e guarda, clique ataca, **Q** defende, **R** recarrega, **C** esquiva.
   Trocar de arma: `player:SetAttribute("Weapon", "Greatsword")` no servidor.
2. Ande enquanto saca: as pernas devem continuar andando.
3. Test > Local Server com 2 jogadores: o outro vê o saque e a troca no mesmo instante.
4. Repita com 3 avatares de proporções diferentes.
5. Aperte **F** cinco vezes seguidas: nunca pode haver duas espadas nem nenhuma.
`scripts/verify_runtime.py <lune>` compara o tocador com o Python e testa 31 regras do servidor sem abrir o Studio.

## Juntar com as outras skills
Copie as pastas para `src/` e use um projeto só:
```json
{
  "name": "Jogo",
  "tree": {
    "$className": "DataModel",
    "ReplicatedStorage": {
      "Animation": { "$path": "src/animacao/shared", "Clips": { "$path": "src/animacao/clips" } },
      "Vfx": { "$path": "src/vfx/shared" },
      "Gui": { "$path": "src/gui/shared" }
    },
    "ServerScriptService": { "Animation": { "$path": "src/animacao/server" }, "Vfx": { "$path": "src/vfx/server" } },
    "StarterPlayer": { "StarterPlayerScripts": { "Animation": { "$path": "src/animacao/client" }, "Vfx": { "$path": "src/vfx/client" } } }
  }
}
```
Com `Vfx` presente, acertos e bloqueios soltam faíscas. Para o HUD: `slots[i].cooldown(ability.cooldown)` ao receber `CastAbility`, e
`hud.health.set(humanoid.Health, humanoid.MaxHealth)` em `HealthChanged`.
