/* FICHA DO JOGO. Tudo o que aparece no vídeo sai daqui. Rode "python3 make.py check" depois de cada mudança:
 * nome errado, plano que falta dado ou corte fora da batida aparecem na hora, com a lista do que é aceito. */
export default {
 title:'Nome do Jogo',fps:24,

 // LOGO: 1 a 3 linhas. accent:true cai depois das outras, com impacto próprio. neon = contorno aceso, color = corpo da letra.
 logo:{rows:[{text:'NOME DO',size:3.1,neon:'#39d9ff',color:'#1c2a3a'},{text:'JOGO',size:4.6,neon:'#ffd34a',color:'#3a2f1c',accent:true}]},

 // main e alt pintam títulos, impactos e domo.
 palette:{main:'#39d9ff',alt:'#ffd34a'},

 // CENÁRIO: {kind:'city',signs?} | {kind:'nature',biome:'forest|swamp|desert|snow|candy|volcano|beach|space|sky'} | {kind:'arena'}
 set:{kind:'nature',biome:'sky'},

 // HERÓIS: 1 a 4. Silhuetas diferentes valem mais que cores diferentes. Opções completas em references/modelos.md.
 heroes:{
  um:{name:'LUMA',role:'EXPLORADORA',skin:'#c98a5e',top:'#ff7a1a',pants:'#2c3f66',shoe:'#e8e8f0',hair:'pigtails',hairColor:'#3a2015',extras:['backpack'],accent:'#39d9ff',element:'electric',weapon:'sword'},
  dois:{name:'TOM',role:'ARQUEIRO',skin:'#8a5636',top:'#3f9a4a',pants:'#4a3420',shoe:'#3a2a22',hat:'hood',hatColor:'#2f7a3d',extras:['cape'],accent:'#a6ff4a',element:'nature',weapon:'bow'}},

 // INIMIGOS: o conjunto se repete até foeCount (30 a 50 já parece uma multidão).
 foes:[{kind:'goblin'},{kind:'skeleton'}],foeCount:40,

 // PETS: usados por chocar, colecao, ficha e logo.
 pets:{
  a:{name:'FOFUXO',rarity:'Legendary',form:'quad',color:'#ff9f43',belly:'#fff1d6',accent:'#ffd23f',ears:'cat',tail:'fluffy',extras:['wings']},
  b:{name:'GELECA',rarity:'Epic',form:'blob',color:'#a45cff',belly:'#e8d6ff',accent:'#7df9ff',ears:'horns',tail:'none',extras:['gem']},
  c:{name:'PIU',rarity:'Rare',form:'bird',color:'#3aa0ff',belly:'#ffffff',accent:'#ffd23f',ears:'none',tail:'short',extras:['wings']}},

 // CHEFE: titan (gigante de blocos) ou serpent (serpente). skin: stone lava ice wood metal candy sand
 boss:{kind:'titan',skin:'wood',name:'RAIZÃO'},

 // SOM: style epico | sombrio | alegre | folclore. A 120 bpm, cortes em múltiplos de 0,5 s caem na batida.
 audio:{style:'epico',bpm:120},

 // NARRAÇÃO opcional: arquivos na pasta do projeto. at = segundo em que entra; from/to = trecho do arquivo.
 voice:[/* {file:'audio/voz1.mp3',at:1.2} */],

 // ROTEIRO: um plano por linha, na ordem. dur em segundos. Os planos e o que cada um precisa estão em references/planos.md.
 timeline:[
  {shot:'mundo',title:'UM MUNDO NOVO'},
  {shot:'chocar',pet:'a'},
  {shot:'colecao',title:'COLECIONE'},
  {shot:'esquadrao',title:'ESCOLHA SEU HERÓI'},
  {shot:'golpe',hero:'um'},
  {shot:'chefe'},
  {shot:'golpe_final',hero:'um'},
  {shot:'logo',slogan:'A AVENTURA COMEÇA'}]
};
