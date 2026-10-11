// main.js: boot, then either play in the browser (preview) or wait for the renderer.
'use strict';
const CANVAS = document.getElementById('c'), CTX = CANVAS.getContext('2d');
window.READY = (async () => {
  await Promise.all(["40px 'Patrick Hand'", "40px 'Caveat Brush'", "20px 'JetBrains Mono'", "bold 20px 'JetBrains Mono'"].map((f) => document.fonts.load(f)));
  initTextures(); initArt(); initStory();
  return true;
})();
window.renderFrame = (t) => { drawFrame(CTX, t); };
if (!/render/.test(location.search)) {
  window.READY.then(() => {
    const q = new URLSearchParams(location.search), t0 = performance.now() / 1000 - (+q.get('t') || 0);
    const audio = new Audio('../pip-cheapest-flights.mp4'); let started = false;
    CANVAS.onclick = () => { if (!started) { started = true; audio.currentTime = performance.now() / 1000 - t0; audio.play(); } };
    const loop = () => { drawFrame(CTX, performance.now() / 1000 - t0); requestAnimationFrame(loop); };
    loop();
  });
}
