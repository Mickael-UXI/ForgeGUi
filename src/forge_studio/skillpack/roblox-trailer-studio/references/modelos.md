# Modelos, cenários e climas

Índice: [Heróis](#heróis) · [Armas](#armas) · [Inimigos](#inimigos) · [Pets](#pets) · [Chefes](#chefes) · [Cenários](#cenários) · [Climas](#climas-mood) · [Logo](#logo) · [Forma própria](#forma-própria-com-build)

Todas as cores são `'#rrggbb'`. Para ver os modelos antes do roteiro, usar o plano `vitrine`.

## Heróis

```js
saci:{name:'SACI',role:'VENTANIA',oneLeg:true,skin:'#4a2c1c',top:'#d8322a',pants:'#c0281f',shoe:'#4a2c1c',
      hat:'redcap',hatColor:'#e5302a',extras:['pipe'],accent:'#4fe0ff',element:'wind',weapon:'staff'}
```

| Campo | Valores |
|---|---|
| `name`, `role` | textos do vídeo |
| `skin top pants shoe` | cores básicas |
| `sleeve glove trim belt knee sole cuff` | cores de detalhe, opcionais |
| `hair` + `hairColor` | none short spiky long pigtails afro mohawk flame |
| `hat` + `hatColor` | none headlamp firefighter cap hood redcap crown wizard straw knight astronaut leaves feathers bandana |
| `extras` | battery backpack tanks stripes zipper emblem cape beard glasses headphones visor eyepatch pipe armor wings poncho grass_skirt hair_buns |
| `armorColor wingColor ponchoColor skirtColor` | cor do extra correspondente |
| `accent` | cor da energia, do nome e dos efeitos. Uma por herói, bem distantes entre si |
| `element` | electric fire ice nature shadow wind water light magic |
| `weapon`, `weaponColor`, `weaponSize` | ver Armas |
| `width` | 1,75 é o normal; 2,0 a 2,2 fica parrudo; 1,5 fica magro |
| `stance` | ready guard heavy gun bow tech fists cast point crouch raise cheer. Sem ele, a arma decide |
| `bareChest backwardFeet oneLeg smile:false eyeGlow browAngle drone:true` | traços especiais |

Montar o elenco pela silhueta: um com chapéu alto, um com cabelo grande, um parrudo, um com arma comprida.
Depois escolher as cores.

## Armas

bat sword axe hammer pickaxe (corpo a corpo) · blaster bow staff spear (alcance ou haste) · shield tablet flashlight (apoio).

## Inimigos

`foes:[{kind,...cores opcionais}]` e `foeCount`. Tipos: zombie zombie_delivery zombie_fan zombie_chef zombie_office
skeleton mummy robot goblin alien shadow demon bandit.

Trocar cor de um tipo: `{kind:'shadow',eye:'#ff4f8b'}`. Tamanho: `size:1.2`. Misturar 3 a 5 tipos evita a multidão de clones.
Mais de 60 inimigos quase não muda a imagem e pesa na renderização.

## Pets

```js
onca:{name:'ONÇA FAÍSCA',rarity:'Legendary',form:'quad',color:'#ffb02e',belly:'#fff1d6',accent:'#5a3418',
      ears:'bear',tail:'lizard',extras:['spots','flame_mane']}
```

| Campo | Valores |
|---|---|
| `rarity` | Common Uncommon Rare Epic Legendary Mythic. Aparecem em português; muda cor e força do brilho |
| `form` | quad (quatro patas) blob (gorducho) bird chibi (mini humano) snake |
| `ears` | none cat bunny bear horns antler leaf fins |
| `tail` | none short fluffy lizard flame fish rainbow |
| `extras` | flame_mane crystals leaves wings spots stripes shell collar crown gem halo one_leg backward_feet fish_legs belly_mouth fur |
| `eyes` | 2 ou 1 (ciclope) |
| `color belly accent wingColor eyeColor size` | aparência |

A forma `chibi` aceita `skin top pants hair hat extras` como um herói. Raridade alta combina com um traço exagerado:
juba de fogo, coroa, olho único.

`eggs:[[casca,manchas],...]` troca a cor dos 3 ovos do plano `chocar`.

## Chefes

- `kind:'titan'`: gigante de blocos quebrados com fendas acesas. Anda, ergue o punho, ruge.
- `kind:'serpent'`: serpente com crista que sobe do chão e dá o bote. Boa para Boitatá, dragão, minhocão.
- `skin`: stone lava ice wood metal candy sand. Dá para sobrescrever `crack` (fendas) e `eye`.

## Cenários

| `set` | Visual |
|---|---|
| `{kind:'city',signs:['MERCADO','PIZZARIA']}` | rua com prédios, letreiros, bandeirinhas, postes e fios |
| `{kind:'nature',biome}` | forest swamp desert snow candy volcano beach space sky (ilhas flutuantes) |
| `{kind:'arena'}` | arena de pedra com torcida e estandartes. Cores: `stone trim banner:[a,b] lampC` |

Em `nature` e `arena` qualquer cor do bioma pode ser trocada na própria ficha (`a` e `b` são o chão, `path` a trilha,
`leaf` as copas): `{kind:'nature',biome:'forest',leaf:['#b04a2a','#d8703a','#8a3a20','#e89a4a']}` faz outono.

## Climas (mood)

| Escuros | Uso | Claros | Uso |
|---|---|---|---|
| `noite` | abertura calma | `dia` | mundo, coleção |
| `apagao` | terror, só a lua | `entardecer` | jornada, despedida |
| `luta` | combate, pose | `doce` | pets, mundo de doces |
| `toxico` `arcano` `fogo` `tempestade` | horda, magia, impacto, perigo | | |
| `chefe` | bloco do chefe | | |
| `magico` | ovo, descoberta | | |

Climas claros reduzem o brilho sozinhos. Neon forte aparece melhor nos escuros.

## Logo

`logo:{rows:[...]}`, de 1 a 3 linhas: `text`, `size` (3 a 6), `neon` (contorno), `color` (corpo), `accent:true` (cai depois, com impacto).
O tamanho final se ajusta à tela. Até 10 letras por linha continua legível no celular. Aceita acento e cedilha.

## Forma própria com `build`

`build(p)` recebe os construtores de cada junta: `pel spn head shL elL shR elR hipL knL hipR knR`. Cada uma tem `l` (plástico),
`m` (metal) e `g` (neon). As medidas partem da junta; a cabeça vai de y = 0 a 1,35 e o rosto está em z = +0,66.

```js
iara:{ /* ... */ build:p=>{
  p.head.g.sph(.14,.55,1.35,.3,'#7df9ff',{k:3});                       // pérola acesa: raio, x, y, z, cor
  for(let i=0;i<5;i++)p.pel.l.box(.5-.06*i,.3,.2,0,-.3-i*.25,-.6,i%2?'#1fa7a0':'#2fd0c4',{r:.06});  // cauda
}}
```

Construtores: `box(l,a,p,x,y,z,cor,{r,seg,rx,ry,rz})`, `sph(raio,x,y,z,cor,{sx,sy,sz})`, `cyl(rTopo,rBase,altura,x,y,z,cor,{rx,rz,seg})`,
`tor(raio,tubo,x,y,z,cor)`, `add(geometria,x,y,z,cor,opções)`. `k` é a força do neon. Todos podem ser encadeados.
