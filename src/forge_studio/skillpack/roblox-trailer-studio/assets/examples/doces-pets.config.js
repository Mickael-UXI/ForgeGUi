/* Example: bright candy world, cute tone, four pets and no enemies or boss. Shows daytime moods and the daytime logo. */
export default {
 title:'Docelândia Pets',fps:24,
 logo:{rows:[{text:'DOCELÂNDIA',size:3.6,neon:'#ff6fb5',color:'#fff3fa'},{text:'PETS',size:5.2,neon:'#5fe3ff',color:'#fff3fa',accent:true}]},
 set:{kind:'nature',biome:'candy'},
 audio:{style:'alegre'},
 heroes:{
  mel:{name:'MEL',role:'DOCEIRA',skin:'#f2c79a',top:'#ff7ab8',pants:'#7a4a2a',shoe:'#fff',hair:'pigtails',hairColor:'#7a3b1c',extras:['backpack'],accent:'#ff6fb5',element:'light',weapon:'staff',stance:'cheer'},
  nico:{name:'NICO',role:'CAÇADOR DE OVOS',skin:'#8a5a36',top:'#38c6d9',pants:'#26415f',shoe:'#ffd23f',hat:'cap',hatColor:'#ffd23f',extras:['glasses'],accent:'#38d9ff',element:'ice',weapon:'tablet'}},
 foes:[],
 pets:{
  gomo:{name:'GOMO',rarity:'Uncommon',form:'blob',color:'#7be36b',belly:'#d9ffcf',accent:'#3fae3a',ears:'none',tail:'none',extras:['crystals']},
  bala:{name:'COELHO BALA',rarity:'Rare',form:'quad',color:'#ff9fcf',belly:'#fff',accent:'#5fe3ff',ears:'bunny',tail:'fluffy',extras:['stripes','collar']},
  algodao:{name:'NUVEM DOCE',rarity:'Epic',form:'bird',color:'#c79bff',belly:'#fff',wingColor:'#ffb6e6',accent:'#ffd23f',tail:'fluffy',extras:['wings','halo']},
  brigadao:{name:'DRAGÃO BRIGADEIRO',rarity:'Mythic',form:'quad',color:'#6b3a22',belly:'#ffd9a8',accent:'#ff4f8b',ears:'horns',tail:'flame',extras:['wings','crown','spots'],wingColor:'#ff6fb5',size:1.1}},
 eggs:[['#fff0f8','#ff6fb5'],['#e9fbff','#38c6d9'],['#fff3c9','#ff9b2f']],
 timeline:[
  {shot:'chocar',pet:'brigadao',egg:0},
  {shot:'mundo',title:'DOCELÂNDIA',mood:'doce'},
  {shot:'colecao',title:'COLECIONE TODOS',pets:['gomo','bala','algodao','brigadao']},
  {shot:'esquadrao',title:'CHAME OS AMIGOS',mood:'dia'},
  {shot:'ficha',pet:'algodao',sub:'ÉPICO'},
  {shot:'ficha',pet:'bala'},
  {shot:'chocar',pet:'gomo',egg:1,title:'O QUE VEM AGORA?'},
  {shot:'logo',slogan:'CHOQUE. CUIDE. COLECIONE.',cta:'EM BREVE NO ROBLOX',mood:'doce'}]};
