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
  // ---- Hold variants for comparing on a phone (URL switch; no switch = the behavior above, unchanged) ----
  // ?hold=A  every scene plays at 1.0x (no 0.72x) and, when it needs more reading/voice time, holds at a REST frame (a film time where the
  //          picture is settled) instead of 0.25 s before the cut. A scene whose rest time is null (UNSET) holds at end - 0.25 as today, at 1.0x.
  // ?hold=B  as A, except scene 1 (rain, no still frame) never holds: it plays slower so the scene lasts as long as its voice line
  //          (or MIN_HOLD with the voice off). Rate = film left / time left, never above 1.0, never below 0.5.
  // Reading time stays in both: a scene is on screen at least MIN_HOLD, and with the voice on, until the line has ended.
  const HOLD_MODE = (m => m === 'A' || m === 'B' ? m : '')(new URLSearchParams(location.search).get('hold'));
  // REST FRAMES: film second per scene where the picture is settled (check: test/t_sp_hold_frames.py; candidates: tools/extract_hold_frames.sh).
  // null = UNSET, to be filled by the integrator from the extracted frames. Only scene 3 is known (advisor, 15.2 s: the phone form fully shown).
  const REST = [
    null,   // 0 intro            UNSET
    null,   // 1 rain             no rest frame (variant A: UNSET -> end - 0.25; variant B: stretched, no hold)
    null,   // 2 records          UNSET
    15.2,   // 3 website form     set (advisor)
    null,   // 4 call the crew    UNSET
    null,   // 5 review           UNSET
    null,   // 6 neighbors        UNSET
    null,   // 7 months later     UNSET
    null    // 8 repair shop      UNSET  (scene 9 never holds)
  ];
  // Measured length in seconds of media/narration/line0..9.mp3 (advisor, Dec 25); the real audio.duration replaces it once the file has loaded.
  const VOICE_S = [5.4, 8.9, 4.7, 6.1, 6.5, 6.4, 3.7, 4.2, 9.2, 14.2], STRETCH_MARGIN = 0.4;
  const holdAt = i => {
    const end = cuts[i + 1] || 41;
    return HOLD_MODE && REST[i] != null ? REST[i] : end - 0.25;
  };
  // What the hold check reads. times[i] = film time of the hold, null = no hold or UNSET (the check shows UNSET for A/B entries that are null in REST).
  window.spHold = {
    mode: HOLD_MODE || 'default',
    times: Array.from({ length: 10 }, (_, i) => i >= 9 ? null : !HOLD_MODE ? (cuts[i + 1] || 41) - 0.25 : (HOLD_MODE === 'B' && i === 1) ? null : REST[i])
  };
  const MIN_HOLD = 3800;          // ms each scene stays on screen at least, when playing on its own
  const q = s => document.querySelector(s);
  const btn = q('#narr-btn'), sub = q('#narr');
  // Natural narrator voice: pre-rendered audio files, one per scene (no browser robot voice).
  const VOICE_DIR = 'media/narration/';
  const audio = new Audio(); audio.preload = 'none';
  let voiceOn = false, cur = -1, sceneStart = 0, holding = false, speaking = false;
  const voiceLen = i => (audio.src.endsWith('line' + i + '.mp3') && isFinite(audio.duration) && audio.duration > 0) ? audio.duration : VOICE_S[i];
  // Film speed while the story plays on its own: today's rateFor, or 1.0x in the variants (B stretches scene 1 to its voice line).
  const playRate = i => {
    if (!HOLD_MODE) return rateFor(i);
    if (HOLD_MODE === 'B' && i === 1) {
      const need = Math.max(MIN_HOLD / 1000, voiceOn ? voiceLen(1) + STRETCH_MARGIN : 0) - (performance.now() - sceneStart) / 1000;
      const left = (cuts[2]) - vid.currentTime;
      return need > 0.05 && left > 0 ? Math.min(1, Math.max(0.5, left / need)) : 1;
    }
    return 1;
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
    if (!playing) { if (cur !== -1) audio.pause(); cur = -1; return; }
    const t = vid.currentTime, i = scene(t);
    if (i !== cur) {
      cur = i; sceneStart = performance.now();
      if (auto) vid.playbackRate = playRate(i);
      sub.textContent = LINES[i];
      // Speak only once the visitor settles on a scene (fast scrolling won't chatter).
      setTimeout(() => { if (cur === i) say(i); }, auto ? 0 : 450);
    }
    if (!auto) { holding = false; return; }
    if (HOLD_MODE === 'B' && i === 1 && !holding && !vid.paused) {
      const r = playRate(1); if (Math.abs(r - vid.playbackRate) > 0.01) vid.playbackRate = r;
    }
    holdStep();
  }, 100);
  // Hold at the end of a scene (default: 0.25 s before the cut; variants: at the rest frame) until it has been readable long enough and the voice is done.
  function holdStep() {
    if (!auto || cur < 0) return;
    const t = vid.currentTime, i = scene(t);
    if (i !== cur) return;
    const end = cuts[i + 1] || 41;
    const needs = performance.now() - sceneStart < MIN_HOLD || (voiceOn && speaking);
    const noHold = HOLD_MODE === 'B' && i === 1;
    if (!holding && needs && !noHold && t >= (HOLD_MODE ? holdAt(i) : end - 0.25) && !vid.paused && i < 9) { holding = true; vid.pause(); }
    else if (holding && !needs) { holding = false; vid.play().catch(() => {}); }
  }
  // The 100 ms scene tick is too coarse to stop on a rest frame at 1.0x: in the variants the hold test also runs every 20 ms.
  if (HOLD_MODE) setInterval(holdStep, 20);
  document.addEventListener('visibilitychange', () => { if (document.hidden) audio.pause(); });
})();
