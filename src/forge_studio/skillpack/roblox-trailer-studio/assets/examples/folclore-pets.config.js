/* Example: forest at dusk and night, folklore heroes, pets with rarities, egg hatch and a fire-serpent boss. */
export default {
 title:'Guardiões da Mata',fps:24,
 logo:{rows:[{text:'GUARDIÕES',size:3.1,neon:'#5dffb0',color:'#1f3a34'},{text:'DA MATA',size:4.2,neon:'#ffc23a',color:'#3a2f1c',accent:true}]},
 palette:{main:'#5dffb0',alt:'#ffc23a'},
 set:{kind:'nature',biome:'forest'},
 heroes:{
  curupira:{name:'CURUPIRA',role:'GUARDIÃO',skin:'#a9653c',top:'#3f7a3a',bareChest:true,pants:'#6b4422',shoe:'#a9653c',sole:'#7a4526',hair:'flame',hairColor:'#ff5a12',backwardFeet:true,extras:['grass_skirt'],accent:'#ff7a1a',element:'fire',weapon:'spear'},
  saci:{name:'SACI',role:'VENTANIA',oneLeg:true,skin:'#4a2c1c',top:'#d8322a',pants:'#c0281f',shoe:'#4a2c1c',sole:'#2f1a10',hat:'redcap',hatColor:'#e5302a',extras:['pipe'],accent:'#4fe0ff',element:'wind',weapon:'staff'},
  iara:{name:'IARA',role:'CORRENTEZA',skin:'#c98a5e',top:'#1fa7a0',pants:'#157f8c',shoe:'#1fa7a0',hair:'long',hairColor:'#1c3a2c',extras:['emblem'],accent:'#3aa8ff',element:'water',weapon:'bow'},
  caipora:{name:'CAIPORA',role:'BRUTA',skin:'#8a5636',top:'#5a7a2f',pants:'#4a3420',shoe:'#6b4422',hair:'spiky',hairColor:'#b03a1c',hat:'leaves',hatColor:'#5fbf4a',extras:['armor'],armorColor:'#7a5632',accent:'#a6ff4a',element:'nature',weapon:'hammer',width:2.0}},
 foes:[{kind:'shadow'},{kind:'goblin'},{kind:'skeleton'},{kind:'shadow',eye:'#ff4f8b'}],foeCount:42,
 pets:{
  onca:{name:'ONÇA FAÍSCA',rarity:'Legendary',form:'quad',color:'#ffb02e',belly:'#fff1d6',accent:'#5a3418',ears:'bear',tail:'lizard',extras:['spots','flame_mane']},
  boto:{name:'BOTO',rarity:'Epic',form:'chibi',skin:'#ff9ac6',top:'#ffffff',pants:'#ffffff',hat:'straw',hatColor:'#f4e3b0',accent:'#ff6fae',extras:['fish_legs']},
  arara:{name:'ARARA',rarity:'Rare',form:'bird',color:'#2f8fe0',belly:'#ffd23f',accent:'#ffd23f',ears:'none',tail:'rainbow',extras:['wings'],wingColor:'#ffd23f'},
  jabuti:{name:'JABUTI',rarity:'Uncommon',form:'quad',color:'#8fcf5a',belly:'#e8f0b0',accent:'#a86a34',ears:'none',tail:'short',extras:['shell']},
  mapinguari:{name:'MAPINGUARI',rarity:'Mythic',form:'blob',color:'#a5432a',belly:'#e9b08a',accent:'#ff4f8b',ears:'horns',eyes:1,tail:'none',extras:['fur','belly_mouth']}},
 boss:{kind:'serpent',skin:'lava',name:'BOITATÁ'},
 audio:{style:'folclore'},
 timeline:[
  {shot:'mundo',dur:3,title:'A MATA ACORDOU',mood:'entardecer'},
  {shot:'chocar',dur:3,pet:'onca'},
  {shot:'colecao',dur:3,title:'COLECIONE'},
  {shot:'esquadrao',title:'ESCOLHA SEU GUARDIÃO'},
  {shot:'ficha',hero:'saci',dur:1.5},
  {shot:'golpe',dur:1.5},
  {shot:'chefe'},
  {shot:'rugido'},
  {shot:'golpe_final'},
  {shot:'logo',slogan:'PROTEJA A FLORESTA'}]
};
