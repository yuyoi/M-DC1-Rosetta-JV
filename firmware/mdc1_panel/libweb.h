// The patch library on the phone: the page at / and what it talks to. Everything that changes something is a POST with the header
// X-Rosetta: 1, so a link on some other page can't do it. b = bank name, i = patch number from 0.
//   GET  /lib/state                      part, channel, what is loaded, rev (goes up when a bank changes)
//   GET  /lib/list  /lib/bank?b=         banks with their sizes / the patch names of one bank
//   GET  /lib/export?b=                  the bank as .syx (JV-880 addresses: internal 1-64, card 1-64)
//   POST /lib/load?b=&i=  /lib/step?d=1  /lib/part?p=0..6  /lib/play?on=1
//   POST /lib/save?b=&i=-1&name=         what the part plays now -> the bank (i = -1 adds, else replaces)
//   POST /lib/rename?b=&i=&name=  /lib/drop?b=&i=  /lib/new?b=  /lib/bankname?b=&to=  /lib/dropbank?b=  /lib/format
//   POST /lib/import?b=                  multipart file, .syx or .mid
#pragma once
#include <WebServer.h>
#include "library.h"
#include "panel.h"
extern WebServer http;

namespace libweb {
static const char PAGE[] PROGMEM = R"LIB(<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Rosetta JV</title>
<style>*{box-sizing:border-box}body{margin:0;background:#07101c;color:#e6e8ea;font:16px system-ui,sans-serif}
header{position:sticky;top:0;background:#07101c;padding:12px 14px 8px;border-bottom:1px solid #16283f;z-index:1}main,header>div{max-width:720px;margin:0 auto}
h1{font-size:19px;margin:0;color:#1e8cff;flex:1}a{color:#1e8cff}.r{display:flex;gap:8px;align-items:center;margin-top:8px}
select,input,button{font:inherit;color:inherit;background:#12233a;border:1px solid #234061;border-radius:8px;padding:10px;min-width:0}
select,input[type=search]{flex:1;width:100%}button{cursor:pointer;white-space:nowrap}button.g{background:#1e8cff;color:#020812;border-color:#1e8cff}
button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid #fff}#now{color:#9aa4ac;font-size:14px;min-height:20px;margin-top:8px}#now.bad{color:#ffb086}
.p{display:flex;border-bottom:1px solid #11203a}.p button{background:none;border:0;border-radius:0;padding:13px 14px}.p .l{flex:1;text-align:left;overflow:hidden;text-overflow:ellipsis}
.p i{display:inline-block;width:42px;color:#75808a;font-style:normal;font-variant-numeric:tabular-nums}.p .m{color:#9aa4ac}.p.on{background:#0c2748}.p.on i{color:#1e8cff}
#none{padding:26px 14px;color:#9aa4ac;text-align:center}dialog{background:#0d1a2b;color:inherit;border:1px solid #234061;border-radius:12px;padding:14px;width:min(320px,90vw)}dialog::backdrop{background:#000a}
dialog b{display:block;margin-bottom:6px}dialog button{display:block;width:100%;margin-top:8px}</style>
<header><div><div class=r style=margin:0><h1>Rosetta JV</h1><a href=/tb>bass line</a>&nbsp; <a href=/pads>pads</a>&nbsp; <a href=/space>space</a>&nbsp; <a href=/lab>lab</a></div>
<div class=r><select id=bk aria-label=Bank></select><button id=bm>Bank...</button></div>
<div class=r><input type=search id=q placeholder="Find a patch" aria-label="Find a patch"><select id=pt aria-label=Part style=flex:none;width:auto></select></div>
<div class=r><button id=sv class=g style=flex:1>Save what's playing</button><button id=pl>Play note</button></div><div id=now role=status></div></div></header>
<main><div id=ls></div><div id=none hidden></div></main>
<dialog id=dg><b id=dt></b><div id=db></div><button id=dc>Close</button></dialog><input type=file id=fi accept=".syx,.mid,.midi" hidden>
<script>const $=i=>document.getElementById(i),E=encodeURIComponent;let S={},B=[],N=[],bank='',rev=0,busy=0,hold=0;
const say=(t,bad)=>{$('now').textContent=t;$('now').className=bad?'bad':'';hold=Date.now()+(bad?6000:2500)};
async function post(u,o){busy++;try{const r=await fetch(u,{method:'POST',headers:{'X-Rosetta':'1'},...o});const t=await r.text();if(!r.ok)throw Error(t);return t}finally{busy--}}
const go=(u,ok)=>post(u).then(t=>{if(ok)say(ok);return tick(1).then(()=>t)},e=>say(e.message,1));
async function list(){B=await(await fetch('/lib/list')).json();if(!B.some(b=>b.name==bank))bank=S.bank||(B[0]?B[0].name:'');const s=$('bk');s.replaceChildren(...B.map(b=>new Option(b.name+(b.n<0?' (damaged)':' ('+b.n+')'),b.name)));s.value=bank;s.disabled=!B.length;await names()}
async function names(){N=[];if(bank){const r=await fetch('/lib/bank?b='+E(bank));if(r.ok)N=await r.json();else say(await r.text(),1)}draw()}
function draw(){const q=$('q').value.trim().toLowerCase(),l=$('ls');l.replaceChildren();let k=0;N.forEach((n,i)=>{if(q&&!n.toLowerCase().includes(q))return;k++;const d=document.createElement('div');d.className='p';d.dataset.i=i;
const a=document.createElement('button');a.className='l';const c=document.createElement('i');c.textContent=i+1;a.append(c,n);a.onclick=()=>go('/lib/load?b='+E(bank)+'&i='+i);
const m=document.createElement('button');m.className='m';m.textContent='\u22ef';m.setAttribute('aria-label','More for '+n);m.onclick=()=>more(i);d.append(a,m);l.append(d)});
$('none').hidden=k>0;$('none').textContent=!S.disk?S.why:!B.length?'No patches yet. Press Bank... to import a .syx file, or save what is playing.':q?'No patch with that name in this bank.':'This bank is empty.';mark()}
function mark(){for(const d of $('ls').children)d.classList.toggle('on',S.bank==bank&&+d.dataset.i==S.slot)}
function menu(t,x){$('dt').textContent=t;$('db').replaceChildren(...x.map(([n,f])=>{const b=document.createElement('button');b.textContent=n;b.onclick=()=>{$('dg').close();f()};return b}));$('dg').showModal()}
$('dc').onclick=()=>$('dg').close();$('dg').onclick=e=>{if(e.target==$('dg'))$('dg').close()};
function more(i){const u='b='+E(bank)+'&i='+i,n=N[i];menu(n,[['Rename',()=>{const t=prompt('New name (12 letters)',n);if(t)go('/lib/rename?'+u+'&name='+E(t.slice(0,12)),'Renamed')}],
["Replace with what's playing",()=>confirm('Replace "'+n+'"?')&&go('/lib/save?'+u,'Replaced')],['Delete',()=>confirm('Delete "'+n+'"? This cannot be undone.')&&go('/lib/drop?'+u,'Deleted')]])}
$('bm').onclick=()=>{const x=[['Import a .syx or .mid file',()=>$('fi').click()],['New empty bank',()=>{const t=prompt('Name of the bank','My patches');if(t)go('/lib/new?b='+E(t),'Made').then(t=>{if(t){bank=t;list()}})}]];
if(bank)x.push(['Export as .syx',()=>{location='/lib/export?b='+E(bank)}],['Rename bank',()=>{const t=prompt('New name',bank);if(t)go('/lib/bankname?b='+E(bank)+'&to='+E(t),'Renamed').then(t=>{if(t){bank=t;list()}})}],
['Delete bank',()=>confirm('Delete the whole bank "'+bank+'"? This cannot be undone.')&&go('/lib/dropbank?b='+E(bank),'Deleted')]);
if(!S.disk)x.push(['Format the library disk',()=>confirm('This wipes every patch on the panel. Format?')&&go('/lib/format','Formatted')]);menu(bank||'Library',x)};
$('fi').onchange=async()=>{const f=$('fi').files[0];if(!f)return;const d=new FormData;d.append('f',f);$('fi').value='';say('Importing...');hold=Date.now()+6e4;try{const r=JSON.parse(await post('/lib/import?b='+E(f.name.replace(/\.[^.]*$/,'')),{body:d}));bank=r.banks[0];await tick(1);
say(r.patches+' patches in'+(r.partial?', '+r.partial+' damaged ones skipped':r.damaged?', some damaged data skipped':''))}catch(e){say(e.message,1)}};
$('sv').onclick=async()=>{const n=prompt('Name (12 letters, empty = keep its own)','');if(n===null)return;if(!bank){const t=await go('/lib/new?b='+E('My patches'));if(!t)return;bank=t}
go('/lib/save?i=-1&b='+E(bank)+'&name='+E(n.slice(0,12)),'Saved')};
const pn=v=>post('/lib/play?on='+v).catch(e=>say(e.message,1));$('pl').onpointerdown=()=>pn(1);$('pl').onpointerup=$('pl').onpointercancel=()=>pn(0);
$('pl').onkeydown=e=>{if((e.key==' '||e.key=='Enter')&&!e.repeat)pn(1)};$('pl').onkeyup=e=>{if(e.key==' '||e.key=='Enter')pn(0)};
$('bk').onchange=()=>{bank=$('bk').value;$('q').value='';names()};$('q').oninput=draw;$('pt').onchange=()=>go('/lib/part?p='+$('pt').value);
for(let i=0;i<7;i++)$('pt').add(new Option('Part '+(i+1),i));
async function tick(f){if(busy&&!f)return;const o=S;S=await(await fetch('/lib/state')).json();if(document.activeElement!=$('pt'))$('pt').value=S.part;
if(S.rev!=rev){rev=S.rev;await list()}else if(S.bank!=o.bank&&S.bank&&o.bank!==undefined){bank=S.bank;$('bk').value=bank;await names()}else mark();
if(S.slot!=o.slot||S.bank!=o.bank){const e=$('ls').querySelector('.on');if(e)e.scrollIntoView({block:'nearest'})}
if(Date.now()>hold){$('now').className='';$('now').textContent=!S.disk?S.why:S.slot>=0?'Loaded: '+S.name+' ('+S.bank+' '+(S.slot+1)+')':''}}
const loop=()=>tick().catch(()=>say('No connection to the panel',1)).finally(()=>setTimeout(loop,1000));loop()</script></html>)LIB";

static String js(const String& s) { String o = "\""; for (unsigned i = 0; i < s.length(); i++) { char c = s[i]; if (c == '"' || c == '\\') o += '\\'; if ((uint8_t)c >= 32) o += c; } return o + "\""; }
static void answer(bool ok, const String& text = "ok") { if (ok) http.send(200, "text/plain", text); else http.send(400, "text/plain", lib::why); }
static bool mine() { if (http.header("X-Rosetta") == "1") return true; http.send(403, "text/plain", "Use the library page"); return false; }
static int num(const char* a, int none = -1000) { return http.hasArg(a) && http.arg(a).length() ? http.arg(a).toInt() : none; }
template <class F> static void change(const char* where, F f) { http.on(where, HTTP_POST, [f] { if (mine()) f(); }); }

static void takeFile() {                                          // the file arrives in pieces
  HTTPUpload& u = http.upload(); static bool ours = false;
  if (u.status == UPLOAD_FILE_START) { ours = http.header("X-Rosetta") == "1"; if (ours) lib::importStart(http.arg("b").length() ? http.arg("b") : u.filename); }
  else if (!ours) return;
  else if (u.status == UPLOAD_FILE_WRITE) lib::importBytes(u.buf, u.currentSize);
  else if (u.status == UPLOAD_FILE_ABORTED) lib::importCancel();
}
static void sendBank() {
  String b = http.arg("b"); if (!lib::open(b)) { answer(false); return; }
  std::vector<uint8_t> o; uint8_t m[160]; o.reserve(lib::count * 530 + 1);
  for (int i = 0; i < lib::count; i++) { if (!jvpatch::intact(lib::cur[i])) continue;
    for (int k = 0; k < 5; k++) { uint32_t n = jvpatch::dt1(lib::cur[i], k, i < 64 ? 1 : 2, 0x40 + (i & 63), lib::cur[i].toneLen, m); o.insert(o.end(), m, m + n); } }
  http.sendHeader("Content-Disposition", "attachment; filename=\"" + b + ".syx\""); http.setContentLength(o.size()); http.send(200, "application/octet-stream", "");
  if (o.size()) http.client().write(o.data(), o.size());
}
static void begin() {
  http.on("/", [] { http.sendHeader("Cache-Control", "no-store"); http.send_P(200, "text/html", PAGE); });
  http.on("/lib/state", [] {
    String n; if (lib::slot >= 0 && lib::open(lib::bank) && lib::slot < lib::count) n = jvpatch::name(lib::cur[lib::slot]);
    http.send(200, "application/json", String("{\"disk\":") + (lib::disk ? "true" : "false") + ",\"why\":" + js(lib::why) + ",\"rev\":" + lib::rev + ",\"part\":" + lib::part + ",\"bank\":" + js(lib::bank) + ",\"slot\":" + lib::slot + ",\"name\":" + js(n) + "}");
  });
  http.on("/lib/list", [] { String s = "["; for (auto& b : lib::banks()) s += String(s.length() > 1 ? "," : "") + "{\"name\":" + js(b.name) + ",\"n\":" + b.n + "}"; http.send(200, "application/json", s + "]"); });
  http.on("/lib/bank", [] {
    if (!lib::open(http.arg("b"))) { answer(false); return; }
    String s = "["; for (int i = 0; i < lib::count; i++) s += String(i ? "," : "") + js(jvpatch::intact(lib::cur[i]) ? jvpatch::name(lib::cur[i]) : String("(damaged)"));
    http.send(200, "application/json", s + "]");
  });
  http.on("/lib/export", sendBank);
  change("/lib/load", [] { answer(lib::load(http.arg("b"), num("i"))); });
  change("/lib/step", [] { answer(lib::step(num("d", 1))); });
  change("/lib/part", [] { answer(lib::setPart(num("p"))); });
  change("/lib/play", [] { uint8_t m[3] = {(uint8_t)(0x90 | lib::channel()), 60, (uint8_t)(num("on") == 1 ? 100 : 0)}; midiio::send(m, 3); answer(true); });
  change("/lib/save", [] { int i = num("i"); if (i == -1000) { http.send(400, "text/plain", "Which patch?"); return; } answer(lib::save(http.arg("b"), i, http.arg("name"))); });
  change("/lib/rename", [] { answer(lib::rename(http.arg("b"), num("i"), http.arg("name"))); });
  change("/lib/drop", [] { answer(lib::drop(http.arg("b"), num("i"))); });
  change("/lib/new", [] { String n; bool ok = lib::create(http.arg("b"), n); answer(ok, n); });
  change("/lib/bankname", [] { String n; bool ok = lib::renameBank(http.arg("b"), http.arg("to"), n); answer(ok, n); });
  change("/lib/dropbank", [] { answer(lib::dropBank(http.arg("b"))); });
  change("/lib/format", [] { if (lib::disk) { http.send(400, "text/plain", "The disk is fine, not formatting it"); return; } answer(lib::format()); });
  http.on("/lib/import", HTTP_POST, [] {
    if (!mine()) return; if (!lib::importEnd()) { answer(false); return; }
    String s = "{\"banks\":["; for (size_t i = 0; i < lib::inBanks.size(); i++) s += String(i ? "," : "") + js(lib::inBanks[i]);
    const auto& r = lib::reader; http.send(200, "application/json", s + "],\"patches\":" + r.patches + ",\"partial\":" + r.partial + ",\"damaged\":" + r.damaged + ",\"other\":" + (r.otherModel + r.notPatch) + ",\"changed\":" + lib::inFitted + "}");
  }, takeFile);
}
}  // namespace libweb
