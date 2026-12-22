"use strict";
// Live Orbit: a crisp vector renderer of the Survives Production system.
// One renderer drives four views: the hero, the corner tracker during the story,
// the sky finale and the "How it connects" explainer. Everything is drawn in
// canvas at device resolution, so it stays sharp at any zoom.
(function () {
  const GOLD = '#ffbc78', BLUE = '#a3e5fc', GREEN = '#3ddc84', RED = '#ff5a5f';
  // The chain a lead travels, in order. ring: 0 inner .. 2 outer. a: angle in radians.
  const CHAIN = [{"phase": "Collect", "label": "Town records", "short": "Records", "at": 0.3}, {"phase": "Collect", "label": "Permit history", "short": "Permits", "at": 1.6}, {"phase": "Collect", "label": "Owner and tax status", "short": "Owner", "at": 2.9}, {"phase": "Enrich", "label": "Storm history", "short": "Storms", "at": 4.4}, {"phase": "Enrich", "label": "Tree cover", "short": "Trees", "at": 5.2}, {"phase": "Enrich", "label": "Siding and roof age", "short": "Siding", "at": 6.0}, {"phase": "Score", "label": "Evidence weighing", "short": "Evidence", "at": 6.8}, {"phase": "Score", "label": "Fit filters", "short": "Filters", "at": 7.6}, {"phase": "Score", "label": "Lead score", "short": "Score", "at": 8.4}, {"phase": "Score", "label": "Human check", "short": "Check", "at": 9.4}, {"phase": "Reach", "label": "Postcard", "short": "Postcard", "at": 10.5}, {"phase": "Reach", "label": "Local ads", "short": "Ads", "at": 12.0}, {"phase": "Reach", "label": "Website", "short": "Website", "at": 14.2}, {"phase": "Reach", "label": "Financing link", "short": "Financing", "at": 15.2}, {"phase": "Reach", "label": "Call the crew", "short": "Call", "at": 16.8}, {"phase": "Reach", "label": "Automatic follow-up", "short": "Follow-up", "at": 18.5}, {"phase": "Repeat", "label": "Finished job", "short": "Job", "at": 22.6}, {"phase": "Repeat", "label": "Google reviews", "short": "Reviews", "at": 23.2}, {"phase": "Repeat", "label": "Neighbor mailers", "short": "Neighbors", "at": 24.0}, {"phase": "Every shop", "label": "Repair shop", "short": "Shop", "at": 27.6}, {"phase": "Every shop", "label": "Online booking", "short": "Booking", "at": 31.6}, {"phase": "Every shop", "label": "Care plan", "short": "Care plan", "at": 35.0}];
  const PHASE_COLORS = { 'Collect': '#7fb6ff', 'Enrich': '#5fd4e8', 'Score': '#ffbc78', 'Reach': '#ff8fb1', 'Repeat': '#3ddc84', 'Every shop': '#b49cff' };
  // The chain spirals inward: each step moves one notch around and one notch closer to the business at the center.
  CHAIN.forEach((c, i) => { c.r = 0.98 - i * 0.03; c.a = 3.0 + i * 0.33; });
  const SECTORS = ['RECORDS', 'DATA', 'SCORING', 'MAIL', 'WEBSITES', 'CALLS', 'JOBS', 'REVIEWS', 'SHOPS', 'CARE PLANS'];
  const SECTOR_COLORS = ['#7fb6ff', '#5fd4e8', '#ffbc78', '#ff8fb1', '#a3e5fc', '#9b8cff', '#3ddc84', '#ffd36e', '#ff9a6b', '#8fe3c4'];
  const RINGS = [0.36, 0.62, 0.9];
  const TILT = 0.5;

  // Deterministic background stars and nodes, so every view looks the same.
  function rng(seed) { return () => (seed = (seed * 16807) % 2147483647) / 2147483647; }
  const r = rng(7);
  const NODES = [];
  for (let i = 0; i < 150; i++) {
    const s = Math.floor(r() * SECTORS.length);
    const a = (s / SECTORS.length) * Math.PI * 2 + (r() - 0.5) * 0.55;
    const ring = 0.18 + r() * 0.8;
    NODES.push({ a, ring, s, size: 0.6 + r() * 1.5, twinkle: r() * 6.28, hub: r() < 0.12 });
  }
  const STARS = [];
  for (let i = 0; i < 220; i++) STARS.push({ x: r(), y: r(), s: r() * 1.1 + 0.2, t: r() * 6.28 });

  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const views = new Set();
  let raf = 0;

  class Orbit {
    constructor(canvas, opts) {
      this.c = canvas; this.g = canvas.getContext('2d');
      this.o = Object.assign({ mini: false, labels: true, stars: true, core: true, boost: 1, fit: 1, cy: 0.52 }, opts || {});
      this.step = 0; this.all = false; this.focus = -1; this.active = true; this.shown = 0;
      this.ro = new ResizeObserver(() => this.size()); this.ro.observe(canvas);
      this.size(); views.add(this); kick();
    }
    size() {
      const b = this.c.getBoundingClientRect();
      const dpr = Math.min(3, (window.devicePixelRatio || 1) * this.o.boost);
      this.w = Math.max(1, b.width); this.h = Math.max(1, b.height);
      this.c.width = Math.round(this.w * dpr); this.c.height = Math.round(this.h * dpr);
      this.g.setTransform(dpr, 0, 0, dpr, 0, 0); this.dirty = true;
    }
    // step: how many chain links are lit (0..CHAIN.length). all: light everything.
    set(step, all) { if (step !== this.step || !!all !== this.all) { this.step = step; this.all = !!all; this.changed = performance.now(); this.dirty = true; } }
    pos(ring, a, theta) {
      const R = this.R * ring, ang = a + theta;
      const depth = (Math.sin(ang) + 1) / 2; // 0 back, 1 front
      return { x: this.cx + R * Math.cos(ang), y: this.cy + R * Math.sin(ang) * this.tilt, d: depth };
    }
    draw(ms) {
      const g = this.g, w = this.w, h = this.h, mini = this.o.mini;
      const still = reduce.matches;
      const theta = still ? 0.2 : ms * (mini ? 0.000045 : 0.00006);
      this.narrow = w < 560 && !mini; this.tilt = this.narrow ? 0.66 : TILT;
      this.cx = w / 2; this.cy = h * (mini ? 0.5 : this.o.cy);
      this.R = this.o.fit * Math.min(w * 0.46, (h * 0.86) / (2 * this.tilt));
      g.clearRect(0, 0, w, h);

      // Stars
      if (this.o.stars) {
        for (const s of STARS) {
          const tw = still ? 0.6 : 0.45 + 0.35 * Math.sin(ms * 0.0011 + s.t);
          g.fillStyle = `rgba(200,225,255,${0.35 * tw})`;
          g.fillRect(s.x * w, s.y * h, s.s, s.s);
        }
      }
      // Rings
      g.lineWidth = 1;
      RINGS.forEach((k, i) => {
        g.setLineDash(i === 2 ? [2, 7] : [4, 6]);
        g.strokeStyle = `rgba(143,190,230,${mini ? 0.22 : 0.28})`;
        g.beginPath(); g.ellipse(this.cx, this.cy, this.R * k, this.R * k * this.tilt, 0, 0, Math.PI * 2); g.stroke();
      });
      g.setLineDash([]);
      // Outer ring markers (hexes)
      if (!mini) {
        for (let i = 0; i < 12; i++) {
          const p = this.pos(1.06, (i / 12) * Math.PI * 2, theta * 0.5);
          hex(g, p.x, p.y, 4 + 3 * p.d, `rgba(120,180,255,${0.25 + 0.45 * p.d})`);
        }
      }
      // Sector labels
      if (this.o.labels && !mini) {
        g.font = `600 ${Math.max(9, Math.min(13, w / 95))}px Inter, system-ui, sans-serif`;
        g.textAlign = 'center';
        SECTORS.forEach((name, i) => {
          const p = this.pos(0.98, (i / SECTORS.length) * Math.PI * 2 + 0.3, theta);
          g.fillStyle = hexA(SECTOR_COLORS[i], 0.25 + 0.4 * p.d);
          spaced(g, name, p.x, p.y - 10, 2);
        });
      }
      // Background nodes and faint spokes
      const lit = this.all ? CHAIN.length : this.step;
      for (const n of NODES) {
        const p = this.pos(n.ring, n.a, theta);
        const tw = still ? 0.8 : 0.65 + 0.35 * Math.sin(ms * 0.002 + n.twinkle);
        const col = SECTOR_COLORS[n.s];
        if (n.hub && !mini) {
          g.strokeStyle = hexA(col, 0.07 + 0.08 * p.d);
          g.beginPath(); g.moveTo(this.cx, this.cy); g.lineTo(p.x, p.y); g.stroke();
        }
        const rad = (mini ? 0.7 : 1) * n.size * (0.6 + 0.7 * p.d);
        g.fillStyle = hexA(col, (0.35 + 0.5 * p.d) * tw * (this.all ? 1 : 0.75));
        g.beginPath(); g.arc(p.x, p.y, rad, 0, Math.PI * 2); g.fill();
      }
      // Chain nodes
      const pts = CHAIN.map(c => this.pos(c.r, c.a, theta));
      // Links
      for (let i = 0; i < CHAIN.length - 1; i++) {
        const a = pts[i], b = pts[i + 1];
        const on = i < lit - 1, current = i === lit - 2 && !this.all;
        // Follow the spiral: interpolate radius and angle so the link reads as an orbit path.
        const A = CHAIN[i], B = CHAIN[i + 1], seg = 16, path = [];
        for (let k = 0; k <= seg; k++) { const u = k / seg; path.push(this.pos(A.r + (B.r - A.r) * u, A.a + (B.a - A.a) * u, theta)); }
        g.lineWidth = on ? (mini ? 1.6 : 2.4) : 1;
        if (on) {
          g.strokeStyle = GOLD; g.shadowColor = GOLD; g.shadowBlur = mini ? 6 : 12; g.setLineDash([]);
        } else {
          g.strokeStyle = 'rgba(160,190,215,.22)'; g.shadowBlur = 0; g.setLineDash([3, 6]);
        }
        g.beginPath(); path.forEach((p, k) => g[k ? 'lineTo' : 'moveTo'](p.x, p.y)); g.stroke();
        g.shadowBlur = 0; g.setLineDash([]);
        // Traveling pulse on the newest lit link (or on every link in "all" mode)
        if ((current || (this.all && on)) && !still) {
          const speed = this.all ? 0.00035 : 0.0006;
          const t = ((ms * speed) + (this.all ? i * 0.13 : 0)) % 1;
          const qp = this.pos(A.r + (B.r - A.r) * t, A.a + (B.a - A.a) * t, theta), qx = qp.x, qy = qp.y;
          glow(g, qx, qy, mini ? 2.5 : 4, '#fff4e2', GOLD, mini ? 8 : 16);
        }
      }
      // Core
      if (this.o.core) {
        const cr = mini ? 7 : Math.max(10, this.R * 0.07);
        const grd = g.createRadialGradient(this.cx, this.cy, 0, this.cx, this.cy, cr * 4);
        grd.addColorStop(0, 'rgba(255,255,255,.95)'); grd.addColorStop(0.25, 'rgba(160,240,200,.35)'); grd.addColorStop(1, 'rgba(61,220,132,0)');
        g.fillStyle = grd; g.beginPath(); g.arc(this.cx, this.cy, cr * 4, 0, Math.PI * 2); g.fill();
        const spin = still ? 0 : ms * 0.0006;
        g.lineWidth = mini ? 2 : Math.max(2.5, cr * 0.28); g.strokeStyle = GREEN; g.lineCap = 'round';
        g.beginPath(); g.arc(this.cx, this.cy, cr * 1.6, spin + 0.5, spin + 0.5 + Math.PI * 1.7); g.stroke();
        const ex = this.cx + cr * 1.6 * Math.cos(spin + 0.15), ey = this.cy + cr * 1.6 * Math.sin(spin + 0.15);
        glow(g, ex, ey, mini ? 1.8 : cr * 0.22, RED, RED, 8);
        if (mini) { g.fillStyle = '#fff'; g.beginPath(); g.arc(this.cx, this.cy, cr * 0.55, 0, Math.PI * 2); g.fill(); }
        else {
          // The brand mark at the center: SP inside the green ring.
          g.save(); g.shadowColor = 'rgba(255,255,255,.6)'; g.shadowBlur = 12; g.fillStyle = '#fff';
          g.font = `800 ${Math.round(cr * 1.15)}px Inter, system-ui, sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle';
          g.fillText('SP', this.cx, this.cy + cr * 0.06); g.restore(); g.textBaseline = 'alphabetic';
        }
      }
      // Chain node dots + labels (front-most last)
      const order = pts.map((p, i) => i).sort((i, j) => pts[i].d - pts[j].d);
      for (const i of order) {
        const p = pts[i], on = i < lit, isFocus = (!this.all && i === lit - 1) || i === this.focus;
        const rad = (mini ? 3 : 5) * (0.75 + 0.5 * p.d) * (isFocus ? 1.35 : 1);
        if (on) glow(g, p.x, p.y, rad, '#fff7ea', GOLD, isFocus ? 22 : 10);
        else { g.fillStyle = hexA(PHASE_COLORS[CHAIN[i].phase], 0.45 + 0.4 * p.d); g.beginPath(); g.arc(p.x, p.y, rad * 0.8, 0, Math.PI * 2); g.fill(); }
        if (isFocus && !still) {
          const k = (ms % 1600) / 1600;
          g.strokeStyle = `rgba(255,188,120,${0.6 * (1 - k)})`; g.lineWidth = 1.5;
          g.beginPath(); g.arc(p.x, p.y, rad + 4 + k * (mini ? 9 : 18), 0, Math.PI * 2); g.stroke();
        }
        const phaseHead = i === 0 || CHAIN[i].phase !== CHAIN[i - 1].phase;
        if (this.o.labels && (isFocus || (!mini && (!this.narrow || phaseHead)))) {
          const txt = CHAIN[i].short;
          const fs = mini ? 10 : Math.max(11, Math.min(15, this.w / 80));
          g.font = `${on ? 650 : 520} ${fs}px Inter, system-ui, sans-serif`;
          const tw = g.measureText(txt).width, px = 8, ph = fs + 9;
          const lx = p.x - tw / 2 - px, ly = p.y - rad - ph - 6;
          g.fillStyle = on ? 'rgba(16,27,45,.92)' : 'rgba(16,27,45,.6)';
          round(g, lx, ly, tw + px * 2, ph, ph / 2); g.fill();
          g.strokeStyle = on ? hexA(GOLD, 0.75) : hexA(PHASE_COLORS[CHAIN[i].phase], 0.35); g.lineWidth = 1; g.stroke();
          g.fillStyle = on ? '#fff' : 'rgba(205,220,235,.55)'; g.textAlign = 'center'; g.textBaseline = 'middle';
          g.fillText(txt, p.x, ly + ph / 2 + 0.5); g.textBaseline = 'alphabetic';
        }
      }
      this.dirty = false;
    }
  }
  function frame(ms) {
    raf = 0;
    let any = false;
    for (const v of views) {
      if (!v.active || !v.c.isConnected) continue;
      const vis = v.c.offsetParent !== null && v.w > 2 && v.h > 2;
      if (!vis) continue;
      if (!reduce.matches || v.dirty) { v.draw(ms); }
      any = true;
    }
    if (any && !document.hidden && !reduce.matches) raf = requestAnimationFrame(frame);
  }
  function kick() { if (!raf) raf = requestAnimationFrame(frame); }
  document.addEventListener('visibilitychange', kick);
  reduce.addEventListener('change', kick);

  // Drawing helpers
  function glow(g, x, y, rad, fill, shadow, blur) {
    g.save(); g.shadowColor = shadow; g.shadowBlur = blur; g.fillStyle = fill;
    g.beginPath(); g.arc(x, y, rad, 0, Math.PI * 2); g.fill(); g.restore();
  }
  function hex(g, x, y, s, col) {
    g.strokeStyle = col; g.lineWidth = 1.2; g.beginPath();
    for (let i = 0; i < 6; i++) { const a = Math.PI / 3 * i + Math.PI / 6; g[i ? 'lineTo' : 'moveTo'](x + s * Math.cos(a), y + s * Math.sin(a) * 0.9); }
    g.closePath(); g.stroke();
  }
  function round(g, x, y, w, h, r) {
    g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r);
    g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath();
  }
  function spaced(g, txt, x, y, sp) {
    const w = g.measureText(txt).width + sp * (txt.length - 1); let cx = x - w / 2; g.textAlign = 'left';
    for (const ch of txt) { g.fillText(ch, cx, y); cx += g.measureText(ch).width + sp; }
    g.textAlign = 'center';
  }
  function hexA(hex, a) {
    const n = parseInt(hex.slice(1), 16);
    return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${Math.max(0, Math.min(1, a)).toFixed(3)})`;
  }

  window.SPOrbit = { Orbit, CHAIN, PHASE_COLORS, kick };
})();
