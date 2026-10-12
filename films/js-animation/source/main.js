// main.js: boot, then either play in the browser (preview) or wait for the renderer.
'use strict';
const CANVAS = document.getElementById('c'), CTX = CANVAS.getContext('2d');
window.READY = (async () => {
  await Promise.all(["40px 'Patrick Hand'", "40px 'Caveat Brush'", "20px 'JetBrains Mono'", "bold 20px 'JetBrains Mono'"].map((f) => document.fonts.load(f, 'Ag²³·…↑→↓∞≤▸✓✗')));
  initTextures(); initArt(); initStory();
  return true;
})();
window.renderFrame = (t) => { drawFrame(CTX, t); };
if (!/render/.test(location.search)) {
  window.READY.then(() => {
    const q = new URLSearchParams(location.search), t0 = performance.now() / 1000 - (+q.get('t') || 0);
    // the rebuilt soundtrack when there is one (audio.py, then voice.py), else the delivered film's
    const sources = ['build/mix.wav', 'build/voice.wav', '../pip-cheapest-flights.mp4'];
    const audio = new Audio(sources.shift()); let started = false;
    audio.onerror = () => { if (sources.length) { audio.src = sources.shift(); if (started) audio.play(); } };
    CANVAS.onclick = () => { if (!started) { started = true; audio.currentTime = performance.now() / 1000 - t0; audio.play(); } };
    const loop = () => { drawFrame(CTX, performance.now() / 1000 - t0); requestAnimationFrame(loop); };
    loop();
  });
}
