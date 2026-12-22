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
button:active:not(:disabled){transform:scale(.97)}
.pack{background:linear-gradient(160deg,var(--card2),var(--card));transition:transform .15s,border-color .15s,box-shadow .15s}
.pack:hover{box-shadow:0 12px 28px -16px var(--acc)}
.wk{padding:28px 18px 32px}
.wkic{font-size:46px;animation:bob 1.2s ease-in-out infinite}
.wkok{font-size:56px;animation:pop .35s cubic-bezier(.2,1.6,.4,1)}
.wkbar{height:6px;border-radius:99px;background:var(--line);overflow:hidden;margin:14px 0}
.wkbar i{display:block;height:100%;width:40%;border-radius:99px;background:linear-gradient(90deg,var(--acc),#00b8d9);animation:ind 1.1s ease-in-out infinite}
@keyframes ind{0%{margin-left:-40%}100%{margin-left:100%}}
@keyframes bob{50%{transform:translateY(-6px)}}
@keyframes pop{from{transform:scale(.3);opacity:0}}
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
.qov{position:fixed;inset:0;background:rgba(5,8,15,.72);backdrop-filter:blur(4px);z-index:20;display:flex;align-items:flex-end;justify-content:center}
.qbox{background:var(--card);border:1px solid var(--line);border-radius:22px 22px 0 0;width:100%;max-width:520px;max-height:94vh;overflow:auto;padding:0;text-align:center;animation:qup .25s ease-out}
@keyframes qup{from{transform:translateY(40px);opacity:0}to{transform:none;opacity:1}}
.qbox .qh{padding:16px 18px 4px}.qbox .qh:before{content:"";display:block;width:40px;height:4px;border-radius:4px;background:var(--line);margin:0 auto 12px}
.qbox h3{margin:0;font-size:15px;font-weight:600;color:var(--mu,#8a94a6)}
.qamt{font-size:34px;font-weight:800;margin:4px 0 2px;letter-spacing:-.5px}
.qbox .qb{padding:6px 18px 8px}
.qbox img.qr{width:170px;max-width:55%;background:#fff;padding:10px;border-radius:16px;margin:10px auto;display:block;box-shadow:0 8px 28px rgba(0,0,0,.35)}
.qsr{width:100%;box-sizing:border-box;margin:10px 0 0;padding:11px 14px;border-radius:12px;border:1px solid var(--line);background:transparent;color:inherit;font-size:14px}
.qbanks{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:12px 0 6px}
.qbanks a{display:flex;flex-direction:column;align-items:center;gap:5px;padding:9px 2px 7px;border:1px solid var(--line);border-radius:14px;color:inherit;text-decoration:none;font-size:11px;line-height:1.15;word-break:break-word;background:var(--card2,transparent);transition:transform .12s,border-color .12s;min-height:84px}
.qbanks a:active{transform:scale(.95);border-color:var(--acc,#3b82f6)}
.qbanks a img,.qbanks a b{width:42px;height:42px;border-radius:11px;flex:none}
.qbanks a img{object-fit:contain;background:#fff;padding:0;margin:0;max-width:none;box-shadow:none;display:block}
.qbanks a b{background:linear-gradient(135deg,#334155,#1e293b);display:flex;align-items:center;justify-content:center;font-size:17px;font-weight:700;color:#e2e8f0}
.qmore{width:100%;margin:2px 0 8px;padding:10px;border:1px dashed var(--line);border-radius:12px;background:transparent;color:inherit;font-size:13px;cursor:pointer}
.qf{position:sticky;bottom:0;padding:10px 18px 16px;background:linear-gradient(to top,var(--card) 80%,transparent)}
.qpb{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;padding:15px;margin:0 0 6px;border:0;border-radius:14px;font-size:17px;font-weight:800;background:linear-gradient(135deg,#1a73e8,#00b8d9);color:#fff;cursor:pointer;box-shadow:0 6px 20px rgba(26,115,232,.35)}
.qpb:disabled{opacity:.6}
.qpb small{font-weight:500;font-size:12px;opacity:.9;display:block}
.qchips{display:flex;gap:6px;justify-content:center;flex-wrap:wrap;margin:8px 0}.qchips span{border:1px solid var(--line);border-radius:99px;padding:3px 10px;font-size:12px}
.qamt{font-size:22px;font-weight:700;margin:4px 0}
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
body::before{content:"";position:fixed;inset:-20%;z-index:-1;pointer-events:none;
background:radial-gradient(420px 420px at 15% 20%,rgba(56,189,248,.10),transparent 70%),radial-gradient(480px 480px at 85% 70%,var(--glow),transparent 70%);animation:drift 18s ease-in-out infinite alternate}
@keyframes drift{to{transform:translate(3%,4%) scale(1.06)}}
@keyframes fade{from{opacity:0;transform:translateY(6px)}}
#tab-coin,#tab-svc,#tab-key{animation:fade .28s ease-out}
#login{display:grid;gap:8px 32px;padding:24px}
.lg-h h1{background:linear-gradient(90deg,var(--tx),var(--acc));-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.hero li{display:flex;gap:10px;align-items:center;padding:8px 12px;border-radius:12px;background:var(--card2);border:1px solid var(--line)}
.av{display:inline-grid;place-items:center;width:38px;height:38px;border-radius:50%;background:linear-gradient(135deg,var(--acc),#38bdf8);color:var(--acc-ink);font-weight:800;margin-right:10px;vertical-align:middle;flex:none}
.who{display:flex;align-items:center;min-width:0}.who span:last-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bar{height:6px;border-radius:99px;background:var(--line);margin-top:8px;overflow:hidden}.bar i{display:block;height:100%;width:0;border-radius:99px;background:linear-gradient(90deg,var(--acc),#38bdf8);transition:width .8s cubic-bezier(.2,.8,.2,1)}
.gh{font-size:12px;text-transform:uppercase;letter-spacing:.8px;color:var(--mut);margin:18px 0 2px;font-weight:700}.gh:first-child{margin-top:4px}
.search{margin:0 0 6px}
.pack{padding:16px;gap:2px}.pack .top{display:flex;align-items:center;gap:10px}.pack .coinic{width:44px;height:44px;border-radius:14px;display:grid;place-items:center;font-size:24px;background:linear-gradient(135deg,rgba(251,191,36,.25),rgba(251,191,36,.05));border:1px solid rgba(251,191,36,.35);flex:none}
.pack .bonus{display:inline-block;margin:6px 0 0;font-size:12px;font-weight:700;padding:3px 9px;border-radius:99px;background:rgba(56,189,248,.15);color:#38bdf8;align-self:flex-start}
.pack .price{font-size:22px;color:var(--tx);margin:10px 0 0}.pack .per{font-size:12px;color:var(--mut);margin:0 0 12px}
.pack.best{background:linear-gradient(180deg,var(--glow),var(--card2) 60%)}
.pack .top b{font-size:18px;line-height:1.2}
@media (min-width:700px){.grid{grid-template-columns:repeat(auto-fill,minmax(200px,1fr))}}
.foot{text-align:center;color:var(--mut);font-size:13px;margin:28px 0 0}
@media (min-width:860px){#login{grid-template-columns:1.1fr .9fr;max-width:900px;padding:32px;align-items:center}.lg-h h1{font-size:34px}#loginForm{background:var(--card2);border:1px solid var(--line);border-radius:14px;padding:18px}}
.kpis{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin:14px 0}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:14px 16px;box-shadow:var(--shadow);min-width:0}
.kpi span{color:var(--mut);font-size:13px}.kpi b{display:block;font-size:22px;margin-top:2px;overflow:hidden;text-overflow:ellipsis}
.kpi.alert{border-color:var(--acc2)}.kpi.alert b{color:var(--acc2)}
.atabs{display:flex;gap:4px;overflow-x:auto;padding:4px;background:var(--card);border:1px solid var(--line);border-radius:14px;scrollbar-width:none}
.atabs::-webkit-scrollbar{display:none}.atabs button{flex:0 0 auto;background:transparent;color:var(--mut);padding:10px 14px;font-size:14px;white-space:nowrap}
.atabs button.on{background:var(--acc);color:var(--acc-ink)}.atabs button i{font-style:normal;background:var(--acc2);color:#1a1100;border-radius:99px;padding:0 7px;margin-left:6px;font-size:12px}
.toolbar{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}.toolbar input,.toolbar select{margin:0;flex:1;min-width:140px}
.badge{display:inline-block;font-size:12px;font-weight:700;padding:2px 9px;border-radius:99px;background:var(--line);color:var(--mut);white-space:nowrap}
.badge.ok{background:rgba(52,211,153,.16);color:var(--acc)}.badge.wait{background:rgba(251,191,36,.16);color:var(--acc2)}.badge.err{background:rgba(248,113,113,.16);color:var(--bad)}
.sm{padding:6px 10px;font-size:13px;border-radius:9px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}
.mini{background:var(--card2);border:1px solid var(--line);border-radius:14px;padding:12px}.mini label{display:block;font-size:12px;color:var(--mut);margin-top:6px}.mini input{margin:2px 0}
.mini .row{margin-top:8px;justify-content:space-between}
.pr{display:flex;gap:8px;align-items:center;padding:10px 0;border-bottom:1px solid var(--line)}.pr:last-child{border:0}.pr .nm{flex:1;min-width:0}.pr input{width:120px;margin:0}
.keybox{white-space:pre-wrap;word-break:break-all;background:var(--card2);border:1px dashed var(--line);border-radius:12px;padding:10px;margin:10px 0;font:13px ui-monospace,Menlo,monospace}
.tw{overflow:auto;border:1px solid var(--line);border-radius:12px}.tw table{min-width:560px}.tw th{position:sticky;top:0;background:var(--card2);font-size:12px;color:var(--mut);text-transform:uppercase;letter-spacing:.4px}
.empty{padding:22px;text-align:center;color:var(--mut)}
@media (min-width:700px){.kpis{grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}}
.kpi:last-child:nth-child(odd){grid-column:1/-1}
@media (min-width:700px){.kpi:last-child:nth-child(odd){grid-column:auto}}
@media (max-width:480px){#refresh{font-size:0;padding:8px 12px}#refresh::before{content:"⟳";font-size:16px}}
.admin main{max-width:1100px}
@media (min-width:700px){body{padding-top:8px}h1{font-size:30px}.card{padding:22px}#svcs{display:grid;grid-template-columns:1fr 1fr;column-gap:28px}
#svcs>div:nth-last-child(2):nth-child(odd) .svc{border-bottom:0}}
@media (min-width:960px){header{margin:0;padding:14px 0;background:transparent;backdrop-filter:none}main{max-width:1120px}
#app{display:grid;grid-template-columns:330px minmax(0,1fr);gap:0 20px;align-items:start}
#app>.card:first-child .stats{grid-template-columns:1fr}
#app>.card:first-child{grid-column:1;grid-row:1/span 6;position:sticky;top:16px;margin-top:0}
#app>:not(:first-child){grid-column:2}#app>.tabs{margin-top:0}
}
@media (min-width:1400px){main{max-width:1240px}}
@media (pointer:coarse){button,input{min-height:44px}.tabs button{min-height:44px}}
@media (max-width:420px){.tabs button{font-size:13px;padding:10px 2px;white-space:nowrap}}
@media (max-width:360px){body{font-size:15px}.stat b{font-size:17px}.card{padding:14px}}
@media (max-width:420px){.stats{grid-template-columns:1fr 1fr}h1{font-size:22px}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}

.admin{background:radial-gradient(900px 420px at 85% -10%,rgba(56,189,248,.10),transparent 60%),radial-gradient(800px 400px at -10% 0,rgba(52,211,153,.10),transparent 55%),var(--bg)}
.admin .card{border-radius:20px;background:linear-gradient(180deg,var(--card),rgba(18,23,36,.82));margin:14px 0}
.admin .card h2{display:flex;align-items:center;gap:8px;font-size:18px;margin:0 0 14px}
.admin .card h2 .mut{font-size:13px;font-weight:500}
.admin .kpis{gap:12px;margin:16px 0}
.admin .kpi{position:relative;overflow:hidden;padding:16px;border-radius:18px}
.admin .kpi .ki{display:grid;place-items:center;width:34px;height:34px;border-radius:11px;background:var(--card2);border:1px solid var(--line);font-style:normal;font-size:17px;margin-bottom:10px}
.admin .kpi span{display:block;font-size:12px;letter-spacing:.3px;text-transform:uppercase}
.admin .kpi b{font-size:24px;letter-spacing:-.3px}
.admin .kpi.hero{grid-column:1/-1;background:linear-gradient(135deg,rgba(52,211,153,.20),rgba(56,189,248,.10) 60%,var(--card));border-color:rgba(52,211,153,.35)}
.admin .kpi.hero b{font-size:32px;color:var(--acc)}
.admin .kpi.alert{background:linear-gradient(135deg,rgba(251,191,36,.16),var(--card))}
.admin .atabs{position:sticky;top:62px;z-index:4;gap:6px;padding:6px;border-radius:16px;background:rgba(18,23,36,.86);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);margin-bottom:6px}
.admin .atabs button{border-radius:11px;padding:10px 14px;font-weight:600;transition:background .15s,color .15s}
.admin .atabs button.on{background:linear-gradient(135deg,var(--acc),#38bdf8);color:var(--acc-ink);box-shadow:0 6px 16px -8px rgba(52,211,153,.8)}
.admin .pr{padding:12px 0}
.admin .pr input{width:110px;text-align:right;font-weight:700}
.admin .mini{border-radius:16px;padding:14px}
.admin .mini.disc.on{border-color:rgba(251,191,36,.55);background:linear-gradient(135deg,rgba(251,191,36,.14),var(--card2))}
.admin .mini.disc>b{display:block;margin-bottom:6px;font-size:15px}
.admin .badge{padding:3px 10px;font-size:12px}
.admin .badge::before{content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:currentColor;margin-right:6px;vertical-align:middle}
.admin .tw{border-radius:14px}
.admin .tw table{min-width:0;width:100%}
.admin .tw tr:nth-child(even) td{background:rgba(255,255,255,.018)}
.admin .tw td .mut{font-size:12px;margin-top:3px}
.admin .toolbar{gap:10px}
.admin .keybox{border-radius:14px}
@media (max-width:640px){
.admin .tw{border:0;overflow:visible}
.admin .tw table,.admin .tw tr,.admin .tw td{display:block;width:100%}
.admin .tw tr:first-child{display:none}
.admin .tw tr{background:var(--card2);border:1px solid var(--line);border-radius:14px;padding:6px 12px;margin-bottom:10px}
.admin .tw tr:nth-child(even) td{background:transparent}
.admin .tw td{display:flex;justify-content:space-between;align-items:center;gap:12px;border:0;border-bottom:1px solid var(--line);padding:9px 0;text-align:right}
.admin .tw td:last-child{border-bottom:0;justify-content:flex-end;flex-wrap:wrap}
.admin .tw td::before{content:attr(data-l);color:var(--mut);font-size:12px;text-transform:uppercase;letter-spacing:.3px;text-align:left;flex:0 0 auto}
.admin .tw td:last-child::before{display:none}
.admin .tw td:empty{display:none}
.admin .pr{flex-wrap:wrap}.admin .pr .nm{flex:1 1 100%}.admin .pr input{flex:1;width:auto}
}
@media (min-width:700px){.admin .kpi.hero{grid-column:span 2}}
:root{--bg:#0e1217;--card:#151b23;--card2:#1b222c;--line:#2b3340;--mut:#97a1b0;--acc:#ffc933;--acc-ink:#1a1400;--acc2:#5aa9ff;--glow:rgba(255,201,51,.07);--r:10px;--shadow:none;--plate:#f5f3ea;--plate-ink:#10151c;--paint:rgba(245,243,234,.7);--display:Bahnschrift,"DIN Alternate","Roboto Condensed","Arial Narrow",system-ui,sans-serif}
@media (prefers-color-scheme:light){:root{--bg:#eef0f3;--card:#fff;--card2:#f6f7f9;--line:#d8dde5;--mut:#5a6473;--acc:#e0a800;--acc-ink:#1a1400;--acc2:#1f6fd1;--glow:rgba(224,168,0,.08);--plate:#fff;--paint:#c7ccd4}}
body{background:var(--bg)}
h1,h2,.brand,.price,.kpi b,.qamt{font-family:var(--display);letter-spacing:.2px}
h1{font-size:30px;font-weight:800}
header{border-bottom:2px dashed var(--line);margin-bottom:6px;padding-bottom:14px}
.brand i{border-radius:5px;background:var(--plate);color:var(--plate-ink);border:2px solid var(--plate-ink);width:34px;height:26px;font-weight:800;font-size:13px}
.brand span{color:var(--acc)}
.card{border-radius:var(--r);background:var(--card)}
input,select{border-radius:8px;background:var(--card2)}
button{border-radius:8px;letter-spacing:.2px}
button.warn{background:var(--acc2);color:#fff}
.pack{border:0;border-radius:6px;padding:18px 24px;background:var(--card);box-shadow:inset 4px 0 0 var(--paint),inset -4px 0 0 var(--paint)}
.pack:has(.tag.hot){box-shadow:inset 4px 0 0 var(--acc),inset -4px 0 0 var(--acc)}
.pack:hover{box-shadow:inset 4px 0 0 var(--acc),inset -4px 0 0 var(--acc)}
.price{display:inline-block;background:var(--plate);color:var(--plate-ink);border:2px solid var(--plate-ink);border-radius:6px;padding:0 10px;font-weight:800;font-size:24px;line-height:1.35;box-shadow:0 0 0 2px var(--plate)}
.price s{color:#6b7280}
.tag.hot{background:var(--acc);color:var(--acc-ink);border-radius:4px;font-weight:800}
.per{color:var(--mut)}
.admin .kpi.hero{background:var(--card);border-color:var(--line);border-left:4px solid var(--acc)}
.admin .kpi.hero b{color:var(--tx)}
.admin .atabs button.on{background:var(--acc);color:var(--acc-ink);box-shadow:none}
.admin .card{background:var(--card)}
.admin .badge{border-radius:4px}

.pack .price{all:unset}
.pricebox{display:flex;flex-direction:column;align-items:flex-start;gap:6px;margin:12px 0 2px}
.pricebox .was{display:flex;align-items:center;gap:8px;font-size:14px;color:var(--mut)}
.pricebox .was s{text-decoration-thickness:2px}
.pricebox .off{font-size:12px;font-weight:800;padding:2px 7px;border-radius:4px;background:#e5484d;color:#fff}
.pricebox .now{background:var(--plate);color:var(--plate-ink);border:2px solid var(--plate-ink);border-radius:6px;padding:0 10px;font:800 24px/1.35 var(--display);box-shadow:0 0 0 2px var(--plate);white-space:nowrap}
.pack .bonus{white-space:nowrap}
.pack .per{margin:8px 0 12px}
.pack .top b{background:none;-webkit-text-fill-color:currentColor;color:var(--tx)}
#deal{display:flex;align-items:center;gap:14px;padding:12px 14px;margin:0 0 14px;border-radius:8px;border:2px dashed var(--acc);background:var(--glow)}
#deal[hidden]{display:none}
#deal .dpct{font:800 30px/1 var(--display);color:var(--acc)}
#deal .dlbl{font-weight:700}
#deal .dend{font-size:13px;color:var(--mut)}
@media (max-width:480px){.pack{padding:16px 14px}.pricebox .now{font-size:21px}}


#contact{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:center;margin:22px 0 4px}
#contact[hidden]{display:none}
.soc{display:inline-flex;align-items:center;gap:8px;padding:9px 14px;border-radius:8px;border:1px solid var(--line);background:var(--card2);color:var(--tx);text-decoration:none;font-weight:600;font-size:14px}
.soc svg{width:18px;height:18px;flex:none}
.soc.facebook svg{color:#4c8bf5}.soc.instagram svg{color:#e1568d}
.soc:hover{border-color:var(--acc)}
.soc:focus-visible{outline:2px solid var(--acc);outline-offset:2px}


/* ===== ARHAT CPM — PORSCHE INSPIRED GLASS LOGIN / LUXURY DASHBOARD ===== */
:root{
 color-scheme:dark!important;
 --bg:#050608!important;
 --card:rgba(20,23,29,.76)!important;
 --card2:rgba(255,255,255,.045)!important;
 --line:rgba(255,255,255,.12)!important;
 --tx:#f5f5f5!important;
 --mut:#a2a5ad!important;
 --acc:#e9bd58!important;
 --acc-ink:#17130a!important;
 --acc2:#d9a83f!important;
 --glow:rgba(232,184,75,.16)!important;
 --r:20px!important;
 --shadow:0 24px 80px rgba(0,0,0,.48)!important;
}
html,body{background:#050608!important;color:var(--tx)!important}
body{
 background:
  radial-gradient(ellipse at 50% 18%,rgba(43,57,67,.42),transparent 46%),
  radial-gradient(ellipse at 12% 65%,rgba(181,131,43,.09),transparent 35%),
  radial-gradient(ellipse at 90% 75%,rgba(181,131,43,.08),transparent 34%),
  #050608!important;
 font-family:Bahnschrift,"DIN Alternate","Segoe UI",system-ui,sans-serif!important;
 letter-spacing:.1px;
}
body:before{
 content:"";position:fixed;inset:0;z-index:-1;pointer-events:none;
 background:
  radial-gradient(circle at 9% 27%,rgba(236,190,92,.13) 0 2px,transparent 90px),
  radial-gradient(circle at 88% 38%,rgba(236,190,92,.12) 0 3px,transparent 120px),
  radial-gradient(circle at 72% 82%,rgba(236,190,92,.08) 0 2px,transparent 150px);
 animation:arhatAtmosphere 16s ease-in-out infinite alternate;
}
@keyframes arhatAtmosphere{to{transform:translate3d(0,-12px,0) scale(1.035);opacity:.8}}
header{
 background:rgba(7,9,12,.72)!important;
 border-bottom:1px solid rgba(255,255,255,.09);
 backdrop-filter:blur(22px)!important;-webkit-backdrop-filter:blur(22px)!important;
}
.brand{font-size:18px;letter-spacing:1px}
.brand i{
 width:42px!important;height:42px!important;border-radius:13px!important;
 background:linear-gradient(145deg,#fff0ba,#d6a63c 68%,#8f6720)!important;
 color:#191307!important;box-shadow:0 8px 28px rgba(218,170,61,.25);
}
.card{
 background:linear-gradient(145deg,rgba(27,31,39,.86),rgba(13,16,21,.79))!important;
 border:1px solid rgba(255,255,255,.12)!important;
 border-radius:20px!important;
 box-shadow:0 18px 55px rgba(0,0,0,.28),inset 0 1px 0 rgba(255,255,255,.045)!important;
 backdrop-filter:blur(22px)!important;-webkit-backdrop-filter:blur(22px)!important;
}
#login{
 position:relative;isolation:isolate;overflow:hidden;
 display:grid!important;gap:22px!important;
 max-width:540px!important;margin:clamp(42px,8vh,92px) auto 0!important;
 padding:clamp(23px,5vw,38px)!important;
 background:
  radial-gradient(circle at 88% 12%,rgba(224,177,76,.16),transparent 26%),
  linear-gradient(145deg,rgba(30,34,42,.82),rgba(12,15,20,.88))!important;
 border:1px solid rgba(221,180,89,.28)!important;
 box-shadow:0 30px 100px rgba(0,0,0,.58),0 0 55px rgba(211,163,63,.055),inset 0 1px 0 rgba(255,255,255,.09)!important;
}
#login:before{
 content:"";position:absolute;z-index:-1;pointer-events:none;
 width:210px;height:210px;right:-82px;top:-96px;border-radius:50%;
 background:radial-gradient(circle at 35% 30%,#ffe6a5 0,rgba(207,157,58,.48) 17%,rgba(184,133,43,.13) 43%,transparent 70%);
 filter:blur(2px);animation:arhatOrb 8s ease-in-out infinite alternate;
}
#login:after{
 content:"";position:absolute;z-index:-1;pointer-events:none;
 width:145px;height:145px;left:-76px;bottom:5%;border-radius:50%;
 background:radial-gradient(circle at 35% 30%,rgba(255,225,155,.7),rgba(198,145,45,.18) 40%,transparent 72%);
 filter:blur(4px);animation:arhatOrb 10s ease-in-out infinite alternate-reverse;
}
@keyframes arhatOrb{to{transform:translate(12px,16px) scale(1.12);opacity:.65}}
.lg-h{position:relative}
.lg-h:after{
 content:"ARHAT  /  CPM ACCESS";
 display:block;margin-top:18px;padding-top:13px;
 border-top:1px solid rgba(255,255,255,.09);
 color:rgba(226,190,111,.78);font-size:10px;font-weight:800;letter-spacing:2.2px;
}
.lg-h h1{
 font-size:clamp(29px,6vw,39px)!important;line-height:1.15!important;
 letter-spacing:-1.1px!important;
 background:linear-gradient(105deg,#fff 10%,#e9d6a7 58%,#d4a53f 100%)!important;
 -webkit-background-clip:text!important;background-clip:text!important;
 -webkit-text-fill-color:transparent!important;
}
.lg-h p{font-size:15px!important;line-height:1.8!important;color:#aeb3bd!important;max-width:54ch}
.hero{gap:9px!important;margin:18px 0 0!important}
.hero li{
 background:rgba(255,255,255,.045)!important;
 border:1px solid rgba(255,255,255,.085)!important;
 border-radius:13px!important;padding:12px 14px!important;
 color:#c4c7ce!important;font-size:14px!important;
 backdrop-filter:blur(10px);
}
#loginForm{position:relative;z-index:1}
#loginForm>.card{
 background:rgba(5,7,10,.52)!important;
 border:1px solid rgba(220,177,77,.52)!important;
 border-radius:15px!important;
 box-shadow:0 10px 30px rgba(0,0,0,.22)!important;
}
#loginForm input{
 background:rgba(5,8,12,.72)!important;
 border:1px solid rgba(255,255,255,.15)!important;
 color:#fff!important;border-radius:12px!important;
 min-height:51px;padding:14px 16px!important;
}
#loginForm input::placeholder{color:#858b95!important}
#loginForm input:focus{
 border-color:#e5bc60!important;
 box-shadow:0 0 0 3px rgba(229,188,96,.13)!important;
}
#loginBtn{
 background:linear-gradient(135deg,#fff4d4,#e7c16c 52%,#c99a3b)!important;
 color:#17130a!important;border:1px solid rgba(255,244,212,.55)!important;
 border-radius:12px!important;min-height:52px!important;
 font-size:16px!important;font-weight:850!important;letter-spacing:.3px;
 box-shadow:0 8px 28px rgba(204,157,57,.2)!important;
}
#loginBtn:hover{filter:brightness(1.07);transform:translateY(-2px)}
#loginForm button.ghost{border-color:rgba(255,255,255,.16)!important}
#loginForm .card b{color:#f2cb70}
#banner .card{border-color:rgba(231,188,96,.3)!important}
h2{letter-spacing:-.35px}
button{
 border-radius:12px!important;transition:transform .18s ease,filter .18s ease,box-shadow .18s ease!important;
}
button:hover:not(:disabled){transform:translateY(-1px);filter:brightness(1.07)}
button:active:not(:disabled){transform:scale(.98)}
button:not(.ghost):not(.warn):not(.qpb){
 background:linear-gradient(135deg,#f4d88e,#d7a83f)!important;color:#191407!important;
}
.tabs,.atabs{background:rgba(14,17,22,.82)!important;border-color:rgba(255,255,255,.09)!important;backdrop-filter:blur(16px)}
.tabs button.on,.atabs button.on{background:linear-gradient(135deg,#f4d88e,#d2a13c)!important;color:#191407!important}
.stat,.kpi,.mini,.pack{
 background:linear-gradient(145deg,rgba(31,36,45,.92),rgba(16,20,26,.92))!important;
 border-color:rgba(255,255,255,.10)!important;border-radius:16px!important;
}
.pack.best{border-color:rgba(230,187,92,.65)!important;box-shadow:0 0 0 1px rgba(230,187,92,.15),0 14px 36px rgba(0,0,0,.28)!important}
.pack .price,.stat.coin b{color:#e8bf66!important}
.pack .tag.hot{background:linear-gradient(135deg,#f4d88e,#d2a13c)!important;color:#1a1408!important}
.qov{background:rgba(0,0,0,.78)!important;backdrop-filter:blur(12px)!important}
.qbox{background:linear-gradient(145deg,#20242c,#0d1117)!important;border-color:rgba(232,190,100,.24)!important}
.qpb{background:linear-gradient(135deg,#f4d88e,#c99734)!important;color:#1a1408!important;box-shadow:0 8px 25px rgba(201,151,52,.2)!important}
@media(min-width:860px){
 #login{grid-template-columns:1fr 1fr!important;max-width:980px!important;gap:34px!important;padding:42px!important}
 #loginForm{align-self:center;padding:0 3px}
 #loginForm>.card{padding:16px!important}
}
@media(max-width:600px){
 #login{margin:38px auto 0!important;padding:23px 19px!important;gap:17px!important}
 .lg-h h1{font-size:30px!important}
 .hero li{font-size:13px!important;padding:11px 12px!important}
}
@media(prefers-reduced-motion:reduce){body:before,#login:before,#login:after{animation:none!important}}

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
const SOC={facebook:['Facebook','<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="currentColor" d="M13.5 21v-8h2.7l.5-3.2h-3.2V7.9c0-.9.3-1.6 1.7-1.6h1.6V3.4c-.3 0-1.300-.2-2.400-.2-2.400 0-4 1.500-4 4.100v2.500H7.800V13h2.700v8z"/></svg>'],instagram:['Instagram','<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3.500" y="3.500" width="17" height="17" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.100" cy="6.900" r=".9" fill="currentColor" stroke="none"/></svg>']};
function drawContact(c){const box=$('#contact');if(!box)return;const ks=['facebook','instagram'].filter(k=>c&&/^https:\/\//.test(c[k]||''));
 box.replaceChildren(...ks.map(k=>{const a=el('a',{class:'soc '+k,href:c[k],target:'_blank',rel:'noopener noreferrer','aria-label':SOC[k][0]});a.append(new DOMParser().parseFromString(SOC[k][1],'image/svg+xml').documentElement,SOC[k][0]);return a}));
 if(ks.length)box.prepend(el('span',{class:'mut'},'Холбоо барих:'));box.hidden=!ks.length}
const cget=k=>{try{return JSON.parse(localStorage.getItem('arhat_'+k))}catch(e){return null}};
const cset=(k,v)=>{try{v==null?localStorage.removeItem('arhat_'+k):localStorage.setItem('arhat_'+k,JSON.stringify(v))}catch(e){}};
const ICO={cars:'🚗',w16:'🏎️',horns:'📯',fuel:'⛽',damage:'🛡️',smoke:'💨',rank:'👑',cpm2_rank:'👑',fix:'🛠️',animations:'🎬',wheels:'🛞',houses:'🏠',levels:'🏁',ultimate:'⚡',change_id:'🆔',money:'💰',coin:'🪙',change_email:'✉️',change_pass:'🔑'};
const STATS=['#sMoney','#sCoin','#sCars','#sId'];
function skeleton(on){STATS.forEach(s=>{const n=$(s);n.classList.toggle('sk',on);if(on)n.textContent='00000'})}
function show(which){$('#boot').classList.add('hide');if(which==='login'){cset('me',null);cset('acc',null)}$('#login').classList.toggle('hide',which!=='login');$('#app').classList.toggle('hide',which!=='app');$('#logout').classList.toggle('hide',which!=='app')}
async function loadMe(){me=await api('/api/me');if(!me.logged_in){show('login');return false}cset('me',me);show('app');renderAll();bump();return true}
const RM=matchMedia('(prefers-reduced-motion:reduce)').matches;
function countTo(node,n){n=Number(n)||0;if(RM||n<2){node.textContent=fmt(n);return}const t0=performance.now(),D=600;(function f(t){const k=Math.min(1,(t-t0)/D);node.textContent=fmt(Math.round(n*(1-Math.pow(1-k,3))));if(k<1)requestAnimationFrame(f)})(t0)}
const MAXCOIN=500000;
function applyAccount(a){haveAcc=true;cset('acc',a);skeleton(false);const nm=a.name||me.email||'';const ml=a.email||me.email||'';$('#accMail').textContent=ml?'📧 '+ml:'';
 $('#accName').replaceChildren(el('span',{class:'av'},(nm[0]||'A').toUpperCase()),el('span',{},nm));
 countTo($('#sMoney'),a.money);countTo($('#sCoin'),a.coin);countTo($('#sCars'),a.cars);$('#sId').textContent=a.local_id||'-';
 $('#coinBar').style.width=Math.min(100,(a.coin||0)/MAXCOIN*100)+'%';$('#coinCap').textContent='/ '+fmt(MAXCOIN)}
async function loadAccount(force,pending){if(!haveAcc)skeleton(true);try{applyAccount(await(pending||api('/api/account'+(force?'?fresh=1':''))))}catch(e){skeleton(false);if(!haveAcc)STATS.forEach(s=>$(s).textContent='-');if(e.status===401){show('login')}else toast(e.message,true)}}
const GROUPS=[['👥 Account Tools',['clone_account']],['🚗 Машин & тоног төхөөрөмж',['cars','w16','horns','smoke','animations','wheels','houses','levels','ultimate']],['🎮 Тоглоомын тохиргоо',['fuel','damage','rank','cpm2_rank','fix']],['💰 Мөнгө & Coin',['money','coin']],['👤 Аккаунт',['change_id','change_email','change_pass']]];
function renderPacks(){
 let best=null;
 if(!me.free)me.packs.forEach(p=>{const r=p.coins/Math.max(1,p.price);if(!best||r>best.r)best={r,id:p.id}});
 const hot=me.packs.length>2;
 if($('#tab-coin p'))$('#tab-coin p').textContent=me.free
  ?'🔑 Access Key эрх идэвхтэй: бүх coin багцыг үнэгүй, дахин дахин авах боломжтой. Аккаунтын дээд хязгаар 500,000 coin.'
  :'Төлбөр ормогц coin таны аккаунтад автоматаар нэмэгдэнэ. Аккаунтын дээд хязгаар 500,000 coin.';
 let dl=$('#deal');if(!dl){dl=el('div',{id:'deal'});($('#tab-coin p')||$('#packs')).before(dl)}
 if(me.discount&&!me.free){const u=me.discount.until?new Date(me.discount.until*1000):null;dl.replaceChildren(el('b',{class:'dpct'},'-'+me.discount.pct+'%'),el('div',{},el('div',{class:'dlbl'},me.discount.label||'Хямдрал'),u?el('div',{class:'dend'},u.toLocaleDateString()+' '+u.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})+' хүртэл'):el('div',{class:'dend'},'Бүх багцад')));dl.hidden=false}else{dl.replaceChildren();dl.hidden=true}
 $('#packs').replaceChildren(...me.packs.map(p=>el('div',{class:'pack'+(!me.free&&hot&&p.id===best?.id?' best':'')},
  !me.free&&hot&&p.id===best?.id?el('span',{class:'tag hot'},'🔥 Хамгийн хямд'):null,
  me.free?el('span',{class:'tag hot'},'🔑 ACCESS KEY · ҮНЭГҮЙ'):null,
  el('div',{class:'top'},el('div',{class:'coinic'},'🪙'),el('b',{},fmt(p.coins)+' coin')),
  p.money?el('span',{class:'bonus'},'+ '+fmt(p.money)+' money'):null,
  el('div',{class:'pricebox'},p.old_price&&!me.free?el('div',{class:'was'},el('s',{},fmt(p.old_price)+' ₮'),me.discount?el('span',{class:'off'},'-'+me.discount.pct+'%'):null):null,el('div',{class:'now'},me.free?'ҮНЭГҮЙ':fmt(p.price)+' ₮')),
  el('div',{class:'per'},me.free?'Key эрхээр үнэгүй авах боломжтой':'≈ '+fmt(Math.round(p.price/p.coins*1000))+' ₮ / 1,000 coin'),
  el('button',{onclick:e=>buyPack(p,e.currentTarget)},me.free?'Үнэгүй авах':'Худалдан авах'))))}
function svcRow(s){
 const cr=me.credits[s.id]||0;const f=el('div',{class:'form hide'});const inputs={};
 s.fields.forEach(fl=>{const i=el('input',{type:fl.type==='number'?'text':fl.type,placeholder:fl.label,autocomplete:'off','aria-label':fl.label});if(fl.type==='number')i.setAttribute('inputmode','numeric');inputs[fl.name]=i;f.append(i)});
 if(s.fields.length)f.append(el('button',{onclick:e=>runSvc(s,inputs,e.currentTarget)},'Ажиллуулах'));
 const label=el('div',{class:'lbl'},el('span',{class:'ico'},ICO[s.id]||'⚙️'),s.label,el('span',{class:'tag'},s.old_price?el('s',{style:'margin-right:6px'},fmt(s.old_price)):null,s.price>0?fmt(s.price)+' ₮':'үнэгүй'),cr?el('span',{class:'tag'},'эрх: '+cr):null);
 const act=s.fields.length?el('button',{class:'ghost',onclick:()=>f.classList.toggle('hide')},'Нээх'):el('button',{onclick:e=>runSvc(s,{},e.currentTarget)},'Ажиллуулах');
 return el('div',{},el('div',{class:'svc'},label,act),f)}
function renderSvcs(){
 const q=($('#svcQ').value||'').trim().toLowerCase();const by={};me.services.forEach(s=>by[s.id]=s);const used=new Set();const out=[];
 function push(title,list){list=list.filter(s=>!q||s.label.toLowerCase().includes(q));if(list.length)out.push(el('div',{class:'gh'},title),...list.map(svcRow))}
 GROUPS.forEach(([title,ids])=>{const list=ids.map(i=>by[i]).filter(Boolean);list.forEach(s=>used.add(s.id));push(title,list)});
 push('⚙️ Бусад',me.services.filter(s=>!used.has(s.id)));
 $('#svcs').replaceChildren(...(out.length?out:[el('div',{class:'empty'},'Үйлчилгээ олдсонгүй')]))}
function renderAll(){
 {const n=$('#notice');if(n){n.textContent=me.notice?'📢 '+me.notice:'';n.classList.toggle('hide',!me.notice)}}
 $('#freeNote').textContent=me.free?'✅ Key/админ эрхтэй: бүх үйлчилгээ үнэгүй.'+(me.free_until?' ⏰ '+new Date(me.free_until*1000).toLocaleString()+' хүртэл':''):'';
 renderPacks();renderSvcs()}
function qrMake(text){
 const ECC=[7,10,15,20,26,18,20,24,30,18,20,24,26,30,22,24,28,30,28,28,28,28,30,30,26,28,30,30,30,30,30,30,30,30,30,30,30,30,30,30];
 const BLK=[1,1,1,1,1,2,2,2,2,4,4,4,4,4,6,6,6,6,7,8,8,9,9,10,12,12,12,13,14,15,16,17,18,19,19,20,21,22,24,25];
 const data=Array.from(new TextEncoder().encode(text));
 const rawMods=v=>{let r=(16*v+128)*v+64;if(v>=2){const a=Math.floor(v/7)+2;r-=(25*a-10)*a-55;if(v>=7)r-=36}return r};
 const nData=v=>Math.floor(rawMods(v)/8)-ECC[v-1]*BLK[v-1];
 let ver=1;for(;;ver++){if(ver>40)throw new Error('too long');const cc=ver<10?8:16;if(4+cc+data.length*8<=nData(ver)*8)break}
 const bits=[];const put=(v,n)=>{for(let i=n-1;i>=0;i--)bits.push((v>>>i)&1)};
 put(4,4);put(data.length,ver<10?8:16);data.forEach(b=>put(b,8));
 const cap=nData(ver)*8;put(0,Math.min(4,cap-bits.length));while(bits.length%8)bits.push(0);
 for(let p=0xEC;bits.length<cap;p^=0xEC^0x11)put(p,8);
 const cw=[];for(let i=0;i<bits.length;i+=8){let b=0;for(let j=0;j<8;j++)b=b<<1|bits[i+j];cw.push(b)}
 // Reed-Solomon
 const EXP=new Array(512),LOG=new Array(256);{let x=1;for(let i=0;i<255;i++){EXP[i]=x;LOG[x]=i;x<<=1;if(x&256)x^=0x11D}for(let i=255;i<512;i++)EXP[i]=EXP[i-255]}
 const mul=(a,b)=>a&&b?EXP[LOG[a]+LOG[b]]:0;
 const gen=d=>{let g=[1];for(let i=0;i<d;i++){const n=new Array(g.length+1).fill(0);for(let j=0;j<g.length;j++){n[j]^=g[j];n[j+1]^=mul(g[j],EXP[i])}g=n}return g};
 const rs=(d,n)=>{const g=gen(n),r=new Array(n).fill(0);for(const b of d){const f=b^r.shift();r.push(0);for(let i=0;i<n;i++)r[i]^=mul(g[i+1],f)}return r};
 const nb=BLK[ver-1],eb=ECC[ver-1],raw=Math.floor(rawMods(ver)/8),ns=nb-raw%nb,sl=Math.floor(raw/nb);
 const blocks=[];for(let i=0,k=0;i<nb;i++){const dl=sl-eb+(i<ns?0:1);const d=cw.slice(k,k+dl);k+=dl;const e=rs(d,eb);if(i<ns)d.push(0);blocks.push({d,e,dl})}
 const out=[];for(let i=0;i<=sl-eb;i++)blocks.forEach((b,j)=>{if(i!==sl-eb||j>=ns)out.push(b.d[i])});
 for(let i=0;i<eb;i++)blocks.forEach(b=>out.push(b.e[i]));
 // matrix
 const N=ver*4+17,M=[],F=[];for(let i=0;i<N;i++){M.push(new Array(N).fill(0));F.push(new Array(N).fill(false))}
 const set=(x,y,v)=>{if(x>=0&&y>=0&&x<N&&y<N){M[y][x]=v?1:0;F[y][x]=true}};
 const finder=(cx,cy)=>{for(let dy=-4;dy<=4;dy++)for(let dx=-4;dx<=4;dx++){const d=Math.max(Math.abs(dx),Math.abs(dy));set(cx+dx,cy+dy,d!==2&&d!==4)}};
 for(let i=0;i<N;i++){set(6,i,i%2===0);set(i,6,i%2===0)}
 finder(3,3);finder(N-4,3);finder(3,N-4);
 if(ver>1){const n=Math.floor(ver/7)+2,st=ver===32?26:Math.floor((ver*8+n*3+5)/(n*4-4))*2;const pos=[6];for(let p=N-7;pos.length<n;p-=st)pos.splice(1,0,p);
  pos.forEach((x,i)=>pos.forEach((y,j)=>{if((i===0&&j===0)||(i===0&&j===n-1)||(i===n-1&&j===0))return;for(let dy=-2;dy<=2;dy++)for(let dx=-2;dx<=2;dx++)set(x+dx,y+dy,Math.max(Math.abs(dx),Math.abs(dy))!==1)}))}
 const fmt=mask=>{let d=(1<<3|mask),r=d;for(let i=0;i<10;i++)r=r<<1^((r>>>9)*0x537);const b=(d<<10|r)^0x5412;
  for(let i=0;i<=5;i++)set(8,i,(b>>>i)&1);set(8,7,(b>>>6)&1);set(8,8,(b>>>7)&1);set(7,8,(b>>>8)&1);for(let i=9;i<15;i++)set(14-i,8,(b>>>i)&1);
  for(let i=0;i<8;i++)set(N-1-i,8,(b>>>i)&1);for(let i=8;i<15;i++)set(8,N-15+i,(b>>>i)&1);set(8,N-8,1)};
 fmt(0);
 if(ver>=7){let r=ver;for(let i=0;i<12;i++)r=r<<1^((r>>>11)*0x1F25);const b=ver<<12|r;for(let i=0;i<18;i++){const v=(b>>>i)&1,a=N-11+i%3,c=Math.floor(i/3);set(a,c,v);set(c,a,v)}}
 const bitsOut=[];out.forEach(b=>{for(let i=7;i>=0;i--)bitsOut.push((b>>>i)&1)});
 let k=0;for(let right=N-1;right>=1;right-=2){if(right===6)right=5;for(let v=0;v<N;v++)for(let j=0;j<2;j++){const x=right-j,up=((right+1)&2)===0,y=up?N-1-v:v;if(!F[y][x]&&k<bitsOut.length)M[y][x]=bitsOut[k++]}}
 const masks=[(x,y)=>(x+y)%2===0,(x,y)=>y%2===0,(x,y)=>x%3===0,(x,y)=>(x+y)%3===0,(x,y)=>(Math.floor(x/3)+Math.floor(y/2))%2===0,(x,y)=>x*y%2+x*y%3===0,(x,y)=>(x*y%2+x*y%3)%2===0,(x,y)=>((x+y)%2+x*y%3)%2===0];
 const pen=()=>{let s=0;for(let t=0;t<2;t++)for(let a=0;a<N;a++){let run=1;for(let b=1;b<N;b++){const c=t?M[b][a]:M[a][b],p=t?M[b-1][a]:M[a][b-1];if(c===p){run++;if(run===5)s+=3;else if(run>5)s++}else run=1}}
  for(let y=0;y<N-1;y++)for(let x=0;x<N-1;x++){const c=M[y][x];if(c===M[y][x+1]&&c===M[y+1][x]&&c===M[y+1][x+1])s+=3}
  let dark=0;M.forEach(r=>r.forEach(v=>dark+=v));s+=(Math.ceil(Math.abs(dark*20-N*N*10)/(N*N))-1)*10;return s};
 let best=0,bp=1e9;for(let m=0;m<8;m++){for(let y=0;y<N;y++)for(let x=0;x<N;x++)if(!F[y][x]&&masks[m](x,y))M[y][x]^=1;fmt(m);const p=pen();if(p<bp){bp=p;best=m}for(let y=0;y<N;y++)for(let x=0;x<N;x++)if(!F[y][x]&&masks[m](x,y))M[y][x]^=1}
 for(let y=0;y<N;y++)for(let x=0;x<N;x++)if(!F[y][x]&&masks[best](x,y))M[y][x]^=1;fmt(best);
 return M}
function qrSvg(text,px){const M=qrMake(text),N=M.length,q=4;let d='';for(let y=0;y<N;y++)for(let x=0;x<N;x++)if(M[y][x])d+='M'+(x+q)+' '+(y+q)+'h1v1h-1z';
 return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+(N+2*q)+' '+(N+2*q)+'" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#fff"/><path d="'+d+'"/></svg>'}

let qOv=null;
function payChoose(title,amount,go){if(!me.inline_pay){go().catch(x=>toast(x.message,true));return}closeQpay();
 const ov=qOv=el('div',{class:'qov'},el('div',{class:'qbox'},
  el('div',{class:'qh'},el('h3',{},'QPay-р төлөх · '+title),el('div',{class:'qamt'},fmt(amount)+' ₮')),
  el('div',{class:'qb'},el('div',{class:'wkbar'},el('i',{})),el('div',{class:'mut',style:'margin:10px 0 18px'},'⏳ QR болон банкуудыг бэлдэж байна…')),
  el('div',{class:'qf'},el('button',{class:'ghost',style:'width:100%',onclick:closeQpay},'Болих'))));
 document.body.append(ov);
 go().catch(x=>{if(qOv===ov)closeQpay();toast(x.message,true)})}
function closeQpay(){if(qOv){qOv.remove();qOv=null}}
function working(title,sub){closeQpay();
 const msg=el('div',{class:'mut'}),steps=['CPM сервертэй холбогдож байна…','Аккаунтын өгөгдлийг уншиж байна…','Өөрчлөлтийг хадгалж байна…'];let k=0;msg.textContent=sub||steps[0];
 const box=el('div',{class:'qbox wk'},el('div',{class:'wkic'},'🪙'),el('h3',{},title),el('div',{class:'wkbar'},el('i',{})),msg,el('div',{class:'mut',style:'font-size:12px;margin-top:8px'},'Хуудсаа хаахгүй байна уу.'));
 const ov=qOv=el('div',{class:'qov'},box);document.body.append(ov);
 const t=setInterval(()=>{k=Math.min(k+1,steps.length-1);if(!sub)msg.textContent=steps[k]},2500);
 const close=()=>{clearInterval(t);if(qOv===ov)closeQpay()};
 return {close,done(lines){clearInterval(t);box.classList.add('wk');box.replaceChildren(el('div',{class:'wkok'},'✅'),el('h3',{},'Амжилттай!'),...(lines||[]).map(l=>el('div',{class:'qamt',style:'font-size:17px'},l)));ov.onclick=close;setTimeout(close,2200)}}}
function qrText(q){if(q.qr_text)return q.qr_text;for(const u of(q.urls||[])){const m=/[?&]qPay_QRcode=([^&#]+)/i.exec(u.link||'');if(m){try{return decodeURIComponent(m[1])}catch(e){return m[1]}}}return q.short_url||''}
function qrImg(q){let src='';if(q.qr_image)src='data:image/png;base64,'+q.qr_image;else{const t=qrText(q);if(t){try{src='data:image/svg+xml;utf8,'+encodeURIComponent(qrSvg(t))}catch(e){}}}
 return src?el('img',{class:'qr',src,alt:'QPay QR'}):null}
function showQpay(q,amount,oid,noTrack){closeQpay();
 const TOP=['qpay','хаан','төрийн','хас','голомт','tdb','мон пэй','monpay','m банк','арриг','ариг','капитрон','богд','toki','хаан банк'];
 const raw=(q.urls||[]).filter(u=>/^[a-z][a-z0-9+.-]*:/i.test(u.link));
 const rank=u=>{const n=((u.description||u.name||'')+'').toLowerCase();const i=TOP.findIndex(t=>n.includes(t));return i<0?99:i};
 const sorted=raw.map((u,i)=>[u,i]).sort((x,y)=>rank(x[0])-rank(y[0])||x[1]-y[1]).map(x=>x[0]);
 const mk=u=>{const nm=u.description||u.name||'Банк';const ini=el('b',{},(nm.trim()[0]||'🏦').toUpperCase());
  const a=el('a',{href:u.link,rel:'noopener'});
  if(u.logo){const im=el('img',{src:u.logo,alt:nm,loading:'lazy',referrerpolicy:'no-referrer'});im.onerror=()=>im.replaceWith(ini);a.append(im)}else a.append(ini);
  a.append(nm);return a};
 const all=sorted.map(mk),N=8;const names=sorted.map(u=>((u.description||u.name||'')+'').toLowerCase());
 const grid=all.length?el('div',{class:'qbanks'},...all.slice(0,N)):null;
 const more=all.length>N?el('button',{class:'qmore',onclick:e=>{grid.append(...all.slice(N));e.currentTarget.remove()}},'Бусад банк, апп ('+(all.length-N)+') харах ▾'):null;
 const chk=el('button',{class:'qpb',onclick:async e=>{const b=e.currentTarget;b.disabled=true;try{const o=await api('/api/order/'+oid);if(o.status==='done'||o.status==='paid'||o.status==='review'){closeQpay();if(noTrack)track(oid)}else toast('Төлбөр хараахан ороогүй байна.')}catch(x){toast(x.message,true)}finally{b.disabled=false}}},el('span',{},'✅ Төлсөн — шалгах'));
 qOv=el('div',{class:'qov',onclick:e=>{if(e.target===qOv)closeQpay()}},el('div',{class:'qbox'},
  el('div',{class:'qh'},el('h3',{},'QPay-р төлөх'),el('div',{class:'qamt'},fmt(amount)+' ₮')),
  el('div',{class:'qb'},
   qrImg(q),
   el('div',{class:'mut',style:'font-size:13px'},(q.qr_image||qrText(q))?'Банкаа сонгоод шууд төлнө, эсвэл QR-г өөр төхөөрөмжөөр уншуулна.':'Банкаа сонгоно уу.'),
   all.length>N?el('input',{class:'qsr',type:'search',placeholder:'🔎 Банк хайх…',oninput:e=>{const v=e.target.value.trim().toLowerCase();if(v){all.forEach((a,i)=>{a.style.display=names[i].includes(v)?'':'none'});grid.replaceChildren(...all);if(more)more.style.display='none'}else{grid.replaceChildren(...all.slice(0,N));all.forEach(a=>a.style.display='');if(more)more.style.display=''}}}):null,grid,more),
  el('div',{class:'qf'},chk,el('div',{class:'mut',style:'font-size:12px'},'⏳ Төлбөр ормогц автоматаар баталгаажна.'),
   el('button',{class:'ghost',style:'margin-top:8px;width:100%',onclick:closeQpay},'Хаах'))));
 document.body.append(qOv);if(!noTrack)track(oid)}
function goPay(r,amount){
 if(r.qpay&&(r.qpay.qr_image||(r.qpay.urls||[]).length||r.qpay.short_url)){showQpay(r.qpay,amount,r.order);}
 else if(r.url){location.href=r.url;}
 else{throw new Error('Төлбөрийн холбоос олдсонгүй. Дахин оролдоно уу.')}
}
async function coinBuy(p){try{return await api('/api/coin/buy',{pack:p.id})}catch(e){if(e.status===409&&e.data&&e.data.cap&&e.data.room>0&&window.confirm(e.message))return await api('/api/coin/buy',{pack:p.id,confirm:true});throw e}}
async function buyPack(p,btn){if(busy)return;
 if(me.free){busy=true;const w=working('🪙 '+fmt(p.coins)+' coin нэмж байна');try{const r=await coinBuy(p);const na=Object.assign({},cget('acc')||{},{coin:r.coin_after});if(r.money_after!=null)na.money=r.money_after;applyAccount(na);w.done(['🪙 Coin: '+fmt(r.coin_before)+' → '+fmt(r.coin_after)].concat(r.money_after!=null?['💰 Money: '+fmt(r.money_before)+' → '+fmt(r.money_after)]:[]));loadAccount(true)}catch(e){w.close();toast(e.message,true)}finally{busy=false}return}
 payChoose('🪙 '+fmt(p.coins)+' coin багц',p.price,async()=>{busy=true;try{const r=await coinBuy(p);goPay(r,p.price)}finally{busy=false}})}
async function runSvc(s,inputs,btn){if(busy)return;const params={};for(const k in inputs)params[k]=inputs[k].value;
 busy=true;try{await busyBtn(btn,async()=>{const w=working(s.label,'Түр хүлээнэ үү…');let r;try{r=await api('/api/service/run',{service:s.id,params})}finally{w.close()}me.credits=r.credits;renderAll();if(r.ok&&(s.id==='money'||s.id==='coin')){const am=Number(params.amount);if(am>0){const na=Object.assign({},cget('acc')||{});na[s.id]=am;applyAccount(na)}}toast((r.ok?'✅ ':'❌ ')+(r.message||(r.ok?'Амжилттай':'Амжилтгүй'))+(r.refunded?'\nТөлсөн эрх буцаан олгогдлоо.':''),!r.ok);if(r.ok&&!askedAfterRun){askedAfterRun=true;setTimeout(()=>askSignOut('Үйлдэл амжилттай боллоо. Ашиглаж дууссан бол аккаунтаасаа гарах нь аюулгүй.'),3500)};loadAccount()})}
 catch(e){if(e.status===402){payChoose(s.label,e.data.price,async()=>{const b=await api('/api/service/buy',{service:s.id,params});goPay(b,e.data.price)})}else toast(e.message,true)}finally{busy=false}}
async function track(oid){
 const b=$('#banner');b.replaceChildren(el('div',{class:'card banner'},'⏳ Төлбөрийн баталгаажуулалтыг хүлээж байна...'));
 for(let i=0;i<400;i++){let o;try{o=await api('/api/order/'+oid)}catch(e){if(e.status===401){b.replaceChildren();return}await new Promise(r=>setTimeout(r,4000));continue}
  if(o.status==='done'){closeQpay();b.replaceChildren();history.replaceState(null,'','/');await loadMe();loadAccount(true);
   if(o.kind==='coin')toast('✅ Төлбөр баталгаажлаа!\n🪙 Coin: '+fmt(o.coin_before)+' → '+fmt(o.coin_after)+(o.money_after!=null?'\n💰 Money: '+fmt(o.money_before)+' → '+fmt(o.money_after):''));
   else if(o.ran&&o.run_ok){toast('✅ Төлбөр баталгаажаад үйлчилгээ шууд ажиллалаа!'+(o.run_msg?'\n'+o.run_msg:''));if(!askedAfterRun){askedAfterRun=true;setTimeout(()=>askSignOut('Үйлдэл амжилттай боллоо. Ашиглаж дууссан бол аккаунтаасаа гарах нь аюулгүй.'),3500)}}
   else if(o.ran){toast('⚠️ Төлбөр баталгаажлаа, гэвч үйлчилгээ ажиллаагүй.'+(o.run_msg?'\n'+o.run_msg:'')+'\nТөлсөн эрх нэмэгдсэн тул дахин ажиллуулна уу.',true)}
   else toast('✅ Төлбөр баталгаажлаа! «Үйлчилгээнүүд» хэсгээс ажиллуулна уу.');
   if(o.kind==='service'){document.querySelector('[data-t=svc]').click()}return}
  if(o.status==='review'){closeQpay();b.replaceChildren(el('div',{class:'card banner'},'✅ Төлбөр баталгаажлаа. Захиалгыг админ шалгаад аккаунтад тань нэмнэ.'));history.replaceState(null,'','/');return}
  if(o.status==='paid'){b.replaceChildren(el('div',{class:'card banner'},'⚠️ Төлбөр орсон. '+(o.error?o.error:'Боловсруулж байна...'),' ',el('button',{class:'warn',onclick:async e=>{await busyBtn(e.currentTarget,async()=>{try{await api('/api/order/'+oid+'/retry',{})}catch(x){toast(x.message,true)}})}},'Дахин оролдох')))}
  else if(['expired','error','mismatch'].includes(o.status)){b.replaceChildren(el('div',{class:'card banner'},'Захиалга '+o.status+'. Дахин оролдоно уу.'));history.replaceState(null,'','/');return}
  else if(o.qpay&&(o.qpay.qr_image||(o.qpay.urls||[]).length||o.qpay.short_url)){
   b.replaceChildren(el('div',{class:'card banner'},'⏳ QPay төлбөр хүлээж байна... ',el('button',{class:'warn',onclick:()=>showQpay(o.qpay,o.amount,o.id,true)},'QR нээх')))
  }
  else if(o.url){b.replaceChildren(el('div',{class:'card banner'},'⏳ Төлбөр хүлээж байна... ',el('a',{href:o.url,style:'color:var(--acc)'},'Wire төлбөрийн хуудас нээх')))}
  await new Promise(r=>setTimeout(r,i<30?3000:8000))}
}
$('#loginForm').addEventListener('submit',async e=>{e.preventDefault();const b=$('#loginBtn');
 try{await busyBtn(b,async()=>{await api('/api/login',{email:$('#email').value.trim(),password:$('#password').value});saveMail($('#email').value.trim());$('#password').value='';
  const acc=api('/api/account');acc.catch(()=>{});await loadMe();loadAccount(false,acc);const q=new URLSearchParams(location.search).get('order')||me.pending_order;if(q)track(q)})}catch(e){toast(e.message,true)}});
function recentMails(){try{return JSON.parse(localStorage.getItem('arhat_mails')||'[]')}catch(e){return[]}}
function saveMail(m){try{const l=[m,...recentMails().filter(x=>x!==m)].slice(0,5);localStorage.setItem('arhat_mails',JSON.stringify(l))}catch(e){}}
function fillMails(){$('#mails').replaceChildren(...recentMails().map(m=>el('option',{value:m})))}
fillMails();
$('#switchAcc').addEventListener('click',async()=>{let list=[];try{list=(await api('/api/accounts')).accounts}catch(e){toast(e.message,true);return}
 closeQpay();
 const rows=list.map(a=>el('button',{class:a.current?'':'ghost',style:'width:100%;margin:5px 0;text-align:left',onclick:async()=>{if(a.current){closeQpay();return}
  try{await api('/api/switch',{uid:a.uid});cset('me',null);cset('acc',null);location.reload()}catch(e){toast(e.message,true)}}},(a.current?'✅ ':'👤 ')+(a.name?a.name+' — ':'')+a.email));
 qOv=el('div',{class:'qov',onclick:e=>{if(e.target===qOv)closeQpay()}},el('div',{class:'qbox'},el('h3',{},'🔄 Аккаунт солих'),...rows,
  list.length<5?el('button',{class:'ghost',style:'width:100%;margin:5px 0',onclick:()=>{closeQpay();fillMails();$('#login').classList.remove('hide');$('#app').classList.add('hide');$('#loginCancel').classList.remove('hide');$('#email').value='';$('#password').value='';$('#email').focus()}},'➕ Өөр аккаунт нэмэх'):null,
  el('button',{class:'ghost',style:'width:100%;margin-top:8px',onclick:closeQpay},'Хаах')));
 document.body.append(qOv)});
$('#loginCancel').addEventListener('click',()=>location.reload());
let idleT,snoozeUntil=0,askedAfterRun=false,hiddenAt=0;
function askSignOut(why){if(!me||!me.logged_in||$('#soq')||Date.now()<snoozeUntil)return;
 const ov=el('div',{class:'qov',id:'soq',role:'dialog','aria-modal':'true','aria-label':'Аккаунтаасаа гарах уу?'},el('div',{class:'qbox'},
  el('div',{class:'qh'},el('h3',{},'Аккаунтаасаа гарах уу?')),
  el('div',{class:'qb'},el('p',{class:'mut'},why),
   el('div',{class:'row',style:'gap:8px;margin:14px 0 4px'},
    el('button',{class:'ghost grow',onclick:()=>{snoozeUntil=Date.now()+30*60000;ov.remove();bump()}},'Үлдэх'),
    el('button',{class:'grow',onclick:()=>{ov.remove();$('#logout').click()}},'Гарах')))));
 document.body.append(ov)}
function bump(){clearTimeout(idleT);idleT=setTimeout(()=>askSignOut('Хэсэг хугацаанд идэвхгүй байна. Гарвал серверт хадгалсан нэвтрэлт бүрэн устана.'),10*60000)}
['pointerdown','keydown','touchstart'].forEach(ev=>addEventListener(ev,bump,{passive:true}));
document.addEventListener('visibilitychange',()=>{if(document.hidden){hiddenAt=Date.now()}else if(hiddenAt&&Date.now()-hiddenAt>10*60000){hiddenAt=0;askSignOut('Удаан хугацаанд нэвтэрсэн хэвээр байна. Ашиглаж дууссан бол гарах нь аюулгүй.')}});
$('#logout').addEventListener('click',async()=>{let r={};try{r=await api('/api/logout',{})}catch(e){}cset('me',null);cset('acc',null);if(r.remaining>0){location.reload();return}me=null;haveAcc=false;show('login')});
$('#svcQ').addEventListener('input',()=>me&&renderSvcs());
$('#refresh').addEventListener('click',e=>busyBtn(e.currentTarget,()=>loadAccount(true)));
$('#keyBtn').addEventListener('click',e=>busyBtn(e.currentTarget,async()=>{try{await api('/api/redeem',{key:$('#keyIn').value});$('#keyIn').value='';await loadMe();toast('✅ Key идэвхжлээ. Бүх үйлчилгээ үнэгүй.')}catch(x){toast(x.message,true)}}));
document.querySelectorAll('.tabs button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.tabs button').forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-selected',x===b)});['coin','svc','key'].forEach(t=>$('#tab-'+t).classList.toggle('hide',t!==b.dataset.t))}));
(async()=>{
 // /api/me and /api/account are requested in parallel: the slow CPM lookup no longer waits for the first round trip.
 const c=cget('me'),ca=cget('acc');
 if(c&&c.logged_in){me=c;show('app');renderAll();if(ca)applyAccount(ca)}  // instant paint from last visit, revalidated below
 const acc=api('/api/account');acc.catch(()=>{});
 drawContact(cget('contact'));api('/api/contact').then(c=>{cset('contact',c);drawContact(c)}).catch(()=>{});
 let ok=false;try{ok=await loadMe()}catch(e){show('login');toast(e.message,true)}
 if(ok){loadAccount(false,acc);const q=new URLSearchParams(location.search).get('order')||me.pending_order;if(q)track(q)}
})();
"""

ADMIN_JS = r"""
const $=s=>document.querySelector(s);const fmt=n=>Number(n).toLocaleString('en-US');
function el(tag,attrs,...kids){const e=document.createElement(tag);for(const k in (attrs||{})){if(k==='class')e.className=attrs[k];else if(k.startsWith('on'))e.addEventListener(k.slice(2),attrs[k]);else e.setAttribute(k,attrs[k]);}for(const c of kids){if(c==null)continue;e.append(c.nodeType?c:document.createTextNode(String(c)));}return e;}
async function api(path,body){const r=await fetch(path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-Requested-With':'fetch'},body:body===undefined?undefined:JSON.stringify(body)});let j={};try{j=await r.json()}catch(e){}if(!r.ok){const e=new Error(j.error||('Алдаа '+r.status));e.status=r.status;throw e}return j}
let tt;function toast(m,bad){const t=$('#toast');t.replaceChildren(el('div',{class:'toast'+(bad?' bad':''),role:'status'},m));clearTimeout(tt);tt=setTimeout(()=>t.replaceChildren(),4000)}
const dt=t=>t?new Date(t*1000).toLocaleString():'-';
const TABS=[['prices','💲 Үнэ'],['packs','🪙 Багц'],['keys','🔑 Key'],['orders','🧾 Захиалга'],['users','👥 Хэрэглэгч']];
let S=null,tab='prices';try{tab=localStorage.getItem('arhat_atab')||tab}catch(e){}
async function act(fn,btn){if(btn)btn.disabled=true;try{await fn();await load()}catch(e){toast(e.message,true)}finally{if(btn)btn.disabled=false}}
const badge=st=>el('span',{class:'badge '+({done:'ok',paid:'wait',pending:'',error:'err',mismatch:'err',expired:'err'}[st]||'')},st);
const empty=t=>el('div',{class:'empty'},t);
function copy(t){try{navigator.clipboard.writeText(t);toast('Хуулсан')}catch(e){toast('Хуулж чадсангүй',true)}}
function setTab(t){tab=t;try{localStorage.setItem('arhat_atab',t)}catch(e){}renderTabs()}
function renderTabs(){
 $('#atabs').replaceChildren(...TABS.map(([id,l])=>{const n=id==='orders'&&S&&S.stuck?el('i',{},S.stuck):null;return el('button',{class:id===tab?'on':'',role:'tab','aria-selected':id===tab,onclick:()=>setTab(id)},l,n)}));
 TABS.forEach(([id])=>$('#v-'+id).classList.toggle('hide',id!==tab))}
function renderKpis(){const k=[['💰','Нийт орлого',fmt(S.revenue)+' ₮','hero'],['📈','Сүүлийн 24ц',fmt(S.revenue_24h)+' ₮'],['👥','Хэрэглэгч',fmt(S.users_total)],['🧾','Төлсөн захиалга',fmt(S.paid_orders)]];
 if(S.stuck)k.push(['⚠️','Дуусаагүй төлбөр',fmt(S.stuck),'alert']);else k.push(['⏳','Хүлээгдэж буй',fmt(S.pending)]);
 $('#kpis').replaceChildren(...k.map(([i,l,v,c])=>el('div',{class:'kpi '+(c||'')},el('i',{class:'ki'},i),el('span',{},l),el('b',{},v))))}
function renderDisc(){const d=S.discount||{};
 const pct=el('input',{value:d.pct||'',inputmode:'numeric',placeholder:'Хөнгөлөлт % (1-90)'});
 const hrs=el('input',{inputmode:'numeric',placeholder:'Хэдэн цаг үргэлжлэх (0 = хугацаагүй)'});
 const lbl=el('input',{value:d.label||'',placeholder:'Нэр, жишээ: Шинэ жилийн хямдрал'});
 const save=(p,h,l,msg)=>e=>act(async()=>{await api('/admin/api/discount',{pct:p(),hours:h(),label:l()});toast(msg)},e.currentTarget);
 $('#disc').replaceChildren(el('div',{class:'mini disc'+(d.active?' on':'')},el('b',{},d.active?('🏷️ Идэвхтэй: -'+d.pct+'%'+(d.until?' · '+dt(d.until)+' хүртэл':' · хугацаагүй')):'Одоо хөнгөлөлт байхгүй'),
  pct,hrs,lbl,el('div',{class:'row'},
   el('button',{class:'sm',onclick:save(()=>Number(pct.value),()=>Number(hrs.value||0),()=>lbl.value,'Хөнгөлөлт идэвхжлээ')},'Идэвхжүүлэх'),
   el('button',{class:'warn sm',onclick:save(()=>0,()=>0,()=>'','Хөнгөлөлт зогслоо')},'Зогсоох'))))}
function renderPrices(){$('#prices').replaceChildren(...S.services.map(v=>{const i=el('input',{value:v.price,inputmode:'numeric','aria-label':v.label});
 return el('div',{class:'pr'},el('div',{class:'nm'},v.label),i,el('span',{class:'mut'},'₮'),el('button',{class:'sm',onclick:e=>act(async()=>{await api('/admin/api/prices',{service:v.id,price:Number(i.value)});toast('Хадгалсан: '+v.label)},e.currentTarget)},'Хадгалах'))}))}
function renderPacks(){$('#packs').replaceChildren(...S.packs.map(p=>{const fld=(l,v)=>({l:el('label',{},l),i:el('input',{value:v,inputmode:'numeric'})});
 const a=fld('Үнэ ₮',p.price),b=fld('Coin',p.coins),c=fld('+Money',p.money);
 const on=el('input',{type:'checkbox',style:'width:auto;margin:0'});on.checked=!!p.active;
 return el('div',{class:'mini'},a.l,a.i,b.l,b.i,c.l,c.i,el('div',{class:'row'},el('label',{style:'display:flex;gap:6px;align-items:center;margin:0'},on,'идэвхтэй'),
  el('button',{class:'sm',onclick:e=>act(async()=>{await api('/admin/api/pack',{id:p.id,price:Number(a.i.value),coins:Number(b.i.value),money:Number(c.i.value),active:on.checked});toast('Хадгалсан')},e.currentTarget)},'Хадгалах')))}))}
function renderKeys(){$('#keyinfo').textContent='Чөлөөтэй (ашиглах боломжтой): '+S.keys_free+' · Нийт (сүүлийн 200): '+S.keys.length;
 $('#keys').replaceChildren(S.keys.length?el('div',{class:'tw'},el('table',{},el('tr',{},...['Key','Төлөв',''].map(h=>el('th',{},h))),...S.keys.map(k=>el('tr',{},el('td',{},k.access_key),
  el('td',{},el('span',{class:'badge '+(k.uses?(k.max_uses&&k.uses>=k.max_uses?'':'wait'):'ok')},k.uses+' / '+(k.max_uses||'∞')+' account'),k.used_at?el('div',{class:'mut'},dt(k.used_at)):null),
  el('td',{},el('button',{class:'ghost sm',onclick:()=>copy(k.access_key)},'Хуулах'),' ',el('button',{class:'ghost sm',onclick:e=>{const v=prompt('Хэдэн account дээр ашиглах боломжтой вэ? (0 = хязгааргүй)',k.max_uses);if(v!==null&&v.trim()!=='')act(()=>api('/admin/api/keys/limit',{key:k.access_key,max_uses:Number(v)}),e.currentTarget)}},'Хязгаар'),' ',k.uses?'':el('button',{class:'ghost sm',onclick:e=>{if(confirm('Энэ key-г устгах уу?\n'+k.access_key))act(()=>api('/admin/api/keys/delete',{key:k.access_key}),e.currentTarget)}},'Устгах')))))):empty('Key алга'))}
function renderOrders(){const q=$('#oq').value.trim().toLowerCase(),st=$('#os').value;
 const rows=S.orders.filter(o=>(!st||o.status===st)&&(!q||(String(o.uid)+o.kind+o.item+(o.error||'')).toLowerCase().includes(q)));
 $('#orders').replaceChildren(rows.length?el('div',{class:'tw'},el('table',{},el('tr',{},...['Огноо','Хэрэглэгч','Төрөл','Дүн','Төлөв',''].map(h=>el('th',{},h))),...rows.map(o=>el('tr',{},el('td',{},dt(o.created_at)),el('td',{},o.uid),el('td',{},o.kind+':'+o.item),el('td',{},fmt(o.amount)+' ₮'),
  el('td',{},badge(o.status),o.error?el('div',{class:'mut'},o.error):null,o.run_msg!==undefined?el('div',{class:'mut'},(o.run_ok?'✅ ':'❌ ')+(o.run_msg||(o.run_ok?'ажилласан':'ажиллаагүй'))):null),el('td',{},o.status==='pending'?el('button',{class:'warn sm',onclick:e=>act(async()=>{const r=await api('/admin/api/order/diag',{id:o.id});const d=$('#diagOut');d.textContent=JSON.stringify({wire:r.info,status:r.order&&r.order.status,error:r.order&&r.order.error},null,1);d.classList.remove('hide');toast('Төлөв: '+(r.order?r.order.status:'?'))},e.currentTarget)},'Шалгах'):o.status==='paid'?el('button',{class:'warn sm',onclick:e=>act(()=>api('/admin/api/order/retry',{id:o.id}),e.currentTarget)},'Дахин оролдох'):''))))):empty('Захиалга олдсонгүй'))}
function renderUsers(){const q=$('#uq').value.trim().toLowerCase();
 const rows=S.users.filter(u=>!q||((u.email||'')+(u.name||'')+u.uid).toLowerCase().includes(q));
 const tg=(u,k,on,label)=>el('button',{class:'ghost sm',onclick:e=>act(()=>api('/admin/api/user',{uid:u.uid,[k]:!u[k]}),e.currentTarget)},on?label+' ✓':'Үгүй');
 $('#users').replaceChildren(rows.length?el('div',{class:'tw'},el('table',{},el('tr',{},...['Имэйл','Нэр','Сүүлд','Үнэгүй','Хаасан',''].map(h=>el('th',{},h))),...rows.map(u=>el('tr',{},el('td',{},u.email),el('td',{},u.name||''),el('td',{},dt(u.last_login)),el('td',{},tg(u,'free',u.free,'Тийм')),el('td',{},tg(u,'banned',u.banned,'Хаасан')),el('td',{},el('button',{class:'warn sm',onclick:e=>{if(confirm('Token цуцлах уу?\n'+u.email+'\nХэрэглэгч бүх төхөөрөмжөөс гарч, дахин нэвтэрнэ.'))act(async()=>{await api('/admin/api/user/revoke',{uid:u.uid});toast('Token цуцлагдлаа')},e.currentTarget)}},'Token цуцлах'),' ',el('button',{class:'ghost sm',onclick:e=>{if(confirm('ХЭРЭГЛЭГЧИЙГ УСТГАХ УУ?\n'+u.email+'\nЭрх, token устна (захиалгын түүх хэвээр).'))act(async()=>{await api('/admin/api/user/delete',{uid:u.uid});toast('Устгагдлаа')},e.currentTarget)}},'Устгах')))))):empty('Хэрэглэгч олдсонгүй'))}
function renderEnv(){const m=S.missing_env||[];$('#envwarn').replaceChildren(...(m.length?[el('div',{class:'card banner'},'⚠️ Vercel дээр дутуу environment variable: ',el('b',{},m.join(', ')))]:[]))}
function renderNotice(){const t=el('textarea',{rows:3,maxlength:300,placeholder:'Сайтад харагдах зарлал (хоосон = арилгах)'});t.value=S.notice||'';
 $('#notice').replaceChildren(t,el('div',{class:'row'},el('button',{class:'sm',onclick:e=>act(async()=>{await api('/admin/api/notice',{text:t.value});toast('Зарлал хадгалагдлаа')},e.currentTarget)},'Хадгалах')))}
function renderContact(){const c=S.contact||{};
 const fb=el('input',{value:c.facebook||'',placeholder:'Facebook: холбоос эсвэл нэр',autocomplete:'off','aria-label':'Facebook'});
 const ig=el('input',{value:c.instagram||'',placeholder:'Instagram: холбоос эсвэл нэр',autocomplete:'off','aria-label':'Instagram'});
 $('#contactAdm').replaceChildren(fb,ig,el('div',{class:'row'},el('button',{class:'sm',onclick:e=>act(async()=>{const r=await api('/admin/api/contact',{facebook:fb.value,instagram:ig.value});fb.value=r.contact.facebook;ig.value=r.contact.instagram;toast('Холбоо барих хаяг хадгалагдлаа')},e.currentTarget)},'Хадгалах')),el('p',{class:'mut',style:'margin:8px 0 0;font-size:12px'},'Хоосон үлдээвэл сайтад харагдахгүй. Холбоос эсвэл зөвхөн хаягийн нэр (жишээ: arhatcpm) бичиж болно.'))}
function renderAll(){renderContact();renderNotice();renderTabs();renderEnv();renderKpis();renderDisc();renderPrices();renderPacks();renderKeys();renderOrders();renderUsers()}
async function load(){let s;try{s=await api('/admin/api/state')}catch(e){if(e.status===401){S=null;$('#login').classList.remove('hide');$('#panel').classList.add('hide');$('#logout').classList.add('hide');return}throw e}
 S=s;$('#login').classList.add('hide');$('#panel').classList.remove('hide');$('#logout').classList.remove('hide');renderAll()}
$('#lf').addEventListener('submit',e=>{e.preventDefault();act(async()=>{await api('/admin/api/login',{password:$('#pw').value});$('#pw').value=''})});
$('#logout').addEventListener('click',()=>act(()=>api('/admin/api/logout',{})));
$('#npAdd').addEventListener('click',e=>act(async()=>{await api('/admin/api/pack',{id:'new',price:Number($('#npPrice').value),coins:Number($('#npCoins').value),money:Number($('#npMoney').value||0),active:true});['npPrice','npCoins','npMoney'].forEach(i=>$('#'+i).value='');toast('Нэмсэн')},e.currentTarget));
$('#kCustomBtn').addEventListener('click',e=>act(async()=>{const r=await api('/admin/api/keys/create',{custom:$('#kCustom').value,uses:Number($('#kUses').value)});$('#kCustom').value='';const b=$('#kNewOut');b.textContent=r.keys.join('\n');b.classList.remove('hide');toast('Key үүслээ: '+r.keys[0])},e.currentTarget));
$('#kNew').addEventListener('click',e=>act(async()=>{const r=await api('/admin/api/keys/create',{count:Number($('#kCount').value||1),uses:Number($('#kUses').value)});const b=$('#kNewOut');b.textContent=r.keys.join('\n');b.classList.remove('hide');$('#kCopy').classList.remove('hide');$('#kCopy').onclick=()=>copy(r.keys.join('\n'))},e.currentTarget));
['oq','os'].forEach(i=>$('#'+i).addEventListener('input',()=>S&&renderOrders()));$('#uq').addEventListener('input',()=>S&&renderUsers());
$('#refresh').addEventListener('click',e=>act(async()=>{},e.currentTarget));
$('#sweep').addEventListener('click',e=>act(async()=>{const r=await api('/admin/api/orders/sweep',{});toast('Шалгасан: '+r.checked+' · Дууссан: '+r.done+' · Алдаатай: '+r.failed)},e.currentTarget));
function cardify(){document.querySelectorAll('.tw table').forEach(t=>{const h=[...t.rows[0].cells].map(c=>c.textContent);[...t.rows].slice(1).forEach(r=>[...r.cells].forEach((c,i)=>c.setAttribute('data-l',h[i]||'')))})}
['renderKeys','renderOrders','renderUsers'].forEach(n=>{const f=window[n];window[n]=function(){f.apply(this,arguments);cardify()}});
load().catch(e=>toast(e.message,true));

/* ===== ARHAT CPM PREMIUM DESIGN — FINAL OVERRIDES ===== */
:root{
 color-scheme:dark;
 --bg:#090d12;--card:#141b24;--card2:#1b2531;--line:#303b49;
 --tx:#f5f7fa;--mut:#a1adbb;--acc:#f5c84b;--acc-ink:#171204;
 --acc2:#75baff;--bad:#ff7777;--glow:rgba(245,200,75,.14);
 --r:18px;--shadow:0 22px 60px rgba(0,0,0,.34)
}
@media(prefers-color-scheme:light){:root{color-scheme:dark}}
html{background:#090d12;scroll-behavior:smooth}
body{
 color:var(--tx);
 background:
 radial-gradient(650px 420px at 8% 0%,rgba(245,200,75,.13),transparent 65%),
 radial-gradient(650px 420px at 100% 28%,rgba(65,137,205,.10),transparent 65%),
 linear-gradient(155deg,#0a0f15 0%,#101923 48%,#090e14 100%);
 font-family:Bahnschrift,"DIN Alternate","Segoe UI",system-ui,sans-serif;
}
main{max-width:790px}
#login{max-width:520px;margin:clamp(34px,7vh,76px) auto 0}
header{
 padding:18px 0 15px;margin-bottom:14px;
 border-bottom:1px solid rgba(170,188,208,.13)
}
.brand{gap:12px;font-size:18px;letter-spacing:.8px}
.brand i{
 width:42px;height:42px;border-radius:13px;
 background:linear-gradient(145deg,#ffe99b 0%,#f5c84b 52%,#d99a16 100%);
 color:#211805;font-size:17px;
 box-shadow:0 8px 26px rgba(245,200,75,.24),inset 0 1px 0 rgba(255,255,255,.5)
}
.card{
 position:relative;overflow:hidden;
 margin:16px 0;padding:22px;
 border:1px solid rgba(173,190,209,.16);
 border-radius:19px;
 background:linear-gradient(145deg,rgba(27,37,50,.98),rgba(16,23,32,.99));
 box-shadow:0 18px 55px rgba(0,0,0,.27),inset 0 1px 0 rgba(255,255,255,.025)
}
#login>.card:first-child:before{
 content:"";position:absolute;left:0;top:0;right:0;height:2px;
 background:linear-gradient(90deg,transparent,#f5c84b 28%,#75baff 72%,transparent);
 opacity:.8
}
h1{font-size:clamp(27px,5vw,36px);line-height:1.18;letter-spacing:-.8px;margin:3px 0 14px}
h2{font-size:19px;letter-spacing:-.3px}
.mut{color:#a8b3c0;line-height:1.65}
#login .card p{line-height:1.65}
#login .banner{
 border:1px solid rgba(245,200,75,.72);
 border-left:3px solid #f5c84b;
 border-radius:17px;
 padding:17px 18px;
 color:#f5f1e6;
 background:linear-gradient(135deg,rgba(245,200,75,.12),rgba(35,34,28,.94) 62%,rgba(20,27,36,.98));
 box-shadow:0 10px 30px rgba(0,0,0,.16),inset 0 1px 0 rgba(255,255,255,.035)
}
#login .banner strong,#login .banner b{color:#ffe08a}
input,select{
 background:rgba(9,15,22,.78);border:1px solid #344150;
 border-radius:13px;padding:14px 16px;color:#f5f7fa;
 box-shadow:inset 0 2px 7px rgba(0,0,0,.12)
}
input::placeholder{color:#7f8c9b}
input:focus,select:focus{
 border-color:#f5c84b;box-shadow:0 0 0 3px rgba(245,200,75,.13),0 5px 20px rgba(0,0,0,.12)
}
button{
 border-radius:12px;padding:13px 17px;
 background:linear-gradient(135deg,#ffe18a,#f2bd35 70%,#dda21e);
 color:#211806;box-shadow:0 7px 20px rgba(245,190,48,.15);
 transition:transform .18s ease,filter .18s ease,box-shadow .18s ease
}
button:hover:not(:disabled){transform:translateY(-2px);filter:brightness(1.06);box-shadow:0 11px 25px rgba(245,190,48,.2)}
button:active:not(:disabled){transform:translateY(0) scale(.985)}
button.ghost{
 color:#e8edf3;background:linear-gradient(145deg,#202b38,#17212c);
 border:1px solid #394654;box-shadow:none
}
button.ghost:hover:not(:disabled){background:#263342;border-color:rgba(245,200,75,.42)}
button.warn{background:linear-gradient(135deg,#8bc8ff,#4d9de6);color:#071725}
.stats{gap:12px}
.stat{
 padding:15px;border-radius:15px;
 border:1px solid rgba(173,190,209,.13);
 background:linear-gradient(145deg,#202b38,#151e28);
 box-shadow:inset 0 1px 0 rgba(255,255,255,.025)
}
.stat b{font-size:22px;color:#fff}
.tabs{
 gap:6px;padding:5px;border-radius:15px;
 background:#111923;border:1px solid #303b49
}
.tabs button{border-radius:11px;color:#a8b3c0}
.tabs button.on{background:linear-gradient(135deg,#ffe18a,#edb72e);color:#211806}
.grid{gap:13px}
.pack{
 padding:17px;border-radius:16px;
 background:linear-gradient(145deg,#202b38,#141d27);
 border:1px solid rgba(173,190,209,.16);
 box-shadow:0 9px 26px rgba(0,0,0,.13)
}
.pack:hover{transform:translateY(-4px);border-color:rgba(245,200,75,.65);box-shadow:0 17px 35px rgba(0,0,0,.25)}
.pack.best{
 border-color:#f5c84b;
 background:linear-gradient(145deg,rgba(92,71,27,.43),#17212b 72%);
 box-shadow:0 0 0 1px rgba(245,200,75,.18),0 13px 30px rgba(0,0,0,.2)
}
.pack b{font-size:22px;letter-spacing:-.4px}
.pack .price{color:#ffda70;font-size:17px}
.tag{border-radius:8px}
.tag.hot{background:linear-gradient(135deg,#ffe18a,#eab32a);color:#211806}
.svc{padding:14px 0;border-color:rgba(173,190,209,.13)}
.svc button{padding:9px 13px}
table{border-collapse:separate;border-spacing:0 6px}
th{font-size:11px;letter-spacing:.8px;text-transform:uppercase;color:#9eabba}
td,th{padding:11px 9px;border-bottom:0}
tbody tr td{background:#18222d;border-top:1px solid rgba(173,190,209,.10);border-bottom:1px solid rgba(173,190,209,.10)}
tbody tr td:first-child{border-left:1px solid rgba(173,190,209,.10);border-radius:9px 0 0 9px}
tbody tr td:last-child{border-right:1px solid rgba(173,190,209,.10);border-radius:0 9px 9px 0}
.qov{background:rgba(2,6,11,.78);backdrop-filter:blur(9px)}
.qbox{
 background:linear-gradient(145deg,#202b38,#111923);
 border:1px solid #3a4654;box-shadow:0 -15px 55px rgba(0,0,0,.35)
}
.toast{background:#1b2632;border-color:#3a4654;box-shadow:0 15px 45px rgba(0,0,0,.4)}
@media(min-width:700px){
 #login{max-width:540px}
 #login .card{padding:28px}
 .card{padding:23px}
}
@media(max-width:600px){
 body{padding-left:14px;padding-right:14px}
 #login{margin-top:clamp(28px,5vh,48px)}
 #login .card{padding:19px;border-radius:17px}
 .card{padding:17px;border-radius:16px}
 .stats{gap:9px}
 .stat{padding:12px}
 .grid{grid-template-columns:repeat(auto-fill,minmax(145px,1fr));gap:9px}
}
@media(prefers-reduced-motion:reduce){
 *,*:before,*:after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important}
}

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
<section id="login" class="card hide"><div class="lg-h"><h1>CPM аккаунтаараа нэвтэрнэ үү</h1>
<p class="mut">Таны CPM имэйл болон нууц үгийг зөвхөн таны аккаунт дээр үйлчилгээ үзүүлэхэд ашиглана. Нууц үг шифрлэгдэж хадгалагдана.</p>
<ul class="hero"><li>⚡ Хурдан, автомат үйлчилгээ</li><li>🔒 Нууц үг шифрлэгдэж хадгалагдана</li><li>🪙 Төлбөр ормогц coin автоматаар нэмэгдэнэ</li></ul></div>
<form id="loginForm"><div class="card" style="border-color:#f5a623;background:rgba(245,166,35,.08);margin:0 0 12px;padding:12px;text-align:left;line-height:1.5">
<b>⚠️ АНХААРУУЛГА</b><br>📧 Account password бас Gmail 😊<br>
Заавал <b>sign out</b> хийсэн байх.<br>
Хийгээгүй тохиолдолд car, coin, money ороогүй тохиолдолд манай вэбсайт хариуцлага тооцохгүйг анхаарна уу!<br>
<b>Sign out хийж нэвтэрнэ үү!</b></div><input id="email" type="email" list="mails" autocomplete="username" placeholder="CPM имэйл" required><datalist id="mails"></datalist>
<input id="password" type="password" autocomplete="current-password" placeholder="Нууц үг" required>
<button id="loginBtn" style="width:100%;margin-top:8px">Нэвтрэх</button><button type="button" class="ghost hide" id="loginCancel" style="width:100%;margin-top:8px">← Буцах</button></form></section>
<section id="app" class="hide">
<div class="card hide" id="notice" style="border-color:var(--acc,#6c8cff)"></div>
<div class="card"><div class="row"><h2 class="grow who" id="accName">...</h2><button class="ghost" id="refresh">Шинэчлэх</button></div>
<div class="row" style="margin:-4px 0 12px;gap:8px"><p class="mut grow" id="accMail" style="margin:0;word-break:break-all"></p><button class="ghost" id="switchAcc">🔄 Аккаунт</button></div>
<div class="stats"><div class="stat"><span class="mut">💰 Money</span><b id="sMoney" class="sk">00000</b></div><div class="stat coin"><span class="mut">🪙 Coin <small id="coinCap"></small></span><b id="sCoin" class="sk">00000</b><div class="bar"><i id="coinBar"></i></div></div>
<div class="stat"><span class="mut">🚗 Машин</span><b id="sCars" class="sk">00000</b></div><div class="stat"><span class="mut">🆔 ID</span><b id="sId" class="sk">00000</b></div></div>
<p class="mut" id="freeNote"></p></div>
<div class="tabs" role="tablist"><button role="tab" aria-selected="true" data-t="coin" class="on">🪙 Coin багц</button><button role="tab" aria-selected="false" data-t="svc">⚙️ Үйлчилгээ</button><button role="tab" aria-selected="false" data-t="key">🔑 Key</button></div>
<div id="tab-coin" class="card"><h2>Coin тариф</h2><p class="mut">Төлбөр ормогц coin таны аккаунтад автоматаар нэмэгдэнэ. Аккаунтын дээд хязгаар 500,000 coin.</p><div class="grid" id="packs"></div></div>
<div id="tab-svc" class="card hide"><h2>Үйлчилгээнүүд</h2><input id="svcQ" class="search" type="search" placeholder="🔎 Үйлчилгээ хайх..." autocomplete="off" aria-label="Хайх"><div id="svcs"></div></div>
<div id="tab-key" class="card hide"><h2>Key идэвхжүүлэх</h2><p class="mut">Key идэвхжүүлсэн бол бүх үйлчилгээ үнэгүй. Нэг key-г хэд хэдэн account дээр (admin-ы тохируулсан хязгаарт) ашиглаж болно.</p>
<input id="keyIn" placeholder="ARHAT-XXXXXXXXXXXX" autocomplete="off"><button id="keyBtn">Идэвхжүүлэх</button></div>
</section><div id="toast"></div><div id="contact" hidden></div><p class="foot">© ARHAT CPM · Төлбөр Wire-ээр аюулгүй баталгаажна</p></main>
<script src="%APPJS%" defer></script></body></html>""".replace("%APPJS%", APP_JS_URL)

ADMIN_HTML = _head("ARHAT CPM Admin", '<link rel="preload" href="%s" as="script">' % ADMIN_JS_URL).replace("<body>", "") + r"""<body class="admin"><main>
<header><div class="brand"><i>A</i><div>ARHAT <span>Admin</span></div></div><div class="row"><button id="refresh" class="ghost">⟳ Шинэчлэх</button><button id="logout" class="ghost hide">Гарах</button></div></header>
<section id="login" class="card hide"><h2>Админ нэвтрэх</h2><form id="lf"><input id="pw" type="password" placeholder="Админ нууц үг" autocomplete="current-password" required><button style="width:100%;margin-top:6px">Нэвтрэх</button></form></section>
<section id="panel" class="hide">
<div id="envwarn"></div>
<div class="kpis" id="kpis"></div>
<div class="atabs" id="atabs" role="tablist"></div>
<div id="v-prices"><div class="card"><h2>🏷️ Хөнгөлөлт</h2><div id="disc"></div></div>
<div class="card"><h2>📢 Зарлал</h2><div id="notice"></div></div>
<div class="card"><h2>📞 Холбоо барих</h2><div id="contactAdm"></div></div>
<div class="card"><h2>💲 Үйлчилгээний үнэ <span class="mut">(0 = үнэгүй)</span></h2><div id="prices"></div></div></div>
<div id="v-packs" class="card hide"><h2>Coin багцууд</h2><div class="cards" id="packs"></div>
<h2 style="margin-top:18px">Шинэ багц</h2><div class="toolbar"><input id="npPrice" placeholder="Үнэ ₮" inputmode="numeric"><input id="npCoins" placeholder="Coin" inputmode="numeric"><input id="npMoney" placeholder="+Money (0)" inputmode="numeric"><button id="npAdd">Нэмэх</button></div></div>
<div id="v-keys" class="card hide"><h2>Key-үүд</h2><div class="toolbar"><input id="kCount" value="1" inputmode="numeric" aria-label="Key-ийн тоо" style="max-width:90px;flex:0 0 90px"><select id="kUses" aria-label="Хэдэн account дээр"><option value="1">1 account</option><option value="2">2 account</option><option value="3">3 account</option><option value="5">5 account</option><option value="10">10 account</option><option value="0">Хязгааргүй account</option></select><button id="kNew">Key үүсгэх</button></div><div class="toolbar"><input id="kCustom" placeholder="Өөрийн key (жишээ: ARHAT-VIP1)" maxlength="60" autocapitalize="characters"><button id="kCustomBtn">Custom key үүсгэх</button><button id="kCopy" class="ghost hide">Бүгдийг хуулах</button></div>
<pre id="kNewOut" class="keybox hide"></pre><p class="mut" id="keyinfo"></p><div id="keys"></div></div>
<div id="v-orders" class="card hide"><h2>Захиалгууд</h2><div class="toolbar"><input id="oq" placeholder="Хайх: uid, төрөл, алдаа..." type="search"><select id="os" aria-label="Төлөв"><option value="">Бүх төлөв</option><option>pending</option><option>paid</option><option>done</option><option>error</option><option>mismatch</option><option>expired</option></select><button class="warn sm" id="sweep">🔄 Бүгдийг шалгах</button></div><pre id="diagOut" class="keybox hide"></pre><div id="orders"></div></div>
<div id="v-users" class="card hide"><h2>Хэрэглэгчид</h2><div class="toolbar"><input id="uq" placeholder="Хайх: имэйл, нэр, uid..." type="search"></div><div id="users"></div></div>
</section><div id="toast"></div></main>
<script src="%ADMJS%" defer></script></body></html>""".replace("%ADMJS%", ADMIN_JS_URL)

INDEX_ETAG = hashlib.sha256(INDEX_HTML.encode()).hexdigest()[:16]
ADMIN_ETAG = hashlib.sha256(ADMIN_HTML.encode()).hexdigest()[:16]
