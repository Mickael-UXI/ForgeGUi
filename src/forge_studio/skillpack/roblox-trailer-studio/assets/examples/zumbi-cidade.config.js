/* Example: night city, zombies, stone titan. Every shot preset that the folklore example does not use is here. */
export default {
 title:'Apagão Z',fps:24,
 logo:{rows:[{text:'APAGÃO',size:4.2,neon:'#3fe0ff',color:'#1c2a3a'},{text:'Z',size:6.2,neon:'#8dff3a',color:'#20301a',accent:true}]},
 palette:{main:'#39d9ff',alt:'#ffd34a'},
 set:{kind:'city',wet:true},
 heroes:{
  leo:{name:'LÉO',role:'ELETRICISTA',skin:'#c98a5e',top:'#f2b21c',pants:'#2f4a7a',shoe:'#3a2a22',hat:'headlamp',hatColor:'#f2b21c',hair:'short',hairColor:'#2a1a12',extras:['battery'],accent:'#39d9ff',element:'electric',weapon:'bat'},
  nina:{name:'NINA',role:'INVENTORA',skin:'#8a5636',top:'#8a4fff',pants:'#2a2a3a',shoe:'#e8e8f0',hair:'pigtails',hairColor:'#ff5fae',extras:['visor','backpack'],accent:'#c06bff',element:'magic',weapon:'blaster'},
  bento:{name:'BENTO',role:'BOMBEIRO',skin:'#a9653c',top:'#d8402a',pants:'#3a2f28',shoe:'#1c1c20',hat:'firefighter',hatColor:'#d8402a',extras:['stripes','tanks'],accent:'#ff8a2a',element:'fire',weapon:'axe',width:2.0},
  duda:{name:'DUDA',role:'HACKER',skin:'#e0a882',top:'#1f9a6a',pants:'#22303a',shoe:'#e8e8f0',hair:'afro',hairColor:'#2a1c18',extras:['headphones','glasses'],accent:'#5dff9a',element:'electric',weapon:'tablet',drone:true}},
 foes:[{kind:'zombie'},{kind:'zombie_delivery'},{kind:'zombie_fan'},{kind:'zombie_chef'},{kind:'zombie_office'}],foeCount:48,
 pets:{},
 boss:{kind:'titan',skin:'stone',name:'COLOSSO'},
 audio:{style:'sombrio'},
 timeline:[
  {shot:'abertura',apagar:true,title:'QUANDO A LUZ ACABA'},
  {shot:'revelacao',title:'ELES ACORDAM'},
  {shot:'susto'},
  {shot:'horda'},
  {shot:'despertar',hero:'leo',title:'LIGUE!'},
  {shot:'tiroteio',hero:'nina',dur:1},
  {shot:'esmagar',hero:'bento',dur:1},
  {shot:'construcao',title:'CONSTRUA',title2:'DEFENDA'},
  {shot:'chefe'},
  {shot:'rugido'},
  {shot:'golpe_final',hero:'leo'},
  {shot:'logo',slogan:'RELIGUE A CIDADE'}]
};
