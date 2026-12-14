(() => {
  const panel = document.getElementById('demo-panel');
  const circuit = panel.innerHTML;
  const content = {
    circuit,
    sources: '<div class="demo-text"><h4>A question with a rich history.</h4><p>Einstein, Podolsky and Rosen questioned whether quantum mechanics gives a complete description of reality. Bell later gave a way to test the limits of local hidden-variable theories.</p><p><a href="https://doi.org/10.1103/PhysRev.47.777" target="_blank" rel="noopener noreferrer">Read the EPR paper (1935)</a> · <a href="https://doi.org/10.1103/PhysicsPhysiqueFizika.1.195" target="_blank" rel="noopener noreferrer">Read Bell’s paper (1964)</a></p><p>Illustrative research note · Check the original papers for their assumptions.</p></div>',
    math: '<div class="demo-text"><h4>Two gates. One entangled state.</h4><div class="formula">|00⟩ → (|00⟩ + |10⟩)/√2 → (|00⟩ + |11⟩)/√2</div><p>Apply H to the first qubit, then CNOT with the first qubit as control. Measuring in the computational basis gives 00 or 11, each with probability ½.</p><p>Ideal, noiseless example · Ket order here is first qubit, then second qubit.</p></div>'
  };
  const tabs = [...document.querySelectorAll('[data-tab]')];
  function select(tab) {
    tabs.forEach(t => {t.setAttribute('aria-selected', String(t === tab));t.tabIndex = t === tab ? 0 : -1;});
    panel.innerHTML = content[tab.dataset.tab];
    panel.setAttribute('aria-labelledby', tab.id);
  }
  tabs.forEach((tab, index) => {
    tab.tabIndex = index === 0 ? 0 : -1;
    tab.addEventListener('click', () => select(tab));
    tab.addEventListener('keydown', e => {
      let next;
      if (e.key === 'ArrowRight') next = (index + 1) % tabs.length;
      if (e.key === 'ArrowLeft') next = (index + tabs.length - 1) % tabs.length;
      if (e.key === 'Home') next = 0;
      if (e.key === 'End') next = tabs.length - 1;
      if (next !== undefined) {e.preventDefault();select(tabs[next]);tabs[next].focus();}
    });
  });
})();
