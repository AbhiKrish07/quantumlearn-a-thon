(() => {
  const root = document.documentElement;
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const finePointer = window.matchMedia('(pointer: fine)').matches;
  const progress = document.querySelector('.scroll-progress span');

  // Keep the thin progress cue in sync without running layout work on every scroll event.
  let scrollQueued = false;
  const updateProgress = () => {
    const max = document.documentElement.scrollHeight - window.innerHeight;
    const amount = max > 0 ? window.scrollY / max : 0;
    if (progress) progress.style.transform = `scaleX(${Math.max(0, Math.min(1, amount))})`;
    scrollQueued = false;
  };
  window.addEventListener('scroll', () => {
    if (!scrollQueued) {
      scrollQueued = true;
      requestAnimationFrame(updateProgress);
    }
  }, { passive: true });
  updateProgress();

  // Mark content as it enters the viewport; leave it fully visible for reduced-motion users.
  const revealTargets = document.querySelectorAll(
    '.device-intro, .macbook-device, .phone-device-wrap, .feature-grid .feature, .principles-inner, .integrations > *, .faq > *, .cta > *'
  );
  if (!reduceMotion && 'IntersectionObserver' in window) {
    root.classList.add('motion-ready');
    revealTargets.forEach((element, index) => {
      element.dataset.reveal = '';
      element.style.setProperty('--reveal-delay', `${(index % 3) * 80}ms`);
    });
    const revealObserver = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('is-visible');
        revealObserver.unobserve(entry.target);
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -5% 0px' });
    revealTargets.forEach(element => revealObserver.observe(element));
  }

  // Cursor-lit hero background and card surfaces add a little response without custom cursors.
  if (!reduceMotion && finePointer) {
    const hero = document.querySelector('.hero');
    hero?.addEventListener('pointermove', event => {
      const rect = hero.getBoundingClientRect();
      hero.style.setProperty('--cursor-x', `${event.clientX - rect.left}px`);
      hero.style.setProperty('--cursor-y', `${event.clientY - rect.top}px`);
    }, { passive: true });
    hero?.addEventListener('pointerleave', () => {
      hero.style.removeProperty('--cursor-x');
      hero.style.removeProperty('--cursor-y');
    });

    document.querySelectorAll('.feature, .real-tools a').forEach(card => {
      card.addEventListener('pointermove', event => {
        const rect = card.getBoundingClientRect();
        card.style.setProperty('--spot-x', `${event.clientX - rect.left}px`);
        card.style.setProperty('--spot-y', `${event.clientY - rect.top}px`);
      }, { passive: true });
    });

    const stage = document.querySelector('.device-pair');
    const laptop = document.querySelector('.macbook-frame');
    const phone = document.querySelector('.phone-device');
    stage?.addEventListener('pointermove', event => {
      const rect = stage.getBoundingClientRect();
      const x = (event.clientX - rect.left) / rect.width - 0.5;
      const y = (event.clientY - rect.top) / rect.height - 0.5;
      if (laptop) laptop.style.transform = `perspective(1100px) rotateX(${-y * 2.5}deg) rotateY(${x * 3.5}deg)`;
      if (phone) phone.style.transform = `perspective(900px) rotateX(${y * 3}deg) rotateY(${-x * 5}deg) translateY(-2px)`;
    }, { passive: true });
    stage?.addEventListener('pointerleave', () => {
      if (laptop) laptop.style.transform = '';
      if (phone) phone.style.transform = '';
    });
  }

  // Keep the navigation in step with the section currently being explored.
  if ('IntersectionObserver' in window) {
    const navLinks = [...document.querySelectorAll('.nav nav a[href^="#"]')];
    const navSections = navLinks.map(link => document.querySelector(link.getAttribute('href'))).filter(Boolean);
    const navObserver = new IntersectionObserver(entries => {
      const current = entries.filter(entry => entry.isIntersecting).sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
      if (!current) return;
      navLinks.forEach(link => {
        const active = link.getAttribute('href') === `#${current.target.id}`;
        if (active) link.setAttribute('aria-current', 'location');
        else link.removeAttribute('aria-current');
      });
    }, { threshold: [0.2, 0.45, 0.7], rootMargin: '-18% 0px -55% 0px' });
    navSections.forEach(section => navObserver.observe(section));
  }
})();
