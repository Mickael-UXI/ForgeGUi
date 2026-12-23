# Planos prontos e roteiro

Índice: [Como a linha do tempo funciona](#como-a-linha-do-tempo-funciona) · [Catálogo](#catálogo) · [Câmera e ritmo](#câmera-e-ritmo) · [Plano novo](#plano-novo)

## Como a linha do tempo funciona

`timeline` é uma lista na ordem do vídeo. Cada item: `{shot, dur?, title?, sub?, mood?, hero?, music?}`.

- `dur` em segundos. Sem ele, vale a duração padrão. A 120 bpm, múltiplos de 0,5 s caem na batida; o `check` avisa quando não caem.
- `at` força o início em um segundo exato. Normalmente não usar: os planos se encostam sozinhos.
- `mood` troca a luz e o céu (lista em `modelos.md`). `power` de 0 a 1 acende as lâmpadas do cenário.
- `music` troca o trecho musical do plano: `calm tense riser drop half boss charge logo`.
- `hero` escolhe o herói pelo nome da chave na ficha. Sem ele, entra o primeiro.

## Catálogo

| Plano | Padrão | Precisa | O que mostra | Opções próprias |
|---|---|---|---|---|
| `abertura` | 5 s | herói | grua desce e acompanha o herói andando | `apagar:true` apaga as luzes em sequência; `armado:true` |
| `mundo` | 3 s | – | sobrevoo do cenário com heróis ou pets correndo | |
| `revelacao` | 3 s | herói, inimigos | lanterna acende e a horda vira a cabeça | |
| `susto` | 2,5 s | inimigos | mão sai do chão, corte para grito em close | `foe:N` escolhe quem |
| `horda` | 1,5 s | inimigos | corrida na direção da câmera, fecha em preto | `corte:false` não escurece |
| `despertar` | 2 s | herói | arma carrega, câmera gira, palavra grande | |
| `esquadrao` | 0,5 s por herói + 1,5 s | heróis | cada herói cai na batida com nome e função | `count`, `step` |
| `golpe` | 1,5 s | herói, inimigos | câmera lenta, arma corta três inimigos | |
| `tiroteio` | 1 s | herói, inimigos | rajada, um inimigo por tiro | melhor com blaster, bow ou staff |
| `esmagar` | 1 s | herói | salto e impacto que racha o chão | melhor com hammer ou axe |
| `construcao` | 4 s | – | peças caem no ritmo e um domo fecha | `pieces:[centro,muro,torre]`, `title2`, `dome:false` |
| `chefe` | 3 s | chefe | três passos (ou a serpente sobe) e o nome | |
| `rugido` | 2 s | chefe | rugido em close com ondas e raios | |
| `golpe_final` | 3 s | herói, chefe | corre, salta e acerta; branco total | `corte:false` não escurece |
| `chocar` | 3 s | pets | ovo treme, quebra e revela o pet com a raridade | `pet`, `rarity`, `egg:0-2` |
| `colecao` | 3 s | pets | até 6 pets entram pulando, um por meia batida | `pets:[...]`, `step` |
| `ficha` | 1,5 s | – | herói ou pet no pódio com nome grande | `hero` ou `pet`, `sub` |
| `logo` | 6 s | – | logo neon, slogan, botão, aviso | `slogan`, `cta`, `legal`, `apagar:false` |
| `vitrine` | 2 s | – | fila de modelos com nome, para conferir | `what:'heroes|foes|pets|props'`, `from`, `count`, `spin:false` |

`golpe_final` termina em branco e preto para o `logo` entrar com impacto: deixar os dois juntos.
`chefe` → `rugido` → `golpe_final` funciona como um bloco só.

## Câmera e ritmo

- **Uma ideia por plano.** Se dois acontecimentos disputam o olhar, separar em dois planos.
- **Contraste entre vizinhos:** aberto depois de fechado, escuro depois de claro, lento depois de rápido.
- **Câmera baixa** (y de 1 a 2) deixa herói e chefe grandes; câmera alta mostra mapa e base.
- **Lente:** `fov` 34 a 40 para rosto e pose, 44 a 52 para ação. Acima disso os blocos deformam nas bordas.
- **Tremor** só no impacto, sumindo em 0,2 s. Tremor contínuo esconde a animação.
- **Silêncio antes do logo** já é automático: a música some por 0,2 s e volta no impacto.

## Plano novo

Em `shots.custom.js`. `t` começa em 0 a cada plano. `ev` guarda os tempos; imagem e som leem o mesmo `ev`.

```js
import {V,C,lerp,kf,eio,cut} from './src/util.js';
import * as S from './src/stage.js';
import {ST} from './src/rig.js';
import {word} from './src/text.js';
import {aura,impact,embers,dust,fogTint,halos} from './src/fx.js';

export const CUSTOM={
 aterrissagem:{dur:2,music:'drop',needs:['heroes'],
  ev:s=>({hit:.5}),
  cues:s=>[[0,'whoosh',.8,{d:.5}],[.5,'impact',1.1],[.54,'debris',.7]],
  draw(t,s){
   const hit=CUSTOM.aterrissagem.ev(s).hit,a=S.H[s.hero]||S.H[S.HK[0]];
   S.mood(s.mood||'luta',{at:V(0,0,8)});halos();
   const y=kf(t,[[0,26],[hit,0]]);
   S.show(a,V(0,y,8),0,t<hit?ST.fall:kf(t,[[hit,ST.land],[hit+.3,ST.land],[hit+.7,ST.ready]]));
   aura(a,t,.5);impact(t,hit,V(0,0,8),a.accent,8,50);
   S.pt(V(-4,5,15),C('#ffe0c0'),70,24);
   embers(t,40,a.accent,[20,10,16],8);dust(t,8,V(0,0,-6),fogTint(1.5),9,.2);
   S.look(V(lerp(-4,3,eio(t/s.dur)),1.6,19),V(0,3,8),42,0,.02+.4*cut(t,hit),t);
   return{dof:.04,focus:11,bloom:.16,flash:.3*cut(t,hit),
    text:(g,W,H)=>s.title&&word(g,W,H,s.title,{t,t0:hit+.05,t1:s.dur-.05,y:.86,size:.13,col:'#fff',col2:'#ffd34a'})};
  }}};
```

Unidades: um herói tem cerca de 5,6 de altura e olha para +z. O corredor livre é |x| < 8, de z = 40 a z = −110.
Assunto perto de z = 8 a 10, câmera em z = 18 a 25. O que é longe vai para z negativo.
Um plano com o mesmo nome de um preset substitui o preset.
