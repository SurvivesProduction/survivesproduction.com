"use strict";
// Narrator + pacing. Muted by default: the narration always shows as on-screen text, and the
// voice (recorded narration files) plays only after the visitor turns it on. While the story
// plays on its own, each scene holds long enough to read (and to finish the spoken line).
(function () {
  const LINES = [
    'Every job starts somewhere. For us, it starts with public records at the town hall.',
    'We pull together permits, storm history, tree cover and the age of every house, then score which homes are most likely to need work right now.',
    'The best-fit homes get a postcard, and local ads reach the same streets.',
    'One scan, and they\u2019re on your website: your services, a financing option and a short form.',
    'They tap \u201cCall the crew,\u201d and confirmations and reminders go out on their own, so no lead goes cold.',
    'After the job, a review request goes out automatically, so your reputation keeps growing online.',
    'Then the neighbors notice, and they get a postcard of their own.',
    'Months later, same family, new problem. The fridge stops cooling.',
    'The repair shop\u2019s website answers first: hours, service area and the brands they fix. Customers book online, and the phone stays quiet.',
    'Websites, leads, ads, reviews, and the care to keep it all running. One system, built and run by Survives Production. Founded by Noah Mailloux, a software engineer with ten years of keeping systems running.'
  ];
  // What the voice says, where it differs from the text on screen (pronunciation).
  const SPOKEN = LINES.map(l => l.replace('Noah Mailloux', 'Noah My-you'));
  const RATE = 0.72;              // slowest autoplay film speed (1 = original 41 s)
  // No scene may take much longer than SCENE_CAP seconds on its own (voice off). A scene whose film
  // length at RATE would run past its cap is played faster instead, so the long ones stop dragging.
  // SCENE_CAP_AT overrides the cap for one scene: scene 4 ("Your crew gets the call") sat at 8.2 s
  // between two 4 s neighbours, so it gets a tighter cap. The video files are untouched.
  const SCENE_CAP = 6, SCENE_CAP_AT = { 4: 5 };
  const rateFor = i => {
    const film = (cuts[i + 1] || 41) - cuts[i], cap = SCENE_CAP_AT[i] || SCENE_CAP;
    return Math.max(RATE, film / cap);
  };
  window.spSceneRate = rateFor;
  // ---- Hold modes (URL switch ?hold=): no switch or any other value = B (the default, chosen after the phone check); ?hold=A = A; ?hold=off = the old timing above (rateFor, hold at cut - 0.25) ----
  // Rules for both: the film NEVER plays below 0.70x. A scene is on screen at least MIN_HOLD, and with the voice on until its line has ended (+ STRETCH_MARGIN).
  // Where a scene still needs time, the film is held on its HOLD FRAME (REST[i]: the sharpest readable frame of the scene, outside the zoom into the next scene),
  // and the held picture drifts slowly (CSS scale 1.00 -> 1.04 over the hold, off with prefers-reduced-motion) so it does not look frozen. The film then plays through the zoom without stopping.
  //  A  film at 1.0x everywhere, holds only.
  //  B  stretches the play rate down to 0.70x first, then holds the remainder.
  // A scene whose REST entry is null (UNSET) holds on the last frame before the cut (cut - LAST_FRAME, a moving frame; the hold check shows it as UNSET).
  // HOLD_MODE is '' only for ?hold=off (the old timing); everything else that is not 'A' is B.
  const HOLD_MODE = (m => m === 'off' ? '' : m === 'A' ? 'A' : 'B')(new URLSearchParams(location.search).get('hold'));
  const MIN_RATE = HOLD_MODE === 'B' ? 0.70 : 1;
  // HOLD FRAMES: film second per scene, from tools/pick_hold_frames.py (edge.csv + motion.csv written by tools/extract_hold_frames.sh).
  const REST = [
    3.00,   // 0 intro          provisional from edge/motion tables 18:37, replace by pick_hold_frames output. Window 0-3.1; motion about 12 everywhere (continuous camera move).
    9.30,   // 1 rain           provisional from edge/motion tables 18:37, replace by pick_hold_frames output. Continuous camera move (motion 6-14).
    12.76,  // 2 records        provisional from edge/motion tables 18:37, replace by pick_hold_frames output. Continuous camera move.
    15.15,  // 3 website form   provisional from edge/motion tables 18:37, replace by pick_hold_frames output. Highest edge (64.2) in the advisor's 14.6-15.4 range; camera still drifts (motion about 13). 16.50 was blank amber.
    21.25,  // 4 call the crew  provisional from edge/motion tables 18:37, replace by pick_hold_frames output. Continuous camera move.
    22.85,  // 5 review         provisional from edge/motion tables 18:37, replace by pick_hold_frames output. Only 22.55-22.85 lies outside the zoom; motion 0.3, edge 58 (readable and still).
    26.45,  // 6 neighbors      provisional from edge/motion tables 18:37, replace by pick_hold_frames output. Latest readable frame in the lowest third of motion (7.1); continuous camera move.
    30.08,  // 7 months later   provisional from edge/motion tables 18:37, replace by pick_hold_frames output. Continuous camera move.
    35.65   // 8 repair shop    provisional from edge/motion tables 18:37, replace by pick_hold_frames output. Latest frame with edge >= half the max (31.2 of 62); the motion table does not reach it. 36.4 has edge 14: blurred. (scene 9 never holds)
  ];
  // HONEST LIMIT: scenes 0,1,2,4,6,7 move continuously (motion 6-14 at every frame), so no frame is both readable and motionless; their hold relies on the slow scale drift.
  const LAST_FRAME = 0.05, SLOW_SCALE = 1.04;
  // Measured length in seconds of media/narration/line0..9.mp3 (advisor, Dec 25); the real audio.duration replaces it once the file has loaded.
  const VOICE_S = [5.4, 8.9, 4.7, 6.1, 6.5, 6.4, 3.7, 4.2, 9.2, 14.2], STRETCH_MARGIN = 0.4;
  // What the hold check reads. times[i] = film time of the hold frame, null = UNSET. Off mode: the old end - 0.25.
  window.spHold = {
    mode: HOLD_MODE || 'off',
    minRate: HOLD_MODE ? MIN_RATE : null,
    times: Array.from({ length: 10 }, (_, i) => i >= 9 ? null : !HOLD_MODE ? (cuts[i + 1] || 41) - 0.25 : REST[i]),
    stretch: Array.from({ length: 10 }, (_, i) => HOLD_MODE === 'B' && i < 9)
  };
  const MIN_HOLD = 3800;          // ms each scene stays on screen at least, when playing on its own
  const q = s => document.querySelector(s);
  const btn = q('#narr-btn'), sub = q('#narr');
  // Natural narrator voice: pre-rendered audio files, one per scene (no browser robot voice).
  const VOICE_DIR = 'media/narration/';
  const audio = new Audio(); audio.preload = 'none';
  let voiceOn = false, cur = -1, sceneStart = 0, holding = false, speaking = false;
  const voiceLen = i => (audio.src.endsWith('line' + i + '.mp3') && isFinite(audio.duration) && audio.duration > 0) ? audio.duration : VOICE_S[i];
  // Seconds a scene must still stay on screen: MIN_HOLD, and with the voice on its whole line (+ margin), minus what has passed.
  const needRem = i => Math.max(MIN_HOLD / 1000, voiceOn ? voiceLen(i) + STRETCH_MARGIN : 0) - (performance.now() - sceneStart) / 1000;
  // Film speed while the story plays on its own: today's rateFor, or in the variants film left / time left, between MIN_RATE (A 1.0, B 0.70) and 1.0.
  const playRate = i => {
    if (!HOLD_MODE) return rateFor(i);
    if (i >= 9) return 1;
    const need = needRem(i), left = (cuts[i + 1] || 41) - vid.currentTime;
    return need > 0.05 && left > 0 ? Math.min(1, Math.max(MIN_RATE, left / need)) : 1;
  };
  // Slow drift of the paused picture (scale property: it composes with story.js's own transform on the video).
  const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const drift = (on, secs) => {
    if (reduced()) return;
    if (on) { vid.style.transition = 'scale ' + Math.max(0.3, secs) + 's linear'; vid.style.scale = String(SLOW_SCALE); }
    else if (vid.style.scale) { vid.style.transition = 'scale .35s ease-out'; vid.style.scale = '1'; }
  };
  audio.addEventListener('playing', () => { speaking = true; });
  audio.addEventListener('ended', () => { speaking = false; });
  audio.addEventListener('pause', () => { speaking = false; });
  audio.addEventListener('error', () => { speaking = false; });
  function say(i) {
    audio.pause();
    if (!voiceOn) return;
    audio.src = VOICE_DIR + 'line' + i + '.mp3';
    audio.volume = 0.85;
    audio.play().catch(() => { speaking = false; });
  }
  btn.addEventListener('click', () => {
    voiceOn = !voiceOn;
    btn.setAttribute('aria-pressed', String(voiceOn));
    btn.textContent = voiceOn ? '🔊 Narrator' : '🔇 Narrator';
    if (voiceOn && cur >= 0) say(cur); else audio.pause();
  });

  // Slower autoplay: every time the film starts playing on its own, use the gentler speed.
  vid.addEventListener('play', () => { vid.playbackRate = playRate(Math.max(0, scene(vid.currentTime))); });

  // Scene tracking for both scroll and autoplay.
  setInterval(() => {
    const playing = document.body.classList.contains('playingStory');
    sub.classList.toggle('on', playing);
    if (!playing) { if (cur !== -1) audio.pause(); cur = -1; holding = false; drift(false); return; }
    const t = vid.currentTime, i = scene(t);
    if (i !== cur) {
      cur = i; sceneStart = performance.now(); if (HOLD_MODE) { holding = false; drift(false); }
      if (auto) vid.playbackRate = playRate(i);
      sub.textContent = LINES[i];
      // Speak only once the visitor settles on a scene (fast scrolling won't chatter).
      setTimeout(() => { if (cur === i) say(i); }, auto ? 0 : 450);
    }
    if (!auto) { holding = false; return; }
    if (HOLD_MODE && !holding && !vid.paused) {
      const r = playRate(i); if (Math.abs(r - vid.playbackRate) > 0.01) vid.playbackRate = r;
    }
    holdStep();
  }, 100);
  // Hold at the end of a scene (off: 0.25 s before the cut; A and B: at the rest frame) until it has been readable long enough and the voice is done.
  function holdStep() {
    if (!auto || cur < 0) return;
    const t = vid.currentTime, i = scene(t);
    if (i !== cur) return;
    const end = cuts[i + 1] || 41;
    if (HOLD_MODE) {
      // variants: hold on the hold frame while the time still needed exceeds what the rest of the scene takes at MIN_RATE; resume when it no longer does
      const at = REST[i] != null ? REST[i] : end - LAST_FRAME, extra = needRem(i) - (end - t) / MIN_RATE;
      if (!holding && i < 9 && t >= at && extra > 0.05 && !vid.paused) { holding = true; vid.pause(); drift(true, extra); }
      else if (holding && extra <= 0.05) { holding = false; drift(false); vid.playbackRate = playRate(i); vid.play().catch(() => {}); }
      return;
    }
    const needs = performance.now() - sceneStart < MIN_HOLD || (voiceOn && speaking);
    if (!holding && needs && t > end - 0.25 && !vid.paused && i < 9) { holding = true; vid.pause(); }
    else if (holding && !needs) { holding = false; vid.play().catch(() => {}); }
  }
  // The 100 ms scene tick is too coarse to stop on a rest frame at 1.0x: in the variants the hold test also runs every 20 ms.
  if (HOLD_MODE) setInterval(holdStep, 20);
  document.addEventListener('visibilitychange', () => { if (document.hidden) audio.pause(); });
})();
