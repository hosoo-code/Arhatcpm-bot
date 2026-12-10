"""Front-end for the web version.

CSS and JS are served as separate, content-hashed files (/assets/<hash>.css|js) with
`Cache-Control: immutable`, pre-gzipped once at import time. The HTML shell is tiny and is
revalidated with an ETag (304 = a few hundred bytes), so repeat visits cost almost nothing
and a deploy automatically busts the cache because the hash in the URL changes.
"""
import gzip
import hashlib
import re

STYLE = r"""
:root{color-scheme:dark light;
--bg:#0a0d13;--card:#121724;--card2:#171d2c;--line:#232c40;--tx:#eef1f6;--mut:#8d99ae;
--acc:#34d399;--acc-ink:#04120c;--acc2:#fbbf24;--bad:#f87171;--glow:rgba(52,211,153,.12);
--r:16px;--shadow:0 10px 30px -14px rgba(0,0,0,.7)}
@media (prefers-color-scheme:light){:root{--bg:#f2f5fa;--card:#fff;--card2:#f7f9fc;--line:#dde3ee;--tx:#0f1729;--mut:#5b6678;
--acc:#059669;--acc-ink:#fff;--acc2:#b45309;--bad:#dc2626;--glow:rgba(5,150,105,.10);--shadow:0 10px 30px -16px rgba(15,23,41,.25)}}
*{box-sizing:border-box}html,body{margin:0}
body{background:radial-gradient(900px 420px at 50% -140px,var(--glow),transparent) no-repeat,var(--bg);color:var(--tx);
font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;padding:0 max(16px,env(safe-area-inset-right)) calc(72px + env(safe-area-inset-bottom)) max(16px,env(safe-area-inset-left));min-height:100vh;min-height:100dvh;
-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
main{max-width:760px;margin:0 auto}
#login{max-width:460px;margin:8vh auto 0}
header{display:flex;justify-content:space-between;align-items:center;padding:20px 0 8px}
.brand{display:flex;align-items:center;gap:10px;font-weight:800;letter-spacing:.6px}
.brand i{width:30px;height:30px;border-radius:9px;background:linear-gradient(135deg,var(--acc),#38bdf8);display:grid;place-items:center;
color:var(--acc-ink);font-style:normal;font-size:15px}
.brand span{color:var(--acc)}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:18px;margin:14px 0;box-shadow:var(--shadow)}
h1{font-size:26px;line-height:1.2;margin:4px 0 8px}h2{font-size:18px;margin:0 0 10px}
.mut{color:var(--mut);font-size:14px}
input,select{width:100%;padding:13px 14px;border-radius:12px;border:1px solid var(--line);background:var(--bg);color:var(--tx);
font:inherit;margin:6px 0;transition:border-color .15s,box-shadow .15s}
input:focus{outline:0;border-color:var(--acc);box-shadow:0 0 0 3px var(--glow)}
button{font:inherit;font-weight:700;border:0;border-radius:12px;padding:12px 16px;background:var(--acc);color:var(--acc-ink);cursor:pointer;
transition:transform .08s,filter .15s,background .15s;position:relative}
button:hover:not(:disabled){filter:brightness(1.08)}button:active:not(:disabled){transform:scale(.97)}
button:focus-visible,a:focus-visible,input:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
button.ghost{background:transparent;color:var(--tx);border:1px solid var(--line)}
button.ghost:hover:not(:disabled){background:var(--card2);filter:none}
button.warn{background:var(--acc2);color:#1a1100}
button:disabled{opacity:.55;cursor:default}
button.busy{color:transparent!important;pointer-events:none}
button.busy::after{content:"";position:absolute;inset:0;margin:auto;width:18px;height:18px;border-radius:50%;
border:2px solid var(--acc-ink);border-right-color:transparent;animation:spin .7s linear infinite}
button.ghost.busy::after{border-color:var(--tx);border-right-color:transparent}
@keyframes spin{to{transform:rotate(360deg)}}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.card>.row:first-child{margin-bottom:12px}
header button,#refresh{padding:8px 14px;font-size:14px}.grow{flex:1}
.stats{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
.stat{background:var(--card2);border:1px solid var(--line);border-radius:12px;padding:12px;min-width:0}
.stat b{display:block;font-size:20px;margin-top:2px;overflow:hidden;text-overflow:ellipsis}
.sk{color:transparent!important;border-radius:6px;background:linear-gradient(90deg,var(--line),var(--card2),var(--line));
background-size:200% 100%;animation:sh 1.2s linear infinite;user-select:none}
@keyframes sh{to{background-position:-200% 0}}
.tabs{display:flex;gap:4px;margin:16px 0;padding:4px;background:var(--card);border:1px solid var(--line);border-radius:14px}
.tabs button{flex:1;background:transparent;color:var(--mut);padding:10px 8px;font-size:15px}
.tabs button.on{background:var(--acc);color:var(--acc-ink)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(158px,1fr));gap:10px}
.pack{background:var(--card2);border:1px solid var(--line);border-radius:14px;padding:14px;position:relative;
transition:transform .15s,border-color .15s}
.pack:hover{transform:translateY(-2px);border-color:var(--acc)}
.pack.best{border-color:var(--acc);box-shadow:0 0 0 1px var(--acc) inset}
.pack b{font-size:20px;display:block}
.pack .price{color:var(--acc);font-weight:700;margin:4px 0 10px}
.pack{display:flex;flex-direction:column}.pack button{margin-top:auto;width:100%;padding:12px 6px;font-size:15px;white-space:nowrap}
.tag{display:inline-block;font-size:12px;padding:2px 8px;border-radius:99px;background:var(--line);color:var(--mut);margin-left:6px;vertical-align:middle}
.tag.hot{background:var(--acc);color:var(--acc-ink);margin:0 0 6px;display:inline-block}
.svc{display:flex;justify-content:space-between;gap:10px;align-items:center;padding:12px 0;border-bottom:1px solid var(--line)}
.svc:last-child{border:0}
.form{padding:2px 0 12px}.form button{width:100%;margin-top:6px}
.toast{position:fixed;left:16px;right:16px;bottom:calc(16px + env(safe-area-inset-bottom));max-width:728px;margin:auto;background:var(--card);border:1px solid var(--line);
border-left:4px solid var(--acc);border-radius:12px;padding:14px;z-index:9;white-space:pre-line;box-shadow:var(--shadow);animation:up .2s ease-out}
@keyframes up{from{transform:translateY(12px);opacity:0}}
.toast.bad{border-left-color:var(--bad)}.banner{border-left:4px solid var(--acc2)}
table{width:100%;border-collapse:collapse;font-size:14px}
td,th{text-align:left;padding:8px 6px;border-bottom:1px solid var(--line);word-break:break-word}
.hide{display:none!important}
header{position:sticky;top:0;z-index:5;margin:0 -16px;padding:14px 16px;backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);
background:color-mix(in srgb,var(--bg) 78%,transparent)}
.hero{display:grid;gap:8px;margin:14px 0 4px}.hero li{list-style:none;color:var(--mut);font-size:14px}
.hero{padding:0}.hero li::before{content:"";}
.sk-line{height:16px;margin:10px 0;border-radius:8px}.sk-line.s{width:55%}.sk-box{height:78px;border-radius:12px;margin:8px 0}
.stat.coin b{background:linear-gradient(90deg,var(--acc),#38bdf8);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.stat.coin b.sk{-webkit-text-fill-color:transparent}
.ico{display:inline-grid;place-items:center;width:34px;height:34px;border-radius:10px;background:var(--card2);border:1px solid var(--line);margin-right:10px;font-size:17px;vertical-align:middle}
.svc .lbl{display:flex;align-items:center;flex-wrap:wrap;gap:2px;min-width:0}
.pack .ci{font-size:22px;display:block;margin-bottom:4px}
.admin main{max-width:1100px}
@media (min-width:700px){body{padding-top:8px}h1{font-size:30px}.card{padding:22px}#svcs{display:grid;grid-template-columns:1fr 1fr;column-gap:28px}
#svcs>div:nth-last-child(2):nth-child(odd) .svc{border-bottom:0}}
@media (min-width:960px){header{margin:0;padding:14px 0;background:transparent;backdrop-filter:none}main{max-width:1120px}
#app{display:grid;grid-template-columns:330px minmax(0,1fr);gap:0 20px;align-items:start}
#app>.card:first-child .stats{grid-template-columns:1fr}
#app>.card:first-child{grid-column:1;grid-row:1/span 6;position:sticky;top:16px;margin-top:0}
#app>:not(:first-child){grid-column:2}#app>.tabs{margin-top:0}
.admin #panel{display:grid;grid-template-columns:1fr 1fr;gap:0 16px;align-items:start}.admin #panel>.card:nth-child(n+4){grid-column:1/-1}}
@media (min-width:1400px){main{max-width:1240px}}
@media (pointer:coarse){button,input{min-height:44px}.tabs button{min-height:44px}}
@media (max-width:420px){.tabs button{font-size:13px;padding:10px 2px;white-space:nowrap}}
@media (max-width:360px){body{font-size:15px}.stat b{font-size:17px}.card{padding:14px}}
@media (max-width:420px){.stats{grid-template-columns:1fr 1fr}h1{font-size:22px}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

APP_JS = r"""
const $=s=>document.querySelector(s);
const fmt=n=>Number(n).toLocaleString('en-US');
function el(tag,attrs,...kids){const e=document.createElement(tag);for(const k in (attrs||{})){if(k==='class')e.className=attrs[k];else if(k.startsWith('on'))e.addEventListener(k.slice(2),attrs[k]);else e.setAttribute(k,attrs[k]);}for(const c of kids){if(c==null)continue;e.append(c.nodeType?c:document.createTextNode(String(c)));}return e;}
async function api(path,body){
 const ac=new AbortController(),to=setTimeout(()=>ac.abort(),45000);let r;
 try{r=await fetch(path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-Requested-With':'fetch'},body:body===undefined?undefined:JSON.stringify(body),signal:ac.signal})}
 catch(e){throw new Error(e.name==='AbortError'?'Сервер хариу өгсөнгүй. Дахин оролдоно уу.':'Сүлжээний алдаа.')}finally{clearTimeout(to)}
 let j={};try{j=await r.json()}catch(e){}
 if(!r.ok){const e=new Error(j.error||('Алдаа '+r.status));e.status=r.status;e.data=j;throw e}return j}
let toastT;function toast(msg,bad){const t=$('#toast');t.replaceChildren(el('div',{class:'toast'+(bad?' bad':''),role:'status'},msg));clearTimeout(toastT);toastT=setTimeout(()=>t.replaceChildren(),7000)}
async function busyBtn(btn,fn){if(btn){btn.classList.add('busy');btn.disabled=true}try{return await fn()}finally{if(btn){btn.classList.remove('busy');btn.disabled=false}}}
let me=null,busy=false,haveAcc=false;
const cget=k=>{try{return JSON.parse(localStorage.getItem('arhat_'+k))}catch(e){return null}};
const cset=(k,v)=>{try{v==null?localStorage.removeItem('arhat_'+k):localStorage.setItem('arhat_'+k,JSON.stringify(v))}catch(e){}};
const ICO={w16:'🏎️',horns:'📯',fuel:'⛽',damage:'🛡️',smoke:'💨',rank:'👑',fix:'🛠️',animations:'🎬',wheels:'🛞',houses:'🏠',levels:'🏁',ultimate:'⚡',change_id:'🆔',money:'💰',coin:'🪙',change_email:'✉️',change_pass:'🔑'};
const STATS=['#sMoney','#sCoin','#sCars','#sId'];
function skeleton(on){STATS.forEach(s=>{const n=$(s);n.classList.toggle('sk',on);if(on)n.textContent='00000'})}
function show(which){$('#boot').classList.add('hide');if(which==='login'){cset('me',null);cset('acc',null)}$('#login').classList.toggle('hide',which!=='login');$('#app').classList.toggle('hide',which!=='app');$('#logout').classList.toggle('hide',which!=='app')}
async function loadMe(){me=await api('/api/me');if(!me.logged_in){show('login');return false}cset('me',me);show('app');renderAll();return true}
function applyAccount(a){haveAcc=true;cset('acc',a);skeleton(false);$('#accName').textContent=a.name||me.email;$('#sMoney').textContent=fmt(a.money);$('#sCoin').textContent=fmt(a.coin);$('#sCars').textContent=fmt(a.cars);$('#sId').textContent=a.local_id||'-'}
async function loadAccount(force,pending){if(!haveAcc)skeleton(true);try{applyAccount(await(pending||api('/api/account'+(force?'?fresh=1':''))))}catch(e){skeleton(false);if(!haveAcc)STATS.forEach(s=>$(s).textContent='-');if(e.status===401){show('login')}else toast(e.message,true)}}
function renderAll(){
 $('#freeNote').textContent=me.free?'✅ Key/админ эрхтэй: бүх үйлчилгээ үнэгүй.':'';
 let best=null;me.packs.forEach(p=>{const r=p.coins/p.price;if(!best||r>best.r)best={r,id:p.id}});
 $('#packs').replaceChildren(...me.packs.map(p=>el('div',{class:'pack'+(p.id===best.id&&me.packs.length>2?' best':'')},
  p.id===best.id&&me.packs.length>2?el('span',{class:'tag hot'},'🔥 Хамгийн хямд'):null,
  el('span',{class:'ci'},'🪙'),el('b',{},fmt(p.coins)+' coin'),p.money?el('div',{class:'mut'},'+ '+fmt(p.money)+' money'):null,el('div',{class:'price'},fmt(p.price)+' ₮'),
  el('button',{onclick:e=>buyPack(p,e.currentTarget)},'Худалдан авах'))));
 $('#svcs').replaceChildren(...me.services.map(s=>{
  const cr=me.credits[s.id]||0;const f=el('div',{class:'form hide'});const inputs={};
  s.fields.forEach(fl=>{const i=el('input',{type:fl.type==='number'?'text':fl.type,placeholder:fl.label,autocomplete:'off','aria-label':fl.label});if(fl.type==='number')i.setAttribute('inputmode','numeric');inputs[fl.name]=i;f.append(i)});
  if(s.fields.length)f.append(el('button',{onclick:e=>runSvc(s,inputs,e.currentTarget)},'Ажиллуулах'));
  const label=el('div',{class:'lbl'},el('span',{class:'ico'},ICO[s.id]||'⚙️'),s.label,el('span',{class:'tag'},s.price>0?fmt(s.price)+' ₮':'үнэгүй'),cr?el('span',{class:'tag'},'эрх: '+cr):null);
  const act=s.fields.length?el('button',{class:'ghost',onclick:()=>f.classList.toggle('hide')},'Нээх'):el('button',{onclick:e=>runSvc(s,{},e.currentTarget)},'Ажиллуулах');
  return el('div',{},el('div',{class:'svc'},label,act),f)}));
}
async function buyPack(p,btn){if(busy)return;busy=true;try{await busyBtn(btn,async()=>{const r=await api('/api/coin/buy',{pack:p.id});location.href=r.url})}catch(e){toast(e.message,true);busy=false}}
async function runSvc(s,inputs,btn){if(busy)return;const params={};for(const k in inputs)params[k]=inputs[k].value;
 busy=true;try{await busyBtn(btn,async()=>{const r=await api('/api/service/run',{service:s.id,params});me.credits=r.credits;renderAll();toast((r.ok?'✅ ':'❌ ')+(r.message||(r.ok?'Амжилттай':'Амжилтгүй'))+(r.refunded?'\nТөлсөн эрх буцаан олгогдлоо.':''),!r.ok);loadAccount()})}
 catch(e){if(e.status===402){if(confirm(s.label+' — '+fmt(e.data.price)+' ₮ төлөх үү?')){try{const b=await api('/api/service/buy',{service:s.id});location.href=b.url}catch(x){toast(x.message,true)}}}else toast(e.message,true)}finally{busy=false}}
async function track(oid){
 const b=$('#banner');b.replaceChildren(el('div',{class:'card banner'},'⏳ Төлбөрийн баталгаажуулалтыг хүлээж байна...'));
 for(let i=0;i<400;i++){let o;try{o=await api('/api/order/'+oid)}catch(e){if(e.status===401){b.replaceChildren();return}await new Promise(r=>setTimeout(r,4000));continue}
  if(o.status==='done'){b.replaceChildren();history.replaceState(null,'','/');await loadMe();loadAccount(true);
   if(o.kind==='coin')toast('✅ Төлбөр баталгаажлаа!\n🪙 Coin: '+fmt(o.coin_before)+' → '+fmt(o.coin_after)+(o.money_after!=null?'\n💰 Money: '+fmt(o.money_before)+' → '+fmt(o.money_after):''));
   else toast('✅ Төлбөр баталгаажлаа! «Үйлчилгээнүүд» хэсгээс ажиллуулна уу.');
   if(o.kind==='service'){document.querySelector('[data-t=svc]').click()}return}
  if(o.status==='paid'){b.replaceChildren(el('div',{class:'card banner'},'⚠️ Төлбөр орсон. '+(o.error?o.error:'Боловсруулж байна...'),' ',el('button',{class:'warn',onclick:async e=>{await busyBtn(e.currentTarget,async()=>{try{await api('/api/order/'+oid+'/retry',{})}catch(x){toast(x.message,true)}})}},'Дахин оролдох')))}
  else if(['expired','error','mismatch'].includes(o.status)){b.replaceChildren(el('div',{class:'card banner'},'Захиалга '+o.status+'. Дахин оролдоно уу.'));history.replaceState(null,'','/');return}
  else if(o.url){b.replaceChildren(el('div',{class:'card banner'},'⏳ Төлбөр хүлээж байна... ',el('a',{href:o.url,style:'color:var(--acc)'},'Төлбөрийн хуудас нээх')))}
  await new Promise(r=>setTimeout(r,i<30?3000:8000))}
}
$('#loginForm').addEventListener('submit',async e=>{e.preventDefault();const b=$('#loginBtn');
 try{await busyBtn(b,async()=>{await api('/api/login',{email:$('#email').value.trim(),password:$('#password').value});$('#password').value='';
  const acc=api('/api/account');acc.catch(()=>{});await loadMe();loadAccount(false,acc);const q=new URLSearchParams(location.search).get('order');if(q)track(q)})}catch(e){toast(e.message,true)}});
$('#logout').addEventListener('click',async()=>{try{await api('/api/logout',{})}catch(e){}me=null;haveAcc=false;show('login')});
$('#refresh').addEventListener('click',e=>busyBtn(e.currentTarget,()=>loadAccount(true)));
$('#keyBtn').addEventListener('click',e=>busyBtn(e.currentTarget,async()=>{try{await api('/api/redeem',{key:$('#keyIn').value});$('#keyIn').value='';await loadMe();toast('✅ Key идэвхжлээ. Бүх үйлчилгээ үнэгүй.')}catch(x){toast(x.message,true)}}));
document.querySelectorAll('.tabs button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.tabs button').forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-selected',x===b)});['coin','svc','key'].forEach(t=>$('#tab-'+t).classList.toggle('hide',t!==b.dataset.t))}));
(async()=>{
 // /api/me and /api/account are requested in parallel: the slow CPM lookup no longer waits for the first round trip.
 const c=cget('me'),ca=cget('acc');
 if(c&&c.logged_in){me=c;show('app');renderAll();if(ca)applyAccount(ca)}  // instant paint from last visit, revalidated below
 const acc=api('/api/account');acc.catch(()=>{});
 let ok=false;try{ok=await loadMe()}catch(e){show('login');toast(e.message,true)}
 if(ok){loadAccount(false,acc);const q=new URLSearchParams(location.search).get('order');if(q)track(q)}
})();
"""

ADMIN_JS = r"""
const $=s=>document.querySelector(s);const fmt=n=>Number(n).toLocaleString('en-US');
function el(tag,attrs,...kids){const e=document.createElement(tag);for(const k in (attrs||{})){if(k==='class')e.className=attrs[k];else if(k.startsWith('on'))e.addEventListener(k.slice(2),attrs[k]);else e.setAttribute(k,attrs[k]);}for(const c of kids){if(c==null)continue;e.append(c.nodeType?c:document.createTextNode(String(c)));}return e;}
async function api(path,body){const r=await fetch(path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-Requested-With':'fetch'},body:body===undefined?undefined:JSON.stringify(body)});let j={};try{j=await r.json()}catch(e){}if(!r.ok){const e=new Error(j.error||('Алдаа '+r.status));e.status=r.status;throw e}return j}
let tt;function toast(m,bad){const t=$('#toast');t.replaceChildren(el('div',{class:'toast'+(bad?' bad':''),role:'status'},m));clearTimeout(tt);tt=setTimeout(()=>t.replaceChildren(),5000)}
const dt=t=>t?new Date(t*1000).toLocaleString():'-';
async function act(fn){try{await fn();await load()}catch(e){toast(e.message,true)}}
async function load(){let s;try{s=await api('/admin/api/state')}catch(e){if(e.status===401){$('#login').classList.remove('hide');$('#panel').classList.add('hide');$('#logout').classList.add('hide');return}throw e}
 $('#login').classList.add('hide');$('#panel').classList.remove('hide');$('#logout').classList.remove('hide');
 $('#rev').textContent=fmt(s.revenue)+' ₮';$('#paidN').textContent=s.paid_orders;
 $('#prices').replaceChildren(...s.services.map(v=>{const i=el('input',{value:v.price,inputmode:'numeric',style:'width:130px','aria-label':v.label});return el('div',{class:'svc'},el('div',{},v.label),el('div',{class:'row'},i,el('button',{onclick:()=>act(async()=>{await api('/admin/api/prices',{service:v.id,price:Number(i.value)});toast('Хадгалсан')})},'Хадгалах')))}));
 $('#packs').replaceChildren(...s.packs.map(p=>{const a=el('input',{value:p.price,inputmode:'numeric',style:'width:100px'}),b=el('input',{value:p.coins,inputmode:'numeric',style:'width:110px'}),c=el('input',{value:p.money,inputmode:'numeric',style:'width:120px'}),on=el('input',{type:'checkbox',style:'width:auto'});on.checked=!!p.active;
  return el('div',{class:'svc'},el('div',{class:'row'},a,'₮',b,'coin','+',c,'money',el('label',{},on,' идэвхтэй')),el('button',{onclick:()=>act(async()=>{await api('/admin/api/pack',{id:p.id,price:Number(a.value),coins:Number(b.value),money:Number(c.value),active:on.checked});toast('Хадгалсан')})},'Хадгалах'))}));
 $('#keys').replaceChildren(el('table',{},el('tr',{},el('th',{},'Key'),el('th',{},'Төлөв'),el('th',{},'')),...s.keys.map(k=>el('tr',{},el('td',{},k.access_key),el('td',{},k.used_by?('ашигласан '+dt(k.used_at)):'шинэ'),el('td',{},k.used_by?'':el('button',{class:'ghost',onclick:()=>act(()=>api('/admin/api/keys/delete',{key:k.access_key}))},'Устгах'))))));
 $('#orders').replaceChildren(el('tr',{},...['Огноо','Хэрэглэгч','Төрөл','Дүн','Төлөв',''].map(h=>el('th',{},h))),...s.orders.map(o=>el('tr',{},el('td',{},dt(o.created_at)),el('td',{},o.uid),el('td',{},o.kind+':'+o.item),el('td',{},fmt(o.amount)+' ₮'),el('td',{},o.status+(o.error?(' — '+o.error):'')),el('td',{},o.status==='paid'?el('button',{class:'warn',onclick:()=>act(()=>api('/admin/api/order/retry',{id:o.id}))},'Дахин оролдох'):''))));
 $('#users').replaceChildren(el('tr',{},...['Имэйл','Нэр','Сүүлд','Үнэгүй','Хаасан'].map(h=>el('th',{},h))),...s.users.map(u=>el('tr',{},el('td',{},u.email),el('td',{},u.name||''),el('td',{},dt(u.last_login)),el('td',{},el('button',{class:'ghost',onclick:()=>act(()=>api('/admin/api/user',{uid:u.uid,free:!u.free}))},u.free?'Тийм ✓':'Үгүй')),el('td',{},el('button',{class:'ghost',onclick:()=>act(()=>api('/admin/api/user',{uid:u.uid,banned:!u.banned}))},u.banned?'Хаасан ✓':'Үгүй')))))}
$('#lf').addEventListener('submit',e=>{e.preventDefault();act(async()=>{await api('/admin/api/login',{password:$('#pw').value});$('#pw').value=''})});
$('#logout').addEventListener('click',()=>act(()=>api('/admin/api/logout',{})));
$('#npAdd').addEventListener('click',()=>act(async()=>{await api('/admin/api/pack',{id:'new',price:Number($('#npPrice').value),coins:Number($('#npCoins').value),money:Number($('#npMoney').value||0),active:true});toast('Нэмсэн')}));
$('#kNew').addEventListener('click',()=>act(async()=>{const r=await api('/admin/api/keys/create',{count:Number($('#kCount').value||1)});$('#kNewOut').textContent=r.keys.join('\n')}));
load().catch(e=>toast(e.message,true));
"""


def _minify_css(s):
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s*([{};,>])\s*", r"\1", s)
    return s.strip()


def _asset(body, ext, mime):
    raw = body.encode("utf-8")
    h = hashlib.sha256(raw).hexdigest()[:12]
    gz = gzip.compress(raw, 9, mtime=0)
    return h, "/assets/%s.%s" % (h, ext), {"raw": raw, "gz": gz, "mime": mime}


_CSS_H, CSS_URL, _CSS = _asset(_minify_css(STYLE), "css", "text/css; charset=utf-8")
_APPJS_H, APP_JS_URL, _APPJS = _asset(APP_JS, "js", "application/javascript; charset=utf-8")
_ADMJS_H, ADMIN_JS_URL, _ADMJS = _asset(ADMIN_JS, "js", "application/javascript; charset=utf-8")

# "/assets/<name>" -> payload. Looked up by file name only, so the cache key is the content hash.
ASSETS = {u.rsplit("/", 1)[1]: a for u, a in ((CSS_URL, _CSS), (APP_JS_URL, _APPJS), (ADMIN_JS_URL, _ADMJS))}

_FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' "
            "fill='%2334d399'/%3E%3Ctext x='16' y='22' font-size='17' font-family='Arial' font-weight='700' text-anchor='middle' "
            "fill='%2304120c'%3EA%3C/text%3E%3C/svg%3E")


def _head(title, preload=''):
    return ('<!doctype html><html lang="mn"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="color-scheme" content="dark light"><meta name="theme-color" content="#0a0d13">'
            '<title>%s</title><link rel="icon" href="%s">'
            '<link rel="stylesheet" href="%s">%s</head>' % (title, _FAVICON, CSS_URL, preload))


INDEX_HTML = _head("ARHAT CPM", '<link rel="preload" href="%s" as="script">' % APP_JS_URL) + r"""<body><main>
<header><div class="brand"><i>A</i><div>ARHAT <span>CPM</span></div></div><button id="logout" class="ghost hide">Гарах</button></header>
<div id="banner"></div>
<section id="boot" class="card" aria-hidden="true"><div class="sk sk-line"></div><div class="sk sk-line s"></div><div class="sk sk-box"></div></section>
<section id="login" class="card hide"><h1>CPM аккаунтаараа нэвтэрнэ үү</h1>
<p class="mut">Таны CPM имэйл болон нууц үгийг зөвхөн таны аккаунт дээр үйлчилгээ үзүүлэхэд ашиглана. Нууц үг шифрлэгдэж хадгалагдана.</p>
<ul class="hero"><li>⚡ Хурдан, автомат үйлчилгээ</li><li>🔒 Нууц үг шифрлэгдэж хадгалагдана</li><li>🪙 Төлбөр ормогц coin автоматаар нэмэгдэнэ</li></ul>
<form id="loginForm"><input id="email" type="email" autocomplete="username" placeholder="CPM имэйл" required>
<input id="password" type="password" autocomplete="current-password" placeholder="Нууц үг" required>
<button id="loginBtn" style="width:100%;margin-top:8px">Нэвтрэх</button></form></section>
<section id="app" class="hide">
<div class="card"><div class="row"><h2 class="grow" id="accName">...</h2><button class="ghost" id="refresh">Шинэчлэх</button></div>
<div class="stats"><div class="stat"><span class="mut">💰 Money</span><b id="sMoney" class="sk">00000</b></div><div class="stat coin"><span class="mut">🪙 Coin</span><b id="sCoin" class="sk">00000</b></div>
<div class="stat"><span class="mut">🚗 Машин</span><b id="sCars" class="sk">00000</b></div><div class="stat"><span class="mut">🆔 ID</span><b id="sId" class="sk">00000</b></div></div>
<p class="mut" id="freeNote"></p></div>
<div class="tabs" role="tablist"><button role="tab" aria-selected="true" data-t="coin" class="on">🪙 Coin багц</button><button role="tab" aria-selected="false" data-t="svc">⚙️ Үйлчилгээ</button><button role="tab" aria-selected="false" data-t="key">🔑 Key</button></div>
<div id="tab-coin" class="card"><h2>Coin тариф</h2><p class="mut">Төлбөр ормогц coin таны аккаунтад автоматаар нэмэгдэнэ. Аккаунтын дээд хязгаар 500,000 coin.</p><div class="grid" id="packs"></div></div>
<div id="tab-svc" class="card hide"><h2>Үйлчилгээнүүд</h2><div id="svcs"></div></div>
<div id="tab-key" class="card hide"><h2>Key идэвхжүүлэх</h2><p class="mut">Key идэвхжүүлсэн бол бүх үйлчилгээ үнэгүй.</p>
<input id="keyIn" placeholder="ARHAT-XXXXXXXXXXXX" autocomplete="off"><button id="keyBtn">Идэвхжүүлэх</button></div>
</section><div id="toast"></div></main>
<script src="%APPJS%" defer></script></body></html>""".replace("%APPJS%", APP_JS_URL)

ADMIN_HTML = _head("ARHAT CPM Admin", '<link rel="preload" href="%s" as="script">' % ADMIN_JS_URL).replace("<body>", "") + r"""<body class="admin"><main>
<header><div class="brand"><i>A</i><div>ARHAT <span>Admin</span></div></div><button id="logout" class="ghost hide">Гарах</button></header>
<section id="login" class="card hide"><h2>Админ нэвтрэх</h2><form id="lf"><input id="pw" type="password" placeholder="Админ нууц үг" autocomplete="current-password" required><button style="width:100%">Нэвтрэх</button></form></section>
<section id="panel" class="hide">
<div class="card"><div class="stats"><div class="stat"><span class="mut">Нийт орлого</span><b id="rev">-</b></div><div class="stat"><span class="mut">Төлсөн захиалга</span><b id="paidN">-</b></div></div></div>
<div class="card"><h2>Үйлчилгээний үнэ (0 = үнэгүй)</h2><div id="prices"></div></div>
<div class="card"><h2>Coin багцууд</h2><div id="packs"></div><h2 style="margin-top:16px">Шинэ багц</h2><div class="row"><input id="npPrice" placeholder="Үнэ ₮" inputmode="numeric" class="grow"><input id="npCoins" placeholder="Coin" inputmode="numeric" class="grow"><input id="npMoney" placeholder="+Money (0)" inputmode="numeric" class="grow"><button id="npAdd">Нэмэх</button></div></div>
<div class="card"><h2>Key-үүд</h2><div class="row"><input id="kCount" value="1" inputmode="numeric" style="width:90px"><button id="kNew">Key үүсгэх</button></div><pre id="kNewOut" class="mut" style="white-space:pre-wrap"></pre><div id="keys"></div></div>
<div class="card"><h2>Захиалгууд</h2><div style="overflow:auto"><table id="orders"></table></div></div>
<div class="card"><h2>Хэрэглэгчид</h2><div style="overflow:auto"><table id="users"></table></div></div>
</section><div id="toast"></div></main>
<script src="%ADMJS%" defer></script></body></html>""".replace("%ADMJS%", ADMIN_JS_URL)

INDEX_ETAG = hashlib.sha256(INDEX_HTML.encode()).hexdigest()[:16]
ADMIN_ETAG = hashlib.sha256(ADMIN_HTML.encode()).hexdigest()[:16]
