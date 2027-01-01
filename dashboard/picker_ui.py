"""Self-contained local task picker UI."""
from lean_task_version import VERSION

PICKER_HTML='''<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>انتخاب پروژه و تسک | Lean Task</title>
<style>
@font-face{font-family:Vazirmatn;src:url(/font.woff2) format("woff2");font-weight:100 900;font-display:swap}
*{box-sizing:border-box}body{margin:0;background:#0d1524;color:#e9f1fa;font:15px/1.8 Vazirmatn,Tahoma,Arial,sans-serif}
main{max-width:1120px;margin:auto;padding:28px 18px}header{margin-bottom:20px}h1,h2,h3,p{margin:0 0 10px}
small,.muted{color:#a7b8cf}.brand{color:#70e1c4;font-weight:bold;letter-spacing:1px}
.layout{display:grid;grid-template-columns:minmax(190px,1fr) minmax(0,2.2fr);gap:16px;align-items:start}
section{background:#172337;border:1px solid #30435d;border-radius:16px;padding:17px;min-width:0}
button,input{font:inherit;color:inherit;background:#111c2e;border:1px solid #39506b;border-radius:10px;padding:9px 12px}
button{cursor:pointer}button:hover,button:focus-visible{border-color:#70e1c4}button:disabled{opacity:.55;cursor:default}
input{width:100%;margin:8px 0 12px}button:focus-visible,input:focus-visible{outline:2px solid #86b8ff;outline-offset:2px}
.list{display:grid;gap:8px}.item{text-align:right;width:100%;overflow-wrap:anywhere}
.item.selected{border-color:#70e1c4;background:#18383d}.item small{display:block;font-size:12px}
code{direction:ltr;unicode-bidi:isolate;color:#a4d8ff;overflow-wrap:anywhere}
#detail{margin-top:16px;border-color:#438b83}#detail[hidden], [hidden]{display:none!important}
.primary{background:#70e1c4;color:#102a2a;border-color:#70e1c4;font-weight:bold}
.actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#101b2d;padding:10px;border-radius:8px;font:inherit}
@media(max-width:680px){.layout{grid-template-columns:1fr}main{padding:16px 10px}}
</style></head><body><main><header><div class="brand" dir="ltr">LEAN TASK · v__LEAN_VERSION__</div>
<h1>انتخاب پروژه و تسک</h1><p class="muted">پروژه را انتخاب کنید، سپس جزئیات تسک را ببینید و برای ادامه تأیید کنید. این صفحه خودکار بسته نمی‌شود.</p></header>
<div class="layout"><section><h2>پروژه‌ها</h2><label for="project-search">جست‌وجوی پروژه</label><input id="project-search" type="search" placeholder="نام پروژه">
<div class="list" id="projects"></div></section>
<section><h2 id="task-title">تسک‌ها</h2><p class="muted" id="task-hint"></p>
<label for="task-search">جست‌وجو در فهرست دریافت‌شده</label><input id="task-search" type="search" placeholder="عنوان یا شناسه">
<div class="list" id="tasks"></div><div class="actions"><button id="more" hidden>نمایش بیشتر</button></div>
<section id="detail" hidden><h3>جزئیات تسک</h3><p id="detail-title"></p><p class="muted">شواهد ثبت‌شده</p><pre id="evidence"></pre>
<p class="muted">قدم بعدی</p><pre id="next-step"></pre><div class="actions"><button class="primary" id="confirm">انتخاب برای ادامه</button></div></section>
<section id="done" hidden><h3>انتخاب ثبت شد</h3><p id="done-text"></p><div class="actions"><button id="copy">کپی فرمان ادامه</button></div><p class="muted" id="copy-status" role="status"></p></section>
<p id="status" class="muted" role="status"></p></section></div></main>
<script>
const key='__PICKER_KEY__',el=id=>document.getElementById(id);
let allProjects=[],current=null,rows=[],next=null,chosen=null,serial=0,selection=null;
function element(tag,text,cls){let n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
async function api(path,body){let r=await fetch(path,{method:body?'POST':'GET',headers:{'X-Picker-Key':key,...(body?{'Content-Type':'application/json'}:{})},...(body?{body:JSON.stringify(body)}:{})});
let data=await r.json();if(!r.ok)throw Error(data.error||'خطا در دریافت اطلاعات');return data}
function status(s){el('status').textContent=s}
function projectList(){let box=el('projects');box.replaceChildren();let q=el('project-search').value.toLowerCase();
for(let p of allProjects.filter(p=>p.name.toLowerCase().includes(q))){
let b=element('button',p.name,'item'+(current===p.key?' selected':''));b.append(element('small',p.count.toLocaleString('fa-IR')+' تسک'));
b.setAttribute('aria-pressed',String(current===p.key));b.onclick=()=>loadProject(p);box.append(b)}
if(!box.children.length)box.append(element('p','پروژه‌ای پیدا نشد.','muted'))}
function taskList(){let box=el('tasks');box.replaceChildren();let q=el('task-search').value.toLowerCase();
for(let t of rows.filter(t=>(t.goal+' '+t.id).toLowerCase().includes(q))){
let b=element('button',t.goal,'item'+(chosen===t.id?' selected':''));let sub=element('small');let id=element('code',t.id);sub.append(id,document.createTextNode(' · '+({active:'فعال',pending:'در انتظار',blocked:'مسدود',done:'تکمیل‌شده'}[t.status]||t.status)));b.append(sub);b.onclick=()=>detail(t);box.append(b)}
if(!box.children.length)box.append(element('p','تسکی در این فهرست پیدا نشد.','muted'));
el('more').hidden=next===null}
async function loadProject(p){let n=++serial;current=p.key;chosen=null;rows=[];next=null;el('detail').hidden=true;
el('task-title').textContent='تسک‌های '+p.name;el('task-search').value='';projectList();taskList();status('در حال دریافت تسک‌ها…');
try{let data=await api('/api/tasks?project='+p.key);if(n!==serial)return;rows=data.items;next=data.next_offset;taskList();status('')}
catch(e){if(n===serial)status(e.message)}}
async function detail(t){let n=++serial;chosen=t.id;taskList();el('detail').hidden=true;status('در حال دریافت جزئیات…');
try{let r=await api('/api/task?project='+current+'&id='+encodeURIComponent(t.id));if(n!==serial)return;
let project=allProjects.find(p=>p.key===current);el('detail-title').textContent=r.id+' · '+r.goal+(!project?.root?' · مسیر پروژه ثبت نشده؛ برای ادامه ممکن است لازم باشد پروژه را در Codex باز کنید.':'');el('evidence').textContent=r.evidence||'ثبت نشده';el('next-step').textContent=r.step||'ثبت نشده';
el('detail').hidden=false;status('');el('detail').scrollIntoView({block:'nearest',behavior:'smooth'})}catch(e){status(e.message)}}
function showSelected(s){selection=s;el('done').hidden=false;el('detail').hidden=true;
el('done-text').textContent=s.project.name+' · '+s.task.id+' · '+s.task.goal;
el('confirm').disabled=true;status('انتخاب به نشست Codex برگردانده شد. می‌توانید این صفحه را باز نگه دارید.')}
el('confirm').onclick=async()=>{if(!current||!chosen||selection)return;el('confirm').disabled=true;
try{showSelected(await api('/api/select',{project:current,id:chosen}))}catch(e){status(e.message);el('confirm').disabled=false}};
el('copy').onclick=async()=>{if(!selection)return;try{await navigator.clipboard.writeText('resume task '+selection.task.id);el('copy-status').textContent='فرمان کپی شد.'}
catch{el('copy-status').textContent='فرمان را دستی کپی کنید: resume task '+selection.task.id}};
el('more').onclick=async()=>{if(next===null)return;let p=current,n=next;el('more').disabled=true;
try{let r=await api('/api/tasks?project='+p+'&offset='+n);if(p===current){rows.push(...r.items);next=r.next_offset;taskList()}}catch(e){status(e.message)}finally{el('more').disabled=false}};
el('project-search').oninput=projectList;el('task-search').oninput=taskList;
(async()=>{try{let r=await api('/api/projects');allProjects=r.projects;projectList();let initial=allProjects.find(p=>p.key===r.current)||allProjects[0];if(initial)await loadProject(initial);else status('پروژه‌ای ثبت نشده است.');
let s=await api('/api/selection');if(s.status==='selected')showSelected(s)}catch(e){status(e.message)}})();
</script></body></html>'''.replace('__LEAN_VERSION__',VERSION)
