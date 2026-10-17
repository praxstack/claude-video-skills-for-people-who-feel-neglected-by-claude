// Static scenery: sunset sky dome, the floating island, clouds, stars, trees, lights.
import * as THREE from 'three';

// deterministic random so every render is identical
let seed = 7;
export const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);

export function buildWorld(scene) {
  // sky dome with a vertical sunset gradient
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: {
      top: { value: new THREE.Color('#0d0a2b') }, mid: { value: new THREE.Color('#3b2470') },
      hor: { value: new THREE.Color('#ff8f5e') }, low: { value: new THREE.Color('#2a1748') },
      sunDir: { value: new THREE.Vector3(0.55, 0.08, -0.83).normalize() },
    },
    vertexShader: `varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `uniform vec3 top, mid, hor, low, sunDir; varying vec3 vP;
      void main(){ float h = vP.y; vec3 c;
        if (h > 0.25) c = mix(mid, top, smoothstep(0.25, 0.85, h));
        else if (h > 0.0) c = mix(hor, mid, smoothstep(0.0, 0.25, h));
        else c = mix(hor, low, smoothstep(0.0, 0.18, -h));
        float s = max(dot(vP, sunDir), 0.0);
        c += vec3(1.0, 0.55, 0.3) * pow(s, 10.0) * 0.4 + vec3(1.0, 0.86, 0.62) * smoothstep(0.9990, 0.9996, s) * 0.85;
        gl_FragColor = vec4(c, 1.0); }`,
  });
  scene.add(new THREE.Mesh(new THREE.SphereGeometry(400, 48, 24), skyMat));
  scene.fog = new THREE.Fog('#7a4a86', 55, 190);

  // stars
  const sg = new THREE.BufferGeometry(); const sp = [];
  for (let i = 0; i < 900; i++) {
    const th = rnd() * Math.PI * 2, y = 0.3 + rnd() * 0.7, r = Math.sqrt(1 - y * y);
    sp.push(Math.cos(th) * r * 360, y * 360, Math.sin(th) * r * 360);
  }
  sg.setAttribute('position', new THREE.Float32BufferAttribute(sp, 3));
  scene.add(new THREE.Points(sg, new THREE.PointsMaterial({ color: '#fff3d6', size: 1.6, sizeAttenuation: false, fog: false, transparent: true, opacity: 0.85 })));

  // lights: warm low sun, cool sky fill, magenta rim
  const sun = new THREE.DirectionalLight('#ffc08a', 3.2);
  sun.position.set(16, 14, 9); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16, near: 1, far: 60 });
  sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02;
  scene.add(sun);
  scene.add(new THREE.HemisphereLight('#9b8cff', '#ff9f7a', 1.15));
  const rim = new THREE.DirectionalLight('#ff5fb0', 1.4); rim.position.set(-14, 6, -14); scene.add(rim);

  // the island: cream top, layered rock underside
  const island = new THREE.Group(); scene.add(island);
  const top = new THREE.Mesh(new THREE.CylinderGeometry(11.2, 11.0, 0.7, 72, 1),
    new THREE.MeshStandardMaterial({ color: '#f7e2c0', roughness: 0.95 }));
  top.position.y = -0.35; top.receiveShadow = true; island.add(top);
  const lip = new THREE.Mesh(new THREE.TorusGeometry(11.1, 0.18, 10, 96), new THREE.MeshStandardMaterial({ color: '#8fd19e', roughness: 0.9 }));
  lip.rotation.x = Math.PI / 2; lip.position.y = 0.0; island.add(lip);
  const layers = [['#d9926e', 11.0, 9.6, 1.4], ['#a8607a', 9.6, 6.5, 2.6], ['#6d3f6e', 6.5, 1.0, 4.2]];
  let y = -0.7;
  for (const [c, r1, r2, h] of layers) {
    const g = new THREE.CylinderGeometry(r1, r2, h, 22, 2);
    const pos = g.attributes.position;
    for (let i = 0; i < pos.count; i++) { // roughen the rock
      const vx = pos.getX(i), vz = pos.getZ(i); const r = Math.hypot(vx, vz);
      if (r > 0.5) { const k = 1 + (rnd() - 0.5) * 0.12; pos.setX(i, vx * k); pos.setZ(i, vz * k); pos.setY(i, pos.getY(i) + (rnd() - 0.5) * 0.25); }
    }
    g.computeVertexNormals();
    const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: c, roughness: 1, flatShading: true }));
    m.position.y = y - h / 2; y -= h * 0.92; island.add(m);
  }

  // trees on the rim, keeping clear of the cities
  const trunkM = new THREE.MeshStandardMaterial({ color: '#7a4b3a', roughness: 1 });
  const leafCols = ['#4fb37a', '#6cc58a', '#3e9d76', '#86d19a'].map(c => new THREE.MeshStandardMaterial({ color: c, roughness: 0.9, flatShading: true }));
  for (let i = 0; i < 46; i++) {
    const a = rnd() * Math.PI * 2, r = 8.6 + rnd() * 2.0;
    const x = Math.cos(a) * r, z = Math.sin(a) * r;
    const tr = new THREE.Group(); tr.position.set(x, 0, z);
    const s = 0.55 + rnd() * 0.5; tr.scale.setScalar(s);
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.1, 0.5, 6), trunkM); trunk.position.y = 0.25; trunk.castShadow = true; tr.add(trunk);
    const leaf = new THREE.Mesh(rnd() > 0.5 ? new THREE.ConeGeometry(0.45, 1.2, 7) : new THREE.IcosahedronGeometry(0.5, 0), leafCols[i % 4]);
    leaf.position.y = 1.0; leaf.castShadow = true; tr.add(leaf);
    island.add(tr);
  }

  // clouds: soft clusters of spheres drifting around and under the island
  const cloudMat = new THREE.MeshStandardMaterial({ color: '#ffe3f0', roughness: 1, emissive: '#5a2f6a', emissiveIntensity: 0.35, flatShading: true });
  const clouds = [];
  for (let i = 0; i < 22; i++) {
    const c = new THREE.Group();
    const low = i < 15, a = rnd() * Math.PI * 2, r = low ? 30 + rnd() * 34 : 70 + rnd() * 30, yy = low ? -16 + rnd() * 9 : 6 + rnd() * 16;
    c.position.set(Math.cos(a) * r, yy, Math.sin(a) * r);
    const n = 4 + Math.floor(rnd() * 4);
    for (let j = 0; j < n; j++) {
      const b = new THREE.Mesh(new THREE.IcosahedronGeometry(1, 1), cloudMat);
      b.position.set((j - n / 2) * 1.3 + rnd(), rnd() * 0.8, rnd() * 1.2);
      b.scale.setScalar(1.1 + rnd() * 1.3); b.scale.y *= 0.7; c.add(b);
    }
    c.scale.setScalar(0.9 + rnd() * 1.1);
    c.userData = { a, r, yy, sp: 0.004 + rnd() * 0.006 };
    scene.add(c); clouds.push(c);
  }

  // distant mini islands for depth
  for (const [x, yy, z, s] of [[-38, -4, -30, 1.2], [-30, 6, -70, 2.2], [26, -10, 28, 0.9], [58, -6, 10, 1.4]]) {
    const g = new THREE.Group(); g.position.set(x, yy, z); g.scale.setScalar(s);
    const t = new THREE.Mesh(new THREE.CylinderGeometry(3, 2.8, 0.5, 18), new THREE.MeshStandardMaterial({ color: '#f0c79a', roughness: 1 }));
    const u = new THREE.Mesh(new THREE.ConeGeometry(2.8, 4.5, 9), new THREE.MeshStandardMaterial({ color: '#8a4f78', roughness: 1, flatShading: true }));
    u.rotation.x = Math.PI; u.position.y = -2.5; g.add(t, u);
    const tr = new THREE.Mesh(new THREE.ConeGeometry(0.6, 1.6, 7), leafCols[0]); tr.position.set(0.6, 1, 0.2); g.add(tr);
    scene.add(g);
  }

  return {
    island,
    update(t) {
      for (const c of clouds) {
        const a = c.userData.a + t * c.userData.sp;
        c.position.x = Math.cos(a) * c.userData.r; c.position.z = Math.sin(a) * c.userData.r;
        c.position.y = c.userData.yy + Math.sin(t * 0.3 + c.userData.a) * 0.4;
      }
    },
  };
}
