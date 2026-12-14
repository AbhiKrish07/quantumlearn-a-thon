/* 3D views for the simulator: rotatable circuit model with gate blocks, and interactive Bloch spheres (Plotly).
   Ported from the simulator teammate's Streamlit app and restyled to the app theme. */
let PLOTLY_P=null;
function loadPlotly(){if(window.Plotly)return Promise.resolve();if(PLOTLY_P)return PLOTLY_P;
 PLOTLY_P=new Promise((ok,no)=>{const s=document.createElement('script');s.src='https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.2/plotly.min.js';s.onload=ok;s.onerror=()=>{PLOTLY_P=null;no(new Error('3D engine could not load (check your connection)'))};document.head.appendChild(s)});return PLOTLY_P}
const css=v=>getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const G3={h:'#2c9b70',cx:'#ed9d47',cz:'#9b78d1',cp:'#d46b9d',swap:'#d45a53',u:'#3888b7',rx:'#46a5a1',ry:'#5d9bca',rz:'#8c77c6',x:'#5388c7',y:'#4a9b69',z:'#7a86c9',s:'#7a86c9',t:'#7a86c9',ccx:'#c87a36',mcx:'#c87a36',mcp:'#b46696'};
function layoutBase(){return{paper_bgcolor:'rgba(0,0,0,0)',font:{color:css('--mut'),family:'Inter,sans-serif'},margin:{l:0,r:0,t:6,b:0}}}
/* seq: [{gate, qubits:[..], params:[..]}] */
async function circuit3D(el,qubits,seq){await loadPlotly();const depth=Math.max(1,seq.length),tr=[];
 for(let q=0;q<qubits;q++)tr.push({type:'scatter3d',mode:'lines+text',x:[-.7,depth-.3],y:[q,q],z:[-.12,-.12],text:['q'+q,''],textposition:'middle left',textfont:{color:css('--mut')},line:{color:css('--gateb'),width:5},hoverinfo:'skip',showlegend:false});
 const X=[],Y=[],Z=[],I=[],J=[],K=[],FC=[],EX=[],EY=[],EZ=[],LX=[],LY=[],LT=[],CX=[],CY=[],CZ=[];
 const faces=[[0,1,2],[0,2,3],[4,6,5],[4,7,6],[0,4,5],[0,5,1],[1,5,6],[1,6,2],[2,6,7],[2,7,3],[3,7,4],[3,4,0]],edges=[[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]],loc=[[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]];
 seq.forEach((g,step)=>{const w=g.qubits,name=g.gate.toUpperCase(),p=(g.params||[])[0],label=p!==undefined?name+'<br>'+(+p).toFixed(2):name,col=G3[g.gate]||'#557a70',y=w[w.length-1],half=.24,base=X.length;
  const cs=loc.map(([a,b,c])=>[step+a*half,y+b*half,.06+c*half]);cs.forEach(c=>{X.push(c[0]);Y.push(c[1]);Z.push(c[2])});
  faces.forEach(f=>{I.push(base+f[0]);J.push(base+f[1]);K.push(base+f[2]);FC.push(col)});
  edges.forEach(([a,b])=>{EX.push(cs[a][0],cs[b][0],null);EY.push(cs[a][1],cs[b][1],null);EZ.push(cs[a][2],cs[b][2],null)});
  LX.push(step);LY.push(y);LT.push(label);if(w.length>1){CX.push(step,step,null);CY.push(Math.min(...w),Math.max(...w),null);CZ.push(-.02,-.02,null)}});
 if(X.length){tr.push({type:'mesh3d',x:X,y:Y,z:Z,i:I,j:J,k:K,facecolor:FC,flatshading:true,hoverinfo:'skip'});
  tr.push({type:'scatter3d',mode:'lines',x:EX,y:EY,z:EZ,line:{color:css('--tx'),width:2},hoverinfo:'skip',showlegend:false});
  tr.push({type:'scatter3d',mode:'text',x:LX,y:LY,z:LX.map(()=>.42),text:LT,textfont:{size:10,color:css('--tx')},hoverinfo:'skip',showlegend:false})}
 if(CX.length)tr.push({type:'scatter3d',mode:'lines',x:CX,y:CY,z:CZ,line:{color:css('--mut'),width:4},hoverinfo:'skip',showlegend:false});
 const ax=(t,r,dt)=>({title:{text:t,font:{size:11}},range:r,dtick:dt,gridcolor:css('--line'),zerolinecolor:css('--line'),showbackground:false,tickfont:{size:10}});
 Plotly.react(el,tr,{...layoutBase(),height:Math.max(360,80*qubits+120),scene:{xaxis:ax('Gate order',[-.8,depth-.2],1),yaxis:ax('Qubit',[-.6,qubits-.4],1),zaxis:{visible:false,range:[-.4,.8]},aspectmode:'manual',aspectratio:{x:Math.max(1.6,Math.min(3.2,depth/2.6)),y:Math.max(.8,qubits/2.2),z:.35},camera:{eye:{x:.7,y:-1.6,z:1.5}}}},{displayModeBar:false,scrollZoom:true,responsive:true})}
async function bloch3D(el,v,q){await loadPlotly();const [vx,vy,vz]=v,N=36,xs=[],ys=[],zs=[];
 for(let i=0;i<=N;i++){const th=Math.PI*i/N,rx=[],ry=[],rz=[];for(let j=0;j<=N;j++){const ph=2*Math.PI*j/N;rx.push(Math.sin(th)*Math.cos(ph));ry.push(Math.sin(th)*Math.sin(ph));rz.push(Math.cos(th))}xs.push(rx);ys.push(ry);zs.push(rz)}
 const ring=[...Array(101).keys()].map(i=>2*Math.PI*i/100),tr=[{type:'surface',x:xs,y:ys,z:zs,surfacecolor:zs.map(r=>r.map(()=>0)),colorscale:[[0,css('--soft2')],[1,css('--soft2')]],opacity:.35,showscale:false,hoverinfo:'skip'},
  {type:'scatter3d',mode:'lines',x:ring.map(Math.cos),y:ring.map(Math.sin),z:ring.map(()=>0),line:{color:css('--gateb'),width:2},hoverinfo:'skip',showlegend:false}];
 [['x','#d45a53'],['y','#4a9b69'],['z','#5388c7']].forEach(([a,c])=>{const o={x:[0,0],y:[0,0],z:[0,0]};o[a]=[-1.12,1.12];tr.push({type:'scatter3d',mode:'lines',...o,line:{color:c,width:3},hoverinfo:'skip',showlegend:false})});
 tr.push({type:'scatter3d',mode:'lines+markers',x:[0,vx],y:[0,vy],z:[0,vz],line:{color:css('--tx'),width:7},marker:{size:[0,5],color:css('--tx')},hovertemplate:'x=%{x:.3f}<br>y=%{y:.3f}<br>z=%{z:.3f}<extra></extra>',showlegend:false});
 tr.push({type:'scatter3d',mode:'text',x:[1.25,0,0],y:[0,1.25,0],z:[0,0,1.25],text:['X','Y','Z'],textfont:{size:12,color:['#d45a53','#4a9b69','#5388c7']},hoverinfo:'skip',showlegend:false});
 const h=a=>({visible:false,range:[-1.3,1.3]});
 Plotly.react(el,tr,{...layoutBase(),height:260,scene:{xaxis:h(),yaxis:h(),zaxis:h(),aspectmode:'cube',camera:{eye:{x:1.5,y:1.5,z:1.1}}}},{displayModeBar:false,responsive:true})}
