#!/usr/bin/env python3
"""Read-only local Lean Task dashboard."""
import argparse, json, sqlite3, webbrowser, threading, os, secrets
import providers
from lean_task_version import VERSION
from provider_ui import COMMAND_PANEL, PROVIDER_PANEL, EXTRA_CSS, EXTRA_JS
from codex_usage import UsageReader
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

def collect(folder):
    result=[]
    for path in sorted(folder.glob('*.db')):
        try:
            with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as db:
                db.row_factory=sqlite3.Row
                tasks=[dict(r) for r in db.execute('select * from tasks order by updated desc')]
                tables={r[0] for r in db.execute("select name from sqlite_master where type='table'")}
                events=[dict(r) for r in db.execute('select * from events order by seq')] if 'events' in tables else []
                project=db.execute("select value from metadata where key='project'").fetchone() if 'metadata' in tables else None
                result.append(dict(project=project[0] if project else path.stem[:12],tasks=tasks,events=events))
        except (sqlite3.Error,OSError):
            result.append(dict(project=path.stem[:12],tasks=[],events=[],error=True))
    return result

HTML='''<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lean Task | گزارش محلی</title><style>
@font-face{font-family:Vazirmatn;src:url('/font.woff2') format('woff2');font-weight:100 900;font-style:normal;font-display:swap}

:root{color-scheme:dark;--panel:#151e30;--deep:#0f1727;--line:#2b384f;--muted:#a9bad1;--accent:#70e1c4}
*{box-sizing:border-box}
body{margin:0;background:radial-gradient(ellipse at 85% 0,#153243,transparent 46rem),#0b1120;color:#eaf1fa;font:400 15px/1.8 Vazirmatn,Tahoma,Arial,sans-serif;min-height:100vh}
main{max-width:1160px;margin:auto;padding:32px 28px 64px;overflow-wrap:anywhere}
h1,h2,h3,p{margin:0 0 8px}h1{font-size:clamp(24px,4vw,36px);line-height:1.55;font-weight:800}h2{font-size:20px}h3{font-size:16px}
header,.brand,.filters,.pagination,.switcher,.loading{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header{justify-content:space-between;margin-bottom:24px}
.brand{font:bold 14px/1.5 Arial;letter-spacing:1.6px;color:var(--accent);justify-content:flex-end;margin-bottom:12px}
.brand svg{height:28px;width:28px}
.brand-version{font:600 12px/1.5 Arial;letter-spacing:.4px;border:1px solid #387a70;border-radius:20px;padding:2px 8px;color:var(--accent)}
small,.muted,.refresh-status,label,.card span{color:var(--muted);font-size:14px}
section,dialog,.card{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:22px;box-shadow:0 6px 24px #0002}
section{margin-bottom:18px}
select,input,button{background:var(--deep);color:inherit;border:1px solid #394962;border-radius:10px;padding:8px 14px;font:inherit;max-width:100%}
button,summary{cursor:pointer}button:disabled{opacity:.45;cursor:default}
button:hover:enabled,summary:hover{color:var(--accent);border-color:var(--accent)}
:focus-visible{outline:2px solid #9edaff;outline-offset:3px}
.switcher{background:var(--deep);padding:5px;border-radius:15px;gap:4px;border:1px solid var(--line)}
.switcher button{border:0;font-weight:650;padding:9px 18px}
.switcher button[aria-pressed=true]{color:#052b28;background:var(--accent)}
.filters label{display:grid;gap:4px;min-width:0;flex:1}
.filters{align-items:flex-end}
.filters select,.filters input{width:100%;color:#eaf1fa;min-height:45px}
#refresh{color:var(--accent);background:#173e40;border-color:#24605c}
.refresh-status{align-self:center;margin-top:28px;font-size:13px}
.cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin:18px 0}
.card{--tone:#90baff;position:relative;display:flex;flex-direction:column-reverse;gap:6px;padding:17px 20px;align-items:flex-start;background:linear-gradient(115deg,#ffffff06,transparent),var(--panel)}
.card:nth-child(2){--tone:var(--accent)}.card:nth-child(3){--tone:#f6bf73}.card:nth-child(4){--tone:#c6a9ff}
.card span:before{content:"";display:inline-block;width:8px;height:8px;margin-inline-end:8px;background:var(--tone);border-radius:50%}
.num{font-size:clamp(20px,2.4vw,32px);line-height:1.5;color:var(--tone);font-variant-numeric:tabular-nums;max-width:100%}
#usage-cards .num{font-size:clamp(17px,2vw,24px)}
.bar{height:8px;background:#293953;border-radius:8px;overflow:hidden}
.fill{height:100%;background:#48c9ad;border-radius:8px}
.row{margin:12px 0}.row .bar{margin-top:5px}
details{border-bottom:1px solid var(--line);padding:13px 0}
summary{font-weight:550;line-height:2.4}summary::marker{color:var(--muted)}
summary bdi{font:13px/1.8 monospace;color:#9ec8ff;display:inline-block;margin-inline:6px;max-width:100%}
summary .goal{font:inherit;color:inherit;display:inline}.tag{background:#263c59;color:#abcfff;padding:3px 10px;border-radius:20px;font-size:13px;margin:0 8px;white-space:nowrap}
.tag[data-status=done]{background:#163b39;color:#80e7ca}.tag[data-status=blocked]{background:#432535;color:#ffadc3}.tag[data-status=pending]{background:#443624;color:#f6ca83}
.chart-button{padding:0 9px;line-height:1.7;font-size:19px;vertical-align:middle}
pre{white-space:pre-wrap;overflow-wrap:anywhere;unicode-bidi:plaintext;font:inherit;background:var(--deep);padding:14px;border-radius:10px}
.pagination{margin-top:18px}.pagination label{margin-inline-start:auto}
.pie-layout{display:flex;align-items:center;gap:26px;flex-wrap:wrap;margin:18px 0}
.pie{width:155px;height:155px;border-radius:50%;position:relative;flex-shrink:0}
.pie:after{content:"";position:absolute;inset:25px;background:var(--panel);border-radius:50%}
.legend{display:inline-block;width:11px;height:11px;border-radius:4px;margin-inline-end:8px}
dialog{color:inherit;width:min(460px,92vw)}dialog::backdrop{background:#020610bb}
dialog .pie{margin:16px auto}
[hidden]{display:none!important}.loading{padding:24px;color:var(--accent)}
.spinner{width:24px;height:24px;border:3px solid #344965;border-top-color:var(--accent);border-radius:50%;animation:spin 1s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}@media(prefers-reduced-motion:reduce){.spinner{animation:none}}
.usage-grid,.model-grid{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:18px;margin:20px 0}
.usage-grid>div{background:var(--deep);padding:18px;border-radius:14px;min-width:0}
.daily-chart{height:175px;display:flex;align-items:end;gap:4px;direction:ltr;border-bottom:1px solid #40536e;overflow-x:auto;background:repeating-linear-gradient(to top,transparent 0 24%,#ffffff0d 24% 25%)}
.day-column{height:100%;flex:1;min-width:5px;max-width:46px;display:flex;align-items:end;padding:0;border:0;background:transparent;border-radius:3px}
.day-column span{display:block;width:100%;background:linear-gradient(#6fdfc3,#249288);border-radius:4px 4px 0 0}
.day-column.selected span,.day-column:hover span{background:#88b4ff}.day-column:focus-visible{outline-offset:-2px}
.usage-grid .pie{width:135px;height:135px}.usage-grid .pie:after{background:var(--deep);inset:23px}
@media(max-width:850px){.usage-grid,.model-grid{grid-template-columns:1fr}.cards{grid-template-columns:repeat(2,minmax(0,1fr))}.refresh-status{width:100%;margin:0}}
@media(max-width:600px){main{padding:20px 12px}.cards{gap:9px}.card,section{padding:14px}.switcher,.filters label{flex:1 0 100%}.switcher button{flex:1;padding:8px 5px}.pagination label{width:100%}.pie-layout{gap:15px}.card span{font-size:13px}#usage-cards .num{font-size:clamp(14px,4vw,18px)}}
</style><main><header><div>
<div class="brand" dir="ltr">LEAN TASK <span class="brand-version">v__LEAN_VERSION__</span> <svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="#70e1c4"/><path d="M8 16l5 5L24 10" fill="none" stroke="#113736" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/></svg></div>
<h1>گزارش فعالیت تسک‌ها</h1><p class="muted">داده‌های محلی این حساب کاربری</p></div>
<nav class="switcher" aria-label="نوع گزارش"><button id="task-tab" aria-controls="task-panel" aria-pressed="true">تسک‌ها</button><button id="usage-tab" aria-controls="usage-panel" aria-pressed="false">مصرف Codex</button></nav>
</header><div id="task-panel"><section class="filters"><label>پروژه <select id="project"></select></label><label>جست‌وجو <input id="search" placeholder="شناسه یا عنوان"></label><button id="refresh">به‌روزرسانی</button><span id="refresh-status" class="refresh-status">تازه‌سازی هر ۶۰ ثانیه</span></section>
<div class="cards" id="cards"></div><section><h2>فهرست تسک‌ها</h2><div id="tasks"></div><nav class="pagination"><button id="prev">قبلی</button><span id="page-info"></span><button id="next">بعدی</button><label>تعداد در صفحه <select id="size"><option>10</option><option>20</option><option>50</option></select></label></nav></section><section><h2>سهم مدل‌ها</h2><p class="muted">درصد تسک‌های دارای استفادهٔ ثبت‌شده از هر مدل. یک تسک ممکن است چند مدل داشته باشد. دادهٔ قدیمی بدون شواهد در دستهٔ نامشخص است.</p><div class="model-grid"><div class="pie-layout"><div id="pie" class="pie" role="img" aria-label="نمودار سهم ثبت مدل"></div><div id="legend"></div></div><div><p class="muted">نمودار بر اساس تعداد زوج‌های یکتای تسک و مدل است. هر مدل در هر تسک یک بار شمرده می‌شود. نامشخص‌ها نیز یک دسته هستند.</p><div id="models"></div></div></div></section>
</div><div id="usage-panel" hidden><section><h2>مصرف محلی Codex</h2><p class="muted">آمار همه نشست‌های پروفایل محلی Codex، بر اساس تاریخ UTC</p>
<div id="usage-loading" role="status" class="loading"><span class="spinner"></span>در حال دریافت اطلاعات کدکس…</div>
<div id="usage-content" hidden>
<div class="filters"><label>بازه گزارش <select id="usage-range"><option value="all">همه زمان‌ها</option><option value="30">۳۰ روز اخیر</option><option value="day">تاریخ مشخص</option></select></label>
<label>انتخاب تاریخ <input type="date" id="usage-date"></label></div>
<div id="usage-cards" class="cards"></div>
<div class="usage-grid"><div><h3>مصرف روزانه · ۳۰ روز اخیر</h3><p class="muted">برای مشاهده جزئیات، ستون روز را انتخاب کنید.</p><div id="usage-daily" class="daily-chart"></div></div>
<div><h3>سهم مدل‌ها از توکن</h3><div class="pie-layout"><div id="usage-pie" class="pie" role="img"></div><div id="usage-models"></div></div></div></div>
<h3>آخرین وضعیت محدودیت مصرف</h3><div id="usage-limits"></div></div></section>
</div><dialog id="task-modal"><h2>سهم مدل‌های تسک</h2><p id="modal-title"></p><div id="modal-body"></div><form method="dialog"><button>بستن</button></form></dialog></main>
<script>
let data=[],stats={total:0,done:0,counts:[]},page=1,total=0,request=0;const el=id=>document.getElementById(id);
for(const view of ['task','usage']){
el(view+'-tab').onclick=()=>{
for(const id of ['task','usage']){
el(id+'-panel').hidden=id!==view;
el(id+'-tab').setAttribute('aria-pressed',String(id===view));
}
if(view==='usage'){if(!usageData)loadUsage();externalUsage();}
if(view==='task')load();
};
}
function node(tag,text,cls){let n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
const colors=['#42c6ad','#609bf5','#b48af0','#f4b65d','#e57d92','#76c5e1'];
function showTaskModels(t){
el('modal-title').textContent=t.id+' — '+t.goal;
let body=el('modal-body');body.replaceChildren();
let counts=new Map();for(let e of t.events){if(e.model)counts.set(e.model,(counts.get(e.model)||0)+1)}
let total=[...counts.values()].reduce((a,b)=>a+b,0);
if(!total){body.append(node('p','برای این تسک دادهٔ مدل ثبت نشده است.'));}else{
let pie=node('div',undefined,'pie'),parts=[],pos=0;
for(let [i,[model,n]] of [...counts].entries()){
let pct=100*n/total,end=pos+pct,color=colors[i%colors.length];parts.push(color+' '+pos+'% '+end+'%');pos=end;
let row=node('p'),dot=node('span',undefined,'legend');dot.style.background=color;row.append(dot,node('span',model+' · '+pct.toFixed(1)+'٪ ('+n+')'));body.append(row)
}
pie.style.background='conic-gradient('+parts.join(',')+')';pie.setAttribute('role','img');pie.setAttribute('aria-label','سهم رویدادهای ثبت‌شده مدل');body.prepend(pie);
body.append(node('p','مبنا تعداد رویدادهای دارای مدل ثبت‌شده است. این درصد سهم توکن یا زمان اجرا نیست.','muted'));
}
el('task-modal').showModal();
}
function render(){
let tasks=data;
let done=stats.done,counts=new Map(stats.counts);
el('cards').replaceChildren();for(let [n,v] of [['کل تسک‌ها',stats.total],['تکمیل‌شده',done],['ناتمام',stats.total-done],['مدل نامشخص',counts.get('نامشخص')||0]]){let c=node('div',undefined,'card');c.append(node('b',fmt(v),'num'),node('span',n));el('cards').append(c)}
let palette=['#42c6ad','#609bf5','#b48af0','#f4b65d','#e57d92','#76c5e1'];
let entries=[...counts].sort((a,b)=>b[1]-a[1]), total=entries.reduce((a,b)=>a+b[1],0), cursor=0, segments=[];
el('legend').replaceChildren();
for(let [i,[m,n]] of entries.entries()){let color=palette[i%palette.length],pct=100*n/total,end=cursor+pct;segments.push(color+' '+cursor+'% '+end+'%');cursor=end;let r=node('div',undefined,'row'),dot=node('span',undefined,'legend');dot.style.background=color;r.append(dot,node('span',m+' · '+pct.toFixed(1)+'٪'));el('legend').append(r)}
el('pie').style.background=segments.length?'conic-gradient('+segments.join(',')+')':'#25354d';
el('pie').setAttribute('aria-label',entries.map(([m,n])=>m+' '+(100*n/total).toFixed(1)+'%').join(', ')||'بدون داده');
el('models').replaceChildren();if(!counts.size)el('models').append(node('p','داده‌ای موجود نیست.'));
for(let [m,n] of [...counts].sort((a,b)=>b[1]-a[1])){let pct=Math.round(n*100/stats.total),r=node('div',undefined,'row');r.append(node('div',m+' · '+n+' تسک · '+pct+'٪'));let b=node('div',undefined,'bar'),f=node('div',undefined,'fill');f.style.width=pct+'%';b.append(f);r.append(b);el('models').append(r)}
let expanded=new Set([...el('tasks').querySelectorAll('details[open]')].map(d=>d.dataset.key));el('tasks').replaceChildren();for(let t of tasks){
let d=node('details'),s=node('summary'),tag=node('span',({done:'تکمیل',active:'فعال',blocked:'مسدود',pending:'در انتظار'}[t.status]||t.status),'tag');tag.dataset.status=t.status;s.append(node('bdi',t.id),node('bdi',t.goal,'goal'),tag);d.dataset.key=t.id+'|'+t.goal;d.open=expanded.has(d.dataset.key);let btn=node('button','◔','chart-button');btn.type='button';btn.title='سهم مدل‌های تسک';btn.setAttribute('aria-label','سهم مدل‌های '+t.id);btn.onclick=(ev)=>{ev.preventDefault();ev.stopPropagation();showTaskModels(t)};s.append(btn);d.append(s,node('p','آخرین تغییر '+t.updated,'muted'),node('p','شواهد فعلی'),node('pre',t.evidence),node('p','گام بعدی '+t.step));
for(let e of t.events){d.append(node('pre',[e.at,e.model||'مدل ثبت نشده',e.note].join(' · ')))}el('tasks').append(d)}
if(!el('tasks').children.length)el('tasks').append(node('p','تسکی پیدا نشد.'));
}
const fmt=n=>Number(n||0).toLocaleString('fa-IR');
let usageData=null,usagePending=false;
const usageColors=['#42c6ad','#609bf5','#b48af0','#f4b65d','#e57d92','#76c5e1'];
function dayUTC(offset=0){return new Date(Date.now()-offset*86400000).toISOString().slice(0,10)}
function renderUsage(){
if(!usageData)return;
let u=usageData,range=el('usage-range').value,date=el('usage-date').value;
let days=u.daily.filter(d=>range==='all'||(range==='30'&&d.day>=dayUTC(29))||(range==='day'&&d.day===date));
let totals={input:0,cached:0,output:0,total:0},models=new Map();
for(let d of days){for(let k of Object.keys(totals))totals[k]+=d[k]||0;
for(let [m,v] of Object.entries(u.daily_models[d.day]||{}))models.set(m,(models.get(m)||0)+v.total)}
let cards=el('usage-cards');cards.replaceChildren();
for(let [label,n] of [['ورودی',totals.input],['ورودی کش‌شده',totals.cached],['خروجی',totals.output],['کل توکن',totals.total]]){
let c=node('div',undefined,'card');c.append(node('b',fmt(n),'num'),node('span',label));cards.append(c)}
let chart=el('usage-daily');chart.replaceChildren();
let recent=u.daily.filter(d=>d.day>=dayUTC(29)),max=Math.max(1,...recent.map(d=>d.total));
for(let d of recent){let btn=node('button',undefined,'day-column'+(range==='day'&&date===d.day?' selected':''));
btn.title=d.day+' · '+fmt(d.total);btn.setAttribute('aria-label',btn.title);
let bar=node('span');bar.style.height=Math.max(1,100*d.total/max)+'%';btn.append(bar);
btn.onclick=()=>{el('usage-range').value='day';el('usage-date').value=d.day;renderUsage()};chart.append(btn)}
if(!recent.length)chart.append(node('p','داده‌ای موجود نیست.'));
let legend=el('usage-models');legend.replaceChildren();let total=[...models.values()].reduce((a,b)=>a+b,0),pos=0,parts=[];
for(let [i,[model,n]] of [...models].sort((a,b)=>b[1]-a[1]).entries()){
if(!total)break;
let color=usageColors[i%usageColors.length],pct=100*n/total,end=pos+pct;
parts.push(color+' '+pos+'% '+end+'%');pos=end;
let row=node('p'),dot=node('span',undefined,'legend');dot.style.background=color;
row.append(dot,node('span',model+' · '+pct.toFixed(1)+'٪'));legend.append(row)}
el('usage-pie').style.background=parts.length?'conic-gradient('+parts.join(',')+')':'#25354d';
el('usage-pie').setAttribute('aria-label','سهم توکن مدل‌های انتخاب‌شده');
if(!total)legend.append(node('p','برای این بازه داده‌ای موجود نیست.'));
let limits=el('usage-limits');limits.replaceChildren();
if(!u.limits)limits.append(node('p','وضعیت محدودیت ثبت نشده است.'));
else{for(let v of Object.values(u.limits)){if(typeof v.used_percent!=='number')continue;let d=node('div',undefined,'row');d.append(node('p',fmt(v.window_minutes)+' دقیقه · '+fmt(v.used_percent)+'٪ مصرف‌شده'));let b=node('div',undefined,'bar'),f=node('div',undefined,'fill');f.style.width=Math.max(0,Math.min(100,v.used_percent))+'%';b.append(f);d.append(b);limits.append(d)}
limits.append(node('small','آخرین ثبت UTC '+u.limit_time+' · ممکن است قدیمی باشد'))}
}
el('usage-date').value=dayUTC();el('usage-date').max=dayUTC();
el('usage-range').onchange=renderUsage;
el('usage-date').onchange=()=>{if(el('usage-date').value){el('usage-range').value='day';renderUsage()}};
async function loadUsage(){
if(usagePending)return;usagePending=true;
try{
let r=await fetch('/codex-usage');if(!r.ok)throw Error();usageData=await r.json();
renderUsage();el('usage-loading').hidden=true;el('usage-content').hidden=false;
}catch(e){if(!usageData){el('usage-loading').replaceChildren(node('span','دریافت اطلاعات ناموفق بود. دوباره تلاش کنید.'));let b=node('button','تلاش مجدد');b.onclick=loadUsage;el('usage-loading').append(b)}}
finally{usagePending=false}
}
async function load(){
let seq=++request;
try{
let project=el('project').value||'all',size=Number(el('size').value),q=el('search').value;
let params=new URLSearchParams({project,page,size,q});
let r=await fetch('/data?'+params);if(!r.ok)throw Error();let result=await r.json();if(seq!==request)return;
data=result.items;stats=result.stats;total=result.total;page=result.page;
let select=el('project');select.replaceChildren();
for(let [v,s] of [['all','همه پروژه‌ها'],...result.projects.map(g=>[g.key,g.name])]){let o=node('option',s);o.value=v;select.append(o)}
select.value=[...select.options].some(o=>o.value===project)?project:'all';
let pages=Math.max(1,Math.ceil(total/size));
el('page-info').textContent='صفحه '+page+' از '+pages+' · '+total+' تسک';
el('prev').disabled=page<=1;el('next').disabled=page>=pages;
el('refresh-status').textContent='آخرین دریافت '+new Date().toLocaleTimeString('fa-IR')+' · هر ۶۰ ثانیه';render();
}catch(e){if(seq===request)el('refresh-status').textContent='دریافت ناموفق؛ تلاش مجدد در چرخه بعد'}
}
el('project').onchange=()=>{page=1;load()};
let debounce;el('search').oninput=()=>{clearTimeout(debounce);debounce=setTimeout(()=>{page=1;load()},250)};
el('size').onchange=()=>{page=1;load()};
el('prev').onclick=()=>{if(page>1){page--;load()}};
el('next').onclick=()=>{page++;load()};
el('refresh').onclick=()=>{load();if(!el('usage-panel').hidden){loadUsage();externalUsage()}};
setInterval(()=>{if(!el('task-panel').hidden)load();if(!el('usage-panel').hidden){loadUsage();externalUsage()}},60000);
</script></html>'''

# The dashboard renders locally; provider requests run only after explicit actions.
HTML=HTML.replace('</style>',EXTRA_CSS+'</style>')
HTML=HTML.replace('<nav class="switcher" aria-label="نوع گزارش">','<nav class="switcher" aria-label="نوع گزارش"><button id="commands-tab" aria-controls="commands-panel" aria-pressed="true">فرمان‌ها</button>')
HTML=HTML.replace('<button id="task-tab"', '<button id="providers-tab" aria-controls="providers-panel" aria-pressed="false">ارائه‌دهنده‌ها</button><button id="task-tab"')
HTML=HTML.replace('<div id="task-panel">','<div id="task-panel" hidden>')
HTML=HTML.replace('id="task-tab" aria-controls="task-panel" aria-pressed="true"','id="task-tab" aria-controls="task-panel" aria-pressed="false"')
HTML=HTML.replace('</header><div id="task-panel"', '</header>'+COMMAND_PANEL+PROVIDER_PANEL+'<div id="task-panel"')
HTML=HTML.replace('<h3>آخرین وضعیت محدودیت مصرف</h3>', '<h3>مصرف APIهای خارجی</h3><div id="external-usage"></div><h3>آخرین وضعیت محدودیت مصرف</h3>')

# Hash navigation keeps links to individual dashboard sections shareable.
start=HTML.index("for(const view of ['task'")
end=HTML.index("function node",start)
HTML=HTML[:start]+"""const views=['commands','providers','task','usage'];
function activateView(view){
 if(!views.includes(view))view='commands';
 for(const id of views){
  el(id+'-panel').hidden=id!==view;
  el(id+'-tab').setAttribute('aria-pressed',String(id===view));
 }
 if(view==='usage'){if(!usageData)loadUsage();externalUsage();}
 if(view==='task')load();
 if(view==='providers')loadProviders();
}
for(const view of views)el(view+'-tab').onclick=()=>{
 if(location.hash!=='#'+view)history.pushState(null,'','#'+view);
 activateView(view);
};
window.addEventListener('hashchange',()=>activateView(location.hash.slice(1)));
""" + HTML[end:]
HTML=HTML.replace('</script></html>',EXTRA_JS+"\nactivateView(location.hash.slice(1));\n</script></html>")
HTML=HTML.replace('__LEAN_VERSION__',VERSION)

def page_data(folder,params):
    groups=collect(folder)
    projects=[dict(key=str(i),name=g['project']+(' (خطا)' if g.get('error') else '')) for i,g in enumerate(groups)]
    selected=params.get('project',['all'])[0]
    chosen=[g for i,g in enumerate(groups) if selected=='all' or selected==str(i)]
    all_tasks=[]
    for group in chosen:
        by_id={}
        for event in group['events']:
            by_id.setdefault(event['task_id'],[]).append(event)
        for task in group['tasks']:
            all_tasks.append(dict(task,events=by_id.get(task['id'],[])))
    counts={}
    for task in all_tasks:
        models={e['model'] for e in task['events'] if e.get('model')} or {'نامشخص'}
        for model in models: counts[model]=counts.get(model,0)+1
    stats=dict(total=len(all_tasks),done=sum(t['status']=='done' for t in all_tasks),counts=list(counts.items()))
    query=params.get('q',[''])[0].casefold()
    filtered=[t for t in all_tasks if query in (t['id']+' '+t['goal']).casefold()]
    try:
        size=int(params.get('size',['10'])[0])
        page=int(params.get('page',['1'])[0])
    except ValueError:
        size,page=10,1
    size=size if size in (10,20,50) else 10
    page=max(1,min(page,max(1,(len(filtered)+size-1)//size)))
    start=(page-1)*size
    return dict(projects=projects,stats=stats,items=filtered[start:start+size],total=len(filtered),page=page)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--dir',type=Path,default=Path.home()/'.lean-task')
    p.add_argument('--codex-home',type=Path,default=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex'))
    p.add_argument('--port',type=int,default=0)
    p.add_argument('--no-browser',action='store_true')
    a=p.parse_args()
    token=secrets.token_urlsafe(32)
    usage=UsageReader(a.codex_home)
    lock=threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def allowed_host(self):
            host=self.headers.get('Host','')
            return host in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
        def reply_json(self,status,value):
            body=json.dumps(value,ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)
        def do_POST(self):
            origin=self.headers.get('Origin','')
            expected='http://'+self.headers.get('Host','')
            if not self.allowed_host() or origin!=expected or not secrets.compare_digest(self.headers.get('X-Lean-Token',''),token) or self.path!='/providers':
                self.reply_json(403,dict(error='Request denied.'));return
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=20000:raise providers.Error('Invalid request size.')
                data=json.loads(self.rfile.read(length))
                action=data.get('action')
                with lock:
                    if action=='configure':
                        cfg=providers.configure(data['config'])
                        saved=providers.read_store();saved[cfg['id']]=cfg;providers.write_store(saved)
                        result=dict(ok=True)
                    elif action=='key':
                        providers.store_key(data['id'],data['key']);result=dict(ok=True)
                    elif action=='models':result=dict(models=providers.models(data['id']))
                    else:raise providers.Error('Unknown action.')
                self.reply_json(200,result)
            except (providers.Error,ValueError,KeyError,TypeError,OSError):
                self.reply_json(400,dict(error='Operation failed. Check configuration and credential availability.'))
        def do_GET(self):
            if not self.allowed_host():
                self.send_error(403);return
            path=urlparse(self.path).path
            if path=='/health':
                self.reply_json(200,dict(service='lean-task-dashboard',version=2));return
            if path=='/provider-usage':
                self.reply_json(200,providers.usage_report());return
            if path=='/providers':
                try:
                    items,available=providers.public_list()
                    self.reply_json(200,dict(items=items,keyring=available))
                except providers.Error:self.reply_json(500,dict(error='Settings unavailable.'))
                return
            if path=='/font.woff2':
                font=Path(__file__).parent/'fonts'/'Vazirmatn-variable.woff2'
                try: body=font.read_bytes()
                except OSError: self.send_error(404);return
                self.send_response(200)
                self.send_header('Content-Type','font/woff2')
                self.send_header('Content-Length',str(len(body)))
                self.end_headers();self.wfile.write(body);return
            if path not in ('/','/data','/codex-usage'):
                self.send_error(404);return
            if path=='/codex-usage':
                with lock: body=json.dumps(usage.scan(),ensure_ascii=False).encode()
            else: body=(json.dumps(page_data(a.dir,parse_qs(urlparse(self.path).query)),ensure_ascii=False) if path=='/data' else HTML.replace('__LOCAL_TOKEN__',token)).encode()
            self.send_response(200)
            self.send_header('Content-Type',('application/json' if path in ('/data','/codex-usage') else 'text/html')+'; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.end_headers();self.wfile.write(body)
        def log_message(self,*args): pass
    server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler)
    url=f'http://127.0.0.1:{server.server_port}/'
    print('Local dashboard:',url,flush=True)
    if not a.no_browser: threading.Timer(0.3,webbrowser.open,args=(url,)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()
