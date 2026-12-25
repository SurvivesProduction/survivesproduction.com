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
  // ?hold=A and ?hold=B. Both play at 1.0x and hold scenes 3, 5, 8 at their REST frame (a settled picture) when the scene still needs reading/voice time.
  // They differ for the scenes with no rest frame (REST[i] null: the film never comes to rest, motion 6..15 through the last 1.4 s):
  //  A  plays them at 1.0x, no stretching; if reading/voice time still needs it, the film holds on its LAST FRAME before the cut (cut - LAST_FRAME = cut - 0.05 s).
  //     NOTE: this IS a freeze on a moving frame, but only at the cut (the picture is about to change anyway). The hold check reports it as HOLD-AT-CUT, it does not fail A.
  //  B  stretches their play rate: film left / time left until max(MIN_HOLD, voice line + STRETCH_MARGIN), clamped to 0.5..1.0, so they never freeze on a moving frame.
  //     (Only if even 0.5x is too fast does B also hold, on the last frame before the cut, as A does.)
  // Reading time stays in both: a scene is on screen at least MIN_HOLD, and with the voice on until the line has ended.
  const HOLD_MODE = (m => m === 'A' || m === 'B' ? m : '')(new URLSearchParams(location.search).get('hold'));
  // REST FRAMES (integrator's motion table, tools/extract_hold_frames.sh on phone.mp4; motion = mean luma change per frame, 0 = identical picture):
  const REST = [
    null,   // 0 intro          none: motion 6..15 over the last 1.4 s
    null,   // 1 rain           none
    null,   // 2 records        none
    16.50,  // 3 website form   settles 16.48-16.57, motion 0.45-0.98 (15.2 was NOT settled: pixel diff .0744)
    null,   // 4 call the crew  none
    23.40,  // 5 review         still at 23.34-23.43, motion 0.01
    null,   // 6 neighbors      none
    null,   // 7 months later   none
    37.42   // 8 repair shop    nearly settled 37.33-37.46, motion 1.9-2.1  (scene 9 never holds)
  ];
  const LAST_FRAME = 0.05;
  // Measured length in seconds of media/narration/line0..9.mp3 (advisor, Dec 25); the real audio.duration replaces it once the file has loaded.
  const VOICE_S = [5.4, 8.9, 4.7, 6.1, 6.5, 6.4, 3.7, 4.2, 9.2, 14.2], STRETCH_MARGIN = 0.4;
  // What the hold check reads. times[i] = film time of the rest frame, null = no rest frame (the scene is stretched) or no hold. Default mode: the old end - 0.25.
  window.spHold = {
    mode: HOLD_MODE || 'default',
    times: Array.from({ length: 10 }, (_, i) => i >= 9 ? null : !HOLD_MODE ? (cuts[i + 1] || 41) - 0.25 : REST[i]),
    stretch: Array.from({ length: 10 }, (_, i) => HOLD_MODE === 'B' && i < 9 && REST[i] == null)
  };
  const MIN_HOLD = 3800;          // ms each scene stays on screen at least, when playing on its own
  const q = s => document.querySelector(s);
  const btn = q('#narr-btn'), sub = q('#narr');
  // Natural narrator voice: pre-rendered audio files, one per scene (no browser robot voice).
  const VOICE_DIR = 'media/narration/';
  const audio = new Audio(); audio.preload = 'none';
  let voiceOn = false, cur = -1, sceneStart = 0, holding = false, speaking = false;
  const voiceLen = i => (audio.src.endsWith('line' + i + '.mp3') && isFinite(audio.duration) && audio.duration > 0) ? audio.duration : VOICE_S[i];
  // Film speed while the story plays on its own: today's rateFor, or in the variants 1.0x, stretched for the scenes that have no rest frame.
  const stretches = i => HOLD_MODE === 'B' && i < 9 && REST[i] == null;
  const playRate = i => {
    if (!HOLD_MODE) return rateFor(i);
    if (stretches(i)) {
      const need = Math.max(MIN_HOLD / 1000, voiceOn ? voiceLen(i) + STRETCH_MARGIN : 0) - (performance.now() - sceneStart) / 1000;
      const left = (cuts[i + 1] || 41) - vid.currentTime;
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
    if (stretches(i) && !holding && !vid.paused) {
      const r = playRate(i); if (Math.abs(r - vid.playbackRate) > 0.01) vid.playbackRate = r;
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
    // default: end - 0.25. Variants: the rest frame, or for a no-rest scene the last frame before the cut (A: the normal case; B: only if 0.5x is not slow enough).
    const at = !HOLD_MODE ? end - 0.25 : REST[i] != null ? REST[i] : end - LAST_FRAME;
    if (!holding && needs && t >= at && !vid.paused && i < 9) { holding = true; vid.pause(); }
    else if (holding && !needs) { holding = false; vid.play().catch(() => {}); }
  }
  // The 100 ms scene tick is too coarse to stop on a rest frame at 1.0x: in the variants the hold test also runs every 20 ms.
  if (HOLD_MODE) setInterval(holdStep, 20);
  document.addEventListener('visibilitychange', () => { if (document.hidden) audio.pause(); });
})();
