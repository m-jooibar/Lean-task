"""Dashboard panels and client-side controls."""
COMMAND_GROUPS=[
 ('مدیریت تسک‌ها',[
  ('show last tasks','انتخاب پروژه و ۸ تسک اخیر آن در صفحهٔ پایدار'),
  ('show last tasks 12','نمایش تعداد دلخواه از تسک‌های هر پروژه'),
  ('resume task TASK_ID','ادامهٔ تسک مشخص با شناسه'),
  ('set goal','درخواست Goal با معیار پایان روشن'),
 ]),
 ('انتخاب مدل و سهم مصرف',[
  ('set 6.3 astra low','انتخاب مدل و سطح پردازش برای همین تسک'),
  ('set 6.3 astra low 10%','سهم هدف توکن؛ مجموع سهم‌ها باید ۱۰۰٪ باشد'),
 ]),
 ('بازبینی و کنترل اسکیل',[
  ('code review','بررسی فنی تغییرات کد'),
  ('skip lean-task','غیرفعال‌کردن اسکیل برای همین تسک'),
 ]),
 ('ارائه‌دهنده‌های API',[
  ('list providers','نمایش ارائه‌دهنده‌های تنظیم‌شده'),
  ('list models deepseek','دریافت مدل‌های ارائه‌دهنده'),
  ('set deepseek','انتخاب ارائه‌دهنده برای یک مرحله'),
  ('set deepseek model MODEL_ID','انتخاب مدل مشخص ارائه‌دهنده'),
 ]),
 ('نگهداری و به‌روزرسانی',[
  ('lean task update','دریافت و نصب نسخهٔ جدید از مخزن تنظیم‌شده'),
  ('lean task update check','بررسی نسخهٔ مخزن بدون نصب'),
  ('lean task update source URL','تنظیم اختیاری مخزن جایگزین'),
  ('lean task update rollback','بازگردانی آخرین نسخهٔ پشتیبان'),
  ('lean task update notices off','خاموش‌کردن اعلان بررسی نسخه'),
  ('lean task update notices on','روشن‌کردن اعلان بررسی نسخه'),
  ('lean task update source default','بازگشت به مخزن رسمی'),
 ]),
 ('داشبورد',[
  ('open dashboard','بازکردن داشبورد محلی'),
 ]),
]
COMMANDS=[item for _,items in COMMAND_GROUPS for item in items]

def command_group(index,title,items):
    rows=''.join(
      f'<tr><th scope="row" class="command-col"><div class="command-name"><code dir="ltr">{cmd}</code><button class="copy-command" data-command="{cmd}" aria-label="کپی {cmd}">کپی</button></div></th><td class="usage-col" dir="rtl">{desc}</td></tr>'
      for cmd,desc in items)
    return (f'<div class="command-group" role="group" aria-labelledby="command-group-{index}">'
      f'<div class="command-group-heading"><h3 id="command-group-{index}">{title}</h3><span>{len(items)} فرمان</span></div>'
      '<div class="command-table-wrap"><table class="command-table" dir="ltr"><thead><tr>'
      '<th scope="col" class="command-col">فرمان</th><th scope="col" class="usage-col" dir="rtl">کاربرد</th>'
      '</tr></thead><tbody>'+rows+'</tbody></table></div></div>')

COMMAND_PANEL='''<div id="commands-panel"><section><h2>جدول فرمان‌های Lean Task</h2>
<p class="muted">فرمان‌ها بر اساس کاربرد گروه‌بندی شده‌اند. برای استفاده، فرمان را در پیام تسک بنویسید یا کپی کنید.</p>
<label class="command-search">جست‌وجوی فرمان <input id="command-search" type="search" placeholder="نام فرمان یا توضیح"></label>
<div class="command-groups">''' + ''.join(command_group(i,title,items) for i,(title,items) in enumerate(COMMAND_GROUPS)) + '''</div><p class="muted" id="copy-status" role="status"></p></section></div>'''

PROVIDER_PANEL='''<div id="providers-panel" hidden><section><h2>ارائه‌دهنده‌های API</h2>
<p class="muted">اتصال‌ها محلی هستند. فعال‌سازی اجازهٔ ارسال کد ایجاد نمی‌کند. برای هر پروژه مجوز و برای هر ارسال پیش‌نمایش لازم است.</p>
<div id="provider-status" role="status">در حال خواندن تنظیمات…</div><div class="provider-grid" id="provider-cards"></div></section>
<dialog id="provider-dialog"><form id="provider-form"><h2 id="provider-title">تنظیم اتصال</h2>
<label>نوع API<select id="provider-kind"><option value="chat">Chat Completions</option><option value="messages">Messages</option></select></label>
<label>Base URL<input id="provider-base" type="url" required dir="ltr"></label>
<label>شناسه مدل پیش‌فرض<input id="provider-model" dir="ltr" placeholder="Model ID"></label>
<label>نام متغیر محیطی کلید<input id="provider-env" dir="ltr" placeholder="DEEPSEEK_API_KEY"></label>
<label>کلید برای مخزن امن سیستم (اختیاری)<input id="provider-key" type="password" autocomplete="new-password"></label>
<small id="keyring-status"></small>
<label>مسیرهای مجاز پروژه، هر مسیر یک خط<textarea id="provider-projects" dir="ltr" rows="3"></textarea></label>
<label>واحد پول تعرفه (اختیاری)<input id="price-currency" dir="ltr" placeholder="USD" maxlength="3"></label>
<label>قیمت هر یک میلیون توکن ورودی<input id="price-input" type="number" min="0" step="any"></label>
<label>قیمت هر یک میلیون توکن خروجی<input id="price-output" type="number" min="0" step="any"></label>
<label><input id="provider-enabled" type="checkbox"> فعال</label>
<div><button type="submit">ذخیره</button> <button type="button" id="provider-cancel">انصراف</button></div>
<p id="provider-error" role="alert"></p></form></dialog></div>'''

EXTRA_CSS='''
.provider-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(245px,100%),1fr));gap:14px}
.provider-card{background:var(--deep);border:1px solid var(--line);border-radius:14px;padding:16px;min-width:0}
.provider-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:12px}
.provider-card button,.provider-doc-link{font:inherit;font-size:13px}
.provider-actions button{margin:0}
.provider-doc-link{display:inline-flex;align-items:center;justify-content:center;gap:7px;padding:8px 13px;border:1px solid #397568;border-radius:10px;background:#16332f;color:#94ead4;text-decoration:none;line-height:1.5;transition:background .15s,border-color .15s,color .15s}
.provider-doc-link svg{width:15px;height:15px;flex-shrink:0}
.provider-doc-link:hover{background:#20473e;border-color:#70e1c4;color:#c2ffed;text-decoration:none}
.provider-doc-link:focus-visible{outline:2px solid #9edaff;outline-offset:3px}
@media(prefers-reduced-motion:reduce){.provider-doc-link{transition:none}}
.command-search{display:flex;align-items:center;gap:12px;margin:16px 0;flex-wrap:wrap}
.command-search input{flex:1;min-width:140px}
.command-groups{display:grid;gap:16px}
.command-group{--group-color:#70e1c4;border:1px solid var(--line);border-inline-start:3px solid var(--group-color);border-radius:14px;padding:12px;background:#ffffff03}
.command-group:nth-child(2){--group-color:#89b6ff}
.command-group:nth-child(3){--group-color:#d4aaff}
.command-group:nth-child(4){--group-color:#f2bd76}
.command-group:nth-child(5){--group-color:#78cce5}
.command-group-heading{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:0 2px 10px}
.command-group-heading h3{margin:0;color:var(--group-color);font-size:16px}
.command-group-heading span{font-size:12px;color:var(--muted);background:var(--deep);border:1px solid var(--line);border-radius:20px;padding:2px 9px}
.command-table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:12px}
.command-table{width:100%;border-collapse:collapse;direction:ltr}
.command-table th,.command-table td{padding:11px 14px;border-bottom:1px solid var(--line);vertical-align:middle}
.command-table .command-col{text-align:left;direction:ltr}
.command-table .usage-col{text-align:right;direction:rtl}
.command-table thead{background:var(--deep);color:var(--muted)}
.command-table tbody tr:nth-child(even){background:#ffffff06}
.command-table tbody tr:last-child>*{border-bottom:0}
.command-name{display:flex;align-items:center;justify-content:flex-start;gap:10px;flex-wrap:wrap}
.command-table code{color:#9edaff;overflow-wrap:anywhere;font-size:14px;unicode-bidi:isolate;text-align:left}
.command-table button{padding:5px 12px;white-space:nowrap;font-size:13px}
@media(max-width:520px){.command-table th,.command-table td{padding:8px 6px;font-size:13px}.command-table button{padding:5px 7px}.command-name{gap:5px}}
#provider-form label{display:grid;gap:4px;margin:12px 0}
#provider-form textarea{background:var(--deep);color:inherit;border:1px solid var(--line);border-radius:8px;padding:8px;font:inherit}
#provider-error{color:#ffafbb}#provider-dialog{max-height:90vh;overflow:auto}
'''

EXTRA_JS=r'''
let providerItems=[],editing=null,keyringOK=false;
async function providerApi(action,data={}){
 let r=await fetch('/providers',{method:'POST',headers:{'Content-Type':'application/json','X-Lean-Token':'__LOCAL_TOKEN__'},body:JSON.stringify({action,...data})});
 let v=await r.json();if(!r.ok)throw Error(v.error||'خطای اتصال');return v;
}
for(let b of document.querySelectorAll('.copy-command'))b.onclick=async()=>{
 try{await navigator.clipboard.writeText(b.dataset.command);el('copy-status').textContent='فرمان کپی شد.'}
 catch{el('copy-status').textContent='کپی ممکن نشد. متن فرمان را از جدول انتخاب کنید.'}
};
el('command-search').oninput=()=>{
 let q=el('command-search').value.trim().toLocaleLowerCase(),count=0;
 for(let row of document.querySelectorAll('.command-table tbody tr')){
  row.hidden=!row.textContent.toLocaleLowerCase().includes(q);if(!row.hidden)count++;
 }
 for(let group of document.querySelectorAll('.command-group')){
  group.hidden=![...group.querySelectorAll('tbody tr')].some(row=>!row.hidden);
 }
 el('copy-status').textContent=q?fmt(count)+' فرمان پیدا شد.':'';
};
async function loadProviders(){
 try{
 let r=await fetch('/providers');if(!r.ok)throw Error();let v=await r.json();
 providerItems=v.items;keyringOK=v.keyring;let cards=el('provider-cards');cards.replaceChildren();
 el('provider-status').textContent=keyringOK?'مخزن امن سیستم در دسترس است.':'برای کلید از متغیر محیطی استفاده کنید؛ مخزن امن در دسترس نیست.';
 for(let p of providerItems){
 let c=node('article',undefined,'provider-card');c.append(node('h3',p.name),node('p',p.config?(p.config.enabled?'فعال':'غیرفعال'):'تنظیم نشده','muted'));
 let actions=node('div',undefined,'provider-actions');c.append(actions);
 let configure=node('button','تنظیم');configure.onclick=()=>editProvider(p);actions.append(configure);
 if(p.docs){let link=node('a',undefined,'provider-doc-link');link.href=p.docs;link.target='_blank';link.rel='noopener noreferrer';
 link.setAttribute('aria-label','مستندات '+p.name+'، در پنجرهٔ جدید');
 link.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6M19 5l-9 9"/><path d="M19 14v5H5V5h5"/></svg><span>مستندات</span>';
 actions.append(link)}
 if(p.config&&p.config.enabled){let test=node('button','فهرست مدل‌ها / تست');test.onclick=async()=>{
 test.disabled=true;try{let result=await providerApi('models',{id:p.id});el('provider-status').textContent=p.name+' · '+(result.models.join(', ')||'مدلی برنگشت')}
 catch(e){el('provider-status').textContent=e.message}finally{test.disabled=false}
 };actions.append(test)}
 cards.append(c)}
 }catch(e){el('provider-status').textContent='خواندن تنظیمات ناموفق بود.'}
}
function editProvider(p){
 editing=p.id;let cfg=p.config||{};
 el('provider-title').textContent=p.name;
 el('provider-base').value=cfg.base||p.base||'';
 el('provider-base').readOnly=Boolean(p.base);el('provider-kind').value=cfg.kind||p.kind;el('provider-kind').disabled=p.id!=='custom';
 el('provider-model').value=cfg.model||'';
 el('provider-env').value=cfg.env||'';
 el('provider-key').value='';el('provider-key').disabled=!keyringOK;
 el('keyring-status').textContent=keyringOK?'کلید در مخزن امن ذخیره می‌شود.':'برای کلید، متغیر محیطی را تنظیم کنید.';
 el('provider-projects').value=(cfg.projects||[]).join('\n');
 el('provider-enabled').checked=Boolean(cfg.enabled);
el('price-currency').value=(cfg.pricing||{}).currency||'';
el('price-input').value=(cfg.pricing||{}).input??'';
el('price-output').value=(cfg.pricing||{}).output??'';
 el('provider-error').textContent='';el('provider-dialog').showModal();
}
el('provider-cancel').onclick=()=>{el('provider-key').value='';el('provider-dialog').close()};
el('provider-dialog').addEventListener('close',()=>el('provider-key').value='');
el('provider-form').onsubmit=async e=>{
 e.preventDefault();let p=providerItems.find(p=>p.id===editing);
 try{
 let cfg={id:editing,base:el('provider-base').value,kind:el('provider-kind').value,model:el('provider-model').value,
 env:el('provider-env').value,
 pricing:el('price-currency').value?{currency:el('price-currency').value.toUpperCase(),input:el('price-input').value,output:el('price-output').value}:null,
 projects:el('provider-projects').value.split('\n').map(x=>x.trim()).filter(Boolean),enabled:el('provider-enabled').checked};
 await providerApi('configure',{config:cfg});
 if(el('provider-key').value)await providerApi('key',{id:editing,key:el('provider-key').value});
 el('provider-key').value='';el('provider-dialog').close();await loadProviders();
 }catch(e){el('provider-error').textContent=e.message}
};
'''

EXTRA_JS += r'''
async function externalUsage(){
 try{
  let r=await fetch('/provider-usage');if(!r.ok)throw Error();let rows=await r.json();
  let box=el('external-usage');box.replaceChildren();
  if(!rows.length){box.append(node('p','مصرف API خارجی ثبت نشده است.'));return}
  let totals=new Map();
  for(let r of rows){let key=r.provider+' · '+r.model;let n=totals.get(key)||{input:0,output:0,requests:0,errors:0,cost:new Map()};n.input+=Number(r.usage.input||0);n.output+=Number(r.usage.output||0);n.requests++;if(r.status==='error')n.errors++;if(r.cost)n.cost.set(r.cost.currency,(n.cost.get(r.cost.currency)||0)+r.cost.amount);totals.set(key,n)}
  for(let [key,n] of totals){let cost=[...n.cost].map(([c,v])=>c+' '+v.toFixed(4)).join(', ')||'نامشخص';box.append(node('p',key+' · ورودی '+fmt(n.input)+' · خروجی '+fmt(n.output)+' · درخواست '+fmt(n.requests)+' · خطا '+fmt(n.errors)+' · هزینه تخمینی '+cost))}
 }catch(e){el('external-usage').textContent='دریافت آمار API ناموفق بود.'}
}
'''
