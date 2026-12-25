"use strict";
// v3 additions: live Orbit hero, corner link tracker, the months-later interlude, crisp sky finale,
// previous/next scene, and the "How it connects" explainer. Loaded after story.js and uses its helpers.
(function () {
  const { Orbit, CHAIN, PHASE_COLORS } = window.SPOrbit;
  const N = CHAIN.length;
  const q = s => document.querySelector(s);
  const smooth = x => x * x * (3 - 2 * x), clamp01 = v => Math.max(0, Math.min(1, v));
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');

  // Hero: a lead spirals in toward the business, one link at a time, then starts over.
  const hero = new Orbit(q('.map canvas.live'), { labels: false, stars: false, boost: 1.8 });
  let heroStep = 1; hero.set(heroStep);
  if (reduce.matches) hero.set(N, true);
  else setInterval(() => {
    if (!hero.active || document.hidden) return;
    heroStep = heroStep >= N + 3 ? 1 : heroStep + 1;
    hero.set(Math.min(heroStep, N), heroStep > N);
  }, 650);
  document.body.classList.add('live-ok');

  const prev = q('#prev'), restart = q('#restart');
  const tracker = q('#tracker'), tkN = q('#tk-n'), tkT = q('#tk-t'), tkP = q('#tk-p');
  const mini = new Orbit(tracker.querySelector('canvas'), { mini: true, stars: false, boost: 1.3 });
  const finaleCanvas = q('#finale'), interlude = q('#interlude');
  const big = new Orbit(finaleCanvas, { labels: true, stars: true, boost: 1.2, fit: 0.86, cy: 0.47 });

  // Film time (seconds) at which each link lights up. Town records first; the "right homes"
  // scene walks through every enrichment and scoring step; the shop and ads come last.
  const AT = CHAIN.map(c => c.at);
  const stepAt = t => { let k = 0; while (k < N && t >= AT[k]) k++; return Math.max(1, k); };
  const pops = [...document.querySelectorAll('#pops .pop')].map(el => ({ el, a: +el.dataset.from, b: +el.dataset.to }));
  let lastStep = -1;
  // Finale layout: the "Survives Production" end card, the narration text and the control row are
  // stacked from the bottom edge up, so they can never overlap. The controls and the text are
  // measured (they wrap differently per width) and the card is placed above both. See v3.css, .stage.fin.
  const stageEl = q('.stage'), ctlEl = q('.controls'), narrEl = q('#narr');
  // Phones: the same measured stack now serves every scene (controls on the bottom, then the narration line, then the headline), see v3.css.
  function reserveFinale() {
    if (!document.body.classList.contains('motion')) return;
    const sb = stageEl.getBoundingClientRect(), cb = ctlEl.getBoundingClientRect();
    stageEl.style.setProperty('--fin-ctl', Math.max(0, Math.ceil(sb.bottom - cb.top)) + 'px');
    stageEl.style.setProperty('--fin-text', Math.ceil(narrEl.offsetHeight) + 'px');
  }
  if (window.ResizeObserver) { const ro = new ResizeObserver(reserveFinale); ro.observe(narrEl); ro.observe(ctlEl); }
  addEventListener('resize', reserveFinale);
  addEventListener('load', reserveFinale);
  reserveFinale();
  window.v3paint = function (t, show, sceneIndex) {
    const step = stepAt(t);
    const wasFin = stageEl.classList.contains('fin');
    stageEl.classList.toggle('fin', !!show && sceneIndex === 9);
    if (wasFin !== stageEl.classList.contains('fin')) reserveFinale();  // otherwise the observers below keep the numbers current (no forced layout per frame)
    // The months-later interlude: Orbit takes the screen while the beam jumps to the repair shop.
    const inter = show ? Math.min(smooth(clamp01((t - 26.8) / 0.6)), smooth(clamp01((29.0 - t) / 0.6))) : 0;
    const fin = show ? smooth(clamp01((t - 35.6) / 1.5)) : 0;
    const bigOn = Math.max(inter, fin);
    finaleCanvas.style.opacity = bigOn.toFixed(3);
    big.active = bigOn > 0;
    if (fin > 0) big.set(N, true); else big.set(step);
    interlude.style.opacity = inter.toFixed(3);
    document.body.classList.toggle('interlude', inter > 0.02);
    tracker.classList.toggle('on', show && bigOn < 0.05);
    mini.active = show;
    if (step !== lastStep) {
      lastStep = step; mini.set(step);
      const c = CHAIN[step - 1];
      tkN.textContent = step; tkP.textContent = c.phase; tkP.style.color = PHASE_COLORS[c.phase];
      tkT.textContent = step === 1 ? c.label : CHAIN[step - 2].label + ' → ' + c.label;
    }
    pops.forEach(p => p.el.classList.toggle('on', show && t >= p.a && t < p.b));
    prev.hidden = !show; restart.hidden = !show;
    document.body.classList.toggle('autoplay', !!auto);
    window.SPOrbit.kick();
  };

  // Previous scene, mirroring story.js's "Next scene".
  prev.addEventListener('click', () => {
    pause();
    const i = scene(timeFor(scrollY / len() * 7));
    if (i <= 0) { scrollTo(0, 0); return; }
    scrollTo(0, len() * posFor((cuts[i - 1] + cuts[i]) / 2) / 7);
  });
  q('#skipstory').addEventListener('click', e => { e.preventDefault(); pause(); q('#how').scrollIntoView(); });

  // Restart the story from the top and let it play again.
  restart.addEventListener('click', () => {
    pause(); scrollTo(0, 0);
    try { vid.currentTime = 0; } catch (e) {}
    setTimeout(() => { if (!auto) q('#play').click(); }, 400);
  });

  // Explainer: click a step to light the chain up to it; auto-steps while on screen.
  const how = q('#how'), list = [...how.querySelectorAll('#links button')];
  const map = new Orbit(how.querySelector('canvas'), { labels: true, stars: true, boost: 1 });
  let cur = 0, autoTimer = 0, touched = false;
  function pick(k) {
    cur = k; map.set(k + 1); map.focus = k;
    list.forEach((b, j) => { b.setAttribute('aria-current', j === k ? 'step' : 'false'); b.classList.toggle('done', j < k); });
    window.SPOrbit.kick();
  }
  list.forEach((b, k) => b.addEventListener('click', () => { touched = true; clearInterval(autoTimer); pick(k); }));
  // Scrolling the page walks the links: the step at the middle of the screen lights up on the map,
  // which stays pinned beside the list. Clicking or the arrow keys work too.
  const listEl = how.querySelector('#links');
  let spyRaf = 0;
  function spy() {
    spyRaf = 0;
    const r = how.getBoundingClientRect();
    if (r.top > innerHeight * 0.4 || r.bottom < innerHeight * 0.5) return;
    const line = innerHeight * 0.5;
    let best = -1, bestD = 1e9;
    list.forEach((b, k) => { const br = b.getBoundingClientRect(); const d = Math.abs((br.top + 18) - line); if (d < bestD) { bestD = d; best = k; } });
    if (best >= 0 && best !== cur && bestD < 120) { touched = true; clearInterval(autoTimer); pick(best); }
  }
  addEventListener('scroll', () => { if (!spyRaf) spyRaf = requestAnimationFrame(spy); }, { passive: true });
  listEl.addEventListener('keydown', e => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault(); touched = true; clearInterval(autoTimer);
    const k = Math.max(0, Math.min(list.length - 1, cur + (e.key === 'ArrowDown' ? 1 : -1)));
    pick(k); list[k].focus();
  });
  pick(0);
  new IntersectionObserver(es => {
    const seen = es[0].isIntersecting;
    map.active = seen; if (seen) window.SPOrbit.kick();
    clearInterval(autoTimer);
    if (seen && !touched && !reduce.matches) autoTimer = setInterval(() => pick((cur + 1) % list.length), 2400);
  }, { threshold: 0.3 }).observe(how);
  new IntersectionObserver(es => { hero.active = es[0].isIntersecting; if (hero.active) window.SPOrbit.kick(); }).observe(q('#cover'));

  // The story plays on its own after a short look at the hero. Any scroll, tap or key takes over (story.js pauses it).
  const playBtn = q('#play');
  playBtn.addEventListener('click', () => setTimeout(() => document.body.classList.toggle('autoplay', !!auto), 0));
  if (document.body.classList.contains('motion') && !reduce.matches) {
    setTimeout(() => { if (scrollY < 5 && !auto && document.body.classList.contains('motion')) playBtn.click(); }, 2600);
  }
})();

// Inquiry form: opens a prefilled email to the studio address. No network call, nothing stored.
(function () {
  const form = document.getElementById('inquiry');
  if (!form) return;
  const clean = s => String(s || '').replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, '').trim();
  form.addEventListener('submit', e => {
    e.preventDefault();
    const f = form.elements, name = clean(f.name.value);
    if (!name) { f.name.focus(); f.name.setAttribute('aria-invalid', 'true'); return; }
    f.name.removeAttribute('aria-invalid');
    const goal = form.querySelector('input[name="goal"]:checked');
    const lines = ['Name: ' + name, 'Business: ' + clean(f.business.value), 'Phone: ' + clean(f.phone.value),
      'Goal: ' + (goal ? goal.value : ''), '', clean(f.message.value)];
    location.href = 'mailto:hello@survivesproduction.com?subject=' + encodeURIComponent('Inquiry from survivesproduction.com') +
      '&body=' + encodeURIComponent(lines.join('\r\n'));
  });
})();
