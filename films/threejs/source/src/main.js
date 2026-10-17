// Entry point: renderer, Theatre.js camera, compositing. The page exposes renderAt(t) and grab() for the frame renderer.
import * as THREE from 'three';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { getProject } from '@theatre/core';
import THEATRE_STATE from './theatre-state.json';
import { buildWorld } from './world.js';
import { createDirector } from './director.js';
import { drawHUD } from './hud.js';
import { TOTAL } from './util.js';
import sg500 from '@fontsource/space-grotesk/files/space-grotesk-latin-500-normal.woff2';
import sg600 from '@fontsource/space-grotesk/files/space-grotesk-latin-600-normal.woff2';
import sg700 from '@fontsource/space-grotesk/files/space-grotesk-latin-700-normal.woff2';
import jb500 from '@fontsource/jetbrains-mono/files/jetbrains-mono-latin-500-normal.woff2';
import jb600 from '@fontsource/jetbrains-mono/files/jetbrains-mono-latin-600-normal.woff2';
import jb700 from '@fontsource/jetbrains-mono/files/jetbrains-mono-latin-700-normal.woff2';
import in500 from '@fontsource/inter/files/inter-latin-500-normal.woff2';
import in600 from '@fontsource/inter/files/inter-latin-600-normal.woff2';
import in700 from '@fontsource/inter/files/inter-latin-700-normal.woff2';
import in800 from '@fontsource/inter/files/inter-latin-800-normal.woff2';
// Inter's arrows, math symbols, checks and star, which Fontsource leaves out (Inter 4.0, SIL OFL, see fonts/OFL.txt)
import is500 from './fonts/inter-symbols-500.woff2';
import is600 from './fonts/inter-symbols-600.woff2';
import is700 from './fonts/inter-symbols-700.woff2';
import is800 from './fonts/inter-symbols-800.woff2';

const W = 1920, H = 1080;

async function loadFonts() {
  const faces = [['Space Grotesk', sg500, '500'], ['Space Grotesk', sg600, '600'], ['Space Grotesk', sg700, '700'], ['JetBrains Mono', jb500, '500'], ['JetBrains Mono', jb600, '600'], ['JetBrains Mono', jb700, '700']];
  for (const [fam, url, weight] of faces) { const f = new FontFace(fam, `url(${url})`, { weight, featureSettings: '"calt" 0, "liga" 0' }); await f.load(); document.fonts.add(f); }
  const SYM = 'U+2190-21FF, U+2200-22FF, U+2605, U+2713, U+2717';
  const inter = [[in500, is500, '500'], [in600, is600, '600'], [in700, is700, '700'], [in800, is800, '800']];
  for (const [text, sym, weight] of inter) for (const [url, unicodeRange] of [[text, undefined], [sym, SYM]]) {
    const f = new FontFace('Inter', `url(${url})`, unicodeRange ? { weight, unicodeRange } : { weight }); await f.load(); document.fonts.add(f);
  }
}

const Q = new URLSearchParams(location.search);
async function init() {
  await loadFonts();
  const renderer = new THREE.WebGLRenderer({ antialias: Q.get('aa') !== '0', preserveDrawingBuffer: true });
  renderer.setPixelRatio(1); renderer.setSize(W, H);
  renderer.shadowMap.enabled = Q.get('shadow') !== '0'; renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.05;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, W / H, 0.1, 900);
  const world = buildWorld(scene);
  const director = createDirector(scene);

  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  if (Q.get('bloom') !== '0') composer.addPass(new UnrealBloomPass(new THREE.Vector2(W, H), 0.5, 0.5, 0.93));
  composer.addPass(new OutputPass());

  // Theatre.js drives the camera: one sheet, one object, keyframed tracks from theatre-state.json
  const project = getProject('LC787 Cheapest Flights', { state: THEATRE_STATE });
  const sheet = project.sheet('Film');
  const cam = sheet.object('Camera', { pos: { x: 0, y: 10, z: 20 }, target: { x: 0, y: 0, z: 0 }, fov: 38 });
  await project.ready;

  const out = document.createElement('canvas'); out.width = W; out.height = H; document.body.appendChild(out);
  const ctx = out.getContext('2d');
  const target = new THREE.Vector3();

  window.TOTAL = TOTAL;
  window.renderAt = t => {
    sheet.sequence.position = Math.min(t, TOTAL - 1e-3);
    const v = cam.value;
    camera.position.set(v.pos.x, v.pos.y, v.pos.z);
    camera.fov = v.fov; camera.updateProjectionMatrix();
    camera.lookAt(target.set(v.target.x, v.target.y, v.target.z));
    world.update(t); director.update(t, camera);
    if (Q.get('direct')) renderer.render(scene, camera); else composer.render();
    ctx.clearRect(0, 0, W, H); ctx.drawImage(renderer.domElement, 0, 0);
    // soft vignette
    const g = ctx.createRadialGradient(W / 2, H / 2, H * 0.45, W / 2, H / 2, H * 1.05); g.addColorStop(0, 'rgba(10,4,24,0)'); g.addColorStop(1, 'rgba(10,4,24,0.45)'); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    drawHUD(ctx, t, director.scan);
    return true;
  };
  window.grab = (q = 0.93) => new Promise(res => out.toBlob(b => { const r = new FileReader(); r.onload = () => res(r.result.split(',')[1]); r.readAsDataURL(b); }, 'image/jpeg', q));
  window.ready = true;
}
init().catch(e => { window.initError = String(e && e.stack || e); console.error(e); });
