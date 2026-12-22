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
  const RATE = 0.72;              // autoplay film speed (1 = original 41 s)
  const MIN_HOLD = 3800;          // ms each scene stays on screen at least, when playing on its own
  const q = s => document.querySelector(s);
  const btn = q('#narr-btn'), sub = q('#narr');
  // Natural narrator voice: pre-rendered audio files, one per scene (no browser robot voice).
  const VOICE_DIR = 'media/narration/';
  const audio = new Audio(); audio.preload = 'none';
  let voiceOn = false, cur = -1, sceneStart = 0, holding = false, speaking = false;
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
  vid.addEventListener('play', () => { vid.playbackRate = RATE; });

  // Scene tracking for both scroll and autoplay.
  setInterval(() => {
    const playing = document.body.classList.contains('playingStory');
    sub.classList.toggle('on', playing);
    if (!playing) { if (cur !== -1) audio.pause(); cur = -1; return; }
    const t = vid.currentTime, i = scene(t);
    if (i !== cur) {
      cur = i; sceneStart = performance.now();
      sub.textContent = LINES[i];
      // Speak only once the visitor settles on a scene (fast scrolling won't chatter).
      setTimeout(() => { if (cur === i) say(i); }, auto ? 0 : 450);
    }
    if (!auto) { holding = false; return; }
    // Hold at the end of a scene until it has been readable long enough and the voice is done.
    const end = cuts[i + 1] || 41;
    const needs = performance.now() - sceneStart < MIN_HOLD || (voiceOn && speaking);
    if (!holding && needs && t > end - 0.25 && !vid.paused && i < 9) { holding = true; vid.pause(); }
    else if (holding && !needs) { holding = false; vid.play().catch(() => {}); }
  }, 100);
  document.addEventListener('visibilitychange', () => { if (document.hidden) audio.pause(); });
})();
