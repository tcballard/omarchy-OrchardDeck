'use strict';
const $ = id => document.getElementById(id);
// All paths are local. No labels or host-provided markup enter SVG.
function icon(contents, view='0 0 64 64') {
  return '<svg aria-hidden="true" viewBox="'+view+'" fill="currentColor">'+contents+'</svg>';
}
function line(d,width=4) {
  return '<path d="'+d+'" stroke="currentColor" stroke-width="'+width+
    '" fill="none" stroke-linecap="round" stroke-linejoin="round"/>';
}
const speaker='M6 24H17L32 11V53L17 40H6Z';
const signs={
  previous:icon(line('M8 10V26H24M9 25A23 23 0 1 1 12 43M33 19V33L43 39')),
  mute:icon(line(speaker+'M43 24L58 40M58 24L43 40')),
  unmute:icon(line(speaker+'M41 24Q49 32 41 40M50 16Q65 32 50 48')),
  up:icon(line(speaker+'M41 32H59M50 23V41')),
  down:icon(line(speaker+'M41 32H59')),
  play:icon(line('M17 9L55 32L17 55Z')),
  pause:icon(line('M17 10H26V54H17ZM38 10H47V54H38Z')),
  calculator:icon(line('M14 7H50V57H14ZM15 24H49M23 34h2m13 0h2m-17 11h2m13 0h2')),
  clock:icon('<circle cx="32" cy="32" r="24" fill="none" stroke="currentColor" stroke-width="4"/>'+line('M32 17v16l11 7')),
  fullscreen:icon(line('M8 23V8H23M41 8H56V23M56 41V56H41M23 56H8V41')),
  exit:icon(line('M24 9V24H9M55 24H40V9M40 55V40H55M9 40H24V55')),
  system:icon(line('M8 24V40M20 15V49M32 5V59M44 15V49M56 24V40',5)),
  back:icon(line('M55 32H8M28 12L8 32l20 20'))
};
function workspace(n){
  const pane='M10 11H54Q58 11 58 15V49Q58 53 54 53H10Q6 53 6 49V15Q6 11 10 11Z';
  const split=['','M32 11V53','M27 11V53M27 32H58','M32 11V53M6 32H58'];
  return icon(line(pane+split[Math.min(3,n-1)]));
}
let ws, ticket, state, received=0, pending='', retry, timer, toast, stopped=false, connected=false;
$('host').textContent = location.hostname;
function say(text,hold=false) {
  clearTimeout(toast);
  $('notice').textContent=text;
  $('notice').hidden=!text;
  if (!hold) toast=setTimeout(()=>say('',true),3200);
}
function status(text,live=false) {
  $('status').textContent=text;
  document.body.classList.toggle('live',live);
  connected=live;
}
function reset(message) {
  clearTimeout(retry);
  clearTimeout(timer);
  if(ws){const old=ws; ws=null; old.close();}
  ticket=null;
  status(message);
  $('approval').hidden=true;
  if(pending) say('Connection lost. Check the host before tapping again.');
  pending='';
  resetMonitor();
  if(state){
    state.panels=null;
    panels();
    for(const key of ['agents','system'])if($(idFor(key)))widget($(idFor(key)),key);
  }
  document.querySelectorAll('.socket button,.transport button').forEach(b=>b.disabled=true);
  $('authorize').close();$('watch').close();$('today').close();
  masterLevel(null);playerLevel(null);displayLevel();
}
function offline() {
  reset('Offline');
  if(!stopped && !document.hidden && navigator.onLine) retry=setTimeout(connect,1400);
}
function connect() {
  reset('Connecting');
  if(stopped || document.hidden || !navigator.onLine) return offline();
  const link=ws=new WebSocket('wss://'+location.host+'/live');
  received=Date.now();
  link.onclose=e=>{
    if(link!==ws) return;
    if(e.code===4003 || e.code===4001){
      const waiting=!$('approval').hidden;
      reset('Unpaired');
      $('pair').hidden=false;
      $('controls').hidden=true;
      $('tools').hidden=true;
      $('prefs').close();
      $('settings').hidden=true;
      $('outside').hidden=true;
      if(e.code===4001) say('Another tab is using this session.');
      else if(waiting) say('Request denied or expired. Ask for a new code.');
      else if(state) say('Access ended. Pair again to continue.');
      state=null;mounted=false;editing=false;pendingKey=null;
      $('editTools').hidden=true;$('identity').hidden=false;
      document.body.classList.remove('editing');
      for(const id of ['grid','system','choices'])$(id).replaceChildren();
      $('choices').dataset.paint='';
    }else offline();
  };
  link.onmessage=e=>{
    if(link!==ws) return;
    const msg=JSON.parse(e.data);
    received=Date.now();
    if(msg.pending){
      status('Waiting');
      $('pair').hidden=true;
      $('approval').hidden=false;
      $('matchID').textContent=msg.pending;
      say('');
    }else if(msg.state){
      $('approval').hidden=true;
      if(!connected) say('');
      state=msg.state;
      ticket=msg.ticket;
      status('Connected',true);
      render();
    }else if(msg.ack===pending) {
      clearTimeout(toast);
      toast=setTimeout(()=>say('Checking desktop…',true),500);
    }else if(msg.done===pending || msg.error){
      clearTimeout(timer);
      pending='';
      const launch=pendingKey?.dataset.key;
      const hint=launch==='picker'?(state.demo?'Demo picker · press Enter in the demo terminal':'Choose a theme on '+state.host):
        launch==='capture'?(state.demo?'Demo Postcard':'Select a region on '+state.host):
        launch==='launcher'?(state.demo?'Demo launcher':'Choose an app on '+state.host):'';
      say(msg.error || hint);
      if(state) render();
    }
  };
}
function tap(id){
  if(!connected || pending || !ticket || state.busy || document.hidden ||
     !navigator.onLine || !ws || ws.readyState!==1 || ws.bufferedAmount ||
     Date.now()-received>2100) return;
  pending=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
  ws.send(JSON.stringify({id,ticket,request:pending}));
  ticket=null;
  render();
  timer=setTimeout(()=>{offline();say('Timed out. Verify on host.');},18000);
}
// The previews are illustrations. No pixels or text from host windows cross the wire.
const palette=icon(line('M33 7C14 7 4 19 6 35Q9 55 29 57Q39 57 35 48Q31 38 43 39C66 41 61 7 33 7Z')+
  [[18,34],[22,22],[34,17],[46,24]].map(([x,y])=>'<circle cx="'+x+'" cy="'+y+'" r="3.6"/>').join(''));
Object.assign(signs,{
  picker:palette,theme:palette,lock:icon(line('M18 28V19A14 14 0 0 1 46 19V28M14 27H50Q55 27 55 32V52Q55 57 50 57H14Q9 57 9 52V32Q9 27 14 27Z')),
  // Native bar marks. See docs/icons.md for sources, authors and licences.
  capture:icon('<path data-icon="crop-free" d="M19,3H15V5H19V9H21V5C21,3.89 20.1,3 19,3M19,19H15V21H19A2,2 0 0,0 21,19V15H19M5,15H3V19A2,2 0 0,0 5,21H9V19H5M3,5V9H5V5H9V3H5A2,2 0 0,0 3,5Z"/>','0 0 24 24'),
  reel:icon('<path data-icon="reel" fill="none" stroke="currentColor" stroke-opacity=".9" stroke-linejoin="round" stroke-width="1.6" d="M 7 5.3 H 17 A 3.7 3.7 0 0 1 20.7 9 V 15 A 3.7 3.7 0 0 1 17 18.7 H 7 A 3.7 3.7 0 0 1 3.3 15 V 9 A 3.7 3.7 0 0 1 7 5.3 Z"/>'+
    '<path d="M 12 8.8 A 3.2 3.2 0 1 0 12 15.2 A 3.2 3.2 0 1 0 12 8.8 Z"/>','0 0 24 24'),
  agents:icon('<path data-icon="robot-excited" d="M22 14H21C21 10.13 17.87 7 14 7H13V5.73C13.6 5.39 14 4.74 14 4C14 2.9 13.11 2 12 2S10 2.9 10 4C10 4.74 10.4 5.39 11 5.73V7H10C6.13 7 3 10.13 3 14H2C1.45 14 1 14.45 1 15V18C1 18.55 1.45 19 2 19H3V20C3 21.11 3.9 22 5 22H19C20.11 22 21 21.11 21 20V19H22C22.55 19 23 18.55 23 18V15C23 14.45 22.55 14 22 14M8.68 17.04L7.5 15.86L6.32 17.04L5.14 15.86L7.5 13.5L9.86 15.86L8.68 17.04M17.68 17.04L16.5 15.86L15.32 17.04L14.14 15.86L16.5 13.5L18.86 15.86L17.68 17.04Z"/>','0 0 24 24'),
  float:icon(line('M9 24H39Q43 24 43 28V51Q43 55 39 55H9Q5 55 5 51V28Q5 24 9 24ZM20 24V13Q20 9 24 9H55Q59 9 59 13V36Q59 40 55 40H43')),
  full:icon(line('M7 22V7H22M7 7L23 23M42 7H57V22M57 7L41 23M57 42V57H42M57 57L41 41M22 57H7V42M7 57L23 41')),
  focus:icon(line('M30 6A26 26 0 1 0 58 34A21 21 0 0 1 30 6Z')),
  launcher:icon(Array.from({length:9},(_,i)=>'<rect x="'+(6+19*(i%3))+'" y="'+(6+19*Math.floor(i/3))+'" width="13" height="13" rx="2" fill="none" stroke="currentColor" stroke-width="4"/>').join('')),
  sun:icon(line('M32 5V11M32 53V59M5 32H11M53 32H59M13 13L17 17M47 47L51 51M13 51L17 47M47 17L51 13M32 18A14 14 0 1 1 31.99 18')),
  watch:icon(line('M32 14A22 22 0 1 0 32.01 14M26 6H38M32 6V13M32 35L39 24M48 19L53 13')),
  calendar:icon(line('M8 13H56V55H8ZM8 25H56M19 6V18M45 6V18M19 36H21M31 36H33M43 36H45M19 45H21M31 45H33')),
  trash:icon(line('M8 15H56M15 17L18 57H46L49 17M23 15V7H41V15M26 27V46M38 27V46')),
  mixer:icon(line('M8 12H56M8 32H56M8 52H56M40 6V18M21 26V38M33 46V58'))
});
const miniatures=[
  '<div class="term"><b>Λ</b><span>Omarchy<br>────────<br>Hyprland<br>Linux<br>▉▉▉▉▉</span></div><small>~ ❯ ▍</small>',
  '<div class="code"><div>▼ src<br>　lib<br>　main<br>　test<br>◇ git</div><div><b>fn</b> main() {<br>　<span>let</span> deck =<br>　　<i>"Omarchy"</i>;<br>　run(deck);<br>}</div></div>',
  '<div class="browser"><strong>Omarchy</strong><br>Linux, made yours.</div>',
  '<div class="chat"><div># dev<br># linux<br># ui<br># ops</div><div>'+[1,2,3].map(()=>'<b></b>').join('')+'</div></div>',
  '<div class="music"><div class="cover"></div><div>Audio<br><i>Omarchy</i></div></div><div class="sound">'+Array.from({length:28},(_,i)=>'<i class="s'+i%5+'"></i>').join('')+'</div>'
];
function preview(n){
  if(n>5)return workspace(n);
  return '<span class="mini"><span class="chrome"><i></i><i></i><i></i>'+
    ['~','main.rs','Omarchy','# omarchy','Music'][n-1]+'</span>'+miniatures[n-1]+'</span>';
}
const six=[0,1,2,3,4,5],meters=['time','load','back',13,'volume',14];
const barMarks=new Map([['Agents',signs.agents],['Postcard',signs.capture],['Reel',signs.reel]]);
$('usage').querySelector('h2').insertAdjacentHTML('afterbegin',signs.agents);
signs.btop=signs.system;
const widgets={btop:'btop',watch:'Stopwatch',system:'System',agents:'Agents',calendar:'Calendar',mixer:'Audio mixer',clock:'Clock'};
const landscape=matchMedia('(min-width:760px) and (min-height:510px) and (orientation:landscape)');
let preference='',mounted=false,pendingKey=null,page='',editing=false,selected=10,historyList=[],arr=[],dragFrom=null;
const storage='deck-grid-3';
function defaults(){
  return [2,3,8,6,7,9,10,11,12,15,'agents',null,'watch',16,4].map((key,i)=>key===null?null:{key,w:i===10?2:1,h:1});
}
function keys(){return [...state.tiles,...state.bank,...state.extra];}
function cells(i,v){
  if(!v||i%5+v.w>5||Math.floor(i/5)+v.h>3)return [];
  return Array.from({length:v.w*v.h},(_,j)=>i+Math.floor(j/v.w)*5+j%v.w);
}
function valid(rows){
  if(!Array.isArray(rows)||rows.length!==15)return false;
  const used=new Set(),names=new Set();
  for(const [i,v] of rows.entries()){
    if(v===null)continue;
    if(![[1,1],[2,1],[3,1],[2,2]].some(([w,h])=>v.w===w&&v.h===h))return false;
    if(!(Number.isInteger(v.key)&&v.key>=0&&v.key<17)&&!Object.keys(widgets).includes(v.key))return false;
    if(names.has(v.key)||!cells(i,v).length)return false;
    names.add(v.key);
    for(const j of cells(i,v)){if(used.has(j))return false;used.add(j);}
  }
  return true;
}
function restore(){
  arr=defaults();
  try{
    const saved=JSON.parse(localStorage.getItem(storage));
    if(valid(saved))arr=saved;
    preference=localStorage.getItem('deck-size')||'';
  }catch{}
}
restore();
function node(tag,cls,text){
  const e=document.createElement(tag);
  e.className=cls;
  if(text!==undefined)e.textContent=text;
  return e;
}
function idFor(key){return 'tile'+key;}
function makeKey(slot,index,v){
  const metric=['volume','load','time'].includes(slot);
  const wrap=node('div','socket');
  const b=node(metric?'div':'button','cap');
  if(index!==undefined){
    wrap.style.gridColumn=(index%5+1)+' / span '+v.w;
    wrap.style.gridRow=(Math.floor(index/5)+1)+' / span '+v.h;
    wrap.dataset.width=v.w;
    b.dataset.pos=index;
  }
  b.id=idFor(slot);
  b.innerHTML='<span class="face"><span class="glyph" aria-hidden="true"></span><span class="label"></span><span class="detail"></span></span>';
  wrap.append(b);
  if(metric){
    b.querySelector('.glyph').id=slot;
    b.querySelector('.glyph').removeAttribute('aria-hidden');
    b.querySelector('.label').textContent={time:'Local time',volume:'Volume',load:'1 min load'}[slot];
  }else if(editing&&index!==undefined){
    b.classList.toggle('selected',index===selected);
    b.draggable=true;
    b.ondragstart=e=>{dragFrom=index;e.dataTransfer.setData('text/plain','Deck');};
    b.ondragend=()=>dragFrom=null;
    b.ondragover=e=>e.preventDefault();
    b.ondrop=e=>{e.preventDefault();if(dragFrom!==null)move(dragFrom,index);dragFrom=null;};
    b.onclick=()=>select(index);
  }else{
    let armed;
    b.onpointerdown=()=>armed=b.dataset.key;
    b.onclick=e=>{
      if(editing||(e.detail&&armed!==b.dataset.key)||b.disabled||b.getAttribute('aria-disabled')==='true')return;
      b.classList.add('pressed');
      setTimeout(()=>b.classList.remove('pressed'),130);
      if(slot==='back')return showPage(preference==='6'?'quick':'desktop');
      if(slot==='watch')return $('watch').showModal();
      if(slot==='btop')return showPage('btop');
      if(slot==='agents')return showPage('plugins');
      if(slot==='mixer')return $('prefs').showModal();
      if(slot==='system')return showPage('plugins');
      if(slot==='calendar'||slot==='clock'){
        $('dateInfo').textContent=new Date().toLocaleString('en-GB',{dateStyle:'full',timeStyle:'short'});
        return $('today').showModal();
      }
      if(['lock','capture','reel'].includes(b.dataset.key))return confirmAction(b);
      pendingKey=b;
      tap(b.dataset.key);
    };
  }
  return wrap;
}
function confirmAction(b){
  const key=b.dataset.key,revision=b.dataset.revision;
  const stop=b.getAttribute('aria-pressed')==='true';
  const request=key==='reel'?(stop?'reel.stop':'reel.start'):key;
  const [question,effect]={
    lock:['Lock '+state.host,'This ends sharing for all devices.'],
    capture:['Open Postcard on '+state.host,'Select a region on the host. The image stays there.'],
    'reel.start':['Record with Reel on '+state.host,'Choose a source on the host. Reel uses its audio and webcam settings and keeps recording if Deck disconnects.'],
    'reel.stop':['Stop Reel on '+state.host,'End the current take. Reel saves it on the host.']
  }[request];
  $('question').textContent=question+'?';
  $('effect').textContent=(state.demo?'Simulation only. ':'')+effect;
  $('yes').onclick=()=>{
    $('authorize').close();
    if(!connected||!b.isConnected||b.dataset.key!==key||b.disabled||b.dataset.revision!==revision)
      return say('Desktop changed. Check the host and tap again.');
    pendingKey=b;
    tap(request);
  };
  $('authorize').showModal();$('no').focus();
}
$('no').onclick=()=>$('authorize').close();
function mount(){
  const large=page==='desktop'||editing;
  $('grid').classList.toggle('large',large);
  $('grid').replaceChildren();
  if(large){
    const taken=new Set(arr.flatMap((v,i)=>cells(i,v)));
    arr.forEach((v,i)=>{
      if(v)$('grid').append(makeKey(v.key,i,v));
      else if(!taken.has(i)){
        const wrap=makeKey('blank'+i,i,{w:1,h:1});
        const b=wrap.firstChild;
        b.classList.add('empty');b.textContent='+';
        b.setAttribute('aria-label','Empty position '+(i+1));
        if(!editing){b.onclick=()=>beginEdit(i);b.disabled=!connected;}
        $('grid').append(wrap);
      }
    });
  }else if(page==='quick')$('grid').replaceChildren(...six.map(k=>makeKey(k)));
  $('system').replaceChildren(...(page==='system'?meters.map(k=>makeKey(k)):[]));
  $('board').hidden=!large&&page!=='quick';
  $('panels').hidden=page!=='plugins';
  $('system').hidden=page!=='system';
  $('monitor').hidden=page!=='btop'||editing;
  $('mixer').hidden=editing||page==='btop';
  for(const id of ['catalog','sizes','editTools','editTitle'])$(id).hidden=!editing;
  $('identity').hidden=$('settings').hidden=editing;
  document.body.classList.toggle('editing',editing);
  for(const id of ['desktop','plugins','btop','quick','edit']){
    $(id).setAttribute('aria-pressed',String(id===(editing?'edit':page)));
  }
  mounted=true;
  if(editing)editor();
  tick();
}
function showPage(next){
  if(!connected)return;
  if(editing)finish();
  page=next;
  mount();render();
}
function paint(b,t){
  const id=t.id,space=id.startsWith('ws.'),number=Number(id.slice(3));
  const stamp=JSON.stringify(t)+editing+page;
  if(b.dataset.paint!==stamp){
    b.dataset.paint=stamp;
    b.dataset.key=id;b.dataset.revision=t.revision??'';b.dataset.tone=t.tone||'auto';
    const tile=b.querySelector('.glyph');
    const pictured=space&&number<=5&&page==='desktop';
    b.classList.toggle('pictured',pictured);
    tile.innerHTML=pictured?preview(number):space?workspace(number):id.startsWith('theme.')?palette:
      id==='mute'&&t.active?signs.unmute:signs[id]||'';
    if(id==='reel' && Number.isSafeInteger(t.elapsed) && !editing){
      const clock=node('span','take-clock');
      clock.dataset.base=t.elapsed;
      clock.dataset.sample=performance.now();
      clock.classList.toggle('running',t.running);
      drawTake(clock);
      tile.replaceChildren(clock);
    }
    let label=t.label;
    if(space&&!label.startsWith('Workspace '))label=number+' '+label;
    if(id==='mute'&&label==='Mute'&&t.active)label='Unmute';
    const detail=t.reason||((id==='picker'||id==='reel'||id==='capture')?t.detail:'');
    b.querySelector('.label').textContent=label;
    b.querySelector('.detail').textContent=detail;
    b.classList.toggle('has-detail',!!detail);
    b.classList.toggle('long',label.length>13);
    b.classList.toggle('verbose',label.length>18||detail.length>17);
    if(['window','workspace','focus','reel'].includes(t.group)||id==='mute'||id.startsWith('theme.'))
      b.setAttribute('aria-pressed',String(!!t.active));
    else b.removeAttribute('aria-pressed');
    b.setAttribute('aria-label',[label,t.reason||t.detail].filter(Boolean).join(', '));
    b.title=b.getAttribute('aria-label');
  }
  b.disabled=!connected||(!editing&&!!t.reason);
  b.classList.toggle('pending',!!pending&&pendingKey===b);
  b.setAttribute('aria-disabled',String(b.disabled||(!editing&&(!!pending||state.busy||!ticket))));
}
function render(){
  if(!state||!connected)return;
  for(const id of ['desktop','plugins','quick','edit'])$(id).hidden=!!state.monitorOnly;
  $('switch').hidden=!!state.monitorOnly;
  $('pair').hidden=true;$('tools').hidden=false;$('settings').hidden=editing;$('controls').hidden=false;
  if(!mounted){page=state.monitorOnly?'btop':preference?(preference==='15'?'desktop':'quick'):landscape.matches?'desktop':'quick';mount();}
  $('host').textContent=state.host+(state.demo?' · Demo':'');
  $('machine').textContent=$('host').textContent+' · '+$('status').textContent;
  $('identity').title=$('machine').textContent;
  $('outside').textContent=[state.theme,state.workspace&&'Workspace '+state.workspace].filter(Boolean).join(' · ');
  $('outside').hidden=false;
  const all=keys();
  for(const b of document.querySelectorAll('.socket button')){
    const key=b.id.slice(4);
    if(b.classList.contains('empty')){b.disabled=!connected;continue;}
    if(all[key])paint(b,all[key]);
    else if(key==='back')paint(b,{id:'back',label:'Back'});
    else widget(b,key);
  }
  if(page==='plugins')panels();
  monitorView();
  if(page==='system'){
    $('load').textContent=state.load.toFixed(2);
    $('volume').textContent=state.volume===null?'—':state.volume+'%';
  }
  mixer();tick();
  if(editing)editor();
}
// One range gesture sends a single absolute target. A lost session cancels it.
function range(key,label,min,art){
  const row=node('label','level');
  row.innerHTML=art+'<input type="range" max="100" step="1"><output></output>';
  const input=row.querySelector('input'),out=row.lastChild;
  input.id='level-'+key;input.min=min;input.setAttribute('aria-label',label);
  if(key==='player')row.prepend(node('span','',label));
  $('sliders').append(row);
  let reading=key==='display'?100:null,drag=null;
  function draw(n){
    input.value=n===null?min:n;
    input.style.setProperty('--progress',100*(input.value-min)/(100-min)+'%');
    out.textContent=n===null?'—':n+'%';
    input.setAttribute('aria-valuetext',out.textContent);
  }
  input.onkeydown=input.onpointerdown=()=>{drag={ws,reading};};
  input.onkeyup=()=>{drag=null;draw(reading);};
  input.onpointercancel=()=>{drag=null;draw(reading);};
  input.oninput=()=>draw(+input.value);
  input.onchange=()=>{
    const n=+input.value;
    const allowed=!!drag&&drag.ws===ws&&drag.reading===reading;
    drag=null;
    if(allowed&&reading!==null&&connected&&n!==reading){
      if(key==='display'){
        reading=n;$('controls').style.filter='brightness('+n+'%)';
      }else{pendingKey=null;tap(key+'.'+n);}
    }
    draw(reading);
  };
  input.onpointerup=()=>setTimeout(()=>{drag=null;draw(reading);},0);
  return n=>{
    if(key!=='display')reading=n;
    input.disabled=!connected||reading===null;
    if(input.disabled)drag=null;
    if(!drag)draw(reading);
  };
}
const masterLevel=range('master','Master volume',0,signs.unmute);
const displayLevel=range('display','Deck brightness',30,signs.sun);
const playerLevel=range('player','Player volume',0,signs.unmute);
$('prefs').insertBefore($('level-player').parentNode,$('expand'));
function seconds(n){return Math.floor(n/60)+':'+String(n%60).padStart(2,'0');}
const jump=icon(line('M15 8V21H28M15 20a23 23 0 1 1-3 21')+
  '<text x="33" y="41" font-size="22" font-weight="750" text-anchor="middle">10</text>');
$('rewind').innerHTML=jump;
$('forward').innerHTML=jump.replace('<path ','<path transform="translate(64 0) scale(-1 1)" ');
for(const [id,key] of [['toggle','play'],['rewind','seek.back'],['forward','seek.forward']]){
  $(id).onclick=()=>{pendingKey=null;tap(key);};
}
function mixer(){
  const playing=state.playing==='Playing';
  const timing=state.timing;
  const pos=timing?timing[0]:0;
  const duration=timing?timing[1]:0;
  $('playstate').textContent=playing?'Now playing':state.playing||'Media off';
  $('timing').textContent=timing?seconds(pos)+' / '+seconds(duration):'';
  $('toggle').innerHTML=playing?icon('<path d="M14 10H27V54H14ZM37 10H50V54H37Z"/>'):icon('<path d="M15 9L55 32L15 55Z"/>');
  $('toggle').setAttribute('aria-label',playing?'Pause media':'Play media');
  $('toggle').disabled=!state.playing;
  $('rewind').disabled=!timing||pos<10;
  $('forward').disabled=!timing||pos+10>=duration;
  $('progress').setAttribute('aria-label',timing?'Playback '+seconds(pos)+' of '+seconds(duration):'Position unavailable');
  if($('progress').dataset.time!==String(timing)){
    $('progress').dataset.time=String(timing);
    let bars='';
    for(let j=0;j<60;j++){
      const height=timing?10+(j%5===0?18:j%2?7:2):4;
      const colour=timing && j/60<pos/duration?'#7aa2f7':'#414762';
      bars+='<rect x="'+(j*4)+'" width="2.5" rx="1" y="'+(32-height)/2+'" height="'+height+'" fill="'+colour+'"/>';
    }
    if(timing)bars+='<rect x="'+(238*pos/duration)+'" width="2" height="32" fill="#dde4ff"/>';
    $('progress').innerHTML=bars;
  }
  displayLevel();
  playerLevel(state.player);
  masterLevel(state.volume);
}

const short=n=>n===null?'—':Intl.NumberFormat('en',{notation:'compact',maximumFractionDigits:1}).format(n);
const percent=n=>n===null?'—':n+'%';
function lineRow(name,value){
  const e=node('span','reading');
  e.append(node('span','',name),node('strong','',value));return e;
}
function widget(b,k){
  if(k==='btop')return monitorTile(b);
  b.disabled=!connected;
  const p=state.panels;
  const stamp=JSON.stringify([k,p,state.volume,state.player,editing,connected]);
  if(b.dataset.paint===stamp)return;
  b.dataset.paint=stamp;b.dataset.key=k;
  const face=b.firstChild;
  face.replaceChildren();
  face.className='face widget';
  const label=node('span','widget-title',widgets[k]);
  if(k==='agents'||k==='system'||k==='mixer'){
    const badge=node('span','badge');badge.innerHTML=signs[k];label.prepend(badge);
    face.append(label);
    if(k==='agents'&&p&&p.agents.length){
      for(const a of p.agents.slice(0,2))face.append(lineRow(a.name,a.used===null?short(a.tokens)+' tokens':a.used+'% used'));
    }else if(k==='system'&&p){
      face.append(lineRow('CPU',percent(p.cpu)),lineRow('RAM',percent(p.ram)));
    }else if(k==='mixer'){
      face.append(lineRow('Master',percent(state.volume)),lineRow('Player',percent(state.player)));
    }else face.append(node('span','emptyText',!connected?'Offline':p?'No usage records':'Plugins permission required'));
  }else{
    face.append(node('span','digits'),node('span','label',widgets[k]));
  }
}
function meter(name,n){
  const el=node('div','meter');
  const progress=document.createElement('progress');
  progress.max=100;progress.value=n||0;progress.setAttribute('aria-label',name);
  el.append(lineRow(name,percent(n)),progress);
  return el;
}
function panels(){
  const p=state.panels;
  const stamp=JSON.stringify([p,connected]);
  if($('panels').dataset.paint===stamp)return;
  $('panels').dataset.paint=stamp;
  for(const id of ['providers','resources','inventory'])$(id).replaceChildren();
  $('panels').classList.toggle('restricted',!p);
  if(!connected){$('providers').textContent='Offline';return;}
  if(!p){$('providers').textContent='Pair again with Plugins permission on the host to see usage and system readings.';return;}
  if(!p.agents.length)$('providers').textContent='No supported usage records. Check Agents on the host.';
  for(const a of p.agents){
    const row=node('div','provider');
    const detail=node('div','stats');
    detail.append(lineRow(a.name,short(a.tokens)+' tokens'),node('span','hint',
      (a.prompts===null?'No count':a.prompts+' prompts')+' · '+new Date(a.updated*1000).toTimeString().slice(0,5)));
    row.append(detail,meter('Peak limit used',a.used));$('providers').append(row);
  }
  $('resources').append(meter('CPU',p.cpu),meter('Memory',p.ram),meter('Battery',p.battery));
  if(!p.enabled||!p.enabled.length)$('inventory').textContent=p.enabled?'None enabled':'Shell list unavailable';
  else for(const name of p.enabled){
    const row=node('div','plugin',name);
    const glyph=barMarks.get(name);
    if(glyph){
      const badge=node('span','badge');
      badge.innerHTML=glyph;
      row.classList.add('marked');
      row.prepend(badge);
    }
    $('inventory').append(row);
  }
}
let started=null,held=0;
function elapsed(){return held+(started===null?0:Date.now()-started);}
// Only interpolate a fresh running sample. Never advance a paused or disconnected take.
function drawTake(clock){
  const age=clock.classList.contains('running') ? Math.floor((performance.now()-Number(clock.dataset.sample))/1000) : 0;
  const n=Number(clock.dataset.base)+Math.min(3,age);
  const text=n>=3600?Math.floor(n/3600)+':'+seconds(n%3600).padStart(5,'0'):seconds(n);
  if(clock.textContent!==text)clock.textContent=text;
  clock.classList.toggle('hours',n>=3600);
}
function tick(){
  if(connected)document.querySelectorAll('.take-clock.running').forEach(drawTake);
  const now=new Date();
  if($('time'))$('time').textContent=now.toTimeString().slice(0,5);
  const value=seconds(Math.max(0,Math.floor(elapsed()/1000))).padStart(5,'0');
  $('elapsed').textContent=value;
  for(const [k,t] of [['watch',value+(started===null?' ▶':' ■')],['calendar',now.toLocaleDateString('en-GB',{day:'numeric',month:'short'})],['clock',now.toTimeString().slice(0,5)]]){
    const e=document.querySelector('#tile'+k+' .digits');
    if(e&&e.textContent!==t)e.textContent=t;
  }
}
setInterval(tick,1000);
$('start').onclick=()=>{
  if(started===null)started=Date.now();else{held=elapsed();started=null;}
  $('start').textContent=started===null?'Resume':'Stop';tick();
};
$('zero').onclick=()=>{started=null;held=0;$('start').textContent='Start';tick();};
$('closeWatch').onclick=()=>$('watch').close();

// The browser saves slot numbers and sizes only. The host owns every action.
function beginEdit(i=10){
  if(!connected)return;
  if(!editing){historyList=[];editing=true;page='desktop';$('search').value='';}
  selected=i;mount();render();
}
function finish(){
  if(!editing)return;
  try{localStorage.setItem(storage,JSON.stringify(arr));localStorage.setItem('deck-size','15');}
  catch{say('Layout will last for this tab only.');}
  preference='15';editing=false;page='desktop';mount();render();
}
function change(rows,i){
  if(!valid(rows)){say('Clear space first or choose a smaller panel.');return;}
  historyList.push([arr,selected]);
  if(historyList.length>40)historyList.shift();
  arr=rows;selected=i;mount();render();
}
function move(i,j){
  if(i===j)return;
  const rows=arr.slice();[rows[i],rows[j]]=[rows[j],rows[i]];
  change(rows,j);
}
function select(i){
  selected=i;
  for(const b of document.querySelectorAll('#grid button'))b.classList.toggle('selected',Number(b.dataset.pos)===i);
  editor();
}
function add(key){
  const old=arr.findIndex(v=>v&&v.key===key);
  if(old>=0)return move(old,selected);
  const rows=arr.slice();
  rows[selected]={key,w:1,h:1};
  change(rows,selected);
}
function resize(w,h){
  if(!arr[selected])return;
  const target={...arr[selected],w,h};
  for(let origin=selected;origin>=0;origin--){
    if(!cells(origin,target).includes(selected)||(origin!==selected&&arr[origin]))continue;
    const rows=arr.slice();
    rows[selected]=null;rows[origin]=target;
    if(valid(rows))return change(rows,origin);
  }
  say('Remove adjacent keys to make room.');
}
for(const [w,h] of [[1,1],[2,1],[3,1],[2,2]]){
  const b=node('button','',w+' × '+h);b.onclick=()=>resize(w,h);b.dataset.size=w+','+h;
  $('formats').append(b);
}
$('remove').innerHTML=signs.trash;
function editor(){
  const v=arr[selected];
  $('undo').disabled=!historyList.length;
  $('remove').disabled=!v;
  for(const b of $('formats').children){
    b.disabled=!v;
    b.setAttribute('aria-pressed',String(!!v&&b.dataset.size===v.w+','+v.h));
  }
  const all=keys(),query=$('search').value.toLowerCase();
  const stamp=JSON.stringify([all.map(t=>[t.id,t.label]),query,arr,selected]);
  if($('choices').dataset.paint===stamp)return;
  $('choices').dataset.paint=stamp;
  $('choices').replaceChildren();
  for(const key of [...Object.keys(widgets),...all.keys()]){
    const t=all[key],name=t?t.label:widgets[key];
    if(!name.toLowerCase().includes(query))continue;
    const pos=arr.findIndex(x=>x&&x.key===key);
    const b=node('button','choice');
    const badge=node('span','badge');
    badge.innerHTML=t?(t.id.startsWith('ws.')?workspace(Number(t.id.slice(3))):signs[t.id]||palette):signs[key];
    b.append(badge,node('span','',name),node('span','insert',pos===selected?'✓':pos===-1?'+':'⇄'));
    b.setAttribute('aria-label',(pos===selected?'Selected ':pos===-1?'Add ':'Move ')+name);
    b.onclick=()=>add(key);$('choices').append(b);
  }
  if(!$('choices').childElementCount)$('choices').textContent='No matches';
}
$('edit').onclick=()=>beginEdit(arr[10]?10:arr.findIndex(Boolean)>=0?arr.findIndex(Boolean):0);
$('remove').onclick=()=>{const rows=arr.slice();rows[selected]=null;change(rows,selected);};
$('undo').onclick=()=>{if(historyList.length){[arr,selected]=historyList.pop();mount();render();}};
$('done').onclick=finish;
$('search').oninput=editor;
$('defaults').onclick=()=>change(defaults(),10);
function choosePage(id){
  if(editing)finish();
  preference=id==='desktop'?'15':'6';
  try{localStorage.setItem('deck-size',preference);}catch{}
  showPage(id);
}
$('desktop').onclick=()=>choosePage('desktop');
$('quick').onclick=()=>choosePage('quick');
$('plugins').onclick=()=>showPage('plugins');
$('switch').onclick=()=>{$('prefs').close();showPage('system');};
landscape.addEventListener('change',()=>{
  if(connected&&!preference&&!editing&&['desktop','quick'].includes(page))showPage(landscape.matches?'desktop':'quick');
});
$('expand').onclick=async()=>{
  try{
    if(document.fullscreenElement)await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  }catch{say('Full screen unavailable in this browser.');}
};
document.addEventListener('fullscreenchange',()=>{
  $('expand').textContent=document.fullscreenElement?'Exit full screen':'Full screen';
});
document.addEventListener('keydown',e=>{
  if(e.key!=='Escape'||state?.monitorOnly||document.querySelector('dialog[open]'))return;
  if(editing){restore();editing=false;showPage('desktop');}
  else if(page==='system'||page==='plugins'||page==='btop')showPage(preference==='6'?'quick':'desktop');
});
$('settings').onclick=()=>{
  $('machine').textContent=$('host').textContent+' · '+$('status').textContent;
  $('identity').title=$('machine').textContent;
  $('prefs').showModal();
};
$('dismiss').onclick=()=>$('prefs').close();
$('leave').onclick=()=>{
  stopped=!stopped;
  $('leave').textContent=stopped?'Reconnect':'Disconnect';
  $('prefs').close();
  if(stopped)reset('Offline');else connect();
};
for(const key of [...'123456789','Clear','0','⌫']){
  const b=document.createElement('button');
  b.type='button';
  b.textContent=key;
  if(key==='⌫') b.setAttribute('aria-label','Delete digit');
  b.onclick=()=>{
    const field=$('code');
    if(field.disabled) return;
    field.value=key==='Clear'?'':key==='⌫'?field.value.slice(0,-1):(field.value+key).slice(0,8);
  };
  $('digits').append(b);
}
document.querySelector('#pair form').onsubmit=async event=>{
  event.preventDefault();
  const button=event.target.querySelector('[type=submit]');
  if(button.disabled) return;
  button.disabled=$('code').disabled=true;
  const body=JSON.stringify({name:$('name').value.trim(),code:$('code').value});
  $('code').value='';
  const abort=new AbortController();
  const deadline=setTimeout(()=>abort.abort(),5000);
  try{
    const result=await fetch('/pair',{method:'POST',redirect:'error',signal:abort.signal,
      headers:{'Content-Type':'application/json','X-Deck':'1'},body});
    if(result.ok){$('pair').hidden=true;stopped=false;connect();}
    else say(result.status===429?'Too many attempts. Wait one minute.':'Check the name and request a fresh code.');
  }catch{say('Cannot reach the host.');}
  finally{clearTimeout(deadline);button.disabled=$('code').disabled=false;}
};
window.addEventListener('offline',offline);
window.addEventListener('online',()=>{if(!stopped)connect();});
document.addEventListener('visibilitychange',()=>{if(!stopped)document.hidden?offline():connect();});
window.addEventListener('pagehide',()=>reset('Offline'));
window.addEventListener('pageshow',e=>{if(e.persisted && !stopped)connect();});
setInterval(()=>{if(ws && Date.now()-received>3200)offline();},500);
// Subscribe only on a visible monitor page or pinned monitor widget.
let subscribed=false,series=[],lastReading=null,sortField=2,lastSeen=0;
function resetMonitor(){
  subscribed=false;
  lastReading=null;series=[];lastSeen=0;
  $('monitorBlocks').hidden=true;
  $('sampleStatus').textContent='Offline';
  $('apps').replaceChildren();
  $('threads').replaceChildren();
  if(state)delete state.monitor;
  if($('tilebtop'))monitorTile($('tilebtop'));
}
function monitorTile(b){
  const m=state.monitor;
  b.disabled=!connected;
  b.dataset.key='btop';
  const stamp=JSON.stringify([m?.cpu,m?.ram,connected,!!m]);
  if(stamp===b.dataset.paint)return;
  b.dataset.paint=stamp;
  const face=b.firstChild;
  face.className='face widget';
  const label=node('span','widget-title','btop');
  const badge=node('span','badge');badge.innerHTML=signs.btop;label.prepend(badge);
  face.replaceChildren(label);
  if(!connected||!m?.ram){
    face.append(node('span','emptyText',!connected?'Offline':m?'Reading host…':'btop permission required'));
    return;
  }
  face.append(lineRow('CPU',percent(m.cpu)),lineRow('RAM',percent(Math.round(m.ram[0]*100/m.ram[1]))));
}
function monitorView(){
  const m=state.monitor;
  const open=page==='btop'&&!editing;
  const need=!!m&&(open||(!editing&&!!$('tilebtop')));
  if(need!==subscribed&&ws?.readyState===1){
    subscribed=need;
    ws.send(JSON.stringify({monitor:need}));
    if(!need){series=[];lastReading=null;lastSeen=0;}
  }
  if(!open){lastReading=null;return;}
  const ok=m?.ram&&m?.net;
  $('monitorBlocks').hidden=!ok;
  $('source').textContent=m?.native?'btop ++':state.demo&&m?.history?'btop · Demo':ok?'Linux monitor':'btop';
  if(!ok){
    $('upTime').textContent='';
    $('sampleStatus').textContent=!m?'Pair with btop permission on the host':m.at?'Host readings unavailable':'Reading host…';
    return;
  }
  if(lastReading!==m.at){
    lastReading=m.at;lastSeen=performance.now();
    if(m.history)series=m.history;
    else series=[...series,[m.cpu,...m.net]].slice(-60);
    drawMonitor(m);
  }
  const stale=performance.now()-lastSeen>4100;
  $('monitor').classList.toggle('stale',stale);
  $('sampleStatus').textContent=stale?'Readings delayed':m.native?'Live · 1s':m.history?'Simulated · 1s':'Linux counters · 1s';
}
function size(bytes){
  if(bytes===null)return '—';
  let n=bytes,i=0;
  while(n>=1024&&i<4){n/=1024;i++;}
  return n.toFixed(i&&n<100?1:0)+' '+['B','KiB','MiB','GiB','TiB'][i];
}
// Left-pad short histories with empty space. Missing readings never draw zero.
function curve(values,ceiling,id,color,base,height){
  let markup='<defs><linearGradient id="'+id+'" x2="0" y2="1"><stop stop-color="'+color+'" stop-opacity=".48"/><stop offset="1" stop-color="'+color+'" stop-opacity=".04"/></linearGradient></defs>';
  let points=[];
  function draw(){
    if(!points.length)return;
    const d='M'+points.join(' L');
    markup+='<path d="'+d+' V'+base+' H'+points[0][0]+' Z" fill="url(#'+id+')"/>'+
      '<path d="'+d+'" fill="none" stroke="'+color+'" vector-effect="non-scaling-stroke" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>';
    points=[];
  }
  values.forEach((v,i)=>{
    if(v===null)return draw();
    const x=values.length===1?599:i*599/(values.length-1);
    points.push([+x.toFixed(1),+(base-height*v/ceiling).toFixed(1)]);
  });
  draw();return markup;
}
function drawApps(m){
  const rows=[...m.groups].sort((a,b)=>(b[sortField]||0)-(a[sortField]||0));
  const list=$('apps'),top=list.scrollTop;
  list.replaceChildren();
  for(const [name,count,cpu,rss] of rows){
    const row=node('div','gRow');
    row.append(node('span','',name),node('span','',count),node('span','',cpu===null?'—':cpu.toFixed(1)+'%'),node('span','',size(rss)));
    list.append(row);
  }
  if(!rows.length)list.textContent='No visible user processes';
  list.scrollTop=top;
  for(const [id,n,title] of [['sortCpu',2,'CPU'],['sortRam',3,'RAM']]){
    $(id).textContent=title+(n===sortField?' ↓':'');
    $(id).setAttribute('aria-pressed',String(n===sortField));
  }
}
function drawMonitor(m){
  $('upTime').textContent='up '+Math.floor(m.uptime/3600)+'h '+Math.floor(m.uptime/60%60)+'m';
  $('cpuTotal').textContent=percent(m.cpu);
  $('loads').textContent='Load  '+m.load.map(v=>v.toFixed(2)).join('  ');
  $('age').textContent=series.length>1?(series.length-1)+'s ago':'Collecting';
  $('cpuPlot').innerHTML=curve(series.map(v=>v[0]),100,'cpuFill','#7aa2f7',139,137);
  const cores=$('threads'),offset=cores.scrollTop;
  cores.replaceChildren();
  m.cores.forEach((v,i)=>{
    const row=node('div','core');
    const level=node('span','bar');level.style.setProperty('--n',(v||0)+'%');
    row.append(node('span','','C'+String(i).padStart(2,'0')),level,node('b','',percent(v)));
    cores.append(row);
  });
  cores.scrollTop=offset;
  const cap=$('capacities');cap.replaceChildren();
  for(const [key,title] of [['ram','RAM'],['swap','Swap'],['disk','Disk']]){
    const [value,total]=m[key];
    const item=node('div','capacity');
    const level=node('div','bar');
    level.style.setProperty('--n', (total?100*value/total:0)+'%');
    item.append(lineRow(title,total?size(value)+' / '+size(total):'Off'),level);
    cap.append(item);
  }
  $('incoming').textContent='↓ '+size(m.net[0])+'/s';
  $('outgoing').textContent='↑ '+size(m.net[1])+'/s';
  const peak=Math.max(1,...series.flatMap(s=>s.slice(1)));
  $('netPlot').innerHTML=curve(series.map(v=>v[1]),peak,'rxFill','#73daca',74,72)+
    curve(series.map(v=>v[2]),peak,'txFill','#bb9af7',77,-61);
  drawApps(m);
}
$('sortCpu').onclick=()=>{sortField=2;drawApps(state.monitor);};
$('sortRam').onclick=()=>{sortField=3;drawApps(state.monitor);};
$('maximise').innerHTML=signs.fullscreen;
$('maximise').onclick=()=>$('expand').click();
$('btop').onclick=$('openMonitor').onclick=()=>showPage('btop');

connect();
