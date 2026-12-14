/* Simulator tab: drag-and-drop circuit builder, 3D circuit and Bloch spheres, Qiskit routing lab, tutorials, optimizer. */
let SIM={n:3,gates:[],shots:1024,noise:0,readout:0,g:'h',theta:'1.5708',pend:null,mode:'build',rtab:'3d',res:null,err:'',lab:null,laberr:'',tut:null,tstep:0,opt:null,demos:null,optres:null,tlist:null,prompt:''};
const G1=['h','x','y','z','s','t','rx','ry','rz'],G2=['cx','cz','swap'],ROT=['rx','ry','rz'];
const GLAB={cx:'CX',cz:'CZ',swap:'SWAP'};
const PRESETS={Bell:{n:2,gates:[{g:'h',q:[0]},{g:'cx',q:[0,1]}]},GHZ:{n:3,gates:[{g:'h',q:[0]},{g:'cx',q:[0,1]},{g:'cx',q:[1,2]}]},'Far CNOT':{n:3,gates:[{g:'h',q:[0]},{g:'cx',q:[0,2]}]},Superposition:{n:3,gates:[{g:'h',q:[0]},{g:'h',q:[1]},{g:'h',q:[2]}]}};
function setSim(m){SIM.mode=m;renderSim()}
$$('#simseg button').forEach(b=>b.onclick=()=>setSim(b.dataset.s));
function renderSim(){$$('#simseg button').forEach(b=>b.classList.toggle('on',b.dataset.s===SIM.mode));const box=$('#simbody');
 if(SIM.mode==='build')simBuild(box);else if(SIM.mode==='desc')simDesc(box);else if(SIM.mode==='tut')simTut(box);else simOpt(box)}
/* ---- helpers: columns, ordering ---- */
function place(gs){let col=0;const last=Array(SIM.n).fill(-1);return gs.map(g=>{const lo=Math.min(...g.q),hi=Math.max(...g.q);let c=0;for(let i=lo;i<=hi;i++)c=Math.max(c,last[i]+1);for(let i=lo;i<=hi;i++)last[i]=c;return {...g,col:c}})}
function ordered(){return SIM.gates.map((g,i)=>({g,i})).sort((a,b)=>(a.g.col-b.g.col)||(a.i-b.i)).map(x=>{const o={g:x.g.g,q:x.g.q};if(x.g.theta!==undefined)o.theta=x.g.theta;return o})}
function loadCircuit(c){if(!EMBED&&view==='work'&&turns.length){openArtifact('sim',c);return}SIM.n=Math.max(1,Math.min(8,c.n));SIM.gates=place(c.gates.map(g=>({...g,q:[...g.q]})));SIM.mode='build';SIM.pend=null;SIM.lab=null;show('sim');doSim()}
function occupied(q,col,skip){return SIM.gates.some((g,i)=>i!==skip&&g.col===col&&q>=Math.min(...g.q)&&q<=Math.max(...g.q))}
/* ---- build ---- */
let simT=0;const simRun=()=>{clearTimeout(simT);simT=setTimeout(doSim,160)};
function cellHTML(q,c){const hit=SIM.gates.findIndex(g=>g.col===c&&g.q.includes(q)),pend=SIM.pend&&SIM.pend.col===c&&SIM.pend.q===q;let inner='',cls='cell';
 if(hit>=0){const g=SIM.gates[hit],ctrl=g.q.length>1&&g.q[0]===q;cls+=' has';inner=g.q.length===1?`<b class="gt" style="--gc:${G3[g.g]||'#557a70'}">${g.g.toUpperCase()}${g.theta!==undefined?`<i>${(+g.theta).toFixed(2)}</i>`:''}</b>`:(ctrl?'<b class="dot"></b>':g.g==='cx'?'<b class="tgt">+</b>':g.g==='cz'?'<b class="dot"></b>':'<b class="sw">&times;</b>')}
 else if(pend)inner='<b class="dot pend"></b>';
 else{const sp=SIM.gates.find(g=>g.col===c&&g.q.length>1&&q>Math.min(...g.q)&&q<Math.max(...g.q));if(sp)cls+=' mid'}
 return `<td class="${cls}" data-q="${q}" data-c="${c}" ondragover="event.preventDefault();this.classList.add('over')" ondragleave="this.classList.remove('over')" ondrop="dropGate(event,${q},${c})" onclick="clickCell(${q},${c})">${inner}</td>`}
function gridHTML(){const cols=Math.max(9,Math.max(-1,...SIM.gates.map(g=>g.col))+3);let h='<table class="wires">';
 for(let q=0;q<SIM.n;q++){h+=`<tr><th>q${q}</th>`;for(let c=0;c<cols;c++)h+=cellHTML(q,c);h+='</tr>'}return h+'</table>'}
function simBuild(box){const rot=ROT.includes(SIM.g);
 box.innerHTML=`<div class="simtop"><div class="card" style="margin:0"><div class="hh"><h4 style="margin:0">Circuit builder</h4><span>${Object.keys(PRESETS).map(p=>`<a class="chip" onclick="simPreset('${p}')">${p}</a>`).join(' ')}</span></div>
  <div class="shelf"><span class="lab">Gates</span>${G1.concat(G2).map(g=>`<b class="gchip ${SIM.g===g?'on':''}" draggable="true" style="--gc:${G3[g]||'#557a70'}" ondragstart="event.dataTransfer.setData('text/plain','${g}');SIM.g='${g}'" onclick="SIM.g='${g}';SIM.pend=null;simBuild($('#simbody'));paintSim()">${g.toUpperCase()}</b>`).join('')}
   ${rot?`<label class="angle">angle <input value="${SIM.theta}" oninput="SIM.theta=this.value" size="6"> rad</label>`:''}<span class="sp"></span>
   <label class="angle">qubits <input type="number" min="1" max="8" value="${SIM.n}" onchange="simN(+this.value)" style="width:48px"></label><button class="btn sm" onclick="SIM.gates=[];SIM.pend=null;SIM.lab=null;simBuild($('#simbody'));doSim()">Clear</button></div>
  <div class="hintline">${SIM.pend?`Click the target wire in this column for ${SIM.pend.g.toUpperCase()}.`:'Drag a gate onto a wire, or select one and click a cell. Click a placed gate to remove it. Two-qubit gates: place the control, then click the target.'}</div>
  <div class="gridwrap">${gridHTML()}</div>
  <div class="runset"><label>Shots <b>${SIM.shots}</b><input type="range" min="100" max="8000" step="100" value="${SIM.shots}" oninput="SIM.shots=+this.value;this.parentElement.firstElementChild.textContent=this.value;simRun()"></label><label>Gate noise <b>${SIM.noise}</b><input type="range" min="0" max="0.1" step="0.005" value="${SIM.noise}" oninput="SIM.noise=+this.value;this.parentElement.firstElementChild.textContent=this.value;simRun()"></label><label>Readout error <b>${SIM.readout}</b><input type="range" min="0" max="0.1" step="0.005" value="${SIM.readout}" oninput="SIM.readout=+this.value;this.parentElement.firstElementChild.textContent=this.value;simRun()"></label></div></div></div>
  <div class="rtabs" id="rtabs">${[['3d','3D circuit'],['bloch','Bloch spheres'],['results','Results'],['lab','Qiskit lab'],['code','Code']].map(([k,t])=>`<a data-r="${k}" class="${SIM.rtab===k?'on':''}">${t}</a>`).join('')}</div><div id="simout" class="simout"></div>`;
 $$('#rtabs a').forEach(a=>a.onclick=()=>{SIM.rtab=a.dataset.r;$$('#rtabs a').forEach(x=>x.classList.toggle('on',x===a));paintSim()});paintSim()}
function dropGate(e,q,c){e.preventDefault();e.currentTarget.classList.remove('over');const g=e.dataTransfer.getData('text/plain')||SIM.g;SIM.g=g;put(q,c)}
function clickCell(q,c){const hit=SIM.gates.findIndex(g=>g.col===c&&g.q.includes(q));
 if(SIM.pend&&SIM.pend.col===c){if(q===SIM.pend.q){SIM.pend=null;return simBuild($('#simbody'))}if(occupied(q,c)){toast('That wire is busy in this column');return}
  const p=SIM.pend;const lo=Math.min(p.q,q),hi=Math.max(p.q,q);for(let i=lo+1;i<hi;i++)if(occupied(i,c)){toast('A gate sits between those wires');return}
  SIM.gates.push({g:p.g,q:[p.q,q],col:c});SIM.pend=null;SIM.lab=null;simBuild($('#simbody'));doSim();return}
 if(hit>=0){SIM.gates.splice(hit,1);SIM.pend=null;SIM.lab=null;simBuild($('#simbody'));doSim();return}put(q,c)}
function put(q,c){if(occupied(q,c)){toast('That cell is taken');return}const g=SIM.g;
 if(G2.includes(g)){if(SIM.n<2){toast('Two-qubit gates need at least 2 qubits');return}SIM.pend={g,q,col:c};simBuild($('#simbody'));return}
 const o={g,q:[q],col:c};if(ROT.includes(g)){const v=parseFloat(SIM.theta);if(isNaN(v)){toast('Angle must be a number');return}o.theta=v}
 SIM.gates.push(o);SIM.lab=null;simBuild($('#simbody'));doSim()}
function simN(n){n=Math.max(1,Math.min(8,n||1));SIM.n=n;SIM.gates=SIM.gates.filter(g=>g.q.every(x=>x<n));SIM.pend=null;SIM.lab=null;simBuild($('#simbody'));doSim()}
function simPreset(p){SIM.n=PRESETS[p].n;SIM.gates=place(JSON.parse(JSON.stringify(PRESETS[p].gates)));SIM.pend=null;SIM.lab=null;simBuild($('#simbody'));doSim()}
async function doSim(){if(!SIM.gates.length){SIM.res=null;SIM.err='';paintSim();return}
 try{SIM.res=await api('/api/simulate','POST',{circuit:{n:SIM.n,gates:ordered()},shots:SIM.shots,noise:SIM.noise,readout:SIM.readout});SIM.err=''}catch(e){SIM.err=e.message;SIM.res=null}paintSim()}
function seq3(){return ordered().map(g=>({gate:g.g,qubits:g.q,params:g.theta!==undefined?[g.theta]:[]}))}
function paintSim(){const o=$('#simout');if(!o)return;if(SIM.err){o.innerHTML=`<div class="errbox">${esc(SIM.err)}</div>`;return}const r=SIM.res,t=SIM.rtab;
 if(!r){o.innerHTML='<div class="card empty">Place gates on the wires above. The 3D circuit, Bloch spheres, counts and code update live.</div>';return}
 if(t==='3d'){o.innerHTML=`<div class="card"><div class="hh"><h4 style="margin:0">3D circuit model</h4><span>drag to rotate · scroll to zoom · depth ${r.stats.depth} · CNOT ${r.stats.cnot_count}</span></div><div id="p3d" style="min-height:360px"><div class="skel"></div></div></div><div class="card">${circuitSVG(r.circuit)}</div>`;
  circuit3D($('#p3d'),SIM.n,seq3()).catch(e=>{$('#p3d').innerHTML=`<div class="errbox">${esc(e.message)}</div>`})}
 else if(t==='bloch'){o.innerHTML=`<div class="g3">${r.bloch.map((v,i)=>`<div class="card" style="margin:0"><div class="hh"><h4 style="margin:0">Qubit q${i}</h4><span>${Math.hypot(...v)<.999?'entangled or mixed':'pure'}</span></div><div id="pb${i}" style="min-height:260px"></div></div>`).join('')}</div><div style="color:var(--mut);font-size:12px;margin-top:8px">A vector shorter than the sphere's radius means the qubit is entangled with others, so it has no single pure state.</div>`;
  loadPlotly().then(()=>r.bloch.forEach((v,i)=>bloch3D($('#pb'+i),v,i))).catch(e=>{o.innerHTML=`<div class="errbox">${esc(e.message)}</div>`})}
 else if(t==='results'){const pr=Object.entries(r.probs).sort((a,b)=>b[1]-a[1]).slice(0,12),tot=Object.values(r.counts).reduce((a,b)=>a+b,0);
  o.innerHTML=`<div class="g2" style="grid-template-columns:1fr 1fr"><div class="card"><div class="hh"><h4 style="margin:0">Measurement counts</h4><span>${tot} shots</span></div>${bars(r.counts,SIM.n)}</div>
  <div class="card"><h4>Exact probabilities</h4>${pr.map(([k,v])=>`<div style="display:flex;gap:10px;align-items:center;margin:3px 0"><span class="mono" style="width:60px">|${k}&gt;</span><span style="flex:1;height:10px;background:var(--soft2);border-radius:3px"><span style="display:block;height:10px;width:${v*100}%;background:var(--blue);border-radius:3px;transition:width .5s"></span></span><span class="mono" style="width:54px;text-align:right">${(v*100).toFixed(1)}%</span></div>`).join('')}</div></div><div style="color:var(--mut);font-size:11.5px">Exact classical simulation. Counts are sampled from the ideal state, with the noise settings applied.</div>`}
 else if(t==='lab'){o.innerHTML=`<div class="card"><div class="hh"><div><h4 style="margin:0">Qiskit lab</h4><small style="color:var(--mut)">Route onto a linear chip, optimize, then run ideal and noisy with Qiskit Aer</small></div><button class="btn pri sm" onclick="runLab()">Route and run</button></div><div id="labout">${SIM.lab?labHTML(SIM.lab):SIM.laberr?`<div class="errbox">${esc(SIM.laberr)}</div>`:'<div style="color:var(--mut);font-size:12.5px">Inserts SWAPs so every two-qubit gate acts on neighbouring qubits, then compares cost before and after.</div>'}</div></div>`;if(SIM.lab)labViz()}
 else{o.innerHTML=`<div class="card"><div class="hh"><h4 style="margin:0">OpenQASM 2</h4><button class="btn sm" onclick="navigator.clipboard.writeText(SIM.res.qasm).then(()=>toast('Copied'))">Copy</button></div><pre class="circ">${esc(r.qasm)}</pre></div>`+(SIM.lab?`<div class="card"><h4>Routed circuit, OpenQASM 3</h4><pre class="circ">${esc(SIM.lab.circuits.refined.openqasm3)}</pre></div><div class="card"><h4>Qiskit Python</h4><pre class="circ">${esc(SIM.lab.circuits.refined.qiskit_python)}</pre></div>`:'<div style="color:var(--mut);font-size:12.5px">Run the Qiskit lab to also get OpenQASM 3 and Qiskit code for the routed circuit.</div>')}}
/* ---- Qiskit lab ---- */
async function runLab(){const o=$('#labout');o.innerHTML='<div class="skel"></div><div class="skel" style="width:70%"></div>';
 try{SIM.lab=await api('/api/lab/run','POST',{circuit:{n:SIM.n,gates:ordered()},shots:SIM.shots,noise:Math.max(SIM.noise,0.01),title:'Simulator circuit'});SIM.laberr=''}catch(e){SIM.lab=null;SIM.laberr=e.message}paintSim()}
function labHTML(r){const a=r.circuits.routed_logical,b=r.circuits.refined,cmp=r.comparison,n=a.qubits,s=r.simulations,links=Math.max(0,n-1);
 const nodes=Array.from({length:n},(_,i)=>`<circle cx="${22+i*52}" cy="22" r="13" fill="var(--tealbg)" stroke="var(--teal)" stroke-width="1.5"/><text x="${22+i*52}" y="26" text-anchor="middle" style="fill:var(--teal);font-weight:600" font-size="11">${i}</text>`+(i?`<line x1="${22+(i-1)*52+13}" x2="${22+i*52-13}" y1="22" y2="22" stroke="var(--teal)" stroke-width="1.5"/>`:'')).join('');
 const stat=(t,x)=>`<div class="card tile" style="margin:0"><small>${t}</small><b>${x}</b></div>`;
 return `<div style="color:var(--mut);font-size:12px;margin:8px 0 4px">Chip: ${esc(r.hardware.name)}, ${links} links. ${cmp.routing_swaps_inserted?`Routing inserted <b>${cmp.routing_swaps_inserted}</b> SWAP${cmp.routing_swaps_inserted>1?'s':''}.`:'Every gate already acts on neighbours, so no SWAPs were needed.'}</div><svg width="${n*52}" height="44">${nodes}</svg>
 <div class="g4" style="margin:10px 0">${stat('SWAPs',a.swap_count+' &rarr; '+b.swap_count)}${stat('CNOT cost',a.cnot_equivalent_count+' &rarr; '+b.cnot_equivalent_count)}${stat('Depth',a.depth+' &rarr; '+b.depth)}${stat('CNOTs saved',cmp.cnot_equivalent_reduction)}</div>
 <div class="g2" style="grid-template-columns:1fr 1fr"><div><small style="color:var(--mut)">Ideal counts</small>${bars(s.refined.ideal_counts,n)}</div><div><small style="color:var(--mut)">Noisy counts (${(s.refined.noise_probability*100).toFixed(1)}% gate error)</small>${bars(s.refined.noisy_counts,n)}</div></div>
 <div style="margin-top:12px"><small style="color:var(--mut)">Routed circuit in 3D</small><div id="lab3d" style="min-height:300px"></div></div>
 <details style="margin-top:8px"><summary style="cursor:pointer;color:var(--mut)">Routed circuit diagram</summary><pre class="circ">${esc(b.circuit_text||'')}</pre></details>
 <div class="hw" style="margin-top:12px"><small style="color:var(--mut)">Other backends</small><div style="display:flex;gap:8px;margin-top:6px;flex-wrap:wrap"><button class="btn sm" onclick="runHw('emulated')">Noisy device emulator</button><button class="btn sm" id="iqmbtn" onclick="runHw('iqm')">IQM Garnet (real hardware)</button></div><div id="hwout" style="margin-top:8px"></div></div>
 <div style="color:var(--mut);font-size:11.5px;margin-top:6px">Noise is a depolarizing + readout model, not measurements from real hardware. Total ${r.timings.total_seconds.toFixed(2)}s.</div>`}
function labViz(){const r=SIM.lab;circuit3D($('#lab3d'),r.circuits.refined.qubits,r.circuits.refined.gate_sequence).catch(()=>{})}
/* ---- describe (agent) ---- */
function simDesc(box){box.innerHTML=`<div class="pad"><p style="color:var(--mut);margin-top:0">Describe a circuit in plain language. The agent plans it, builds it, simulates it, checks noise and depth, and refines it. The result opens in Chat, and you can send it back here to edit.</p>
 <div class="card"><textarea id="descq" rows="3" placeholder="Create a 3-qubit GHZ state optimized for linear hardware connectivity" style="width:100%;border:1px solid var(--line);border-radius:10px;background:var(--panel);padding:10px;outline:0;resize:vertical">${esc(SIM.prompt)}</textarea>
 <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap"><button class="btn pri" onclick="descGo()">Plan, build and simulate</button>${['Prepare a Bell pair and measure it','Build a 3-qubit Grover search for 101','Make a 4-qubit GHZ state for a linear chip'].map(x=>`<a class="chip" onclick="$('#descq').value='${x}'">${x}</a>`).join('')}</div></div></div>`}
function descGo(){const q=$('#descq').value.trim()||$('#descq').placeholder;SIM.prompt=q;newChat();startChat(q,'circuit')}
function openRunInSim(){const f=cur&&cur.final;if(f&&f.circuit)openArtifact('sim',f.circuit)}

/* ---- tutorials ---- */
async function simTut(box){if(!SIM.tlist){box.innerHTML='<div class="pad"><div class="skel"></div><div class="skel" style="width:60%"></div></div>';try{SIM.tlist=await api('/api/tutorials')}catch(e){box.innerHTML=`<div class="pad"><div class="errbox">${esc(e.message)}</div></div>`;return}}
 if(!SIM.tut){box.innerHTML=`<div class="pad"><p style="color:var(--mut);margin-top:0">Step through each idea. The circuit grows one gate at a time and the state updates with it.</p><div class="g3">${SIM.tlist.map(l=>`<div class="sc card" style="margin:0" onclick="openLesson('${l.id}')"><b style="color:var(--teal)">${l.steps} steps</b><span style="font-size:14px;font-weight:600">${esc(l.title)}</span></div>`).join('')}</div></div>`;return}
 const L=SIM.tut,s=L.steps[SIM.tstep],pr=Object.entries(s.probs||{}).filter(x=>x[1]>1e-4).sort((a,b)=>b[1]-a[1]).slice(0,10);
 box.innerHTML=`<div class="pad"><div style="display:flex;align-items:center;gap:10px;margin-bottom:12px"><button class="btn sm" onclick="SIM.tut=null;renderSim()">&larr; Lessons</button><b>${esc(L.title)}</b><span class="sp"></span><span style="color:var(--mut)">Step ${SIM.tstep+1} of ${L.steps.length}</span></div>
 <div class="meter" style="height:4px;margin-bottom:14px"><i style="width:${(SIM.tstep+1)/L.steps.length*100}%"></i></div>
 <div class="card"><h4>${esc(s.title)}</h4><div class="ans">${md(s.text)}</div></div>
 <div class="card"><h4>Circuit so far</h4>${s.circuit.gates.length?circuitSVG(s.circuit):'<div style="color:var(--mut)">No gates yet: every qubit starts in |0&gt;.</div>'}</div>
 <div class="g2" style="grid-template-columns:1fr 1fr"><div class="card"><h4>Measurement probabilities</h4>${pr.map(([k,v])=>`<div style="display:flex;gap:10px;align-items:center;margin:3px 0"><span class="mono" style="width:60px">|${k}&gt;</span><span style="flex:1;height:10px;background:var(--soft2);border-radius:3px"><span style="display:block;height:10px;width:${v*100}%;background:var(--blue);border-radius:3px"></span></span><span class="mono" style="width:54px;text-align:right">${(v*100).toFixed(1)}%</span></div>`).join('')}</div><div class="g3" style="grid-template-columns:repeat(2,1fr)">${(s.bloch||[]).slice(0,4).map(blochCard).join('')}</div></div>
 <div style="display:flex;gap:8px;margin-top:6px"><button class="btn" ${SIM.tstep?'':'disabled'} onclick="SIM.tstep--;renderSim()">Back</button><button class="btn pri" ${SIM.tstep<L.steps.length-1?'':'disabled'} onclick="SIM.tstep++;renderSim()">Next</button><span class="sp"></span><button class="btn" onclick="openInBuilder()">Open in simulator</button></div></div>`}
async function openLesson(id){try{SIM.tut=await api('/api/tutorial/'+id);SIM.tstep=0;renderSim()}catch(e){toast(e.message)}}
function openInBuilder(){const s=SIM.tut.steps[SIM.tstep];loadCircuit(s.circuit)}
/* ---- optimizer ---- */
async function simOpt(box){if(!SIM.demos){box.innerHTML='<div class="pad"><div class="skel"></div></div>';try{SIM.demos=await api('/api/optimize/demos')}catch(e){box.innerHTML=`<div class="pad"><div class="errbox">${esc(e.message)}</div></div>`;return}}
 const names=Object.keys(SIM.demos),r=SIM.optres;
 box.innerHTML=`<div class="pad"><p style="color:var(--mut);margin-top:0">Pick a circuit and the optimizer removes redundant two-qubit gates. Each result is checked by simulating both circuits and comparing the final states.</p>
 <div class="gp" style="margin-bottom:14px">${names.map(n=>`<button class="${SIM.opt===n?'on':''}" onclick="runOpt('${n}')">${n.replace(/_/g,' ')} <span style="opacity:.6">(${SIM.demos[n].cx} CNOT)</span></button>`).join('')}</div>
 ${r&&r.error?`<div class="errbox">${esc(r.error)}</div>`:r?`<div class="g3" style="margin-bottom:12px"><div class="card tile"><small>CNOT count</small><b>${r.before.cx} &rarr; <span class="t" style="color:var(--teal)">${r.after.cx}</span></b></div><div class="card tile"><small>Depth</small><b>${r.before.depth} &rarr; ${r.after.depth}</b></div><div class="card tile"><small>Same final state</small><b style="color:${r.equivalent?'var(--ok)':'var(--bad)'}">${r.equivalent?'Yes':'No'}</b><small>fidelity ${r.fidelity}</small></div></div>
 <div class="card"><h4>Before</h4>${circuitSVG(SIM.demos[SIM.opt].circuit)}</div><div class="card"><h4>After</h4>${circuitSVG(r.optimized)}</div>`:'<div class="card empty">Choose a circuit above.</div>'}</div>`}
async function runOpt(n){SIM.opt=n;SIM.optres=null;simOpt($('#simbody'));try{SIM.optres=await api('/api/optimize','POST',{demo:n})}catch(e){SIM.optres={error:e.message}}simOpt($('#simbody'))}


/* ---- other backends ---- */
async function runHw(b){const o=$('#hwout');if(b==='iqm'){if(!confirm('This submits your circuit to IQM Garnet (20 qubits) through IQM Resonance under your account and uses your credits. Continue?'))return}
 o.innerHTML='<div class="skel"></div>';try{const r=await api('/api/hardware/run','POST',{circuit:{n:SIM.n,gates:ordered()},backend:b,shots:SIM.shots,confirm:b==='iqm'});
  if(r.job_id){o.innerHTML=`<div class="card" style="margin:0">Submitted to ${esc(r.device)}. Job ${esc(r.job_id)} is ${esc(r.status)}. <a class="chip" onclick="pollHw('${r.job_id}')">Check status</a></div>`;return}
  o.innerHTML=`<div class="card" style="margin:0"><small style="color:var(--mut)">${b==='emulated'?'Noisy device emulator (linear coupling, '+esc((r.profile&&r.profile.note)||'')+')':'Result'}</small>${bars(r.counts,SIM.n)}</div>`}catch(e){o.innerHTML=`<div class="errbox">${esc(e.message)}</div>`}}
async function pollHw(id){const o=$('#hwout');try{const r=await api('/api/hardware/job/'+id);o.innerHTML=r.counts?`<div class="card" style="margin:0"><small style="color:var(--mut)">Real device ${esc(r.device)}</small>${bars(r.counts,SIM.n)}</div>`:`<div class="card" style="margin:0">Job ${esc(id)}: ${esc(r.status)} <a class="chip" onclick="pollHw('${id}')">Refresh</a></div>`}catch(e){o.innerHTML=`<div class="errbox">${esc(e.message)}</div>`}}
