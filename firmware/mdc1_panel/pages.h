// Made by tools/make_pages.py from web_src/page_*.html: change those, not this.
#pragma once
namespace pages {
static const char PADS[] PROGMEM = R"PGPADS(<!doctype html><html lang=en><meta charset=utf-8>
<!-- The page /pads of the Rosetta JV (Roland M-DC1): 16 pads, pad 1 bottom left like on an Akai. A pad is a note on one of the unit's
 8 parts; several fingers at once. Where the finger lands on the pad sets how hard it hits (top = hard) when TOUCH is on.
 HOLD = a pad stays down until it is hit again. The notes go out as 3 MIDI bytes over the socket on port 81; the low 3 bits of the
 status byte are the PART (0-7), the panel puts the note on the channel that part listens to. Nothing is kept in the unit. -->
<meta name=viewport content="width=device-width,initial-scale=1,user-scalable=no,viewport-fit=cover"><meta name=theme-color content="#1b1d21"><title>Rosetta JV pads</title>
<style>*{box-sizing:border-box;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none;-webkit-tap-highlight-color:transparent}
body{margin:0 auto;padding:12px 12px 40px;background:#1b1d21;color:#f2f4f6;font:500 15px/1.35 "Helvetica Neue",Arial,sans-serif;max-width:560px;overscroll-behavior:none}
header{display:flex;align-items:baseline;gap:12px;border-bottom:1px solid #fff;margin-bottom:8px}
h1{font-size:20px;margin:0;letter-spacing:2px;font-style:italic}header b{font-size:15px;letter-spacing:5px;color:#2A8CFF}
header a{margin-left:auto;padding:10px 0;color:#d5dade;letter-spacing:1px}
fieldset{border:1px solid #fff;border-radius:3px;margin:0 0 10px;padding:4px 10px 10px;min-width:0}
legend{padding:0 6px;font-size:12px;font-weight:700;letter-spacing:2px;color:#fff}
button{font:inherit;font-weight:700;color:inherit;border:1px solid #747b83;border-radius:3px;background:#272a2f;padding:10px 4px;min-height:46px;letter-spacing:.5px}
button:disabled{opacity:.4}#gf button{font-size:12px;min-height:56px;touch-action:none}button.l{background:#2A8CFF;border-color:#2A8CFF;color:#030b16}button:focus-visible{outline:2px solid #fff;outline-offset:2px}
.row{display:grid;gap:6px;margin-bottom:8px}.r8{grid-template-columns:repeat(8,1fr);gap:4px}.r4{grid-template-columns:repeat(4,1fr)}.r2{grid-template-columns:1fr 1fr}.r5{grid-template-columns:1fr 1fr 2fr 1fr 1fr}
#pads{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:4px 0 10px;touch-action:none}
#pads div{position:relative;aspect-ratio:1;border-radius:6px;border:1px solid #5d646c;background:linear-gradient(#3a3e45,#24272c);box-shadow:inset 0 1px 0 #ffffff2e,0 2px 0 #000;touch-action:none;overflow:hidden}
#pads div.d{background:linear-gradient(#58b0ff,#2A8CFF);border-color:#bfe0ff;box-shadow:0 0 14px #2A8CFF}
#pads div b{position:absolute;left:8px;top:6px;font-size:13px;color:#aeb5bd}#pads div i{position:absolute;right:8px;bottom:6px;font:700 17px "Helvetica Neue",Arial,sans-serif;color:#fff}
#pads div.d b,#pads div.d i{color:#030b16}
#lcd{background:#06182b;border:1px solid #2A8CFF;border-radius:3px;color:#7fc0ff;font:700 14px/46px ui-monospace,Menlo,Consolas,monospace;text-align:center;white-space:nowrap;overflow:hidden}
.f{display:grid;grid-template-columns:86px 1fr 58px;gap:8px;align-items:center;min-height:40px;font-variant:small-caps;letter-spacing:.5px}
.f output{text-align:right;font-variant:normal;color:#2A8CFF;font-weight:700}input[type=range]{width:100%;accent-color:#2A8CFF}
#say{color:#c3c9cf;min-height:22px;margin:4px 0 8px}#say.bad{color:#ff9b8a}p small{color:#c3c9cf;font-size:13px}
</style>
<header><h1>ROSETTA JV</h1><b>PADS</b><a href="/">&lsaquo; back</a></header>
<p id=say role=status>Not connected yet.</p>
<div id=pads role=group aria-label="Sixteen pads, pad 1 bottom left"></div>
<div class="row r4"><button id=hold aria-pressed=false>HOLD</button><button id=touch aria-pressed=false>TOUCH</button><button id=hush style="grid-column:span 2">ALL QUIET</button></div>
<fieldset><legend>PART</legend><div class="row r8" id=pb role=group aria-label="Which of the eight parts the pads play" style="margin:0"></div></fieldset>
<fieldset><legend>SAMPLE</legend><div class="row r2" style="margin:0"><button id=chops aria-pressed=false>CHOPS</button><button id=pitch aria-pressed=false>PITCH</button></div></fieldset>
<fieldset id=gf><legend>GRAIN FX</legend><div class="row r5" style="grid-template-columns:repeat(5,1fr);margin:0"><button id=g1>STUTTER</button><button id=g2>LONG STUT</button><button id=g3>FREEZE</button><button id=g4>BACK</button><button id=g5>MIX</button></div><p style="margin:6px 0 0"><small id=gs>Hold a button while a pad sounds. With HOLD on it stays until you hit it again.</small></p></fieldset>
<fieldset><legend>NOTES</legend>
 <div class="row r5"><button id=o1 aria-label="An octave down">&minus;12</button><button id=s1 aria-label="A semitone down">&minus;1</button><div id=lcd aria-live=polite></div><button id=s2 aria-label="A semitone up">+1</button><button id=o2 aria-label="An octave up">+12</button></div>
 <div class="row r4" id=sc role=group aria-label="Scale of the pads" style="margin:0"></div></fieldset>
<fieldset><legend>HIT</legend>
 <div class=f><span>Hard</span><input type=range id=vel min=1 max=127 aria-label="How hard a pad hits when TOUCH is off, and at the top of a pad when it is on"><output id=velo></output></div></fieldset>
<p><small>Pad 1 is bottom left. A pad plays one note on the PART you picked: the sound is whatever that part holds, a Roland patch or one of your own samples.
 SAMPLE (part 3, with one of your own samples loaded): CHOPS = each pad starts the sample at its own point, at its own pitch, and plays on while you hold it; PITCH = the whole sample at 16 pitches, pad 9 is its own.
 TOUCH on: hit a pad near its top for a hard hit, near its bottom for a soft one. HOLD: a pad stays down until you hit it again. The sample engine plays up to 6 notes at once.</small></p>
<script>
const $=id=>document.getElementById(id),NN=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'],name=n=>NN[n%12]+(Math.floor(n/12)-1);
const SC={CHROMATIC:[0,1,2,3,4,5,6,7,8,9,10,11],MAJOR:[0,2,4,5,7,9,11],MINOR:[0,2,3,5,7,8,10],PENTA:[0,3,5,7,10]};
let S={part:2,base:48,scale:'CHROMATIC',vel:110,touch:1,hold:0};
try{const o=JSON.parse(localStorage.getItem('jv_pads'));if(o&&typeof o=='object')for(const k in S)if(typeof o[k]==typeof S[k])S[k]=o[k]}catch(e){}
if(!SC[S.scale])S.scale='CHROMATIC';S.part=Math.max(0,Math.min(7,S.part|0));S.base=Math.max(0,Math.min(108,S.base|0));S.vel=Math.max(1,Math.min(127,S.vel|0));
const keep=()=>{try{localStorage.setItem('jv_pads',JSON.stringify(S))}catch(e){}};
function say(t,bad){$('say').textContent=t;$('say').className=bad?'bad':''}
// ---- the unit's socket: MIDI bytes as they are, 3 at a time
let ws,up=0;
(function go(){if(!location.hostname)return say('Opened as a file: there is no unit to play.',1);
 try{ws=new WebSocket('ws://'+location.hostname+':81/');ws.binaryType='arraybuffer';ws.onopen=()=>{up=1;say('Connected. Hit a pad.');ws.send('grain off')};ws.onmessage=e=>{if(typeof e.data=='string'&&e.data.startsWith('grain '))grains(+e.data.split(' ')[1])};
  ws.onclose=()=>{up=0;for(const i in on)lamp(i,0);on={};say('Not connected to the unit. Trying again.',1);setTimeout(go,1500)}}catch(e){}})();
const tx=(a,b,c)=>{if(ws&&ws.readyState==1)ws.send(new Uint8Array([a,b,c]))};
// ---- the pads. on[i] = the note and part that went out for pad i, so it is let go on the same ones whatever changed since
let on={};const fingers={};
const note=i=>{const s=SC[S.scale];return Math.min(127,S.base+12*Math.floor(i/s.length)+s[i%s.length])};
const pad=[];
for(let r=3;r>=0;r--)for(let c=0;c<4;c++){const i=r*4+c,d=document.createElement('div');d.innerHTML='<b>'+(i+1)+'</b><i></i>';d.setAttribute('role','button');d.setAttribute('aria-label','Pad '+(i+1));
 d.onpointerdown=e=>{e.preventDefault();try{d.setPointerCapture(e.pointerId)}catch(x){}
  if(S.hold&&on[i]){off(i);return}if(on[i])return;
  const b=d.getBoundingClientRect(),h=Math.max(0,Math.min(1,1-(e.clientY-b.top)/b.height)),v=S.touch?Math.max(1,Math.round(S.vel*(.3+.7*h))):S.vel;
  hit(i,v);if(!S.hold)fingers[e.pointerId]=i};
 d.onpointerup=d.onpointercancel=e=>{const k=fingers[e.pointerId];if(k!==undefined){delete fingers[e.pointerId];off(k)}};
 d.oncontextmenu=e=>e.preventDefault();pad[i]=d;$('pads').appendChild(d)}
function lamp(i,l){pad[i].classList.toggle('d',!!l)}
function hit(i,v){const n=note(i);on[i]={n,p:S.part};tx(0x90|S.part,n,v);lamp(i,1);$('lcd').textContent='P'+(i+1)+' '+name(n)+' '+v}
function off(i){const o=on[i];if(!o)return;delete on[i];tx(0x80|o.p,o.n,0);lamp(i,0)}
function quiet(all){for(const i in on)off(i);for(const k in fingers)delete fingers[k];if(all)tx(0xB0|S.part,123,0)}
// ---- grain effects: the order of the sample's grains, changed in the unit while it plays
let gn=-1,gl=0;const GX=[['g1','stutter 2'],['g2','stutter 5'],['g3','stutter 1'],['g4','back'],['g5','mix']];
function grains(n){if(n==gn)return;gn=n;for(const[i]of GX)$(i).disabled=!n;$("gs").textContent=n?'Hold a button while a pad sounds. With HOLD on it stays until you hit it again.':'The sample in the unit has no grains. Load one made with grains.'}
function gfx(i){if(ws&&ws.readyState==1)ws.send('grain '+(i<0?'off':GX[i][1]));GX.forEach(([id],k)=>$(id).classList.toggle('l',k==i));gl=i+1}
GX.forEach(([id],i)=>{const b=$(id);b.onpointerdown=e=>{e.preventDefault();try{b.setPointerCapture(e.pointerId)}catch(x){}if(b.disabled)return;gfx(S.hold&&gl==i+1?-1:i)};b.onpointerup=b.onpointercancel=()=>{if(!S.hold&&gl==i+1)gfx(-1)};b.oncontextmenu=e=>e.preventDefault()});
// ---- what the pads play
function show(){for(let i=0;i<16;i++)pad[i].lastChild.textContent=name(note(i));const ch=S.scale=='CHROMATIC'&&S.part==2,m=ch&&S.base==36?'chops':ch&&S.base==52?'pitch':'';$('lcd').textContent=(m=='chops'?'CHOPS ':'')+name(note(0))+' .. '+name(note(15));
 for(const id of['chops','pitch']){$(id).classList.toggle('l',m==id);$(id).setAttribute('aria-pressed',m==id)}
 parts.forEach((b,i)=>{b.classList.toggle('l',i==S.part);b.setAttribute('aria-pressed',i==S.part)});scales.forEach(b=>{b.classList.toggle('l',b.textContent==S.scale);b.setAttribute('aria-pressed',b.textContent==S.scale)});
 for(const[k,id]of[['hold','hold'],['touch','touch']]){$(id).classList.toggle('l',!!S[k]);$(id).setAttribute('aria-pressed',!!S[k])}
 $('vel').value=S.vel;$('velo').textContent=S.vel;keep()}
const parts=[...Array(8)].map((_,i)=>{const b=document.createElement('button');b.textContent=i+1;b.onclick=()=>{quiet(1);S.part=i;show()};$('pb').appendChild(b);return b});
const scales=Object.keys(SC).map(k=>{const b=document.createElement('button');b.textContent=k;b.onclick=()=>{quiet();S.scale=k;show()};$('sc').appendChild(b);return b});
const move=d=>()=>{quiet();S.base=Math.max(0,Math.min(108,S.base+d));show()};
$('o1').onclick=move(-12);$('s1').onclick=move(-1);$('s2').onclick=move(1);$('o2').onclick=move(12);
const mode=b=>()=>{quiet(1);S.part=2;S.scale='CHROMATIC';S.base=b;show()};$('chops').onclick=mode(36);$('pitch').onclick=mode(52);
$('hold').onclick=()=>{quiet();if(gl)gfx(-1);S.hold=S.hold?0:1;show()};$('touch').onclick=()=>{S.touch=S.touch?0:1;show()};
$('hush').onclick=()=>{quiet(1);say(up?'All quiet.':'Not connected to the unit.',!up)};
$('vel').oninput=e=>{S.vel=+e.target.value;$('velo').textContent=S.vel;keep()};
document.addEventListener('visibilitychange',()=>{if(document.hidden)quiet(1)});addEventListener('pagehide',()=>quiet(1));
show();
</script>
)PGPADS";
static const char SPACE[] PROGMEM = R"PGSPACE(<!doctype html><html lang=en><meta charset=utf-8>
<!-- The page /space of the Rosetta JV (Roland M-DC1): you in the middle of a circle, the unit's 8 parts (MIDI channels 1-8) around you.
 Drag them; each call is a note, and right before it the page sends CC 10 (pan) and CC 7 (volume) on that part's channel. Distance = velocity
 and volume. REC + drag = that part walks the same way again and again; four scenes are kept on the phone. Timing runs on the phone.
 MIDI goes out as 3 bytes over the socket on port 81; the room (the unit's reverb) goes out as Roland DT1 SysEx through POST /sx. -->
<meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name=theme-color content="#1b1d21"><title>Rosetta JV space</title>
<style>*{box-sizing:border-box;-webkit-user-select:none;user-select:none;-webkit-tap-highlight-color:transparent}
body{margin:0 auto;padding:12px 12px 60px;background:#1b1d21;color:#f2f4f6;font:500 15px/1.35 "Helvetica Neue",Arial,sans-serif;max-width:560px}
header{display:flex;align-items:baseline;gap:12px;border-bottom:1px solid #fff;margin-bottom:8px}
h1{font-size:20px;margin:0;letter-spacing:2px;font-style:italic}header b{font-size:15px;letter-spacing:5px;color:#2A8CFF}
header a{margin-left:auto;padding:10px 0;color:#d5dade;letter-spacing:1px}
fieldset{border:1px solid #fff;border-radius:3px;margin:0 0 10px;padding:4px 10px 10px;min-width:0}
legend{padding:0 6px;font-size:12px;font-weight:700;letter-spacing:2px;color:#fff}
button,select{font:inherit;font-weight:700;color:inherit;border:1px solid #747b83;border-radius:3px;background:#272a2f;padding:10px 6px;min-height:46px;letter-spacing:.5px}
select{width:100%}button.l{background:#2A8CFF;border-color:#2A8CFF;color:#030b16}button.rec.l{background:#e0483a;border-color:#e0483a;color:#fff}button:disabled{opacity:.4}
button:focus-visible,select:focus-visible{outline:2px solid #fff;outline-offset:2px}
.row{display:grid;gap:6px;margin-bottom:8px}.r8{grid-template-columns:repeat(8,1fr);gap:4px;margin:0}.r4{grid-template-columns:repeat(4,1fr)}.r3{grid-template-columns:repeat(3,1fr)}.r2{grid-template-columns:1fr 1fr}
#pb button{font-size:24px;line-height:1.1;padding:4px 0;opacity:.5}#pb button.o{opacity:1;box-shadow:inset 0 -3px 0 currentColor}#pb button.s{border-color:#fff;background:#3b4047}
#pb small{display:block;font-size:10px;letter-spacing:.5px;color:#d5dade}
#sp{display:block;width:100%;aspect-ratio:1;border-radius:50%;touch-action:none;background:radial-gradient(circle,#0d2440 0,#081627 62%,#050c16 100%);margin:4px 0 10px}
.f{display:grid;grid-template-columns:86px 1fr 58px;gap:8px;align-items:center;min-height:40px;font-variant:small-caps;letter-spacing:.5px}
.f output{text-align:right;font-variant:normal;color:#2A8CFF;font-weight:700}input[type=range]{width:100%;accent-color:#2A8CFF}
#say{color:#c3c9cf;min-height:22px;margin:4px 0 8px}#say.bad{color:#ff9b8a}p small{color:#c3c9cf;font-size:13px}
</style>
<header><h1>ROSETTA JV</h1><b>SPACE</b><a href="/">&lsaquo; back</a></header>
<p id=say role=status>Not connected yet.</p>
<fieldset><legend>PARTS</legend><div class="row r8" id=pb role=group aria-label="The eight parts"></div></fieldset>
<canvas id=sp width=600 height=600 aria-label="You in the middle, the eight parts around you. Up is in front of you."></canvas>
<div class="row r3"><button id=go aria-pressed=false>PLAY</button><button id=rec class=rec aria-pressed=false>REC PATH</button><button id=hush>ALL QUIET</button></div>
<div class=f><span>Busy</span><input type=range id=bz min=10 max=300 aria-label="How busy all the parts are"><output id=bzo></output></div>
<fieldset><legend id=et>PART 1</legend>
 <div class=f><span>Note</span><input type=range id=en min=0 max=127 aria-label="Its note"><output id=eno></output></div>
 <div class=f><span>Every</span><input type=range id=eev min=5 max=400 step=5 aria-label="How often it calls"><output id=eevo></output></div>
 <div class=f><span>Random</span><input type=range id=ern min=0 max=100 aria-label="How uneven its timing is"><output id=erno></output></div>
 <div class=f><span>Length</span><input type=range id=eln min=1 max=150 aria-label="How long a note lasts"><output id=elno></output></div>
 <div class=f><span>Vel far</span><input type=range id=elo min=1 max=127 aria-label="Velocity at the edge of the circle"><output id=eloo></output></div>
 <div class=f><span>Vel near</span><input type=range id=ehi min=1 max=127 aria-label="Velocity in the middle"><output id=ehio></output></div>
 <div class="row r4" style="margin:6px 0 0"><button id=eon aria-pressed=false>ON</button><button id=ew aria-pressed=false>WANDER</button><button id=ec>STOP PATH</button><button id=ek>CALL NOW</button></div></fieldset>
<fieldset><legend>ROOM</legend>
 <div class=f><span>Type</span><select id=rt aria-label="Reverb type"></select><span></span></div>
 <div class=f><span>Level</span><input type=range id=rl min=0 max=127 aria-label="Reverb level"><output id=rlo></output></div>
 <div class=f><span>Time</span><input type=range id=rm min=0 max=127 aria-label="Reverb time"><output id=rmo></output></div></fieldset>
<fieldset><legend>SCENES</legend><div class="row r4" id=sc role=group aria-label=Scenes></div>
 <div class="row r2" style="margin:0"><button id=sv>SAVE TO SCENE</button><button id=help>HOW</button></div></fieldset>
<p><small>The unit's eight parts stand around you, part 1 to 8, each on the MIDI channel it listens to (the unit works that out). A part that is ON plays its NOTE now and then: EVERY is the time between two notes,
RANDOM makes that time uneven, LENGTH is how long a note lasts, BUSY speeds all parts up or slows them down. Left and right on the circle is left and right in the sound.
Near the middle a part is loud and plays VEL NEAR, at the edge it is quiet and plays VEL FAR. Up is in front of you; behind you is only a bit quieter, stereo can't do more
(headphones help). A note that still sounds follows its part as it moves. It plays while this page is open and the phone is awake.<br>
ROOM sets the unit's reverb for everything it plays, and stays after you leave. Nothing is sent to the reverb before you touch ROOM or load a scene that has one.
STOP and ALL QUIET put pan in the middle and volume at full on the parts.</small></p>
<script>
const $=i=>document.getElementById(i),R=Math.random,cl=(v,a,b)=>Math.max(a,Math.min(b,v)),
 keep=(k,v)=>{try{if(v===undefined)return localStorage['jv_'+k];localStorage['jv_'+k]=v}catch(e){}},
 json=k=>{try{return JSON.parse(keep(k)||'null')}catch(e){return null}},
 lit=(id,v)=>{$(id).classList.toggle('l',!!v);$(id).setAttribute('aria-pressed',!!v)};
function say(t,bad){$('say').textContent=t;$('say').classList.toggle('bad',!!bad)}
// ---- the unit's socket: MIDI bytes as they are, 3 at a time
let ws,up=0,playing=0;
(function go(){if(!location.hostname)return say('Opened as a file: there is no unit to play.',1);
 try{ws=new WebSocket('ws://'+location.hostname+':81/');ws.binaryType='arraybuffer';ws.onopen=()=>{up=1;say(playing?'Connected. Playing.':'Connected. Press PLAY.')};
  ws.onclose=()=>{up=0;say('Not connected to the unit. Trying again.',1);setTimeout(go,1500)}}catch(e){}})();
const tx=(a,b,c)=>{if(ws&&ws.readyState==1)ws.send(new Uint8Array([a,b,c]))};
// ---- the 8 parts. Part i (0-7) plays on MIDI channel i+1. n = note, ev = time between calls (1/10 s), rn = how uneven that is (%),
// ln = note length (1/10 s), lo/hi = velocity at the edge / in the middle, x y = where it stands (-1..1, up = front), path = [[ms,x,y]...]
const COL=['#2A8CFF','#34D5C4','#6FE06A','#E9D54A','#FF9D3C','#FF6161','#EC6FD9','#AB8FFF'],
 DEF=[[36,200,30,80,50,100,0,-.3],[48,140,35,60,45,100,-.45,-.4],[55,90,45,40,45,105,.5,-.35],[60,70,50,25,40,105,-.75,.1],
  [63,80,50,20,40,105,.75,.05],[67,60,60,15,40,110,-.4,.55],[72,110,70,12,35,110,.4,.6],[75,160,80,10,35,110,0,-.8]]
  .map(([n,ev,rn,ln,lo,hi,x,y])=>({n,ev,rn,ln,lo,hi,x,y,on:1,w:0,path:null})),
 KEYS=['n','ev','rn','ln','lo','hi','x','y','on','w','path'],
 fresh=s=>DEF.map((d,i)=>({...d,...(Array.isArray(s)&&s[i]&&typeof s[i]=='object'?s[i]:{}),t0:0,next:0})),
 slim=()=>A.map(a=>{const o={};for(const k of KEYS)o[k]=a[k];return o}),save=()=>keep('space',JSON.stringify(slim()));
let A=fresh(json('space')),sel=0,on=0,drag=null,busy=cl(+keep('busy')||100,10,300);
const cv=$('sp'),g=cv.getContext('2d'),W=600,C=300,RAD=280,BL='42,140,255';
const xy=e=>{const r=cv.getBoundingClientRect();return[((e.clientX-r.left)/r.width*W-C)/RAD,((e.clientY-r.top)/r.height*W-C)/RAD]};
const clamp=(x,y)=>{const d=Math.hypot(x,y);return d>1?[x/d,y/d]:[x,y]};
// where it is now: its path, if it has one, else where it stands
function at(a,t){if(!a.path||a.path.length<2)return[a.x,a.y];const L=a.path[a.path.length-1][0],u=((t-a.t0)%L+L)%L;let i=1;while(i<a.path.length-1&&a.path[i][0]<u)i++;
 const p=a.path[i-1],q=a.path[i],k=q[0]>p[0]?(u-p[0])/(q[0]-p[0]):0;return[p[1]+(q[1]-p[1])*k,p[2]+(q[2]-p[2])*k]}
// ---- sound: left/right -> CC 10; distance -> CC 7 and velocity; behind -> a bit quieter (CC 7 and velocity only)
const panOf=x=>cl(Math.round(64+63*x),0,127),
 volOf=(x,y)=>{const d=Math.min(1,Math.hypot(x,y));return cl(Math.round(127*(1-.55*d)*(y>0?1-.15*y:1)),0,127)},
 velOf=(a,x,y)=>{const d=Math.min(1,Math.hypot(x,y)),lo=Math.min(a.lo,a.hi),hi=Math.max(a.lo,a.hi);return cl(Math.round((lo+(hi-lo)*(1-d))*(y>0?1-.2*y:1)),1,127)};
function off(a,i){if(a.cur===undefined)return;tx(0x80|i,a.cur,0);clearTimeout(a.ot);a.cur=undefined}
// a call: pan and volume right before the note on that part's channel. One note per part at a time.
function fire(a){const i=A.indexOf(a);if(i<0)return;const now=performance.now(),[x,y]=at(a,now),n=cl(a.n|0,0,127);off(a,i);
 a.sp=panOf(x);a.sv=volOf(x,y);tx(0xB0|i,10,a.sp);tx(0xB0|i,7,a.sv);tx(0x90|i,n,velOf(a,x,y));a.cur=n;a.lit=now;a.tch=1;
 a.ot=setTimeout(()=>off(a,i),Math.max(1,a.ln)*100)}
// a note that still sounds follows its part: the unit moves a held voice with the live pan and volume
function follow(a,i,now){const[x,y]=at(a,now),p=panOf(x),v=volOf(x,y);if(p!=a.sp){tx(0xB0|i,10,p);a.sp=p}if(Math.abs(v-a.sv)>=2){tx(0xB0|i,7,v);a.sv=v}}
let mt=0;
function tick(){const now=performance.now(),slow=now-mt>=50;if(slow)mt=now;
 A.forEach((a,i)=>{if(slow&&a.cur!==undefined)follow(a,i,now);if(!playing||!a.on)return;
  if(a.w&&!a.path&&(!drag||drag.a!==a)){a.dx=(a.dx||0)*.98+(R()-.5)*.0016;a.dy=(a.dy||0)*.98+(R()-.5)*.0016;[a.x,a.y]=clamp(a.x+a.dx,a.y+a.dy)}
  if(!a.next)a.next=now+300+R()*Math.min(a.ev*100,6000)*100/busy;
  if(now>=a.next){fire(a);a.next=now+Math.max(150,a.ev*100*(1+(R()*2-1)*a.rn/125)*100/busy)}});
 draw(now);requestAnimationFrame(tick)}
// ---- the picture: a blue radar, you in the middle (seen from above, nose to the front)
function me(){g.save();g.translate(C,C);g.scale(1.4,1.4);g.lineWidth=2;g.strokeStyle='#fff';g.fillStyle='#0d2440';
 g.beginPath();g.ellipse(0,14,46,17,0,0,7);g.fill();g.stroke();
 for(const s of[-1,1]){g.beginPath();g.ellipse(s*22,0,5,9,0,0,7);g.fill();g.stroke()}
 g.fillStyle='#14335c';g.beginPath();g.ellipse(0,0,19,22,0,0,7);g.fill();g.stroke();
 g.beginPath();g.moveTo(-6,-20);g.lineTo(0,-30);g.lineTo(6,-20);g.stroke();g.restore()}
function draw(now){g.clearRect(0,0,W,W);g.lineWidth=2;g.textAlign='center';
 for(const r of[1/3,2/3,1]){g.strokeStyle='rgba('+BL+','+(r==1?.9:.4)+')';g.beginPath();g.arc(C,C,RAD*r,0,7);g.stroke()}
 g.strokeStyle='rgba('+BL+',.3)';g.beginPath();g.moveTo(C-RAD,C);g.lineTo(C+RAD,C);g.moveTo(C,C-RAD);g.lineTo(C,C+RAD);
 for(let k=0;k<24;k++){const c=Math.cos(k*Math.PI/12),s=Math.sin(k*Math.PI/12),r=RAD-(k%2?8:16);g.moveTo(C+c*r,C+s*r);g.lineTo(C+c*RAD,C+s*RAD)}g.stroke();
 if(playing){const t=now/4000*6.2832;g.fillStyle='rgba('+BL+',.1)';g.beginPath();g.moveTo(C,C);g.arc(C,C,RAD,t-.6,t);g.fill();
  g.strokeStyle='rgba('+BL+',.7)';g.beginPath();g.moveTo(C,C);g.lineTo(C+Math.cos(t)*RAD,C+Math.sin(t)*RAD);g.stroke()}
 g.fillStyle='rgba('+BL+',.85)';g.font='600 18px sans-serif';g.fillText('FRONT',C,46);g.fillTex)PGSPACE"
R"PGSPACE(t('L',42,C-8);g.fillText('R',W-42,C-8);g.fillText('BEHIND',C,W-32);
 me();
 A.forEach((a,i)=>{const[x,y]=at(a,now),px=C+x*RAD,py=C+y*RAD,dim=a.on?1:.35;g.strokeStyle=g.fillStyle=COL[i];
  if(a.path){g.globalAlpha=dim*.4;g.lineWidth=3;g.beginPath();a.path.forEach(([,u,v],j)=>j?g.lineTo(C+u*RAD,C+v*RAD):g.moveTo(C+u*RAD,C+v*RAD));g.stroke()}
  const fl=Math.max(0,1-(now-(a.lit||0))/250);if(fl||a.cur!==undefined){g.globalAlpha=.25+fl*.35;g.beginPath();g.arc(px,py,36+fl*10,0,7);g.fill()}
  g.globalAlpha=dim;g.fillStyle='#07121f';g.lineWidth=3;g.beginPath();g.arc(px,py,27,0,7);g.fill();g.stroke();
  g.fillStyle=COL[i];g.font='700 40px sans-serif';g.fillText(i+1,px,py+14);g.globalAlpha=1;
  if(i==sel){g.strokeStyle='#fff';g.lineWidth=3;g.beginPath();g.arc(px,py,33,0,7);g.stroke()}});
 if(drag&&drag.rec){g.fillStyle='#e0483a';g.beginPath();g.arc(W-30,30,12,0,7);g.fill()}}
// ---- touch: tap a part to pick it, drag to move it (REC: the way you drag is its path)
cv.onpointerdown=e=>{const[x,y]=xy(e),now=performance.now();let hit=-1,best=.14;A.forEach((a,i)=>{const[u,v]=at(a,now),d=Math.hypot(u-x,v-y)-(i==sel?.03:0);if(d<best){best=d;hit=i}});
 if(hit<0)return;sel=hit;const a=A[hit],[u,v]=at(a,now);cv.setPointerCapture(e.pointerId);drag={a,id:e.pointerId,rec:on,t0:now,old:a.path,mv:0,pts:[[0,u,v]]};
 if(on){a.x=u;a.y=v;a.path=null}editor()};
cv.onpointermove=e=>{if(!drag||e.pointerId!==drag.id)return;const a=drag.a,p=drag.pts,[x,y]=clamp(...xy(e)),t=performance.now()-drag.t0;
 if(!drag.mv&&Math.hypot(x-p[0][1],y-p[0][2])<.03)return;drag.mv=1;a.path=null;a.x=x;a.y=y;
 if(drag.rec&&t-p[p.length-1][0]>=30)p.push([Math.round(t),Math.round(x*1e3)/1e3,Math.round(y*1e3)/1e3])};
cv.onpointerup=cv.onpointercancel=e=>{if(!drag||e.pointerId!==drag.id)return;const d=drag,p=d.pts;drag=null;
 if(d.rec){if(p.length>4&&p[p.length-1][0]>400){p.push([p[p.length-1][0]+300,p[0][1],p[0][2]]);d.a.path=p;d.a.t0=performance.now();say('Path kept: it walks that way again and again. REC again for another part.')}
  else d.a.path=d.old}save();editor()};
// ---- the parts' buttons and the editor of the chosen part
const NN=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B'],name=n=>NN[n%12]+(Math.floor(n/12)-1),sec=v=>v/10+' s',
 F=[['en','n',name],['eev','ev',sec],['ern','rn',v=>v+'%'],['eln','ln',sec],['elo','lo',String],['ehi','hi',String]];
const PB=COL.map((c,i)=>{const b=document.createElement('button');b.style.color=c;b.innerHTML=(i+1)+'<small>PART</small>';b.setAttribute('aria-label','Part '+(i+1));
 b.onclick=()=>{sel=i;editor();say('PART '+(i+1)+'.')};$('pb').appendChild(b);return b});
function editor(){const a=A[sel];$('et').textContent='PART '+(sel+1)+(a.path?' (walks its path)':'');$('et').style.color=COL[sel];
 F.forEach(([id,f,fmt])=>{$(id).value=a[f];$(id+'o').value=fmt(a[f])});lit('eon',a.on);$('eon').textContent=a.on?'ON':'OFF';lit('ew',a.w);$('ec').disabled=!a.path;
 PB.forEach((b,i)=>{b.classList.toggle('s',i==sel);b.classList.toggle('o',!!A[i].on)})}
F.forEach(([id,f,fmt])=>$(id).oninput=()=>{const a=A[sel];a[f]=+$(id).value;$(id+'o').value=fmt(a[f]);if(f=='ev')a.next=0;save()});
$('eon').onclick=()=>{const a=A[sel];a.on=a.on?0:1;a.next=0;if(!a.on)off(a,sel);save();editor()};
$('ew').onclick=()=>{const a=A[sel];a.w=a.w?0:1;save();editor()};
$('ec').onclick=()=>{const a=A[sel];[a.x,a.y]=at(a,performance.now());a.path=null;save();editor()};
$('ek').onclick=()=>{fire(A[sel]);say(up?'PART '+(sel+1)+' called.':'Not connected to the unit.',!up)};
function showBusy(){$('bz').value=busy;$('bzo').value=busy+'%'}
$('bz').oninput=()=>{busy=cl(+$('bz').value,10,300);keep('busy',busy);showBusy()};
// ---- the room: the unit's reverb, as Roland DT1 messages through POST /sx. One message per 60 ms at most, one at a time, the last value always.
const RV=['ROOM1','ROOM2','STAGE1','STAGE2','HALL1','HALL2','DELAY','PAN-DELAY'],
 dt1=(a4,v)=>{const b=[0,0,0x10,a4&127,v&127],s=b.reduce((p,q)=>p+q,0);return[0xF0,0x41,0x10,0x46,0x12,...b,(128-s%128)%128,0xF7]},
 hex=b=>b.map(x=>x.toString(16).padStart(2,'0')).join(' '),Q={};
let room=json('room'),roomOn=Array.isArray(room)&&room.length==3?1:0,qt=0,fly=0;if(!roomOn)room=[4,80,70];
function pump(){if(qt||fly)return;const k=Object.keys(Q)[0];if(k===undefined)return;const body=hex(dt1(+k,Q[k]));delete Q[k];qt=setTimeout(()=>{qt=0;pump()},60);
 if(!location.hostname)return;fly=1;let c,t;try{c=new AbortController();t=setTimeout(()=>c.abort(),4000)}catch(e){}
 fetch('/sx?wait=0',{method:'POST',headers:{'Content-Type':'text/plain'},body,signal:c&&c.signal}).then(r=>{if(!r.ok)throw 0}).catch(()=>say('The unit did not take the room setting.',1))
  .then(()=>{clearTimeout(t);fly=0;pump()})}
const sx=(a4,v)=>{Q[a4]=v;pump()},sendRoom=()=>{sx(13,room[0]);sx(14,room[1]);sx(15,room[2])};
RV.forEach((n,i)=>$('rt').add(new Option(n,i)));
function showRoom(){$('rt').value=room[0];$('rl').value=room[1];$('rlo').value=room[1];$('rm').value=room[2];$('rmo').value=room[2]}
function setRoom(i,v){const first=!roomOn;room[i]=cl(v|0,0,i?127:7);roomOn=1;keep('room',JSON.stringify(room));showRoom();first?sendRoom():sx(13+i,room[i])}
$('rt').onchange=()=>{setRoom(0,+$('rt').value);say('Room: '+RV[room[0]]+'.')};$('rl').oninput=()=>setRoom(1,+$('rl').value);$('rm').oninput=()=>setRoom(2,+$('rm').value);
// ---- play, record, quiet
function quiet(every){A.forEach((a,i)=>{off(a,i);if(!every&&!a.tch)return;tx(0xB0|i,123,0);tx(0xB0|i,10,64);tx(0xB0|i,121,0);tx(0xB0|i,7,127);tx(0xE0|i,0,64);a.tch=0;a.sp=a.sv=-9})}
$('go').onclick=()=>{playing=playing?0:1;$('go').textContent=playing?'STOP':'PLAY';lit('go',playing);
 if(!playing){quiet();say('Stopped.')}else{A.forEach(a=>a.next=0);if(roomOn)sendRoom();say(up?'Playing.':'Not connected to the unit yet.',!up)}};
$('rec').onclick=()=>{on=on?0:1;lit('rec',on);say(on?'REC: drag a part the way it should walk, then let go.':'REC off: dragging moves a part and stops its path.')};
$('hush').onclick=()=>{if(playing)$('go').onclick();quiet(1);say('All quiet.')};
// ---- scenes: four on this phone
let scene=cl(+keep('scene')||0,0,3);
const SB=[0,1,2,3].map(s=>{const b=document.createElement('button');b.textContent='SCENE '+(s+1);b.onclick=()=>{scene=s;keep('scene',s);showScene();const o=json('scene'+s);
 if(!o||!Array.isArray(o.A))return say('Scene '+(s+1)+' is empty: set the parts up, then SAVE TO SCENE.');
 quiet();A=fresh(o.A);const now=performance.now();A.forEach(a=>a.t0=now);if(o.busy){busy=cl(+o.busy,10,300);keep('busy',busy);showBusy()}
 if(Array.isArray(o.room)&&o.room.length==3){room=o.room.map((v,i)=>cl(v|0,0,i?127:7));roomOn=1;keep('room',JSON.stringify(room));showRoom();sendRoom()}
 save();editor();say('Scene '+(s+1)+'.')};$('sc').appendChild(b);return b});
function showScene(){SB.forEach((b,i)=>b.classList.toggle('l',i==scene))}
$('sv').onclick=()=>{keep('scene'+scene,JSON.stringify({A:slim(),room:roomOn?room:null,busy}));say('Saved to scene '+(scene+1)+'.')};
$('help').onclick=()=>say('Tap a number to pick a part, drag it on the circle. REC PATH + drag = it walks that way again and again. PLAY starts every part that is ON.');
showScene();showBusy();showRoom();editor();requestAnimationFrame(tick);
</script></html>
)PGSPACE";
static const char TB[] PROGMEM = R"PGTB(<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1,user-scalable=no,viewport-fit=cover"><meta name=theme-color content="#1b1d21">
<meta name=mobile-web-app-capable content=yes><meta name=apple-mobile-web-app-capable content=yes><title>Rosetta JV bass line</title>
<style>
*{box-sizing:border-box;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none;-webkit-tap-highlight-color:transparent}
/* A Roland JV rack of the early 90s: a charcoal panel, fine white and grey print, thin outline boxes, dark knobs with a white line, red lamps, a blue LCD. */
body{--print:#eef0f3;--dim:#aab0b9;--line:#c5cad2;--blue:#2A8CFF;--on:#ff2a2a;--pan:#1b1d21;margin:0;height:100vh;overflow:hidden;background:#0c0d0f;color:var(--print);font:700 9px/1 "Helvetica Neue Condensed","Arial Narrow","Roboto Condensed",Arial,sans-serif;letter-spacing:.3px;touch-action:none;overscroll-behavior:none}
#rig{position:fixed;left:0;top:0;transform-origin:0 0;display:grid;grid-template-rows:28px auto minmax(0,1fr) auto;gap:6px;padding:0 max(10px,env(safe-area-inset-right)) max(7px,env(safe-area-inset-bottom)) max(10px,env(safe-area-inset-left));background:var(--pan)}
#rig.rot{transform:rotate(90deg) translateY(-100%);padding:0 max(10px,env(safe-area-inset-bottom)) max(7px,env(safe-area-inset-left)) max(10px,env(safe-area-inset-top))}
/* the strip with the name: black, a blue line under it */
#strip{display:flex;align-items:center;gap:6px;white-space:nowrap;margin:0 -60px;padding:0 64px;background:#0e0f11;box-shadow:inset 0 -1px 0 var(--blue)}
#name{display:flex;align-items:baseline;gap:7px;margin-right:auto}#name b{font-size:13px;letter-spacing:1.6px;color:#fff}#name i{font-style:normal;font-size:11px;letter-spacing:2px;color:var(--blue)}
#strip a,#strip button{color:var(--print);background:#25282d;font:inherit;text-decoration:none;font-size:9px;letter-spacing:1px;border:1px solid #747a83;padding:0 9px;height:24px;display:flex;align-items:center;justify-content:center;gap:6px;border-radius:2px;touch-action:none}#strip button:active{background:#454a52}#strip button:disabled{opacity:.45}#strip .led{width:14px;height:6px;border-radius:2px}#new{min-width:68px}#clr{min-width:50px}
.n{display:flex;align-items:center;font-size:9px;letter-spacing:1px}.n button{width:28px;padding:0!important;font:700 14px Arial,sans-serif!important}.n span{margin-right:5px;color:var(--dim)}
.n output{width:24px;height:24px;line-height:24px;text-align:center;font-size:14px;letter-spacing:0;background:#07101d;color:var(--blue);box-shadow:inset 0 0 0 1px #000}
.nb #name{flex-direction:column;align-items:flex-start;gap:2px}.nb #name i{font-size:9px}.nb #strip{gap:4px}.nb #strip a,.nb #strip button{padding:0 6px;letter-spacing:.5px}
.sm #strip{gap:3px}.sm #strip a,.sm #strip button{padding:0 4px;letter-spacing:.2px}.sm .n button{width:24px}.sm .n output{width:20px}.sm .n span{margin-right:3px}.sm #new{min-width:56px}.sm #clr{min-width:44px}.xs #name b{font-size:11px;letter-spacing:1px}
[hidden]{display:none!important}
:focus-visible{outline:2px solid var(--blue);outline-offset:1px}
/* the two LCD windows */
canvas{display:block;width:100%;height:100%}.glass{background:#000;padding:4px;border-radius:3px;box-shadow:inset 0 0 0 1px #000,0 0 0 1px #5d626b;min-width:0;min-height:0}
/* knobs in outline boxes, the box's name sits in its bottom line */
#top{display:grid;grid-template-columns:minmax(104px,1.6fr) 46px minmax(0,6fr) minmax(0,2.2fr);gap:8px;height:80px}
.box{position:relative;display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);border:1px solid var(--line);border-radius:3px;padding-top:4px}
.box>em{position:absolute;left:8px;bottom:-.55em;padding:0 5px;background:var(--pan);color:var(--dim);font-style:normal;letter-spacing:1.5px}
.k{display:flex;flex-direction:column;align-items:center;gap:1px;cursor:ns-resize;touch-action:none;min-width:0}.k span{white-space:nowrap}.k.d span{color:var(--blue)}
.k div{position:relative;width:62px;height:62px;display:grid;place-items:center}.k svg{position:absolute;left:0;top:0;width:100%;height:100%;stroke:var(--dim);stroke-width:1.1}
.k i{width:38px;height:38px;border-radius:50%;background:radial-gradient(#2a2d32,#08090a);background:repeating-conic-gradient(#08090a 0 8deg,#2a2d32 8deg 15deg);box-shadow:0 0 0 1px #000,0 3px 5px #000b;display:grid;place-items:center}
.k b,.k u{position:absolute;left:50%;top:50%}.k b{width:27px;height:27px;margin:-13.5px;border-radius:50%;box-shadow:0 0 0 1px #000,inset 0 1px 0 #6b7079;background:radial-gradient(circle at 50% 30%,#4b5058,#26292e 60%,#17191c)}
.k u{width:3px;height:13px;margin:-13.5px -1.5px 0;transform-origin:50% 13.5px;background:#fff;border-radius:1px}
.k.big i{width:44px;height:44px;background:radial-gradient(#2a2d32,#08090a);background:repeating-conic-gradient(#08090a 0 6deg,#2a2d32 6deg 12deg)}.k.big b{width:33px;height:33px;margin:-16.5px}.k.big u{height:16px;margin-top:-16.5px;transform-origin:50% 16.5px}
/* the wave: a slide switch, saw above, square below; the one that sounds is blue */
#wave{border:0;background:none;font:inherit;color:inherit;padding:4px 0 0;display:grid;grid-template-columns:1fr 16px;grid-template-rows:auto 1fr 1fr;gap:3px 5px;align-items:center;touch-action:none}#wave>b{grid-column:1/3;text-align:center}
#wave svg{width:22px;height:12px;fill:none;stroke:#7b818a;stroke-width:2}#wave[aria-checked=false] svg:nth-of-type(1),#wave[aria-checked=true] svg:nth-of-type(2){stroke:var(--blue)}
#slot{grid-column:2;grid-row:2/4;width:14px;height:46px;background:#000;border-radius:2px;box-shadow:0 0 0 1px #5d626b;padding:2px}#slot:after{content:"";display:block;height:20px;border-radius:1px;background:repeating-linear-gradient(#c3c8cf 0 2px,#50545b 2px 4px);box-shadow:0 0 0 1px #000;transition:transform .08s}#wave[aria-checked=true] #slot:after{transform:translateY(22px)}
/* 16 steps: lamps, one long LCD, three rows of keys */
#seq{display:grid;grid-template-columns:40px minmax(0,1fr);grid-template-rows:18px minmax(0,1fr) repeat(3,28px);gap:0;min-height:0}.t{align-self:center;white-space:nowrap;line-height:1.35;color:var(--dim)}
.r{display:grid;grid-template-columns:repeat(16,minmax(0,1fr));padding:0 4px;min-width:0}#lamps{align-items:end;padding-bottom:3px;color:var(--dim)}#lamps div{display:flex;align-items:center;justify-content:center;gap:4px}
.led{display:block;width:8px;height:8px;border-radius:50%;background:#4a1517;box-shadow:inset 0 1px 1px #000a,0 0 0 1px #000}.led.on{background:radial-gradient(#ffe1e1 12%,var(--on) 55%);box-shadow:0 0 0 1px #0007,0 0 9px 2px var(--on)}
.f .led{width:min(24px,52%);height:7px;border-radius:2px}.f .led.on{background:linear-gradient(90deg,var(--on),#ffd9d9 50%,var(--on))}.two .led{width:34%}
#lamps div.now{color:#fff;background:#343840;border-radius:2px;box-shadow:0 0 0 2px #343840}
#lcdbox{position:relative}#lanes{position:absolute;left:0;right:0;top:4px;bottom:4px}.lane{touch-action:none;cursor:ns-resize}
.key{border:0;background:none;font:inherit;color:inherit;letter-spacing:inherit;padding:3px 2px;min-width:0;touch-action:none;display:grid}
.f{display:flex;align-items:center;justify-content:center;gap:5px;border-radius:2px;background:linear-gradient(#50555e,#383c43 35%,#2a2d32);box-shadow:inset 0 1px 0 #747a84,0 0 0 1px #000,0 2px 3px #000a;min-width:0}.f.lit{background:linear-gradient(#6d737e,#4b5058 35%,#3b3f46)}.key:disabled{opacity:.45}.key:active .f,.key.d .f{background:#1e2024;box-shadow:inset 0 2px 3px #000c,0 0 0 1px #000}
.r .key:nth-child(4n+1){padding-left:4px}.r .key:nth-child(4n){padding-right:4px}.x{opacity:.35}
/* bottom: print above, key below */
#bar{display:flex;gap:5px;border-top:1px solid var(--line);padding-top:4px}#bar .key{flex:1;grid-template-rows:9px 24px;gap:3px;padding:0 1px;text-align:center;white-space:nowrap}#play{flex:0 0 76px!important}
.grp{display:flex;flex:1;border-left:1px solid var(--line);padding-left:4px;min-width:0}#pats .key{min-width:0}#pats .key:nth-child(4n):not(:last-child){margin-right:5px}
/* DEVILFISH: a drawer that drops down over the LCD and the knobs */
#top.dfo>:not(#k3){display:none}#k3{grid-column:1/-1;grid-template-columns:repeat(2,minmax(0,130px)) minmax(0,1fr);grid-auto-flow:row;animation:drop .2s ease-out}@keyframes drop{from{transform:translateY(-30px);opacity:0}}
#dfk{display:flex;gap:6px;align-items:center;justify-self:end;padding:0 8px 0 4px}#dfk .key{width:66px;grid-template-rows:9px 24px;gap:3px;text-align:center;white-space:nowrap}.sm #dfk .key{width:56px}
@media(min-width:1000px) and (min-height:520px){body{font-size:12px}#rig{grid-template-rows:36px auto minmax(0,1fr) auto;gap:12px}#name b{font-size:19px}#name i{font-size:14px}#strip a,#strip button,.n{font-size:11px}#strip a,#strip button{height:28px}#new{min-width:84px}#clr{min-width:62px}.n output{width:30px;height:28px;line-height:28px;font-size:17px}#play{flex-basis:130px!important}#top{height:118px}.k div{width:94px;height:94px}.k i{width:58px;height:58px}.k b{width:42px;height:42px;margin:-21px}.k u{width:4px;height:20px;margin:-21px -2px 0;transform-origin:50% 21px}.k.big i{width:68px;height:68px}.k.big b{width:52px;height:52px;margin:-26px}.k.big u{height:25px;margin-top:-26px;transform-origin:50% 26px}
 #seq{grid-template-columns:56px minmax(0,1fr);grid-template-rows:24px minmax(0,1fr) repeat(3,42px)}.led{width:10px;height:10px}#bar .key,#dfk .key{grid-template-rows:12px 34px}#dfk .key{width:84px}#slot{height:70px}#slot:after{height:32px}#wave[aria-checked=true] #slot:after{transform:translateY(34px)}}
</style>
<body><div id=rig>
<div id=strip><div id=name><b>ROSETTA JV</b><i>BASS LINE</i></div><div class=n><span>STEPS</span><button id=less aria-label="One step less">&minus;</button><output id=len></output><button id=more aria-label="One step more">+</button></div>
<div class=n><span>PART</span><button id=chd aria-label="Part down">&minus;</button><output id=chn></output><button id=chu aria-label="MIDI channel up">+</button></div>
<button id=new><span>NEW RIFF</span></button><button id=clr><span>CLEAR</span></button><button id=out>JV OUT<span class=led></span></button><button id=df aria-label=Devilfish aria-pressed=false aria-expanded=false><span id=dft>DEVILFISH</span><span class=led></span></button><a id=back href="/" hidden>BACK</a></div>
<div id=top><div class=glass><canvas id=scope aria-label="The wave"></canvas></div>
<button id=wave role=switch aria-label="Square wave" aria-checked=false><b>WAVE</b><svg viewBox="0 0 24 14"><path d="M1 13L12 1V13L23 1V13"/></svg><svg viewBox="0 0 24 14" style="grid-column:1"><path d="M1 13V1H8V13H16V1H23V13"/></svg><span id=slot></span></button>
<div class=box id=k1><em>SYNTH</em></div><div class=box id=k2><em>MASTER</em></div><div class=box id=k3 hidden role=group aria-label=Devilfish><em>DEVILFISH</em><div id=dfk><button id=dfon class=key aria-pressed=false>DEVILFISH<span class=f><span class=led></span></span></button><button id=dfoff class=key>CLASSIC<span class=f><span class=led></span></span></button><button id=dfx class=key>CLOSE<span class=f></span></button></div></div></div>
<div id=seq></div>
<div id=bar><button id=play class=key aria-pressed=false aria-label="Run or stop">RUN / STOP<span class=f><span class=led></span></span></button><div class=grp id=pats role=group aria-label=Pattern></div></div>
</div><script>
// Rosetta JV bass line: the page /tb of the M-DC1 panel. A TB-303 style riff of 16 steps, kept on this phone.
// JV OUT off: it sounds on this phone. JV OUT on: the panel's clock plays it on the JV, this page sends the riff and the knobs.
//   text to the panel:  "303" (on open)   "bass BPM10 CH LEN T1 .. TLEN"   "bplay"   "bstop"          (CH = 0-7 here, parts 1-8)
//   text from it:       "brun 1" / "brun 0"   "bstep K"
//   3 bytes of MIDI on the channel: CC 74 cutoff, 71 resonance, 12 env mod, 75 decay, 70 wave (0 saw, 127 square), 5 slide time
const $=i=>document.getElementById(i),el=(t,c,p)=>{const e=document.createEle)PGTB"
R"PGTB(ment(t);if(c)e.className=c;if(p)p.append(e);return e};
const keep=(k,v)=>{try{return v===undefined?localStorage['jv_'+k]:localStorage['jv_'+k]=v}catch(e){}};   // jv_: other pages on this host keep things too
const NN=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B',"C'"],LOW=36;      // a step's note = 36 + 0-12 + 12 x octave (-1, 0, 1)
// ---- turned sideways by itself when the phone stands up or its rotation is locked: x and y as the player sees them
let rot=false;const pt=e=>rot?[e.clientY,innerWidth-e.clientX]:[e.clientX,e.clientY];
function size(){rot=innerHeight>innerWidth;const w=rot?innerHeight:innerWidth,h=rot?innerWidth:innerHeight;$('rig').className=(rot?'rot':'')+(w<600?' xs':'')+(w<800?' sm':'')+(w<1000?' nb':'');$('rig').style.width=w+'px';$('rig').style.height=h+'px';$('dft').textContent=w<800?'DF':'DEVILFISH';for(const c of[$('scope'),$('lcd')]){c.d=w>1000&&h>519?3:2;c.nx=c.clientWidth/c.d|0;c.ny=c.clientHeight/c.d|0;c.width=c.nx*4;c.height=c.ny*4}steps()}
// ---- knobs: name, key, default, shown as
const K=[['TUNE','tune',.5,v=>{const n=Math.round(v*24-12);return n>0?'+'+n:n}],['CUTOFF','cut',.38],['RESO','res',.7],['ENV MOD','env',.55],['DECAY','dec',.4],['ACCENT','acc',.6],['TEMPO','bpm',.5,v=>bpm(v)],['VOLUME','vol',.7],
 ['ACC DECAY','adc',.4,0,'k3'],['SLIDE','sld',.625,0,'k3']];      // the last 2: DEVILFISH
const bpm=v=>Math.round(60+v*130);let S=null;
// a pattern: "note octave accent slide" per step, ~ = tie, - = rest
const read=t=>{const n=t.trim().split(/\s+/).map(x=>{const m=/^(\d+)([ud]?)(a?)(s?)$/.exec(x);return x[0]=='~'?{on:2,p:0,o:0,a:0,s:x[1]=='s'?1:0}:m?{on:1,p:+m[1],o:m[2]=='u'?1:m[2]=='d'?-1:0,a:m[3]?1:0,s:m[4]?1:0}:{on:0,p:0,o:0,a:0,s:0}});while(n.length<16)n.push({on:0,p:0,o:0,a:0,s:0});return{len:16,n}};
const FIRST=['0a ~ 12s 0 - 3 0as 10d 0 - 0ua 0 7s 5 3a ~','0 - 0u 0a - 0s 7 - 0a 10 - 0us 0 - 3a 1','0a ~ ~ 3 5 - 0ua - 7as 10 ~ - 0 3s 5 0ua','5a - 5 5us 5 - 8a 5 3s 5 - 12 5a 1s 0 -',...Array(12).fill('')];
// what is kept (jv_tb): the knobs, the wave, DEVILFISH, the MIDI channel (0-7), the pattern in use, the 16 patterns
const fresh=()=>({k:Object.fromEntries(K.map(k=>[k[1],k[2]])),w:0,df:0,ch:0,pat:0,out:0,p:FIRST.map(read)});
function load(){const f=fresh();try{const o=JSON.parse(keep('tb')||'null');if(!o)return f;for(const k of K)if(o.k[k[1]]>=0&&o.k[k[1]]<=1)f.k[k[1]]=o.k[k[1]];f.w=o.w?1:0;f.df=o.df?1:0;f.out=o.out?1:0;if(o.ch>=0&&o.ch<8)f.ch=o.ch|0;if(o.pat>=0&&o.pat<16)f.pat=o.pat|0;
 if(Array.isArray(o.p)&&o.p.length==16&&o.p.every(p=>p.len>0&&p.len<17&&p.n.length==16&&p.n.every(s=>[0,1,2].includes(s.on)&&s.p>=0&&s.p<13&&Math.abs(s.o)<2)))f.p=o.p}catch(e){}return f}
S=load();let later;const save=()=>{toPanel();clearTimeout(later);later=setTimeout(()=>keep('tb',JSON.stringify(S)),300)},pat=()=>S.p[S.pat];
const SCALE='<svg viewBox="0 0 62 62">'+Array.from({length:11},(_,i)=>{const a=(i*28-140)*Math.PI/180,x=r=>31+Math.sin(a)*r,y=r=>31-Math.cos(a)*r;return`<path d="M${x(23.5)} ${y(23.5)}L${x(i%5?26:27.5)} ${y(i%5?26:27.5)}"/>`}).join('')+'</svg>';
K.forEach(([name,key,def,text,box],i)=>{const d=el('div','k'+(i==6||i==7?' big':''),$(box||(i>5?'k2':'k1'))),s=el('span','',d),n=el('div','',d);n.innerHTML=SCALE+'<i></i><b></b><u></u>';s.textContent=name;d.tabIndex=0;d.setAttribute('role','slider');d.setAttribute('aria-label',name);d.setAttribute('aria-valuemin',0);d.setAttribute('aria-valuemax',100);
 const set=v=>{S.k[key]=Math.min(1,Math.max(0,v));show();live();save();if(box&&!S.df)devil(1)},show=()=>{const v=S.k[key],o=text?text(v):Math.round(v*100);n.querySelector('i').style.transform=n.querySelector('u').style.transform='rotate('+(v*280-140)+'deg)';s.textContent=d.classList.contains('d')||key=='bpm'?name+' '+o:name;d.setAttribute('aria-valuenow',Math.round(v*100));d.setAttribute('aria-valuetext',o)};   // a turned DEVILFISH knob switches it on
 let y=null,tapped=0;d.onpointerdown=e=>{e.preventDefault();d.setPointerCapture(e.pointerId);if(e.timeStamp-tapped<300)set(def);tapped=e.timeStamp;y=pt(e);d.classList.add('d');show()};
 d.onpointermove=e=>{if(!y)return;const p=pt(e);set(S.k[key]+((y[1]-p[1])+(p[0]-y[0])*.5)/170);y=p};d.onpointerup=d.onpointercancel=()=>{y=null;d.classList.remove('d');show()};
 d.addEventListener('wheel',e=>{e.preventDefault();set(S.k[key]+(e.deltaY<0?.02:-.02))},{passive:false});d.onkeydown=e=>{const u={ArrowUp:.02,ArrowRight:.02,ArrowDown:-.02,ArrowLeft:-.02}[e.key];if(u){e.preventDefault();set(S.k[key]+u)}};show()});
// ---- WAVE: saw or square. On the JV: CC 70, 0 = saw, 127 = square (the panel picks the wave). It goes out at once, and again with the knobs at every start.
$('wave').onclick=()=>{S.w^=1;waves();live();save();wav()};const waves=()=>$('wave').setAttribute('aria-checked',!!S.w);
// ---- the MIDI channel: the M-DC1's 8 parts, 1-8
function chan(d){const c=Math.min(7,Math.max(0,S.ch+d));if(c==S.ch)return;off();for(const x in sent)delete sent[x];S.ch=c;steps();wav();save()}   // the knobs go out again, on the new channel
$('chd').onclick=()=>chan(-1);$('chu').onclick=()=>chan(1);
// ---- DEVILFISH (OG SYSTEMs): the well-known 303 mod as an option; CLASSIC = the 303 as it was. Its drawer drops down over the LCD and the knobs.
// ACC DECAY = accents get their own decay: every note of the riff carries its decay as a 4th number, the panel's clock sends it as CC 75 just before the note
// (and the DECAY knob's own CC 75 stays home). SLIDE = glide time: CC 5, portamento time, 0-127; CLASSIC sends the knob's middle mark (79).
function devil(on){S.df=on?1:0;lampDF();delete sent[75];live();save()}
function lampDF(){for(const b of[$('df'),$('dfon')]){b.setAttribute('aria-pressed',!!S.df);b.querySelector('.led').classList.toggle('on',!!S.df)}lit($('dfon'),[!!S.df]);$('dfoff').querySelector('.led').classList.toggle('on',!S.df);lit($('dfoff'),[!S.df])}
function drawer(open){$('top').classList.toggle('dfo',open);$('k3').hidden=!open;$('df').setAttribute('aria-expanded',open)}
$('df').onclick=()=>drawer($('k3').hidden);$('dfx').onclick=()=>drawer(false);$('dfon').onclick=()=>devil(!S.df);$('dfoff').onclick=()=>{if(S.df)devil(0)};$('k3').append($('dfk'));
const decOf=a=>a?(S.df?.05+S.k.adc*.55:.07):.05+S.k.dec*.55,glide=()=>S.df?.022*6**((S.k.sld-.625)*1.6):.022;
// ---- the 16 steps. Drag a note up or down, tap it: note, tie, rest.
// The LCD is made of dots: 5 x 7 letters, columns, lowest bit on top
const FONT={};'0 3E5149453E 1 00427F4000 2 7249494946 3 2141494D33 4 1814127F10 5 2745454539 6 3C4A494931 7 4121110907 8 3649494936 9 464949291E A 7C1211127C B 7F49494936 C 3E41414122 D 7F4141413E E 7F49494941 F 7F09090901 G 3E41415173 P 7F09090906 # 147F147F14 - 0808080808 + 08083E0808'.split(' ').forEach((x,i,a)=>{if(i%2)FONT[a[i-1]]=x.match(/../g).map(h=>parseInt(h,16))});FONT["'"]=[0,5,3];
// blue on dark, like the M-DC1's own screen. One shade per note, so the same note looks the same on every step: low C = the blue, high C = almost white.
const BG='#07101d',GRID='#02050a',INK='#2A8CFF',PALE='#d6eaff',DIM='#3a5c8c',hue=n=>'rgb('+[[42,235],[140,245],[255,255]].map(([a,b])=>Math.round(a+(b-a)*n/12))+')',PAL=[0,DIM,...NN.map((_,n)=>hue(n))];
function paint(c,dots,pal,from=0,to=0,tint=0){const g=c.getContext('2d');g.fillStyle=BG;g.fillRect(0,0,c.width,c.height);
 if(to){g.fillStyle=pal[tint];g.globalAlpha=.3;g.fillRect(from*4,0,(to-from)*4,c.height);g.globalAlpha=1}for(let y=0,old=0;y<c.ny;y++)for(let x=0;x<c.nx;x++){const v=dots[y*c.nx+x];if(v){if(v!=old)g.fillStyle=pal[old=v];g.fillRect(x*4,y*4,4,4)}}g.globalAlpha=.4;g.fillStyle=GRID;for(let x=0;x<c.nx;x++)g.fillRect(x*4+3,0,1,c.height);for(let y=0;y<c.ny;y++)g.fillRect(0,y*4+3,c.width,1);g.globalAlpha=1}
const text=(D,c,x,y,t,v=1)=>{for(const ch of t){const f=FONT[ch];if(f){f.forEach((b,i)=>{for(let k=0;k<7;k++)if(b>>k&1&&x+i>=0&&x+i<c.nx&&y+k<c.ny)D[(y+k)*c.nx+x+i]=v});x+=f.length}x+=1}};
// which step's note sounds here: itself, the one a tie hangs on, or none (-1)
const root=(p,i)=>{for(let k=0;k<p.len;k++){const j=((i-k)%p.len+p.len)%p.len;if(p.n[j].on!=2)return p.n[j].on?j:-1}return -1},after=(p,i)=>p.n[(i+1)%p.len];
const cell=[],line=(t,c)=>{const s=el('span','t',$('seq'));s.textContent=t;return el('div','r '+c,$('seq'))};
{const r=line('STEP','');r.id='lamps';for(let i=0;i<16;i++){const d=el('div','',r);cell[i]={led:el('span','led',d)};el('span','',d).textContent=i+1}}
el('span','t',$('seq')).innerHTML='NOTE<br>TIE<br>REST';{const g=el('div','glass',$('seq'));g.id='lcdbox';el('canvas','',g).id='lcd';const r=el('div','r',g);r.id='lanes'}
const row=(t,c,f)=>{const r=line(t,c);for(let i=0;i<16;i++)f(i,r)};
for(let i=0;i<16;i++){const d=cell[i].lane=el('div','lane',$('lanes'));d.tabIndex=0;d.setAttribute('role','button');let y=null,from=0,moved=0;
 const to=v=>{const s=pat().n[i];v=Math.min(12,Math.max(0,v));if(v!=s.p||s.on!=1){s.p=v;s.on=1;steps();save()}},flip=()=>{const s=pat().n[i];s.on=[1,2,0][s.on];steps();save()};
 d.onpointerdown=e=>{e.preventDefault();d.setPointerCapture(e.pointerId);y=pt(e)[1];from=pat().n[i].p;moved=0};d.onpointermove=e=>{if(y===null)return;const m=y-pt(e)[1];if(Math.abs(m)>6)moved=1;if(moved)to(from+Math.round(m/9))};
 d.onpointerup=()=>{if(y!==null&&!moved)flip();y=null};d.onpointercancel=()=>y=null;d.onkeydown=e=>{if(e.key=='ArrowUp'||e.key=='ArrowDown'){e.preventDefault();e.stopPropagation();to(pat().n[i].p+(e.key=='ArrowUp'?1:-1))}else if(e.key=='Enter'){e.preventDefault();flip()}}}
const knob=(i,r,f,n=1)=>{const b=el('button','key',r),k=el('span','f',b);b.l=Array.from({length:n},()=>el('span','led',k));b.onclick=()=>{f(pat().n[i]);steps();save()};return b};
row('OCT −+','oct two',(i,r)=>cell[i].o=knob(i,r,s=>s.o=s.o==0?1:s.o==1?-1:0,2));row('ACCENT','acc',(i,r)=>cell[i].a=knob(i,r,s=>s.a^=1));row('SLIDE','sld',(i,r)=>cell[i].s=knob(i,r,s=>s.s^=1));
let at=-1;                                                // the step that plays
function steps(){const p=pat();cell.forEach((c,i)=>{const s=p.n[i],x=i>=p.len;c.lane.setAttribute('aria-label',`Step ${i+1}: `+(s.on==2?'tie':s.on?NN[s.p]:'rest'));c.lane.setAttribute('aria-pressed',!!s.on);c.led.parentNode.classList.toggle('x',x);
  const on=(b,v,l)=>{b.classList.toggle('x',x);v.forEach((q,k)=>b.l[k].classList.toggle('on',!!q));lit(b,v);b.setAttribute('aria-label',`Step ${i+1} ${l}`);b.setAttribute('aria-pressed',v.some(q=>q))};
  on(c.o,[s.o<0,s.o>0],'octave '+(s.o>0?'up':s.o<0?'down':'normal'));on(c.a,[s.a],'accent');on(c.s,[s.s],'slide')});
 $('len').textContent=p.len;$('chn').textContent=S.ch+1;[...$('pats').children].forEach((b,i)=>{b.setAttribute('aria-pressed',i==S.pat);b.querySelector('.led').classList.toggle('on',i==S.pat);lit(b,[i==S.pat])});notes()}
function lit(b,v){const f=b.querySelector('.f');if(f)f.classList.toggle('lit',v.some(q=>q))}
// the long LCD: a shade = which note, a frame = a note, a filled one = with accent, a line to the next one = slide
function notes(){const c=$('lcd'),p=pat(),w=c.nx,h=c.ny;if(!w||h<12)return;const D=new Uint8Array(w*h),X=i=>Math.round(i*w/16),Y=s=>h-11-Math.round((h-12)*s.p/12*(h-11)/(h-12)),set=(x,y,v=1)=>{if(x>=0&&x<w&&y>=0&&y<h)D[y*w+x]=v};let tint=1;
 for(let i=0;i<16;i++){const me=p.n[i],q=i<p.len?root(p,i):-1,s=q<0?me:p.n[q],tie=me.on==2&&i>0,more=i<p.len-1&&after(p,i).on==2,a=X(i)+(tie?-2:2),b=X(i+1)-2,y=Math.max(0,Y(s)),ink=q<0?1:2+s.p;if(i==at)tint=ink;if(i&&i%4==0)for(let k=0;k<h;k+=2)set(X(i),k);if(i>=p.len){for(let k=h-6;k<h-4;k++)set((a+b)/2|0,k);continue}
  if(q<0){for(let x=a+4;x<b-3;x++)set(x,h-6);continue}
  for(let x=a;x<b;x++)for(let k=0;k<11;k++)if(s.a||k==0||k==10||(x==a&&!tie)||(x==b-1&&!more))set(x,y+k,ink);const t=me.on==2?'-':NN[s.p],tw=t.length*6-1-(t[1]=="'"?2:0);text(D,c,Math.round((a+b-tw)/2),y+2,t,s.a?0:ink);
  const n=after(p,i);if(me.s&&n.on==1){const y2=Math.max(0,Y(n))+5,y1=y+5,m=Math.max(4,Math.abs(y2-y1));for(let k=0;k<=m;k++){const x=b+Math.round(4*k/m),q=Math.round(y1+(y2-y1)*k/m);set(x,q,ink);set(x,q+1,ink)}}}
 const go=at>=0&&at<p.len;paint(c,D,PAL,go?X(at):0,go?X(at+1):0,tint)}
for()PGTB"
R"PGTB(let i=0;i<16;i++){const b=el('button','key',$('pats'));b.append('P'+(i+1));el('span','led',el('span','f',b));b.setAttribute('aria-label','Pattern '+(i+1));b.onclick=()=>{S.pat=i;steps();save()}}
$('less').onclick=()=>{pat().len=Math.max(1,pat().len-1);steps();save()};$('more').onclick=()=>{pat().len=Math.min(16,pat().len+1);steps();save()};
let undo=null;const change=(b,t,f)=>b.onclick=()=>{if(undo&&undo.b==b&&undo.i==S.pat){S.p[undo.i]=undo.p;undo=null;b.firstChild.textContent=t;steps();save();return}
 if(undo)undo.b.firstChild.textContent=undo.t;undo={b,t,i:S.pat,p:JSON.parse(JSON.stringify(pat()))};f();b.firstChild.textContent='UNDO';const u=undo;setTimeout(()=>{if(undo==u){undo=null;b.firstChild.textContent=t}},4000);steps();save()};
change($('clr'),'CLEAR',()=>S.p[S.pat]={...read(''),len:pat().len});
change($('new'),'NEW RIFF',()=>{const sc=[0,0,0,0,3,5,7,10,12,1],r=n=>Math.random()<n;S.p[S.pat]={len:pat().len,n:Array.from({length:16},(_,i)=>({on:i==0||r(.7)?1:r(.35)?2:0,p:i?sc[Math.random()*sc.length|0]:0,o:r(.2)?1:r(.12)?-1:0,a:r(.28)?1:0,s:r(.25)?1:0}))}});
// ---- the sound on this phone: one oscillator, two low-pass filters in a row, so you can hear a riff without the JV
let ac,osc,f1,f2,amp,master,sh,timer=0,next=0,pos=0,tied=null,marks=[],env={t:-9,acc:0},hz=65.4;
const cents=()=>S.k.cut*6000,semi=()=>Math.round(S.k.tune*24-12),freq=n=>440*2**((n-69)/12);
function wire(){ac=new(window.AudioContext||webkitAudioContext)();osc=ac.createOscillator();f1=ac.createBiquadFilter();f2=ac.createBiquadFilter();amp=ac.createGain();master=ac.createGain();sh=ac.createWaveShaper();
 const c=new Float32Array(1025);for(let i=0;i<1025;i++)c[i]=Math.tanh((i/512-1)*1.6);sh.curve=c;f1.type=f2.type='lowpass';f1.frequency.value=f2.frequency.value=90;amp.gain.value=0;osc.connect(f1);f1.connect(f2);f2.connect(amp);amp.connect(sh);sh.connect(master);master.connect(ac.destination);osc.start();live()}
function live(){if(!ac)return;const t=ac.currentTime;osc.type=S.w?'square':'sawtooth';for(const f of[f1,f2])f.detune.setTargetAtTime(cents(),t,.01);f1.Q.setTargetAtTime(S.k.res*19,t,.01);f2.Q.setTargetAtTime(S.k.res*5-1,t,.01);master.gain.setTargetAtTime(S.out?0:S.k.vol*.5,t,.01)}
function play(i,t,d){const p=pat(),s=p.n[i],n=LOW+s.p+12*s.o+semi(),hold=s.s||after(p,i).on==2&&p.len>1;marks.push({t,i,n:s.on==1?n:null,a:s.a,tie:tied!==null});
 const end=n=>{if(hold)tied=n;else{tied=null;amp.gain.setTargetAtTime(0,t+d*.55,.008);midi(t+d*.55,()=>off(n))}};
 if(s.on==2&&tied!==null)return end(tied);                                                        // a tie: nothing new happens, it just rings on
 if(s.on!=1){if(tied!==null){amp.gain.setTargetAtTime(0,t,.006);midi(t,()=>off())}tied=null;return}
 if(tied!==null)osc.frequency.setTargetAtTime(freq(n),t,glide());else{osc.frequency.setValueAtTime(freq(n),t);const top=90*2**(S.k.env*4.5*(s.a?1+.5*S.k.acc:1)),dec=decOf(s.a);for(const f of[f1,f2]){f.frequency.setValueAtTime(Math.min(top,9000),t);f.frequency.setTargetAtTime(90,t+.003,dec)}}
 amp.gain.setTargetAtTime((s.a?.42+.45*S.k.acc:.42),t,.002);midi(t,()=>note(n,s.a?90+Math.round(37*S.k.acc):84));end(n)}
// the audio clock moves in jumps, so what it says is late by up to one jump: the smallest difference to the steady clock is the true one
let gap=1e9,busy=0;const look=()=>gap=Math.min(gap,performance.now()-ac.currentTime*1000);
const run=()=>{look();knobs();while(next<ac.currentTime+.12){const d=15/bpm(S.k.bpm);if(pos>=pat().len)pos=0;play(pos,next,d);next+=d;pos++}};
const runs=v=>{$('play').setAttribute('aria-pressed',!!v);$('play').querySelector('.led').classList.toggle('on',!!v);lit($('play'),[!!v])},lamp=i=>{at=i;cell.forEach((x,k)=>{x.led.classList.toggle('on',k==i);x.led.parentNode.classList.toggle('now',k==i)});notes()};
async function start(){if(S.out&&up){if(timer)return;for(const c in sent)delete sent[c];held=null;sentLine='';timer=setInterval(knobs,25);knobs();toPanel();ws.send('bplay');runs(1);return}   // the JV: the panel keeps time
 if(busy)return;busy=1;if(!ac)wire();await ac.resume();gap=1e9;for(let i=0;i<12;i++){look();await new Promise(r=>setTimeout(r,5))}busy=0;if(document.hidden)return;live();pos=0;tied=null;marks=[];next=ac.currentTime+.06;timer=setInterval(run,25);run();runs(1)}
function stop(){clearInterval(timer);timer=0;jobs.forEach(clearTimeout);jobs.clear();if(S.out&&up)ws.send('bstop');for(const c in sent)delete sent[c];off();if(ac){amp.gain.cancelScheduledValues(0);amp.gain.setTargetAtTime(0,ac.currentTime,.01);for(const f of[f1,f2,osc])f.frequency.cancelScheduledValues(0)}marks=[];lamp(-1);runs(0)}
$('play').onclick=()=>timer?stop():start();addEventListener('keydown',e=>{if(e.key==' '&&e.target.tagName!='BUTTON'){e.preventDefault();$('play').click()}});document.addEventListener('visibilitychange',()=>{if(document.hidden&&timer&&!S.out)stop()});   // on the JV it keeps going with the screen off, and when the page is left
// ---- the JV: the panel's socket, MIDI as 3 bytes on the channel. With JV OUT on the panel's clock plays the notes and does the slides
// (it lets two notes overlap on a mono legato patch), so no note and no CC 65 comes from this page then: only the riff, the knobs, PLAY and STOP.
// The knobs: CC 74 cutoff, 71 resonance, 12 env mod, 75 decay, 70 wave, 5 slide time. Only what changed, at most every 25 ms, all of them again at every start.
let ws,up=0,held=null;const jobs=new Set(),tx=(a,b,c)=>{if(ws&&ws.readyState==1)ws.send(new Uint8Array([a|S.ch,b,c]))};
const midi=(t,f)=>{if(!S.out)return;const j=setTimeout(()=>{jobs.delete(j);f()},Math.max(0,t*1000+gap-performance.now()));jobs.add(j)};
const CC=[[74,()=>S.k.cut],[71,()=>S.k.res],[12,()=>S.k.env],[75,()=>S.k.dec],[70,()=>S.w],[5,()=>S.df?S.k.sld:.625]],sent={};
// the riff for the panel's clock: "bass BPM10 CH LEN" + a step each: r = rest, t0/t1 = tie, NOTE,VELOCITY,0/1 (1 = still held at the next step), DEVILFISH: NOTE,VELOCITY,0/1,DECAY
function riff(){const p=pat(),o=[];for(let i=0;i<p.len;i++){const s=p.n[i],h=s.s||after(p,i).on==2&&p.len>1?1:0;o.push(s.on==2?'t'+h:s.on==1?(LOW+s.p+12*s.o+semi())+','+(s.a?90+Math.round(37*S.k.acc):84)+','+h+(S.df?','+Math.round(S.k[s.a?'adc':'dec']*127):''):'r')}
 return 'bass '+Math.round(bpm(S.k.bpm)*10)+' '+S.ch+' '+p.len+' '+o.join(' ')}
let sentLine='';function toPanel(){try{if(!S.out||!timer||!up)return;const l=riff();if(l!=sentLine){sentLine=l;ws.send(l)}}catch(e){}}   // every change goes over at once, the panel takes it at the next step
function heard(k){if(!S.out||!timer)return;const p=pat(),i=k%p.len,s=p.n[i];lamp(i);if(s.on==1){hz=freq(LOW+s.p+12*s.o+semi());env={t:performance.now()/1000,acc:s.a}}}   // the lamps and the little screen follow the panel's steps
function panelRuns(on){if(on&&!timer&&!busy&&up){if(!S.out){S.out=1;outs();live()}sentLine=riff();timer=setInterval(knobs,25);runs(1)}else if(!on&&timer&&S.out){clearInterval(timer);timer=0;for(const c in sent)delete sent[c];lamp(-1);runs(0)}}
function knobs(){if(S.out&&timer)for(const[c,f]of CC){if(c==75&&S.df)continue;const v=Math.round(f()*127);if(sent[c]!==v)tx(0xB0,c,sent[c]=v)}}
function wav(){if(S.out&&up)tx(0xB0,70,sent[70]=S.w?127:0)}
// Only for the phone's own clock (JV OUT on while the panel's clock is not in use: it does not happen as the page is now, the panel's clock always takes over).
// As the 303 page always sent it: a new note = CC 65 0, note on; a slide = CC 65 127, the new note on, then the old one off. Letting go = note off, CC 65 0, CC 121 0.
function rest(){if(held!==null){off();tx(0xB0,65,0);tx(0xB0,121,0)}for(const c in sent)delete sent[c]}
function note(n,v){const old=held;if(old===n)return;held=n;tx(0xB0,65,old===null?0:127);tx(0x90,n,v);if(old!==null)tx(0x80,old,0)}   // a slide to the same note just rings on
function off(n){if(held!==null&&(n===undefined||n===held)){tx(0x80,held,0);held=null}}
const outs=()=>{$('out').setAttribute('aria-pressed',!!S.out);$('out').querySelector('.led').classList.toggle('on',!!S.out);$('out').disabled=!up&&!S.out};
$('out').onclick=()=>{if(!S.out&&!up)return;if(timer)stop();if(S.out){jobs.forEach(clearTimeout);jobs.clear();rest()}S.out^=1;outs();live();save();wav()};
// opened as a file: no panel, no socket, the phone's own sound only
(function go(){if(!/^http/.test(location.protocol))return;$('back').hidden=0;try{ws=new WebSocket('ws://'+location.hostname+':81/');ws.binaryType='arraybuffer';ws.onopen=()=>{up=1;outs();ws.send('303')};ws.onmessage=e=>{const d=e.data;if(typeof d!='string')return;if(d.startsWith('bstep '))heard(+d.slice(6));else if(d.startsWith('brun '))panelRuns(d[5]=='1')};ws.onclose=()=>{up=0;if(timer&&S.out){clearInterval(timer);timer=0;lamp(-1);runs(0)}held=null;for(const c in sent)delete sent[c];if(S.out){S.out=0;live()}outs();setTimeout(go,2000)}}catch(e){}})();
addEventListener('keydown',e=>{if(e.key=='Escape')drawer(false)});
if(S.out)S.out=0;                                        // always starts on the phone: the JV is a choice, once the panel answers
// ---- the picture: two turns of the wave, worked out from the knobs, opening and closing with the notes
const buf=new Float32Array(960);function wave(open){const N=160,ratio=Math.min(70,90*2**(cents()/1200)*open/hz),w=2*Math.PI*ratio/N;
 const lp=db=>{const q=10**(db/20),a=Math.sin(w)/(2*q),c=Math.cos(w),n=1+a;return[(1-c)/2/n,(1-c)/n,-2*c/n,(1-a)/n,0,0,0,0]},A=lp(S.k.res*19),B=lp(S.k.res*5-1);
 const go=(f,x)=>{const o=f[0]*x+f[1]*f[4]+f[0]*f[5]-f[2]*f[6]-f[3]*f[7];f[5]=f[4];f[4]=x;f[7]=f[6];f[6]=o;return o};for(let i=0;i<960;i++){const p=i%N/N;buf[i]=go(B,go(A,S.w?(p<.5?.8:-.8):1-2*p))}return buf}
// the little LCD: the pattern and the tempo in pale print, the wave in blue. Drawn again only when something on it changed.
let drawn='';
function draw(){requestAnimationFrame(draw);const c=$('scope'),W=c.nx,H=c.ny;if(!W)return;if(timer)drawn='';else{const k=[W,H,S.pat,S.w,JSON.stringify(S.k),hz,env.t,env.acc,c.width].join();if(k==drawn)return;drawn=k}const now=S.out&&timer?performance.now()/1000:ac?ac.currentTime:0;
 while(marks.length&&marks[0].t<=now&&timer){const m=marks.shift();lamp(m.i);if(m.n!==null){hz=freq(m.n);if(!m.tie)env={t:m.t,acc:m.a}}}
 const e=timer?Math.exp(-(now-env.t)/(decOf(env.acc))):.35,b=wave(1+(2**(S.k.env*4.5*(env.acc?1+.5*S.k.acc:1))-1)*Math.max(0,Math.min(1,e)));
 const D=new Uint8Array(W*H);for(let x=0;x<W;x++){let a=1e9,z=-1;for(let k=Math.floor(x*320/W);k<=Math.ceil((x+1)*320/W);k++){const y=Math.min(H-2,Math.max(10,Math.round(10+(H-12)*(.5-Math.tanh(b[Math.min(959,600+k)]*.7)*.5))));a=Math.min(a,y);z=Math.max(z,y)}for(let k=a;k<=z;k++)D[k*W+x]=1}text(D,c,1,1,'P'+(S.pat+1),2);const q=''+bpm(S.k.bpm);text(D,c,W-q.length*6,1,q,2);paint(c,D,[0,INK,PALE])}
for(const t of['gesturestart','contextmenu','touchmove'])document.addEventListener(t,e=>e.preventDefault(),{passive:false});
addEventListener('resize',size);waves();outs();lampDF();size();draw();
</script></html>
)PGTB";
}  // namespace pages
