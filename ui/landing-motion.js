(() => {
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const gsap = window.gsap;
  const Lenis = window.Lenis;
  document.documentElement.classList.add('js-ready');

  if (!reduceMotion && Lenis) {
    const lenis = new Lenis({ duration: 1.05, smoothWheel: true, touchMultiplier: 1.2 });
    window.__qraLenis = lenis;
    if (gsap) {
      gsap.ticker.add(time => lenis.raf(time * 1000));
      gsap.ticker.lagSmoothing(0);
    } else {
      const raf = time => { lenis.raf(time); requestAnimationFrame(raf); };
      requestAnimationFrame(raf);
    }
  }

  const intro = document.querySelectorAll('.hero-kicker, .hero h1, .hero-copy>p, .hero-actions, .hero-note');
  if (gsap && !reduceMotion) gsap.from(intro, { y: 24, opacity: 0, duration: .85, stagger: .12, ease: 'power3.out', delay: .15 });
  if (gsap && !reduceMotion) {
    gsap.utils.toArray('.section-intro,.workflow-head,.workflow-card,.screens-heading,.screen-card,.closing-cta .eyebrow,.closing-cta h2,.closing-cta .primary-button').forEach((el, i) => {
      gsap.set(el, { y: 28, opacity: 0 });
      const observer = new IntersectionObserver(([entry]) => {
        if (entry.isIntersecting) { gsap.to(el, { y: 0, opacity: 1, duration: .75, delay: (i % 3) * .07, ease: 'power2.out' }); observer.disconnect(); }
      }, { threshold: .12 });
      observer.observe(el);
    });
  } else {
    document.querySelectorAll('.section-intro,.workflow-head,.workflow-card,.screens-heading,.screen-card,.closing-cta .eyebrow,.closing-cta h2,.closing-cta .primary-button').forEach(el => { el.style.opacity = '1'; el.style.transform = 'none'; });
  }

  const laptop = document.querySelector('[data-tilt]');
  if (laptop && !reduceMotion && matchMedia('(pointer:fine)').matches) {
    const stage = laptop.closest('.laptop-stage');
    stage.addEventListener('pointermove', event => {
      const r = stage.getBoundingClientRect();
      const x = (event.clientX - r.left) / r.width - .5;
      const y = (event.clientY - r.top) / r.height - .5;
      laptop.style.transform = `rotateX(${2 - y * 3}deg) rotateY(${x * 4}deg) translateY(${-Math.abs(y) * 5}px)`;
    });
    stage.addEventListener('pointerleave', () => { laptop.style.transform = ''; });
  }

  const glyphCanvas = document.querySelector('.glyph-canvas');
  const gctx = glyphCanvas?.getContext('2d');
  const glyphs = ['⟨ψ⟩','|0⟩','|1⟩','H','⊕','∿','⋈','◌','✳'];
  let motes = [], w = 0, h = 0, mx = .5, my = .45, frame = 0;
  function sizeGlyphs() {
    if (!glyphCanvas || !gctx) return;
    const dpr = Math.min(devicePixelRatio || 1, 2); w = glyphCanvas.clientWidth; h = glyphCanvas.clientHeight;
    glyphCanvas.width = w * dpr; glyphCanvas.height = h * dpr; gctx.setTransform(dpr,0,0,dpr,0,0);
    motes = Array.from({length: Math.min(48, Math.max(20, Math.round(w / 30)) )}, () => ({x:Math.random()*w,y:Math.random()*h,vx:(Math.random()-.5)*.12,vy:(Math.random()-.5)*.12,r:Math.random()*2+1,word:glyphs[Math.floor(Math.random()*glyphs.length)],phase:Math.random()*7,depth:.3+Math.random()*.7}));
  }
  window.addEventListener('resize', sizeGlyphs, {passive:true}); sizeGlyphs();
  document.querySelector('.hero')?.addEventListener('pointermove', e => { const r=e.currentTarget.getBoundingClientRect(); mx=(e.clientX-r.left)/r.width; my=(e.clientY-r.top)/r.height; }, {passive:true});
  function drawGlyphs() {
    if (!gctx) return;
    gctx.clearRect(0,0,w,h); frame++;
    for (const m of motes) {
      if (!reduceMotion) { const dx=(mx-.5)*.05*m.depth, dy=(my-.5)*.04*m.depth; m.x += m.vx+dx; m.y += m.vy+dy; m.phase += .008; }
      if (m.x<0)m.x=w; if (m.x>w)m.x=0; if(m.y<0)m.y=h; if(m.y>h)m.y=0;
      const alpha=(.16+Math.sin(m.phase+frame*.003)*.08)*m.depth;
      gctx.fillStyle=`rgba(177,236,199,${alpha})`; gctx.font=`${8+m.depth*5}px 'Instrument Serif',serif`; gctx.fillText(m.word,m.x,m.y);
    }
    if (!reduceMotion) requestAnimationFrame(drawGlyphs);
  }
  drawGlyphs();

  const grass = document.querySelector('.grass-canvas'), ctx = grass?.getContext('2d');
  let gw=0,gh=0,dpr=1,grassX=.5,grassY=.5,t=0,blades=[];
  function sizeGrass(){ if(!grass||!ctx)return; const r=grass.getBoundingClientRect();gw=r.width;gh=r.height;dpr=Math.min(devicePixelRatio||1,2);grass.width=gw*dpr;grass.height=gh*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);blades=Array.from({length:Math.ceil(gw/7)},(_,i)=>({x:i*7+Math.random()*3,len:gh*(.3+Math.random()*.68),phase:Math.random()*Math.PI*2,width:.5+Math.random()*1.3})); }
  window.addEventListener('resize',sizeGrass,{passive:true});sizeGrass();
  document.querySelector('.hero')?.addEventListener('pointermove',e=>{const r=e.currentTarget.getBoundingClientRect();grassX=(e.clientX-r.left)/r.width;grassY=(e.clientY-r.top)/r.height;},{passive:true});
  function drawGrass(){ if(!ctx)return; t+=reduceMotion?0:.012;ctx.clearRect(0,0,gw,gh);
    const ridge=gh*.46+Math.sin(t*.4)*3;
    const hill=ctx.createLinearGradient(0,ridge,0,gh);hill.addColorStop(0,'rgba(90,168,126,.25)');hill.addColorStop(1,'rgba(24,79,63,.49)');
    ctx.beginPath();ctx.moveTo(0,gh);ctx.lineTo(0,ridge+gh*.18);for(let x=0;x<=gw;x+=12){const y=ridge+Math.sin(x*.008+t*.22)*gh*.085+Math.sin(x*.019-t*.3)*gh*.025;ctx.lineTo(x,y);}ctx.lineTo(gw,gh);ctx.closePath();ctx.fillStyle=hill;ctx.fill();
    for(const b of blades){const gust=Math.exp(-Math.pow((b.x/gw-grassX)*3,2))*(.12+(1-grassY)*.1);const sway=Math.sin(t+b.phase)*.08+gust;const baseY=gh;const tipY=gh-b.len;ctx.beginPath();ctx.moveTo(b.x,baseY);ctx.quadraticCurveTo(b.x+sway*b.len*.45,baseY-b.len*.48,b.x+sway*b.len,tipY);ctx.strokeStyle=`rgba(${116+Math.floor(50*b.phase%100)},${191+Math.floor(35*b.phase%50)},${139+Math.floor(20*b.phase%40)},${.17+b.width*.08})`;ctx.lineWidth=b.width;ctx.stroke();if(b.phase>5.3){ctx.beginPath();ctx.arc(b.x+sway*b.len,tipY,1.3,0,Math.PI*2);ctx.fillStyle='rgba(211,235,162,.55)';ctx.fill();}}
    if(!reduceMotion)requestAnimationFrame(drawGrass);
  }
  drawGrass();
})();
