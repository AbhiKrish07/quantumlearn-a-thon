const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const rid=i=>String(i).split('-')[0].slice(-4);
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const CHATLIKE=['chat','offtopic','general','smalltalk'];
/* ---------- helpers ---------- */
const _mdc=new Map();
function md(t,live){if(!live&&_mdc.has(t))return _mdc.get(t);const r=_md(t,live);if(!live){_mdc.set(t,r);if(_mdc.size>80)_mdc.delete(_mdc.keys().next().value)}return r}
function _md(t,live){const m=[];t=t.replace(/\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\$([^\n$]+?)\$|\\\(([\s\S]+?)\\\)/g,(a,b,c,d,e)=>{m.push([b??c??d??e,b!==undefined||c!==undefined]);return `@@M${m.length-1}@@`});
 let h=window.marked?marked.parse(t):'<p>'+esc(t).replace(/\n/g,'<br>')+'</p>';h=window.DOMPurify?DOMPurify.sanitize(h):h.replace(/<script[\s\S]*?<\/script>/gi,'').replace(/ on\w+=/gi,' data-x=');
 return h.replace(/@@M(\d+)@@/g,(a,i)=>{const[x,d]=m[i];if(live)return d?'<div class="mlive">'+esc(x)+'</div>':'<code>'+esc(x)+'</code>';try{return katex.renderToString(x,{displayMode:d,throwOnError:false})}catch(e){return esc(x)}})}
const COL=['#2f6fed','#0e9f8e','#d9631e','#d33'];
function chart(series,xl,yl,w=520,h=240){const all=series.flatMap(s=>s.x.map((x,i)=>[x,s.y[i]]));if(!all.length)return'';const xs=all.map(a=>a[0]),ys=all.map(a=>a[1]);let x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);if(x1===x0)x1=x0+1;const pad=(y1-y0)*.08||.1;y0-=pad;y1+=pad;
 const L=52,R=12,T=10,B=36,X=x=>L+(x-x0)/(x1-x0)*(w-L-R),Y=y=>T+(1-(y-y0)/(y1-y0))*(h-T-B);let s=`<svg viewBox="0 0 ${w} ${h}" width="100%" style="max-width:${w}px;font-size:10px">`;
 for(let i=0;i<=4;i++){const v=y0+(y1-y0)*i/4,y=Y(v);s+=`<line x1="${L}" x2="${w-R}" y1="${y}" y2="${y}" stroke="var(--line)"/><text x="${L-6}" y="${y+3}" text-anchor="end">${+v.toPrecision(3)}</text>`}
 [...new Set(xs)].slice(0,12).forEach(v=>s+=`<text x="${X(v)}" y="${h-B+14}" text-anchor="middle">${+(+v).toPrecision(3)}</text>`);
 s+=`<text x="${(L+w-R)/2}" y="${h-4}" text-anchor="middle">${esc(xl||'')}</text><text transform="translate(11 ${(T+h-B)/2}) rotate(-90)" text-anchor="middle">${esc(yl||'')}</text>`;
 series.forEach((se,k)=>{const c=COL[k%4];s+=`<polyline fill="none" stroke="${c}" stroke-width="2" ${k>0?'stroke-dasharray="5 4"':''} points="${se.x.map((x,i)=>`${X(x)},${Y(se.y[i])}`).join(' ')}"/>`;if(k===0)se.x.forEach((x,i)=>s+=`<circle cx="${X(x)}" cy="${Y(se.y[i])}" r="3" fill="${c}"/>`)});
 return s+`</svg><div class="legend">${series.map((se,k)=>`<span><i style="background:${COL[k%4]}"></i>${esc(se.name||se.label||'')}</span>`).join('')}</div>`}
function circuitSVG(c,measure=true){const W=46,H=40,n=c.n,lv=Array(n).fill(0),cols=[];c.gates.forEach(g=>{const lo=Math.min(...g.q),hi=Math.max(...g.q);let l=0;for(let i=lo;i<=hi;i++)l=Math.max(l,lv[i]);for(let i=lo;i<=hi;i++)lv[i]=l+1;(cols[l]=cols[l]||[]).push(g)});
 if(measure)cols.push(Array.from({length:n},(_,i)=>({g:'m',q:[i]})));
 const w=64+cols.length*W+16,h=n*H+14;let s=`<svg viewBox="0 0 ${w} ${h}" width="100%" style="max-width:${w}px"><g font-family="ui-monospace,monospace" font-size="12">`;
 for(let i=0;i<n;i++){const y=20+i*H;s+=`<text x="6" y="${y+4}">q${i}</text><line x1="38" x2="${w-8}" y1="${y}" y2="${y}" stroke="var(--line)" stroke-width="1.5"/>`}
 cols.forEach((col,ci)=>col.forEach(g=>{const x=66+ci*W,ys=g.q.map(q=>20+q*H),lo=Math.min(...ys),hi=Math.max(...ys),clr=g.routing?'var(--warn)':'var(--tx)';
  if(g.g==='m'){s+=`<rect x="${x-13}" y="${ys[0]-13}" width="26" height="26" rx="5" fill="var(--tealbg)" stroke="var(--teal)"/><text x="${x}" y="${ys[0]+4}" text-anchor="middle" style="fill:var(--teal);font-weight:700">M</text>`;return}
  if(g.q.length===1){s+=`<rect x="${x-13}" y="${ys[0]-13}" width="26" height="26" rx="5" fill="var(--gate)" stroke="var(--gateb)"/><text x="${x}" y="${ys[0]+4}" text-anchor="middle" style="fill:var(--tx);font-weight:600">${esc(g.g.toUpperCase().replace('DG','+'))}</text>`;return}
  s+=`<line x1="${x}" x2="${x}" y1="${lo}" y2="${hi}" stroke="${clr}" stroke-width="1.6"/>`;
  if(g.g==='cx'||g.g==='ccx'){const t=ys[ys.length-1];ys.slice(0,-1).forEach(y=>s+=`<circle cx="${x}" cy="${y}" r="4" fill="${clr}"/>`);s+=`<circle cx="${x}" cy="${t}" r="10" fill="var(--panel)" stroke="${clr}" stroke-width="1.6"/><path d="M${x-10} ${t}H${x+10}M${x} ${t-10}V${t+10}" stroke="${clr}" stroke-width="1.6"/>`}
  else if(g.g==='swap'){ys.forEach(y=>s+=`<path d="M${x-6} ${y-6}L${x+6} ${y+6}M${x+6} ${y-6}L${x-6} ${y+6}" stroke="${clr}" stroke-width="2"/>`)}
  else{ys.forEach(y=>s+=`<circle cx="${x}" cy="${y}" r="4" fill="${clr}"/>`);s+=`<text x="${x+7}" y="${lo-4}" font-size="9">${esc(g.g.toUpperCase())}</text>`}}));
 return s+'</g></svg>'}
function blochCard(b,i){const[x,y,z]=b,r=Math.hypot(x,y,z),px=22+x*14+y*5,py=22-z*14-y*4,pur=(1+r*r)/2;
 return `<div class="card" style="display:flex;gap:12px;align-items:center;margin:0"><svg width="44" height="44"><circle cx="22" cy="22" r="19" fill="none" stroke="var(--line)" stroke-width="1.5"/><ellipse cx="22" cy="22" rx="19" ry="6" fill="none" stroke="var(--line)"/><circle cx="${px}" cy="${py}" r="3.2" fill="var(--tx)"/></svg><div><b>q${i}</b><div style="color:var(--mut);font-size:11.5px">${r<.95?'Mixed (entangled)':'Pure state'}<br>purity ${pur.toFixed(2)}</div></div></div>`}
function bars(counts,n){const tot=Object.values(counts).reduce((a,b)=>a+b,0)||1,keys=Array.from({length:2**n},(_,i)=>i.toString(2).padStart(n,'0')),mx=Math.max(...keys.map(k=>counts[k]||0),1);
 const big=keys.filter(k=>(counts[k]||0)/tot>.2);return `<div class="bars">${keys.map(k=>{const v=(counts[k]||0)/tot;return `<div><em>${big.includes(k)?(v*100).toFixed(1)+'%':''}</em><i class="${big.includes(k)?'top':''}" style="height:${Math.max(2,(counts[k]||0)/mx*100)}%"></i><span>${k}</span></div>`}).join('')}</div>`}
function fidelity(probs,counts){const tot=Object.values(counts).reduce((a,b)=>a+b,0)||1;let s=0;for(const k in probs)s+=Math.sqrt(probs[k]*((counts[k]||0)/tot));return s*s}

/* ================= state ================= */
let ART=false,docs=[],convo=[],turns=[],cur=null,busy=false,tab='circuit',view='home',es=null,libf='all',concepts=[],selC=null,saved=[],ME=null,convs=[],cid=null,view_ba='after',lastReq=null;
const LS=(k,d)=>{try{return JSON.parse(localStorage.getItem(k))??d}catch(e){return d}};
let PREF=Object.assign({theme:'light',speed:'',steps:true,agentMode:false},LS('qr_pref',{}));
function savePref(){localStorage.setItem('qr_pref',JSON.stringify(PREF));if(ME&&ME.user)api('/api/me','PATCH',{settings:{theme:PREF.theme,speed:PREF.speed}}).catch(()=>{})}
async function api(u,m='GET',b){const r=await fetch(u,{method:m,headers:b?{'Content-Type':'application/json'}:{},body:b?JSON.stringify(b):undefined});let j={};try{j=await r.json()}catch(e){}if(!r.ok)throw new Error(j.error||j.detail||('Request failed ('+r.status+')'));return j}
let toastT=0;function toast(m){const d=$('#toast');d.textContent=m;d.classList.add('on');clearTimeout(toastT);toastT=setTimeout(()=>d.classList.remove('on'),4200)}
const ICON={
 attach:'<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.5l-8.6 8.6a5.5 5.5 0 0 1-7.8-7.8l9-9a3.7 3.7 0 0 1 5.2 5.2l-9 9a1.8 1.8 0 0 1-2.6-2.6l8.4-8.4"/></svg>',
 wave:'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M3 10v4M7.5 6v12M12 3v18M16.5 8v8M21 11v2"/></svg>',
 up:'<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7"/></svg>',
 stop:'<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><rect x="5" y="5" width="14" height="14" rx="3"/></svg>',
 chev:'<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>'};
const SPEEDS=[['','Auto','Picks depth from the question'],['fast','Fast','Quickest answer'],['shallow','Balanced','Fewer checks'],['deep','Deep','Most thorough']];
const speedName=()=>(SPEEDS.find(s=>s[0]===PREF.speed)||SPEEDS[0])[1];

/* ================= theme / nav ================= */
function setTheme(t,save=true){PREF.theme=t;document.documentElement.dataset.theme=t;if(save)savePref();else localStorage.setItem('qr_pref',JSON.stringify(PREF))}
function show(v){if(busy&&v!=='work'&&false)return;view=v;$$('.view').forEach(x=>x.classList.toggle('on',x.id==='v-'+v));$$('.nav').forEach(n=>n.classList.toggle('on',n.dataset.v===v||(v==='work'&&n.dataset.v==='home')));$('#side').classList.remove('open');sideList();
 if(v==='lib')loadLib();if(v==='rep')loadReports();if(v==='sim'&&window.renderSim)renderSim();if(v==='acct')renderAcct();if(v==='rev')renderRev();if(v==='demo')renderDemo();if(v==='home')setTimeout(()=>{const q=$('#q-home');q&&q.focus()},50)}
$$('.nav').forEach(n=>n.onclick=()=>show(n.dataset.v));
async function sideList(){let h='';
 if(view==='lib'){try{const w=await api('/api/workspace');h=`<div class="cap">Tags</div>`+[['Concepts',w.concepts],['Papers',w.papers],['Experiments',w.experiments],['Open questions',w.open_questions],['Reports',w.reports]].map(([a,b])=>`<div class="item tag"># ${a}<b>${b}</b></div>`).join('')}catch(e){}}
 else{try{convs=await api('/api/conversations')}catch(e){convs=[]}
  h=convs.length?`<div class="cap">Chats</div>`+convs.slice(0,30).map(c=>`<div class="item ${cid===c.id?'on':''}" onclick="openConv('${c.id}')" ondblclick="event.stopPropagation();renameConv('${c.id}',this)" title="${esc(c.title)}"><span>${esc(c.title)}</span><i class="x" title="Rename" onclick="event.stopPropagation();renameConv('${c.id}',this.parentElement)"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg></i><i class="x" title="Delete" onclick="event.stopPropagation();delConv('${c.id}')">&times;</i></div>`).join(''):'<div class="cap">Chats appear here</div>'}
 $('#sidelist').innerHTML=h}
function newChat(){if(es){es.close();es=null}busy=false;turns=[];cur=null;convo=[];docs=[];cid=null;lastReq=null;renderFiles();setBusy();show('home')}

/* ================= composer ================= */
function compHTML(id){return `<div class="box" id="box-${id}"><div class="files" id="files-${id}"></div><textarea id="q-${id}" rows="1" placeholder="Ask anything, or type / for commands" data-id="${id}"></textarea>
 <div class="tools"><label class="ib" title="Attach a PDF or text file" style="cursor:pointer">${ICON.attach}<input type="file" hidden accept=".pdf,.txt,.md" onchange="onFile(event)"></label>
 <button class="txtb" data-speed onclick="speedMenu(event,'${id}')" title="Depth of research">${speedName()} ${ICON.chev}</button><span class="sp"></span>
 <button class="ib mic" title="Dictate" onclick="toggleMic('${id}')">${ICON.wave}</button>
 <button class="send" id="send-${id}" onclick="onSend('${id}')" title="Send" disabled>${ICON.up}</button></div></div>`}
function mountComposers(){['home','follow'].forEach(id=>{const host=$('#comp-'+id);host.innerHTML=compHTML(id);const t=$('#q-'+id);
  t.addEventListener('input',()=>{t.style.height='auto';t.style.height=Math.min(t.scrollHeight,200)+'px';$('#send-'+id).disabled=!busy&&!t.value.trim();slashUpdate(id)});
  t.addEventListener('keydown',e=>{const m=$('#slash-'+id);if(m){const rows=[...m.querySelectorAll('.row')];let i=rows.findIndex(r=>r.classList.contains('on'));
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();rows[i]&&rows[i].classList.remove('on');i=(i+(e.key==='ArrowDown'?1:-1)+rows.length)%rows.length;rows[i].classList.add('on');rows[i].scrollIntoView({block:'nearest'});return}
    if((e.key==='Enter'&&!e.shiftKey&&!t.value.includes(' '))||e.key==='Tab'){e.preventDefault();pickSlash(id,rows[i]?rows[i].dataset.c:rows[0].dataset.c);return}
    if(e.key==='Escape'){closeSlash(id);return}}
   if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();if(busy)return;onSend(id)}})});
 $$('.sc').forEach(c=>c.onclick=()=>{$('#q-home').value=c.dataset.p;onSend('home')})}
function onFile(e){const f=e.target.files[0];if(!f)return;const fd=new FormData();fd.append('file',f);fetch('/api/upload',{method:'POST',body:fd}).then(r=>r.json()).then(j=>{if(j.id){docs.push(j);renderFiles()}else toast(j.error||'Upload failed')}).catch(()=>toast('Upload failed'));e.target.value=''}
function renderFiles(){['home','follow'].forEach(id=>{const f=$('#files-'+id);if(f)f.innerHTML=docs.map(d=>`<b>${esc(d.name)}</b>`).join('')})}
function setBusy(){['home','follow'].forEach(id=>{const b=$('#send-'+id);if(!b)return;const t=$('#q-'+id);b.innerHTML=busy?ICON.stop:ICON.up;b.title=busy?'Stop':'Send';b.disabled=!busy&&!t.value.trim()})}
function onSend(id){if(busy){stopRun();return}const t=$('#q-'+id),q=t.value.trim();if(!q)return;t.value='';t.style.height='auto';closeSlash(id);setBusy();submit(q)}
function speedMenu(ev,id){ev.stopPropagation();closeMenus();const b=ev.currentTarget,r=b.getBoundingClientRect(),m=document.createElement('div');m.className='menu';m.id='spdmenu';
 m.innerHTML=SPEEDS.map(s=>`<div class="row ${s[0]===PREF.speed?'on':''}" data-v="${s[0]}"><span>${s[1]}</span><small>${s[2]}</small></div>`).join('');
 m.style.left=Math.max(8,r.left)+'px';m.style.top=(r.top-SPEEDS.length*34-14)+'px';m.style.position='fixed';m.style.minWidth='230px';document.body.appendChild(m);
 m.querySelectorAll('.row').forEach(x=>x.onclick=()=>{PREF.speed=x.dataset.v;savePref();$$('[data-speed]').forEach(e=>e.innerHTML=speedName()+' '+ICON.chev);closeMenus()})}
function closeMenus(){$$('#spdmenu,.pop').forEach(x=>x.remove())}
document.addEventListener('click',e=>{if(!e.target.closest('.pop,#acct'))$$('.pop').forEach(x=>x.remove());if(!e.target.closest('#spdmenu'))$$('#spdmenu').forEach(x=>x.remove())});

/* ================= slash commands ================= */
const CMDS=[
 {c:'research',d:'Sourced literature review with verified citations',a:'a question',run:q=>q?startChat(q,'research'):need('research')},
 {c:'study',d:'Learn a concept step by step with the maths',a:'a concept',run:q=>q?startChat('Teach me '+q+' step by step. Derive the key equations and check them numerically.','research',q):(show('sim'),setSim('tut'))},
 {c:'demo',d:'Guided tour: paper question to simulation to review',a:'',run:()=>show('demo')},
 {c:'review',d:'Check a paper\'s claims against sources',a:'(optional) sample',run:q=>{if(turns.length){openArtifact('rev')}else show('rev');if(q&&/sample/i.test(q))setTimeout(()=>revSample('real'),400)}},
 {c:'simulate',d:'Build and simulate a circuit from a description',a:'a circuit',run:q=>q?startChat(q,'circuit'):(turns.length?openArtifact('sim'):(show('sim'),setSim('build')))},
 {c:'reproduce',d:'Reproduce a paper result by simulation',a:'a paper or arXiv id',run:q=>q?startStream('/api/reproduce?target='+encodeURIComponent(q),'Reproduce: '+q,'reproduce'):need('reproduce')},
 {c:'advantage',d:'Quantum vs classical scaling experiments',a:'grover | memory | cost',run:q=>advantage(q)},
 {c:'optimize',d:'Reduce CNOT count of a circuit',a:'',run:()=>{show('sim');setSim('opt')}},
 {c:'agent',d:'Run the full agent: it picks research, circuit or experiments itself',a:'anything',run:q=>q?startChat(q,'agent'):need('agent')},
 {c:'orchestrate',d:'Multi-agent orchestration: planner, parallel researchers, supervisor, experiments, cross-checking verifier',a:'a research question',run:q=>q?startChat(q,'research',q,'deep'):need('orchestrate')},
 {c:'circuit',d:'Build a circuit from a description, simulate and check it',a:'a circuit',run:q=>q?startChat(q,'circuit'):(turns.length?openArtifact('sim'):(show('sim'),setSim('desc')))},
 {c:'chat',d:'Plain conversation, no agents',a:'anything',run:q=>q?startChat(q,'chat'):need('chat')},
 {c:'task',d:'Multi-step task in plain language',a:'what to do',run:q=>q?startChat(q,'task'):need('task')},
 {c:'web',d:'Search the web and answer with sources',a:'a question',run:q=>q?startChat(q,'general'):need('web')},
 {c:'new',d:'Start a new chat',a:'',run:()=>newChat()},
 {c:'clear',d:'Clear the current chat',a:'',run:()=>newChat()}];
function need(c){toast('Add what to '+c+', for example /'+c+' '+({orchestrate:'compare surface codes and quantum Tanner codes for fault tolerance',agent:'why do barren plateaus happen and can you show me?',circuit:'a 4-qubit QFT',chat:'what is a Bell state?',research:'barren plateaus in variational circuits',reproduce:'grover',task:'build a Bell pair and compare noise levels',web:'latest IBM quantum processor'}[c]||'...'))}
function slashUpdate(id){const t=$('#q-'+id),v=t.value;const box=$('#box-'+id);let m=$('#slash-'+id);
 if(!v.startsWith('/')||v.includes(' ')||v.includes('\n')){closeSlash(id);return}
 const f=CMDS.filter(c=>c.c.startsWith(v.slice(1).toLowerCase()));if(!f.length){closeSlash(id);return}
 if(!m){m=document.createElement('div');m.id='slash-'+id;m.className='menu slash';box.appendChild(m)}
 m.innerHTML=f.map((c,i)=>`<div class="row ${i?'':'on'}" data-c="${c.c}"><b>/${c.c}</b><span>${esc(c.d)}</span></div>`).join('');m.querySelectorAll('.row').forEach(r=>r.onmousedown=e=>{e.preventDefault();pickSlash(id,r.dataset.c)})}
function closeSlash(id){const m=$('#slash-'+id);m&&m.remove()}
function pickSlash(id,c){const t=$('#q-'+id),cm=CMDS.find(x=>x.c===c);closeSlash(id);if(!cm.a){t.value='';cm.run('');setBusy();return}t.value='/'+c+' ';t.focus();$('#send-'+id).disabled=false}
function submit(raw){const m=raw.match(/^\/(\w+)\s*(.*)$/s);if(m){const cm=CMDS.find(c=>c.c===m[1].toLowerCase());if(cm){cm.run(m[2].trim());return}toast('Unknown command /'+m[1])}startChat(raw)}
async function advantage(a){const map={grover:'grover_vs_classical',memory:'state_memory',cost:'simulation_cost'};const k=map[(a||'grover').toLowerCase().split(' ')[0]];if(!k){toast('Try /advantage grover, memory or cost');return}
 const titles={grover_vs_classical:'Quantum advantage: Grover search vs classical search',state_memory:'Why classical simulation runs out of memory',simulation_cost:'Measured cost of exact classical simulation'};
 const t={q:titles[k],steps:[{key:'sim',title:'Simulate',detail:'running',time:0}],kind:'experiment',badge:'Experiment',done:false};turns.push(t);cur=t;busy=true;setBusy();show('work');$('#ttitle').textContent=t.q;renderThread();renderPanel();
 try{const e=await api('/api/experiment','POST',{kind:k,params:{}});t.steps[0].detail=Object.entries(e.summary||{}).filter(([a])=>a!=='note').slice(0,3).map(([a,b])=>a+' '+(typeof b==='number'?+b.toPrecision(4):b)).join(', ');t.done=true;t.runId=e.run_id;
  t.final=Object.assign({answer:(e.summary&&e.summary.note?e.summary.note+'\n\n':'')+'Computed by simulation, not generated by a model.',run_id:e.run_id},e);tab='results'}catch(err){t.done=true;t.err=err.message;t.steps[0].warn=true;t.steps[0].detail=err.message}
 busy=false;setBusy();renderThread();renderPanel();saveConv()}

/* ================= voice ================= */
let mrec=null,mchunks=[],mstream=null;
function micState(on,wait){$$('.mic').forEach(m=>{m.classList.toggle('rec',on);m.classList.toggle('wait',!!wait);m.title=on?'Stop and transcribe':wait?'Transcribing...':'Dictate'})}
async function toggleMic(id){const t=$('#q-'+id);if(mrec){mrec.stop();return}
 if(!navigator.mediaDevices||!window.MediaRecorder)return browserDictate(t);
 try{mstream=await navigator.mediaDevices.getUserMedia({audio:true})}catch(e){toast('Microphone blocked. Allow it in the address bar and try again.');return}
 const mt=['audio/webm;codecs=opus','audio/webm','audio/mp4'].find(x=>MediaRecorder.isTypeSupported(x))||'';mchunks=[];mrec=new MediaRecorder(mstream,mt?{mimeType:mt}:{});
 mrec.ondataavailable=e=>e.data.size&&mchunks.push(e.data);
 mrec.onstop=async()=>{mstream.getTracks().forEach(k=>k.stop());const blob=new Blob(mchunks,{type:mrec.mimeType||'audio/webm'});mrec=null;micState(false,true);
  try{const fd=new FormData();fd.append('audio',blob,'speech.'+(blob.type.includes('mp4')?'mp4':'webm'));const r=await fetch('/api/transcribe',{method:'POST',body:fd});const j=await r.json();
   if(j.text){t.value=(t.value?t.value+' ':'')+j.text;t.dispatchEvent(new Event('input'));t.focus()}else toast(j.error||'Could not transcribe that. Try again.')}catch(e){toast('Transcription failed.')}micState(false,false)};
 mrec.start();micState(true);setTimeout(()=>{if(mrec&&mrec.state==='recording')mrec.stop()},90000)}
function browserDictate(t){const SR=window.SpeechRecognition||window.webkitSpeechRecognition;if(!SR)return toast('Voice input is not supported in this browser.');const r=new SR();r.interimResults=true;r.onresult=e=>{t.value=[...e.results].map(x=>x[0].transcript).join('');t.dispatchEvent(new Event('input'))};r.onend=()=>micState(false);r.start();micState(true)}

/* ================= agent run ================= */
const TITLES={lab:'Route onto a linear chip',reviewer:'Review claims',plan:'Plan',read:'Read equations',search:'Search literature',notes:'Extract quote-checked notes',math:'Explain the maths',sim:'Simulate',sup:'Supervisor',write:'Write report',verify:'Verify citations',revise:'Revise',gen:'Generate circuit',simulate:'Simulate',analyze:'Analyze noise and depth',refine:'Refine',understand:'Understand the question',web:'Search the web'};
function addStep(t,key,detail,warn,e){let s=t.steps.find(x=>x.key===key);const dt=Math.max(0,(e.t||0)-(t.lastT||0));t.lastT=e.t||0;
 if(!s){s={key,title:TITLES[key]||key,detail:'',warn:false,time:0};t.steps.push(s)}s.time+=dt;if(detail)s.detail=detail;if(warn)s.warn=true;return s}
function onEvent(t,e){
 if(e.step==='intent'){t.kind=e.intent;t.badge=CHATLIKE.includes(e.intent)?'Chat':'Agent';return}
 if(e.step==='token'){if(e.replace)t.live='';t.live=(t.live||'')+e.text;return}
 const a=(e.agent||'').replace(/#\d+/,'');
 if(e.step==='rewrite')addStep(t,'understand','Understood as: '+e.standalone,0,e);
 else if(a==='lab')addStep(t,'lab','SWAP insertion, CNOT cost and noisy run with Qiskit',0,e);
 else if(a==='reviewer')addStep(t,'reviewer',e.title||'',0,e);
 else if(a==='web')addStep(t,'web',`${e.n} result(s) read`,0,e);
 else if(a==='planner'||a==='task_planner'||(a==='orchestrator'&&e.step==='plan')){const d=e.sub_questions?`${e.sub_questions.length} sub-questions, ${(e.math_concepts||[]).length} maths concepts${e.experiment?', simulation: '+e.experiment:''}`:e.steps?e.steps.map(s=>s.type).join(' then '):`Target ${e.goal||'circuit'}${e.n_qubits?' ('+e.n_qubits+' qubits)':''}. Hardware: ${e.hardware==='linear'?'linear coupling map':'all-to-all'}.`;addStep(t,'plan',d,0,e)}
 else if(a==='reader')addStep(t,'read',`Equations read from ${Object.keys(e.found||{}).length} paper(s)`,0,e);
 else if(a==='researcher'&&e.step==='search'){t.ids=t.ids||new Set();(e.sources||[]).forEach(x=>t.ids.add(x));addStep(t,'search',`${t.ids.size} candidate papers${e.errors&&e.errors.length?' ('+e.errors.length+' source errors)':''}`,e.errors&&e.errors.length>2,e)}
 else if(a==='researcher'&&e.step==='notes'){t.g=(t.g||0)+(e.grounded||0);t.d=(t.d||0)+(e.dropped_ungrounded||0);addStep(t,'notes',`${t.g} notes with quotes found in the source text${t.d?`, ${t.d} dropped because the quote was not found`:''}`,0,e)}
 else if(a==='math_explainer'){t.m=(t.m||0)+1;(t.chk=t.chk||[]).push(...(e.checks||[]));const bad=t.chk.filter(c=>c.ok===false).length,ok=t.chk.filter(c=>c.ok).length;addStep(t,'math',`${t.m} derivation(s); ${ok} identities checked numerically${bad?', '+bad+' failed':''}`,bad>0,e)}
 else if(a.startsWith('experiment')&&e.step==='experiment')addStep(t,'sim',`${e.kind}: ${JSON.stringify(e.summary).slice(0,80)}`,0,e);
 else if(a==='supervisor'||e.step==='spawn')addStep(t,'sup',(e.spawned&&e.spawned.length)?`Spawned ${e.spawned.length} subagent(s)`:'No extra subagents needed',0,e);
 else if(a==='writer'&&e.step==='draft')addStep(t,'write',`${e.chars||0} characters`,0,e);
 else if(a==='verifier')addStep(t,'verify',e.supported?'Every citation resolves to a retrieved source':(e.issues||[]).join('; ').slice(0,120),!e.supported,e);
 else if(a==='reviser')addStep(t,'revise','Rewrote the draft to fix flagged issues',0,e);
 else if(a==='generator')addStep(t,'gen',`${e.circuit.gates.length} gates on ${e.circuit.n} qubits`,0,e);
 else if(a==='simulator')addStep(t,'simulate',`Depth ${e.stats.depth}, ${e.stats.cnot_count} CNOT.`,0,e);
 else if(a==='analyzer'&&e.step==='analyze'){const p=e.problems||[];addStep(t,'analyze',p.length?p.join('; ').slice(0,150):`Matches expectation. CNOT ${e.stats.cnot_count}, depth ${e.stats.depth}.`,p.length>0,e)}
 else if(a==='refiner')addStep(t,'refine',e.step==='rejected'?e.reason:`Rewrote the circuit (fidelity vs previous ${e.state_fidelity_vs_previous}).`,0,e);
 else if(a==='task'){addStep(t,'task'+e.i,`${e.type}${e.step==='failed'?': '+e.error:''}`,e.step==='failed',e);t.steps.find(s=>s.key==='task'+e.i).title='Step '+e.i+': '+e.text}
 else if(e.step==='error'){addStep(t,'err',e.error,true,e);t.steps.find(s=>s.key==='err').title='Error';t.err=e.error}
 else if(e.step!=='final'&&a!=='router'&&a!=='context'){const d=e.verdict||e.title||e.kind||e.text||e.message||'';const k=(a||'step')+':'+e.step;addStep(t,k,typeof d==='string'?d.slice(0,140):JSON.stringify(d).slice(0,140),0,e);t.steps.find(s=>s.key===k).title=(a||'').replace(/_/g,' ').replace(/^./,c=>c.toUpperCase())+' '+(e.step||'').replace(/_/g,' ')}
 if(e.step==='final'){if(e.report&&!e.answer)e.answer=e.report;t.final=e;t.answer=e.answer||'';t.done=true;t.runId=e.run_id}}
function startChat(q,force,display,modeOverride){const p=new URLSearchParams({q,docs:docs.map(d=>d.id).join(','),h:JSON.stringify(convo.slice(-4).map(c=>({u:c.u.slice(0,300),a:c.a.slice(0,500)})))});if(modeOverride)p.set('mode',modeOverride);else if(PREF.speed)p.set('mode',PREF.speed);if(force)p.set('force',force);else if(PREF.agentMode)p.set('agent','1');docs=[];renderFiles();
 startStream('/api/chat?'+p,display||q,force||'')}
function startStream(url,label,force){if(busy)return;busy=true;lastReq={url,label,force};setBusy();const t={q:label,steps:[],kind:force==='reproduce'?'reproduce':'research',badge:'Agent',live:'',lastT:0};turns.push(t);cur=t;if(view!=='work')show('work');
 if(!cid)cid=Math.random().toString(36).slice(2,12);$('#ttitle').textContent=turns[0].q.slice(0,46);tab=null;renderThread();renderPanel();const t0=Date.now();
 es=new EventSource(url);const fin=()=>{if(es){es.close();es=null}busy=false;t.done=true;if(!t.secs)t.secs=((Date.now()-t0)/1000).toFixed(1);tab=null;setBusy();renderThread();renderPanel();saveConv();sideList();refreshMe()};
 es.addEventListener('done',fin);es.onerror=()=>{if(busy&&!t.final&&!t.err){t.err='The connection closed before the answer finished.'}if(busy)fin()};let tm=0;
 es.onmessage=m=>{const e=JSON.parse(m.data);onEvent(t,e);if(e.step==='final'){convo.push({u:label,a:t.answer||''});t.secs=(e.t!=null?e.t:(Date.now()-t0)/1000).toFixed(1);tab=null}
  if(e.step==='final'||e.step==='intent'||e.step==='error'){renderThread();renderPanel()}else if(!tm){tm=setTimeout(()=>{tm=0;requestAnimationFrame(renderThread)},e.step==='token'?220:120)}}}
function stopRun(){if(es){es.close();es=null}const t=turns[turns.length-1];if(t&&!t.done){t.done=true;t.stopped=true;if(!t.final&&t.live)t.answer=t.live}busy=false;setBusy();renderThread();renderPanel();saveConv()}
function retry(){if(!lastReq||busy)return;turns.pop();convo.pop&&0;startStream(lastReq.url,lastReq.label,lastReq.force)}
function renderThread(){const solo=turns.length&&turns.every(t=>CHATLIKE.includes(t.kind))&&!ART;$('#thread').classList.toggle('wide',!!solo);$('#panel').style.display=solo?'none':'';
 const last=turns[turns.length-1];if(last)$('#tbadge').textContent=last.badge;const hasPanel=turns.some(t=>t.final&&!CHATLIKE.includes(t.kind));$('#showpanel').style.display=hasPanel?'':'none';
 const sc=$('#tscroll');const near=sc.scrollHeight-sc.scrollTop-sc.clientHeight<120;
 const turnHTML=(t,ti)=>{const agentic=!CHATLIKE.includes(t.kind);
  const st=t.steps.map((s,i)=>{const lastS=!t.done&&i===t.steps.length-1;return `<div class="st"><span class="ic ${s.warn?'warn':lastS?'run':''}">${s.warn?'!':lastS?'':'&#10003;'}</span><div><b>${esc(s.title)}</b><small>${esc(s.detail)}</small></div><span class="t">${s.time?s.time.toFixed(1)+'s':''}</span></div>`}).join('');
  const src=(t.final&&t.final.sources||[]).slice(0,8).map(s=>`<a class="chip" ${s.url&&s.url.startsWith('http')?`href="${esc(s.url)}" target="_blank" rel="noopener"`:''}>[${s.n}] ${esc((s.title||'').slice(0,34))}${(s.title||'').length>34?'...':''}</a>`).join('');
  const body=t.done&&t.final&&(t.final.answer||t.final.circuit)?(agentic&&t.final.takeaway?md(t.final.takeaway)+'<div style="margin-top:6px"><a class="chip" onclick="tab=\'report\';renderPanel();$(\'#panel\').classList.add(\'show\')">Read the full report</a></div>':t.final.answer?md(t.final.answer):summaryText(t.final)):(t.live&&!agentic?md(t.live,!t.done)+(t.done?'':'<span class="caret"></span>'):(t.done&&t.stopped&&t.answer?md(t.answer):''));
  return `<div class="ub">${esc(t.q)}</div>`+(agentic&&PREF.steps&&(t.steps.length||!t.done)?`<div class="run"><div class="h"><span>${t.done?'Agent run':'Working'}</span><span>${t.steps.length} steps${t.secs?' · '+t.secs+'s':''}</span></div>${st||'<div class="st"><span class="ic run"></span><div><b>Starting</b></div><span></span></div>'}</div>`:'')+
  `<div class="ans">${body}</div>`+(t.err&&t.done?`<div class="errbox"><span>${esc(t.err)}</span>${ti===turns.length-1&&lastReq?'<button class="btn sm" onclick="retry()">Retry</button>':''}</div>`:'')+(t.stopped?`<div style="color:var(--mut);font-size:12px">Stopped. ${ti===turns.length-1&&lastReq?'<a class="chip" onclick="retry()">Retry</a>':''}</div>`:'')+
  (!t.done&&!t.live&&!agentic?'<div class="skel" style="width:60%"></div><div class="skel" style="width:40%"></div>':'')+
  (t.done&&t.final&&t.final.conversational&&t.kind==='chat'?`<div class="chips"><button class="btn sm" onclick="rerunAs(${ti},'research')">Research with sources</button><button class="btn sm" onclick="rerunAs(${ti},'circuit')">Build and simulate it</button></div>`:'')+
  (t.done&&t.final&&t.final.suggestions&&t.final.suggestions.length&&ti===turns.length-1?`<div class="sug">${t.final.suggestions.map((x,i)=>`<button style="animation-delay:${i*70}ms" onclick="followWith(this.textContent)">${esc(x)}</button>`).join('')}</div>`:'')+
  (t.done&&t.final&&t.final.consistency_warning?`<div class="errbox" style="color:var(--warn);border-color:var(--warn)"><span>Check: ${esc(t.final.consistency_warning)}</span></div>`:'')+(t.done&&t.final&&t.final.circuit?`<div class="chips"><a class="chip run" onclick="openRunInSim()">Open in Simulator</a><a class="chip" onclick="tab='3d';renderPanel();$('#panel').classList.add('show')">View in 3D</a></div>`:'')+(t.done&&t.final&&t.final.review?`<div class="chips"><a class="chip run" href="/api/review/${t.final.review.id}/review.html" target="_blank">Full review</a><a class="chip" href="/api/review/${t.final.review.id}/paper.pdf" target="_blank">Revised paper (PDF)</a></div>`:'')+
  (t.done&&(src||t.runId)?`<div class="chips">${src}${t.runId&&agentic?`<a class="chip run" onclick="tab='report';renderPanel();$('#panel').classList.add('show')">Run #${rid(t.runId)}</a>`:''}</div>`:'')};
 let root=sc.firstElementChild;if(!turns.length){sc.innerHTML='<div><div class="empty">Nothing here yet. Ask something from Chat, or type / for commands.</div></div>';return}
 if(!root||root.dataset.n===undefined){sc.innerHTML='<div data-n="0"></div>';root=sc.firstElementChild}
 while(root.children.length>turns.length)root.lastElementChild.remove();
 turns.forEach((t,ti)=>{const h=turnHTML(t,ti);let el=root.children[ti];if(!el){el=document.createElement('div');el.className='turn';root.appendChild(el);el._h=null}
  if(el._h!==h){const fresh=el._h===null;el.innerHTML=h;el._h=h;if(!fresh)el.classList.add('still')}});
 if(near||!last||!last.done)sc.scrollTop=sc.scrollHeight}
function summaryText(f){const b=f.before_stats,a=f.after_stats;if(!f.circuit)return'';return `Built a ${f.circuit.n}-qubit circuit with ${f.stats.gates} gates, depth ${f.stats.depth} and ${f.stats.cnot_count} CNOT${f.stats.cnot_count===1?'':'s'}.`+(f.expected_mass!=null?` Ideal probability on the expected outcomes is ${(f.expected_mass*100).toFixed(1)}%, and ${(f.noisy_expected_mass*100).toFixed(1)}% under noise.`:'')+(b&&a&&b.cnot_count!==a.cnot_count?` The refinement cut CNOTs from ${b.cnot_count} to ${a.cnot_count}.`:'')}
function followWith(q){submit(q)}
function rerunAs(ti,force){const q=turns[ti].q;turns.splice(ti,1);convo.pop();startChat(q,force)}

/* ================= conversations ================= */
function saveConv(){if(!cid||!turns.length)return;const data={turns:turns.map(t=>({q:t.q,kind:t.kind,badge:t.badge,done:true,secs:t.secs,runId:t.runId,steps:t.steps,final:t.final,err:t.err,stopped:t.stopped,answer:t.answer})),convo:convo.slice(-8)};
 api('/api/conversations/'+cid,'PUT',{title:(convs.find(x=>x.id===cid)||{}).title||turns[0].q.slice(0,60),data}).then(sideList).catch(()=>{})}
async function openConv(id){try{const c=await api('/api/conversations/'+id);const d=c.data||c;turns=(d.turns||[]).map(t=>Object.assign({live:'',lastT:0},t));convo=d.convo||[];cid=id;cur=turns[turns.length-1];tab=null;lastReq=null;busy=false;setBusy();$('#ttitle').textContent=(turns[0]?turns[0].q:'Chat').slice(0,46);show('work');renderThread();renderPanel()}catch(e){toast('Could not open that chat')}}
function renameConv(id,el){const c=convs.find(x=>x.id===id);if(!c)return;const inp=document.createElement('input');inp.value=c.title;inp.className='renameinp';el.innerHTML='';el.appendChild(inp);el.onclick=e=>e.stopPropagation();el.ondblclick=null;inp.focus();inp.select();
 let done=false;const fin=async ok=>{if(done)return;done=true;const t=inp.value.trim();if(ok&&t&&t!==c.title){try{await api('/api/conversations/'+id,'PATCH',{title:t});if(id===cid&&turns[0])$('#ttitle').textContent=t.slice(0,46)}catch(e){toast(e.message)}}sideList()};
 inp.onkeydown=e=>{if(e.key==='Enter')fin(true);else if(e.key==='Escape')fin(false)};inp.onblur=()=>fin(true)}
async function delConv(id){await api('/api/conversations/'+id,'DELETE').catch(()=>{});if(cid===id)newChat();sideList()}

/* ================= right panel ================= */
$$('#tabs a').forEach(a=>a.onclick=()=>{tab=a.dataset.tab;if(tab==='sim'||tab==='rev'){openArtifact(tab,tab==='sim'&&cur&&cur.final&&cur.final.circuit?cur.final.circuit:null);return}$('#pscroll').style.padding='';renderPanel()});
/* Artifact window: the Simulator or Review opens beside the chat (the same app in an embedded frame) */
let ARTSRC='';
function openArtifact(kind,circuit){ART=true;tab=kind;if(view!=='work'){view='work';$$('.view').forEach(x=>x.classList.toggle('on',x.id==='v-work'));$$('.nav').forEach(n=>n.classList.toggle('on',n.dataset.v==='home'))}
 ARTSRC='/app?embed='+kind+(circuit?'#c='+encodeURIComponent(btoa(JSON.stringify(circuit))):'');$('#panel').classList.add('show');renderThread();renderPanel()}
function renderArtifact(t){$$('#tabs a').forEach(a=>a.classList.toggle('on',a.dataset.tab===tab));const box=$('#pscroll');box.style.padding='0';
 $('#sharebtn').style.display=$('#exportpdf').style.display=$('#exportnb').style.display='none';
 const want=ARTSRC;if(box.dataset.src!==want||!box.querySelector('iframe')){box.dataset.src=want;box.innerHTML=`<iframe src="${want}" style="width:100%;height:100%;border:0;display:block" title="${tab==='sim'?'Simulator':'Review'}"></iframe>`}}
function setBA(v){view_ba=v;renderPanel()}
function defaultTab(f){if(!f)return'circuit';if(f.review)return'report';if(f.circuit&&!f.answer)return'circuit';if(f.series||(f.experiments&&f.experiments.length&&!f.answer))return'results';return f.answer?'report':'results'}
function renderPanel(){const t=cur,f=t&&t.final;if(ART&&(tab==='sim'||tab==='rev'))return renderArtifact(t);if(!tab&&f)tab=defaultTab(f);if(!tab)tab='circuit';$$('#tabs a').forEach(a=>a.classList.toggle('on',a.dataset.tab===tab));const box=$('#pscroll');
 $('#exportnb').style.display=$('#exportpdf').style.display=t&&t.runId?'':'none';$('#exportnb').onclick=()=>{location='/api/library/'+t.runId+'/notebook'};$('#sharebtn').style.display=t&&t.runId?'':'none';$('#sharebtn').onclick=async()=>{try{const j=await api('/api/library/'+t.runId+'/share','POST',{});await navigator.clipboard.writeText(j.url).catch(()=>{});toast('Read-only link copied: '+j.url)}catch(e){toast(e.message)}};$('#exportpdf').onclick=()=>{location='/api/library/'+t.runId+'/report.pdf'};
 if(!f){box.innerHTML=t&&!t.done?'<div class="skel"></div><div class="skel" style="width:70%"></div><div class="skel" style="width:85%"></div>':'<div class="empty">Nothing to show yet.</div>';return}
 if(tab==='circuit')box.innerHTML=tabCircuit(f);else if(tab==='state')box.innerHTML=tabState(f);else if(tab==='3d'){box.innerHTML=tab3d(f)}else if(tab==='results')box.innerHTML=tabResults(f);else if(tab==='report')box.innerHTML=tabReport(f);else if(tab==='compare'){box.innerHTML='<div class="skel"></div>';tabCompare()}}
function tabCircuit(f){if(!f.circuit)return`<div class="empty">This run has no circuit. See the Report and Results tabs.</div>`;const n=f.circuit.n,showBefore=view_ba==='before'&&f.before_circuit,c=showBefore?f.before_circuit:f.circuit,st=showBefore?f.before_stats:f.after_stats||f.stats;
 const lin=f.hardware==='linear',pairs=(f.before_circuit||f.circuit).gates.filter(g=>g.q.length===2&&Math.abs(g.q[0]-g.q[1])>1).map(g=>g.q.join('-'));
 const fid=f.noisy_counts&&f.probs?fidelity(f.probs,f.noisy_counts):null,b=f.before_stats||f.stats,a=f.after_stats||f.stats,tot=Object.values(f.noisy_counts||{}).reduce((x,y)=>x+y,0);
 const nodes=Array.from({length:n},(_,i)=>`<circle cx="${22+i*52}" cy="22" r="13" fill="var(--tealbg)" stroke="var(--teal)" stroke-width="1.5"/><text x="${22+i*52}" y="26" text-anchor="middle" style="fill:var(--teal);font-weight:600" font-size="11">${i}</text>`+(i?`<line x1="${22+(i-1)*52+13}" x2="${22+i*52-13}" y1="22" y2="22" stroke="var(--teal)" stroke-width="1.5"/>`:'')).join('');
 return `<div class="card"><div class="hh"><div style="display:flex;gap:14px;align-items:center"><b>Circuit</b>${f.before_circuit?`<div class="togg"><button class="${showBefore?'on':''}" onclick="setBA('before')">Before</button><button class="${!showBefore?'on':''}" onclick="setBA('after')">After refine</button></div>`:''}</div><span>depth ${st.depth} · CNOT ${st.cnot_count} · SWAP ${st.swaps||0}</span></div>${circuitSVG(c)}</div>
 <div class="g2"><div class="card"><h4>Coupling map</h4><svg width="${n*52}" height="44">${nodes}</svg><div style="color:var(--mut);font-size:12px;margin-top:6px">${lin?'Linear chain. '+(pairs.length?'Pairs '+pairs.join(', ')+' in the first draft are not connected, so routing needs SWAPs.':'Every gate acts on neighbours, so no SWAPs are needed.'):'All-to-all connectivity: no routing constraint.'}</div></div>
 <div class="card"><div class="hh"><h4 style="margin:0">Measurement counts</h4><span>${tot} shots · noisy</span></div>${f.noisy_counts?bars(f.noisy_counts,n):'<div class="empty">No shot data</div>'}</div></div>
 <div class="g3" style="margin-bottom:12px">${(f.bloch||[]).slice(0,3).map(blochCard).join('')}</div>
 <div class="g4"><div class="card tile"><small>Fidelity</small><b class="t">${fid==null?'n/a':fid.toFixed(3)}</b></div><div class="card tile"><small>Depth</small><b>${b.depth} &rarr; ${a.depth}</b></div><div class="card tile"><small>CNOT count</small><b>${b.cnot_count} &rarr; ${a.cnot_count}</b></div><div class="card tile"><small>Run</small><b>#${f.run_id?rid(f.run_id):'-'}</b></div></div>
 <div style="color:var(--mut);font-size:11.5px">Fidelity is the classical overlap between ideal and noisy outcome distributions.</div>`}
function tab3d(f){if(!f.circuit)return'<div class="empty">3D view is shown for circuit runs.</div>';
 const lab=f.lab;setTimeout(()=>{if(!$('#c3d'))return;if(lab){circuit3D($('#c3d'),lab.circuits.refined.qubits,lab.circuits.refined.gate_sequence).catch(e=>$('#c3d').innerHTML=`<div class="errbox">${esc(e.message)}</div>`);(lab.circuits.refined.bloch_vectors||[]).forEach((v,i)=>{const el=$('#cb'+i);el&&bloch3D(el,[v.x,v.y,v.z],i).catch(()=>{})})}},30);
 return lab?`<div class="card"><div class="hh"><h4 style="margin:0">3D circuit after routing and optimization</h4><span>${lab.comparison.routing_swaps_inserted} SWAP · CNOT cost ${lab.circuits.routed_logical.cnot_equivalent_count} &rarr; ${lab.circuits.refined.cnot_equivalent_count}</span></div><div id="c3d" style="min-height:340px"><div class="skel"></div></div></div>
 <div class="g3">${(lab.circuits.refined.bloch_vectors||[]).map((v,i)=>`<div class="card" style="margin:0"><h4>Qubit q${i}</h4><div id="cb${i}" style="min-height:260px"></div></div>`).join('')}</div>
 <div style="display:flex;gap:8px;margin-top:12px"><button class="btn pri" onclick="openRunInSim()">Open in Simulator</button></div><div style="color:var(--mut);font-size:11.5px;margin-top:8px">Routed onto a linear chip with Qiskit. Noise is a model, not a hardware measurement.</div>`
 :`<div class="empty">${esc(f.lab_error||'The Qiskit lab pass did not run for this circuit.')}<div style="margin-top:10px"><button class="btn" onclick="openRunInSim()">Open in Simulator</button></div></div>`}
function tabState(f){if(!f.probs)return`<div class="empty">State data is shown for circuit runs.</div>`;const pr=Object.entries(f.probs).sort((a,b)=>b[1]-a[1]).slice(0,16);
 return `<div class="card"><h4>Ideal measurement probabilities</h4>${pr.map(([k,v])=>`<div style="display:flex;gap:10px;align-items:center;margin:3px 0"><span class="mono" style="width:60px">|${k}&gt;</span><span style="flex:1;height:10px;background:var(--soft2);border-radius:3px"><span style="display:block;height:10px;width:${v*100}%;background:var(--blue);border-radius:3px"></span></span><span class="mono" style="width:54px;text-align:right">${(v*100).toFixed(1)}%</span></div>`).join('')}</div>
 <div class="g3">${(f.bloch||[]).map(blochCard).join('')}</div>${f.qasm?`<div class="card" style="margin-top:12px"><h4>OpenQASM</h4><pre class="mono" style="margin:0;font-size:11.5px;overflow:auto">${esc(f.qasm)}</pre></div>`:''}`}
function expCard(e){return `<div class="card"><h4>${esc(e.id||'')} ${esc(e.kind)} ${e.circuit?`<a class="chip run" style="margin-left:8px" onclick='loadCircuit(${JSON.stringify(e.circuit)})'>Open circuit in Simulator</a>`:''}</h4>${chart(e.series,e.xlabel,e.ylabel)}<div style="display:flex;gap:14px;flex-wrap:wrap;margin-top:6px">${Object.entries(e.summary||{}).filter(([k])=>k!=='note').map(([k,v])=>`<span style="color:var(--mut)">${esc(k)} <b style="color:var(--tx)">${typeof v==='number'?+v.toPrecision(4):esc(Array.isArray(v)?v.join(','):v)}</b></span>`).join('')}</div>${e.summary&&e.summary.note?`<div style="color:var(--mut);font-size:12px;margin-top:6px">${esc(e.summary.note)}</div>`:''}<div style="color:var(--mut);font-size:11.5px;margin-top:4px">params ${esc(JSON.stringify(e.params||{}))} · computed by simulation, not generated by a model</div></div>`}
function tabResults(f){let h='';if(f.series&&f.kind)h+=expCard(f);(f.experiments||[]).forEach(e=>h+=expCard(e));
 if(f.maths_checks&&f.maths_checks.length)h+=`<div class="card"><h4>Maths checks (computed)</h4>${f.maths_checks.map(m=>`<div style="margin:4px 0"><span class="tg ${m.ok?'ok':m.ok===false?'warn':'gray'}">${m.ok?'verified':m.ok===false?'failed':'not checkable'}</span> ${esc(m.statement||'')} <small style="color:var(--mut)">${esc(m.method||m.error||'')}</small></div>`).join('')}</div>`;
 return h||'<div class="empty">No simulation or computed checks in this run.</div>'}
function tabReport(f){if(!f.answer&&!f.circuit)return`<div class="empty">No report for this run.</div>`;const src=(f.sources||[]).map(s=>`<div style="margin:5px 0"><span class="badge">${s.n}</span> ${s.url&&s.url.startsWith('http')?`<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)}</a>`:esc(s.title)} <small style="color:var(--mut)">${esc((s.authors||[]).slice(0,3).join(', '))} ${s.year?'('+s.year+')':''}</small></div>`).join('');
 const sr=f.self_review,self=sr?(()=>{const c=sr.counts,chk=c.supported+c.partially_supported+c.contradicted,unc=sr.claims-chk;return `<div class="card"><div class="hh"><h4 style="margin:0">Self-check</h4><span>claims in this answer vs the papers I retrieved${sr.basis?' ('+sr.basis.fulltext+' of '+sr.basis.total+' read in full text)':''}</span></div><div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:6px"><span class="tg ok">${c.supported} supported</span><span class="tg amber">${c.partially_supported} partly</span><span class="tg bad">${c.contradicted} contradicted</span><span class="tg gray">${unc} not covered by the retrieved text</span></div>${sr.flagged.filter(x=>x.verdict!=='needs_source'&&x.verdict!=='unverifiable').map(x=>`<div style="margin:6px 0;font-size:12.5px"><span class="tg ${VT[x.verdict]?VT[x.verdict][0]:'gray'}">${(VT[x.verdict]||[0,x.verdict])[1]}</span> ${esc(x.text)}<small style="display:block;color:var(--mut)">${esc(x.reason||'')}</small></div>`).join('')}<div style="color:var(--mut);font-size:11.5px">Rule-based check against ${sr.basis&&sr.basis.fulltext?'the full text of '+sr.basis.fulltext+' papers and the abstracts of the rest':'abstracts only (full text was not available)'}; an answer can still be right where the retrieved text is silent.</div></div>`})():'';
 const wn=(f.warnings||[]).map(w=>`<div class="errbox" style="color:var(--warn);border-color:var(--warn)"><span>${esc(w)}</span></div>`).join('');
 return `${wn}${self}<div class="card"><div class="hh"><h4 style="margin:0">Report</h4><span>${f.conversational?(f.web?'web sources':'conversational, not source-cited'):f.no_sources?'no relevant papers retrieved, not source-cited':f.verified?'citations verified':'not fully verified'}</span></div><div class="ans">${f.answer?md(f.answer):summaryText(f)}</div></div>${src?`<div class="card"><h4>Sources</h4>${src}</div>`:''}`}
async function tabCompare(){const ids=saved.length?saved:await api('/api/library');saved=ids;$('#pscroll').innerHTML=`<div class="card"><div class="hh"><h4 style="margin:0">Compare runs</h4><button class="btn pri sm" onclick="doCmp()">Compare selected</button></div>${ids.length?ids.slice(0,30).map(x=>`<label style="display:flex;gap:8px;margin:5px 0"><input type="checkbox" class="cmpc" value="${x.id}"> ${esc(x.title)} <small style="color:var(--mut)">${x.kind}</small></label>`).join(''):'<div class="empty">No saved runs yet.</div>'}</div><div id="cmpres"></div>`}
async function doCmp(){const ids=$$('.cmpc').filter(c=>c.checked).map(c=>c.value);if(ids.length<2){$('#cmpres').innerHTML='<div class="empty">Select at least two runs.</div>';return}const d=await api('/api/library/compare?ids='+ids.join(','));
 $('#cmpres').innerHTML=`<div class="card"><h4>Side by side</h4><div style="overflow:auto"><table class="cmp"><tr><th></th>${d.runs.map(r=>`<th>${esc(r.title)}</th>`).join('')}</tr>${d.keys.map(k=>`<tr><td style="color:var(--mut)">${esc(k)}</td>${d.runs.map(r=>`<td>${r.metrics[k]==null?'-':esc(typeof r.metrics[k]==='object'?JSON.stringify(r.metrics[k]):String(r.metrics[k]))}</td>`).join('')}</tr>`).join('')}</table></div>${d.runs.some(r=>r.series&&r.series.length)?'<h4 style="margin-top:12px">Overlay</h4>'+chart(d.runs.filter(r=>r.series&&r.series.length).map(r=>({...r.series[0],name:r.title})),'','',560,250):''}</div>`}
async function openSaved(id){const r=await api('/api/library/'+id);if(!r.payload)return;const p=r.payload;const t={q:r.title,steps:[],kind:r.kind==='research'?'research':r.kind==='circuit'?'circuit':'experiment',badge:'Agent',done:true,runId:r.id,final:Object.assign({run_id:r.id},p)};if(r.kind==='experiment'){t.final={experiments:[],...p,answer:p.summary?'Experiment result (computed by simulation): '+JSON.stringify(p.summary):'',run_id:r.id}}
 if(r.kind==='optimize'){const fr=p.frames||[];t.final={circuit:p.optimized,before_circuit:fr[0]&&fr[0].circuit,stats:p.after_stats||{gates:p.optimized.gates.length,depth:p.after.depth,cnot_count:p.after.cx},before_stats:{depth:p.before.depth,cnot_count:p.before.cx,swaps:0},after_stats:{depth:p.after.depth,cnot_count:p.after.cx,swaps:0},hardware:'all',bloch:[],probs:null,answer:`CNOT count ${p.before.cx} to ${p.after.cx}. Equivalent to the original: ${p.equivalent?'yes':'NO'} (fidelity ${p.fidelity}).`,run_id:r.id}}
 turns=[t];cur=t;tab=null;cid=null;view_ba='after';$('#ttitle').textContent=r.title.slice(0,46);show('work');renderThread();renderPanel()}

/* ================= library / reports ================= */
async function loadLib(){concepts=await api('/api/concepts');renderLib();concepts.filter(c=>c.source==='unchecked').forEach(async c=>{try{const j=await api(`/api/concepts/${c.id}/verify`,'POST');c.source=j.source;renderLib()}catch(e){}})}
const SRC={verified:['ok','Verified'],partial:['amber','Partly verified'],needs_source:['amber','Needs source'],unchecked:['gray','Checking...']};
function renderLib(){const q=$('#lsearch').value.toLowerCase();let L=concepts.filter(c=>(c.name+c.field+c.key_papers.join(' ')).toLowerCase().includes(q));if(libf==='needs')L=L.filter(c=>c.source!=='verified');if(libf==='repro')L=L.filter(c=>c.experiment);
 if(!selC&&L.length)selC=L[0].id;
 $('#ltb').innerHTML=L.map(c=>`<tr class="r ${selC===c.id?'on':''}" onclick="selC='${c.id}';renderLib()"><td><b>${esc(c.name)}</b></td><td><span class="tg ${esc(c.field)}">${esc(c.field)}</span></td><td>${c.key_papers.map(esc).join('<br>')||'<span style="color:var(--mut)">none yet</span>'}</td><td><span class="tg ${SRC[c.source][0]}">${SRC[c.source][1]}</span></td><td><span class="tg ${c.understanding==='Mastered'?'ok':c.understanding==='Learning'?'amber':'gray'}" style="cursor:pointer" onclick="event.stopPropagation();cycle('${c.id}')">${esc(c.understanding)}</span></td><td>${c.experiment?`<button class="btn sm" onclick="event.stopPropagation();reproduceC('${c.id}')">Reproduce</button>`:''}</td></tr>`).join('')||'<tr><td colspan=6 class="empty">No concepts match.</td></tr>';
 const c=concepts.find(x=>x.id===selC);$('#ldetail').innerHTML=c?`<div class="card" style="flex:1;margin:0"><div style="display:flex;gap:8px;align-items:center;margin-bottom:6px"><b style="font-size:14px">${esc(c.name)}</b><span class="tg ${SRC[c.source][0]}">${SRC[c.source][1]}</span></div><div style="max-width:640px">${esc(c.blurb)}</div></div><div class="card" style="margin:0;width:260px;display:flex;flex-direction:column;gap:8px"><button class="btn pri" ${c.experiment?'':'disabled'} onclick="reproduceC('${c.id}')">Reproduce this experiment</button><button class="btn" onclick="askC('${c.id}')">Ask in chat</button><div style="color:var(--mut);font-size:11.5px">Marked "approximated" unless the paper's full method is reproduced.</div></div>`:''}
$('#lsearch').oninput=renderLib;$$('.ltabs a').forEach(a=>a.onclick=()=>{libf=a.dataset.f;$$('.ltabs a').forEach(x=>x.classList.toggle('on',x===a));renderLib()});
async function cycle(id){const c=concepts.find(x=>x.id===id),o=['To learn','Learning','Mastered'];c.understanding=o[(o.indexOf(c.understanding)+1)%3];renderLib();api(`/api/concepts/${id}/understanding`,'POST',{level:c.understanding}).catch(()=>{})}
function askC(id){const c=concepts.find(x=>x.id===id);newChat();startChat(`Explain ${c.name} with the key papers and the maths, and show a small simulation if one applies.`,'research')}
async function reproduceC(id){const c=concepts.find(x=>x.id===id);try{const e=await api('/api/experiment','POST',{kind:c.experiment,params:{}});
 const t={q:'Reproduce: '+c.name,steps:[{key:'sim',title:'Simulate',detail:`${e.kind}: ${JSON.stringify(e.summary).slice(0,90)}`,time:0}],kind:'experiment',badge:'Agent',done:true,runId:e.run_id,final:Object.assign({answer:`Small-scale simulation of ${c.name}. Marked approximated: it uses a reduced setup, not the paper's full method.`,run_id:e.run_id},e)};turns=[t];cur=t;tab='results';cid=null;$('#ttitle').textContent=t.q;show('work');renderThread();renderPanel()}catch(err){toast(err.message)}}
function addCard(){const n=prompt('Concept name');if(!n)return;const f=prompt('Field (for example Variational)','General')||'General';api('/api/concepts','POST',{name:n,field:f}).then(()=>loadLib())}
async function loadReports(){const l=(await api('/api/library')).filter(x=>x.kind==='research');$('#replist').innerHTML=l.length?l.map(x=>`<div class="card" style="display:flex;align-items:center;gap:10px"><span style="flex:1;cursor:pointer" onclick="openSaved('${x.id}')"><b>${esc(x.title)}</b><br><small style="color:var(--mut)">${new Date(x.created*1000).toLocaleString()}</small></span><a class="btn sm" href="/api/library/${x.id}/report.pdf">PDF</a><a class="btn sm" href="/api/library/${x.id}/notebook" download>Notebook</a></div>`).join(''):'<div class="empty">Reports from your research runs appear here.</div>'}

/* ================= account ================= */
async function refreshMe(){try{ME=await api('/api/me')}catch(e){ME=ME||{user:null,usage:{today:{tokens:0}},limit:0}}paintAcct()}
function paintAcct(){const u=ME&&ME.user;$('#av').textContent=u?(u.name||u.email)[0].toUpperCase():'G';$('#an').textContent=u?(u.name||u.email.split('@')[0]):'Guest';
 const used=ME?ME.usage.today.tokens:0,lim=ME?ME.limit:0;$('#as').textContent=u?`${fmtN(used)} tokens today`:'Sign in to keep your work'}
const fmtN=n=>n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?(n/1e3).toFixed(n>=1e4?0:1)+'k':String(n);
function toggleAcct(ev){ev.stopPropagation();if($('.pop')){closeMenus();return}const u=ME&&ME.user,p=document.createElement('div');p.className='pop';
 const used=ME?ME.usage.today.tokens:0,lim=ME?ME.limit:1;
 p.innerHTML=(u?`<div style="padding:7px 9px"><b>${esc(u.name||'Account')}</b><div style="color:var(--mut);font-size:12px">${esc(u.email)}</div></div>`:`<div class="row" onclick="openAuth('login')">Sign in</div><div class="row" onclick="openAuth('signup')">Create account</div><hr>`)+
  `<div style="padding:2px 9px 6px"><div style="display:flex;justify-content:space-between;font-size:12px;color:var(--mut)"><span>Tokens today</span><span>${fmtN(used)} / ${fmtN(lim)}</span></div><div class="meter"><i style="width:${Math.min(100,used/lim*100)}%"></i></div></div><hr>`+
  (u?`<div class="row" onclick="goAcct('profile')">Profile</div>`:'')+`<div class="row" onclick="goAcct('settings')">Settings</div><div class="row" onclick="goAcct('usage')">Usage</div>`+(u?`<hr><div class="row" onclick="logout()">Log out</div>`:'');
 document.body.appendChild(p)}
let acctTab='profile';
function goAcct(t){closeMenus();acctTab=t;show('acct')}
$$('#acctseg button').forEach(b=>b.onclick=()=>{acctTab=b.dataset.a;renderAcct()});
function renderAcct(){const u=ME&&ME.user;if(!u&&acctTab==='profile')acctTab='settings';$$('#acctseg button').forEach(b=>{b.classList.toggle('on',b.dataset.a===acctTab);if(b.dataset.a==='profile')b.style.display=u?'':'none'});const box=$('#acctbody');
 if(acctTab==='profile'){box.innerHTML=`<div class="card"><h4>Profile</h4><label class="field"><span>Name</span><input id="pf-name" value="${esc(u.name||'')}"></label><label class="field"><span>Email</span><input value="${esc(u.email)}" disabled></label><div style="margin-top:12px"><button class="btn pri" onclick="saveProfile()">Save</button></div></div>
  <div class="card"><h4>Change password</h4><label class="field"><span>Current password</span><input id="pf-old" type="password" autocomplete="current-password"></label><label class="field"><span>New password (8+ characters)</span><input id="pf-new" type="password" autocomplete="new-password"></label><div style="margin-top:12px"><button class="btn" onclick="savePw()">Update password</button></div></div>`}
 else if(acctTab==='settings'){box.innerHTML=`<div class="card"><h4>Appearance</h4><div class="togg" id="thm"><button data-t="light" class="${PREF.theme==='light'?'on':''}">Light</button><button data-t="dark" class="${PREF.theme==='dark'?'on':''}">Dark</button></div></div>
  <div class="card"><h4>Default depth</h4><div class="togg" id="spd">${SPEEDS.map(s=>`<button data-v="${s[0]}" class="${PREF.speed===s[0]?'on':''}">${s[1]}</button>`).join('')}</div><div style="color:var(--mut);font-size:12px;margin-top:8px">Auto lets the agent pick. Deep checks more sources and verifies more, and takes longer.</div></div>
  <div class="card"><h4>Agent mode</h4><div class="togg" id="agm"><button data-v="0" class="${!PREF.agentMode?'on':''}">Off</button><button data-v="1" class="${PREF.agentMode?'on':''}">On</button></div><div style="color:var(--mut);font-size:12px;margin-top:8px">Off: a plain message is a quick conversational answer; agents run only for slash commands such as /agent, /research, /orchestrate. On: every question starts the full agent.</div></div>
   <div class="card"><h4>Agent steps</h4><div class="togg" id="stp"><button data-v="1" class="${PREF.steps?'on':''}">Show</button><button data-v="0" class="${!PREF.steps?'on':''}">Hide</button></div></div>${u?'':`<div class="card" style="color:var(--mut)">Sign in to sync these settings and keep chats across devices. <a href="#" onclick="openAuth('login');return false">Sign in</a></div>`}`;
  $$('#thm button').forEach(b=>b.onclick=()=>{setTheme(b.dataset.t);renderAcct()});$$('#spd button').forEach(b=>b.onclick=()=>{PREF.speed=b.dataset.v;savePref();$$('[data-speed]').forEach(e=>e.innerHTML=speedName()+' '+ICON.chev);renderAcct()});$$('#stp button').forEach(b=>b.onclick=()=>{PREF.steps=b.dataset.v==='1';savePref();renderAcct()});$$('#agm button').forEach(b=>b.onclick=()=>{PREF.agentMode=b.dataset.v==='1';savePref();renderAcct()})}
 else{refreshMe().then(()=>{const us=ME.usage,t=us.today,lim=ME.limit,days=(us.days||[]).slice(-14),mx=Math.max(1,...days.map(d=>d.tokens||0));
  box.innerHTML=`<div class="card"><h4>Today</h4><div class="g3"><div class="tile"><small>Tokens (est.)</small><b>${fmtN(t.tokens)}</b></div><div class="tile"><small>Model calls</small><b>${t.calls}</b></div><div class="tile"><small>Runs</small><b>${t.runs}</b></div></div><div class="meter" style="height:7px;margin-top:12px"><i style="width:${Math.min(100,t.tokens/lim*100)}%"></i></div><div style="color:var(--mut);font-size:12px">${fmtN(t.tokens)} of ${fmtN(lim)} daily allowance${ME.user?'':' (guests get a smaller allowance)'}. Resets each day.</div></div>
  <div class="card"><h4>Last 14 days</h4>${days.length?`<div class="bars" style="height:170px">${days.map(d=>`<div style="justify-content:flex-end"><em>${fmtN(d.tokens||0)}</em><i class="top" style="height:${Math.max(3,(d.tokens||0)/mx*120)}px"></i><span>${String(d.day||'').slice(5)}</span></div>`).join('')}</div>`:'<div class="empty">No usage yet.</div>'}<div style="color:var(--mut);font-size:12px;margin-top:8px">Tokens are estimated from text length, so treat them as approximate. All time: ${fmtN(us.total_tokens||0)}.</div></div>`})}}
async function saveProfile(){try{ME=await api('/api/me','PATCH',{name:$('#pf-name').value});paintAcct();toast('Saved')}catch(e){toast(e.message)}}
async function savePw(){try{await api('/api/me','PATCH',{password:$('#pf-new').value,old_password:$('#pf-old').value});$('#pf-old').value=$('#pf-new').value='';toast('Password updated')}catch(e){toast(e.message)}}
function openAuth(m){closeMenus();const up=m==='signup';$('#authc').innerHTML=`<h3>${up?'Create your account':'Welcome back'}</h3><p>${up?'Keep your chats, reports and settings.':'Sign in to continue.'}</p>
 ${up?'<label class="field"><span>Name</span><input id="au-name" autocomplete="name"></label>':''}<label class="field"><span>Email</span><input id="au-email" type="email" autocomplete="email"></label><label class="field"><span>Password${up?' (8+ characters)':''}</span><span style="position:relative;display:block"><input id="au-pw" type="password" style="width:100%;padding-right:62px" autocomplete="${up?'new-password':'current-password'}"><a href="#" id="au-eye" style="position:absolute;right:10px;top:50%;transform:translateY(-50%);font-size:12px;color:var(--mut);text-decoration:none" onclick="const i=$('#au-pw');i.type=i.type==='password'?'text':'password';this.textContent=i.type==='password'?'Show':'Hide';return false">Show</a></span></label>
 <div id="au-err" style="color:var(--bad);font-size:12.5px;min-height:18px;margin-top:8px"></div><button class="btn pri" id="au-go" style="width:100%;padding:9px" onclick="doAuth('${m}')">${up?'Create account':'Sign in'}</button>
 <div style="text-align:center;margin-top:12px;color:var(--mut)">${up?'Have an account?':'New here?'} <a href="#" onclick="openAuth('${up?'login':'signup'}');return false">${up?'Sign in':'Create one'}</a></div>`;
 $('#authm').classList.add('on');setTimeout(()=>$('#au-email').focus(),50);$('#authc').onkeydown=e=>{if(e.key==='Enter')doAuth(m)}}
function closeAuth(){$('#authm').classList.remove('on')}
async function doAuth(m){const em=$('#au-email').value.trim(),pw=$('#au-pw').value,nm=$('#au-name')?$('#au-name').value.trim():'',err=$('#au-err'),go=$('#au-go');err.textContent='';
 if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(em)){err.textContent='Enter a valid email address.';$('#au-email').focus();return}
 if(m==='signup'&&pw.length<8){err.textContent='Password must be at least 8 characters.';$('#au-pw').focus();return}
 if(!pw){err.textContent='Enter your password.';$('#au-pw').focus();return}
 const label=go.textContent;go.disabled=true;go.textContent=m==='signup'?'Creating account...':'Signing in...';
 try{await api('/api/auth/'+m,'POST',{email:em,password:pw,name:nm});closeAuth();await refreshMe();applyUserPrefs();sideList();toast(m==='signup'?'Account created. Welcome!':'Signed in')}
 catch(e){err.textContent=e.message;go.disabled=false;go.textContent=label}}
async function logout(){closeMenus();await api('/api/auth/logout','POST',{}).catch(()=>{});await refreshMe();sideList();if(view==='acct')show('home');toast('Signed out')}
function applyUserPrefs(){const s=ME&&ME.user&&ME.user.settings;if(s){if(s.theme)setTheme(s.theme,false);if(s.speed!==undefined)PREF.speed=s.speed;localStorage.setItem('qr_pref',JSON.stringify(PREF));$$('[data-speed]').forEach(e=>e.innerHTML=speedName()+' '+ICON.chev)}}

/* ================= paper review (claim ledger + revised paper) ================= */
let REV={lib:'arxiv',libs:null,res:null,busy:false,err:'',filter:'all'};
const VT={supported:['ok','Supported'],partially_supported:['amber','Partly supported'],contradicted:['bad','Contradicted'],unverifiable:['gray','Unverifiable'],needs_source:['gray','Needs source']};
const INT={verified:'Citation verified',misused:'Citation misused',not_found:'Reference not found',unchecked:'Citation unchecked',no_citation:'No citation'};
async function renderRev(){const box=$('#revbody');if(!REV.libs){try{REV.libs=(await api('/api/review/libraries')).libraries}catch(e){REV.libs=[]}}
 const r=REV.res;const last=lastRows();const libs=[...REV.libs,{id:'auto',name:"Search for this paper's topic (slower, finds related papers)"},...(last?[{id:'rows',name:`The ${last.length} papers from my last research answer`}]:[])];
 let h=`<p style="color:var(--mut);margin-top:0">Check the claims in a paper against a library of sources. Every verdict comes from fixed rules and shows the exact quote and page, so you can verify it by hand. No model decides a verdict.</p>
 <div class="card"><div style="display:flex;gap:12px;flex-wrap:wrap;align-items:flex-end"><label class="field" style="margin:0;min-width:260px;flex:1"><span>Source library</span><select onchange="REV.lib=this.value">${libs.map(l=>`<option value="${l.id}" ${REV.lib===l.id?'selected':''}>${esc(l.name)}</option>`).join('')}</select></label>
 <label class="btn pri" style="cursor:pointer">Upload paper<input type="file" hidden accept=".pdf,.txt,.md" onchange="revUpload(this.files[0]);this.value=''"></label><button class="btn" onclick="revSample('real')">Try a sample paper</button></div>
 <div style="color:var(--mut);font-size:12px;margin-top:8px">PDF (text-based), .txt or .md. ${REV.lib==='auto'?'Searches arXiv and the web for papers on the same topic, then checks every claim against them.':REV.lib==='rows'?'Uses the papers the agent retrieved in your latest research answer.':REV.lib==='demo'?'The demo library holds synthetic placeholder sources, only for showing the format.':'Evidence comes from abstracts of the real papers in the library.'}</div></div>`;
 if(REV.busy)h+='<div class="card"><div class="skel"></div><div class="skel" style="width:70%"></div><div class="skel" style="width:85%"></div></div>';
 if(REV.err)h+=`<div class="errbox">${esc(REV.err)}</div>`;
 if(r&&!REV.busy){const c=r.counts,tot=r.findings.length,f=REV.filter;
  h+=`<div class="card"><div class="hh"><h4 style="margin:0">${esc(r.title)}</h4><span>report ${esc(r.report_id.split('-')[0])} · ${r.coverage.claims} claims</span></div>
  <div class="chips" style="margin:0 0 10px">${Object.entries(VT).map(([k,v])=>`<a class="chip" onclick="REV.filter='${k}';renderRev()" style="${f===k?'background:var(--soft2)':''}"><span class="tg ${v[0]}">${c[k]||0}</span> ${v[1]}</a>`).join('')}<a class="chip" onclick="REV.filter='all';renderRev()" style="${f==='all'?'background:var(--soft2)':''}">All ${tot}</a></div>
  <div style="color:var(--mut);font-size:12.5px">Citations: ${Object.entries(r.integrity).filter(([,n])=>n).map(([k,n])=>`${n} ${(INT[k]||k).toLowerCase()}`).join(', ')}. ${r.coverage.referencesResolved}/${r.coverage.references} references matched to the library.${r.synthetic_library?' <b>Synthetic demo library.</b>':''}</div>
  <div style="display:flex;gap:8px;margin-top:12px"><a class="btn pri sm" href="/api/review/${r.report_id}/paper.pdf" target="_blank">Revised paper (PDF)</a><a class="btn sm" href="/api/review/${r.report_id}/review.html" target="_blank">Full review (HTML)</a></div></div>
  ${r.warnings.length?`<div class="card" style="color:var(--warn)">${r.warnings.map(esc).join('<br>')}</div>`:''}
  ${r.findings.filter(x=>f==='all'||x.verdict===f).map(x=>{const v=VT[x.verdict]||['gray',x.verdict];return `<div class="vrow"><div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap"><span class="tg ${v[0]}">${v[1]}</span><span class="tg gray">${esc(INT[x.integrity]||x.integrity)}</span><small style="display:inline">p.${x.page} · ${esc(x.section)}</small></div><div class="q">${esc(x.text)}</div>${x.reason?`<small>${esc(x.reason)}</small>`:''}${x.fix?`<small style="margin-top:3px"><b>Suggested fix:</b> ${esc(x.fix)}</small>`:''}${x.evidence.map(e=>`<blockquote>&ldquo;${esc(e.quote)}&rdquo;<br><small>${esc(e.source)} · p.${e.page} · ${esc(e.tier.replace('_',' '))}</small></blockquote>`).join('')}</div>`}).join('')}`}
 else if(!REV.busy&&!REV.err)h+='<div class="card empty">Upload a paper or try the sample to see its claim ledger.</div>';
 box.innerHTML=h}
async function revRun(fd){REV.busy=true;REV.err='';renderRev();try{fd.append('library',REV.lib);if(REV.lib==='rows')fd.append('rows',JSON.stringify(lastRows()||[]));const r=await fetch('/api/review',{method:'POST',body:fd});const j=await r.json();if(!r.ok)throw new Error(j.error||'Review failed');REV.res=j;REV.filter='all'}catch(e){REV.err=e.message}REV.busy=false;renderRev()}
function lastRows(){if(EMBED&&window.parent!==window&&window.parent.lastRows)return window.parent.lastRows();for(let i=turns.length-1;i>=0;i--){const f=turns[i].final;if(f&&f.lib_rows&&f.lib_rows.length)return f.lib_rows}return null}
function revUpload(f){if(!f)return;const fd=new FormData();fd.append('paper',f);revRun(fd)}
function revSample(s){const fd=new FormData();fd.append('sample',s);revRun(fd)}

/* ================= guided tour ================= */
const TOURDONE={};
const TOURACT=[()=>startChat('How does Grover search achieve a quadratic speedup?','research'),()=>tourGrover(),()=>advantage('grover'),()=>{show('rev');revSample('real')}];
async function tourGo(i){if(busy){stopRun();await new Promise(r=>setTimeout(r,250));busy=false;setBusy()}TOURDONE[i]=true;toast(['Asking the question. A cached run replays in seconds; a new one takes 20 to 30 s.','Opening the Grover circuit','Running the scaling experiment','Reviewing the sample paper'][i]);try{await TOURACT[i]()}catch(e){toast(e.message||'Something went wrong')}}
function renderDemo(){const steps=[
 ['1','Ask a research question','The agent plans, searches arXiv and the web, extracts quote-checked notes, explains the maths with numeric checks, and verifies every citation. It then checks its own answer against the papers it retrieved.',"Ask: how does Grover search achieve a quadratic speedup?","startChat('How does Grover search achieve a quadratic speedup?','research')"],
 ['2','Reproduce it in the simulator','Open the Grover circuit it reasoned about. Rotate it in 3D, look at the Bloch spheres, and route it onto a linear chip with Qiskit.','Open the Grover circuit',"tourGrover()"],
 ['3','See the quantum advantage','Measure Grover against classical search for 2 to 8 qubits. The fitted scaling exponents come from simulation, not from a model.','Run the scaling experiment',"advantage('grover')"],
 ['4','Review a paper draft','Check every claim in a draft against a source library with fixed rules. Each verdict shows the quote and page, and you can export a revised paper.','Review the sample paper',"show('rev');revSample('real')"]];
 $('#demobody').innerHTML=`<p style="color:var(--mut);margin-top:0">One question taken from literature to simulation to review. Each step runs the real system, so the first run can take 20 to 30 seconds.</p>`+steps.map(s=>`<div class="card" style="display:flex;gap:14px;align-items:flex-start"><div class="av" style="margin-top:2px">${s[0]}</div><div style="flex:1"><b>${s[1]}</b><div style="color:var(--mut);margin:3px 0 10px">${s[2]}</div><button class="btn pri sm" id="tb${s[0]}" onclick="tourGo(${+s[0]-1})">${(TOURDONE[+s[0]-1]?'✓ ':'')+s[3]}</button></div></div>`).join('')}
async function tourGrover(){try{const e=await api('/api/experiment','POST',{kind:'grover_curve',params:{n:3,marked:'101'}});SIM.rtab='3d';loadCircuit(e.circuit)}catch(err){toast(err.message)}}

/* ================= boot ================= */
const EMBED=new URLSearchParams(location.search).get('embed');
if(EMBED){document.body.classList.add('embed');window.addEventListener('load',()=>{show(EMBED==='rev'?'rev':'sim');const m=location.hash.match(/c=([^&]+)/);if(m&&EMBED==='sim'){try{loadCircuit(JSON.parse(atob(decodeURIComponent(m[1]))))}catch(e){console.error(e)}}})}
setTheme(PREF.theme,false);mountComposers();setBusy();
refreshMe().then(applyUserPrefs);sideList();
