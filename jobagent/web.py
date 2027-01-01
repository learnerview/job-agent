DEMO_FORM = """<form id="application">
<label>Full Name <input name="full_name" type="text"></label>
<label>Email <input name="email" type="email"></label>
<label>Phone <input name="phone" type="text"></label>
<label>LinkedIn <input name="linkedin" type="url"></label>
<label>Position Applied For <input name="position" type="text"></label>
<label>Company <input name="company" type="text"></label>
<label>Key Skills <textarea name="skills"></textarea></label>
<label>Cover Letter <textarea name="cover_letter"></textarea></label>
<label>Upload Resume <input name="resume" type="file"></label>
<label>Work Authorized <select name="work_authorized"><option value="">Select</option><option>Yes</option><option>No</option></select></label>
</form>"""

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>JobAgent</title><style>
:root{color-scheme:dark;font-family:system-ui,sans-serif}body{margin:0;background:#0d1420;color:#e6edf7}
main{max-width:1000px;margin:0 auto;padding:28px 18px 60px}h1{margin:0 0 4px;font-size:27px}
.sub,.meta{color:#93a4bd;font-size:13px}.card{background:#162031;border:1px solid #26354b;border-radius:12px;padding:16px;margin-bottom:14px}
label{display:block;font-size:12px;color:#9fb0c8;margin:9px 0 5px}
input,textarea{width:100%;box-sizing:border-box;background:#0d1420;color:#e6edf7;border:1px solid #31445f;border-radius:8px;padding:9px;font:inherit}
textarea{min-height:80px;resize:vertical}.row{display:flex;gap:12px;flex-wrap:wrap}.row>div{flex:1;min-width:180px}
button{margin-top:12px;background:#3b82f6;color:#fff;border:0;border-radius:8px;padding:9px 16px;font:inherit;cursor:pointer}
button.secondary{background:#243450}button:disabled{opacity:.6}.job{border-top:1px solid #26354b;padding:10px 0}
.job a{color:#93c5fd;text-decoration:none}.score{float:right;color:#22c55e}
.step{font-size:13px;padding:4px 0}.step b{color:#6ee7b7}.filled{color:#4ade80}.manual{color:#fbbf24}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{border:1px solid #2b3b52;padding:6px;text-align:left}
pre{white-space:pre-wrap;word-break:break-word;font:inherit;font-size:13px}
</style></head><body><main>
<h1>JobAgent</h1><div class="sub">Resume-driven job discovery, tailoring and application autofill</div>
<div class="card"><span id="status" class="meta">Loading...</span> <button id="refresh" class="secondary">Refresh live jobs</button>
<a href="/demo" target="_blank" rel="noopener noreferrer"><button class="secondary">Open demo form</button></a></div>
<div class="card"><h3>One-time intake</h3><div class="meta">Upload resume (PDF, DOCX, TXT, PNG/JPG with GROQ_API_KEY) to extract and save your profile.</div>
<input id="resumeFile" type="file" accept=".pdf,.docx,.txt,.tex,.png,.jpg,.jpeg"><button id="upload">Upload resume</button>
<label for="profileJson">Saved profile (edit once, then reuse)</label><textarea id="profileJson" style="min-height:150px"></textarea>
<button id="saveProfile" class="secondary">Save profile</button><div id="intakeNote" class="meta"></div></div>
<div class="card"><label for="question">Ask your documents</label><textarea id="question" placeholder="Which projects mention Redis?"></textarea>
<button id="ask">Ask</button><pre id="ragAnswer"></pre></div>
<div class="card"><div class="row">
<div><label for="role">Role</label><input id="role" value="ai"></div>
<div><label for="skills">Skills override</label><input id="skills" placeholder="leave blank to use profile"></div>
<div><label for="min">Min fit</label><input id="min" type="number" value="0.4" min="0" max="1" step="0.1"></div></div>
<button id="search">Find jobs</button>
<div><label for="description">Or paste a full job description</label><textarea id="description" placeholder="Job title on first line..."></textarea>
<button id="prepareText" class="secondary">Prepare from pasted description</button></div></div>
<div class="card"><h3>Matches</h3><div id="jobs"></div></div>
<div class="card" id="output" hidden><h3>Prepared application</h3><div id="steps"></div>
<h4>Tailored summary</h4><pre id="summary"></pre><h4>Cover letter</h4><pre id="cover"></pre>
<h4>Autofill mapping</h4><div id="mapping"></div><div id="packet"></div></div>
<div class="card"><h3>Prepared applications</h3><div id="applications"></div></div>
</main><script>
const byId=id=>document.getElementById(id);const node=(tag,text)=>{const e=document.createElement(tag);e.textContent=text;return e};
function status(){fetch('/health').then(r=>r.json()).then(d=>{byId('status').textContent=`${d.jobs} saved jobs | profile: ${d.profile_name}`})}
function loadProfile(){fetch('/profile').then(r=>r.json()).then(d=>{byId('profileJson').value=JSON.stringify(d,null,2)})}
byId('upload').onclick=async()=>{const f=byId('resumeFile').files[0];if(!f){alert('Choose a resume file');return}
const form=new FormData();form.append('file',f);const r=await fetch('/intake',{method:'POST',body:form});const d=await r.json();
if(!r.ok){alert(d.detail||'Upload failed');return}byId('intakeNote').textContent=`Extracted ${d.chunks} chunks from ${d.characters} characters`;loadProfile();status()};
byId('saveProfile').onclick=async()=>{try{const data=JSON.parse(byId('profileJson').value);const r=await fetch('/profile',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});if(!r.ok){alert('Invalid profile');return}byId('intakeNote').textContent='Profile saved';status()}catch(e){alert('Invalid JSON')}};
byId('ask').onclick=async()=>{const r=await fetch('/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:byId('question').value})});const d=await r.json();if(!r.ok){alert(d.detail);return}byId('ragAnswer').textContent=d.answer};
status();loadProfile();
byId('refresh').onclick=async()=>{const b=byId('refresh');b.disabled=true;try{const r=await fetch('/refresh',{method:'POST'});const d=await r.json();if(!r.ok){alert(d.detail);return}byId('status').textContent=`${d.saved} fetched | ${d.count} total`;byId('search').click()}finally{b.disabled=false}};
byId('search').onclick=async()=>{const p=new URLSearchParams({role:byId('role').value,skills:byId('skills').value,min_score:byId('min').value,limit:'15'});
const r=await fetch('/jobs?'+p);const d=await r.json();const list=byId('jobs');list.replaceChildren();
d.results.forEach(x=>{const div=node('div');div.className='job';const title=node('div');title.className='title';
const a=node('a',x.job.title);a.href=x.job.url||'#';a.target='_blank';a.rel='noopener noreferrer';title.appendChild(a);
title.appendChild(node('span',` — ${x.job.company} (fit ${x.score})`));title.lastChild.className='score';div.appendChild(title);
div.appendChild(node('div',`covered: ${x.covered.join(', ')||'-'} | gaps: ${x.missing.join(', ')||'-'}`));
const btn=node('button','Prepare application');btn.onclick=()=>prepare({job_key:x.job.key,skills:byId('skills').value});div.appendChild(btn);list.appendChild(div)});
if(!d.results.length)list.appendChild(node('div','No matches; refresh or lower the minimum fit.'))};
function show(d){byId('output').hidden=false;const steps=byId('steps');steps.replaceChildren();d.steps.forEach(s=>steps.appendChild(node('div',`${s.step}: ${s.detail}`)));
byId('summary').textContent=d.summary;byId('cover').textContent=d.cover_letter;
const t=node('table');const h=node('tr');['Field','Value','Status'].forEach(x=>h.appendChild(node('th',x)));const thead=node('thead');thead.appendChild(h);t.appendChild(thead);
const body=node('tbody');d.autofill.forEach(x=>{const tr=node('tr');[x.label,x.value||'(manual)',x.status].forEach(v=>tr.appendChild(node('td',String(v))));body.appendChild(tr)});t.appendChild(body);
byId('mapping').replaceChildren(t);const p=node('div');p.appendChild(node('span',`Packet: ${d.packet.resume_tex}, ${d.packet.cover_letter}, ${d.packet.autofill_json}`));byId('packet').replaceChildren(p);applications()};
async function prepare(payload){const r=await fetch('/prepare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
const d=await r.json();if(!r.ok){alert(d.detail||'Prepare failed');return}show(d)}
byId('prepareText').onclick=()=>prepare({description:byId('description').value,skills:byId('skills').value});
function applications(){fetch('/applications').then(r=>r.json()).then(d=>{const list=byId('applications');list.replaceChildren();d.forEach(a=>list.appendChild(node('div',`${a.job_key} — ${a.status} — ${a.created_at}`)))})}
status();applications();
</script></body></html>"""

DEMO_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Application Form Demo</title><style>
:root{color-scheme:dark;font-family:system-ui,sans-serif}body{margin:0;background:#0e131c;color:#e8edf5}
main{max-width:620px;margin:0 auto;padding:28px 18px}label{display:block;font-size:13px;color:#9fb0c8;margin:12px 0 5px}
input,textarea,select{width:100%;box-sizing:border-box;background:#0b1018;color:#e8edf5;border:1px solid #31445f;border-radius:8px;padding:9px;font:inherit}
textarea{min-height:80px}button{background:#3b82f6;color:#fff;border:0;border-radius:8px;padding:10px 16px;font:inherit;cursor:pointer;margin-top:14px}
.meta{color:#94a3b8;font-size:13px}</style></head><body><main>
<h1>Application Form Demo</h1><div class="meta">A realistic form. Autofill pulls values from the resume profile.</div>
""" + DEMO_FORM + """<button id="fill">Autofill from profile</button><div class="meta" id="note"></div>
<script>const byId=id=>document.getElementById(id);
byId('fill').onclick=async()=>{const html=byId('application').outerHTML;
const r=await fetch('/demo-autofill',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({html})});
const d=await r.json();const form=byId('application');
d.forEach(x=>{const el=form.querySelector(`[name="${x.name}"]`);if(el&&x.value){if(el.tagName==='SELECT')el.value=x.value;else el.value=x.value;}});
byId('note').textContent=`Filled ${d.filter(x=>x.value).length}/${d.length} fields. Resume upload and work authorization stay manual.`};
</script></main></body></html>"""
