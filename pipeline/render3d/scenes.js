// Iron Dawn Horror - procedural 3D scenes (three.js, runs in headless Chromium).
// window.setupScene(name, seed) builds a scene; window.drawFrame(t, dur) renders it (t = seconds into scene).
/* global THREE */
(function () {
  const W = window.RW || 1080, H = window.RH || 1920;
  const canvas = document.getElementById('c');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setSize(W, H, false);
  renderer.setPixelRatio(1);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.35;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  let S = null; // current scene state

  // ------------------------------------------------------------ helpers
  function rng(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
  const mat = (c, o = {}) => new THREE.MeshStandardMaterial(Object.assign({ color: c, roughness: 0.85, metalness: 0.1 }, o));
  const emis = (c, i = 2) => new THREE.MeshStandardMaterial({ color: 0x000000, emissive: c, emissiveIntensity: i });
  function box(g, w, h, d, m, x, y, z, cast = true) {
    const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, z);
    b.castShadow = cast; b.receiveShadow = true; g.add(b); return b;
  }
  function cyl(g, rt, rb, h, m, x, y, z, seg = 16) {
    const c = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), m); c.position.set(x, y, z);
    c.castShadow = true; c.receiveShadow = true; g.add(c); return c;
  }
  function noiseTex(base, var_, size = 256, seed = 1, streaks = false) {
    const cv = document.createElement('canvas'); cv.width = cv.height = size;
    const x = cv.getContext('2d'); const r = rng(seed);
    x.fillStyle = base; x.fillRect(0, 0, size, size);
    for (let i = 0; i < size * 30; i++) {
      const v = Math.floor(r() * var_); x.fillStyle = `rgba(${v},${v},${v},${0.08 + r() * 0.12})`;
      const s = 1 + r() * 3; x.fillRect(r() * size, r() * size, streaks ? s * 0.6 : s, streaks ? s * 6 : s);
    }
    for (let i = 0; i < 18; i++) { // stains
      x.fillStyle = `rgba(0,0,0,${0.05 + r() * 0.12})`; x.beginPath();
      x.arc(r() * size, r() * size, 5 + r() * 40, 0, 7); x.fill();
    }
    const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; return t;
  }
  function texMat(base, var_, rep, seed, o = {}, streaks = false) {
    const t = noiseTex(base, var_, 256, seed, streaks); t.repeat.set(rep[0], rep[1]);
    return new THREE.MeshStandardMaterial(Object.assign({ map: t, roughness: 0.95, metalness: 0.05 }, o));
  }
  function crtTex(seed, kind) {
    const cv = document.createElement('canvas'); cv.width = 256; cv.height = 192;
    const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace;
    t.userData = { cv, seed, kind }; drawCrt(t, 0); return t;
  }
  function drawCrt(t, time) {
    const { cv, seed, kind } = t.userData; const x = cv.getContext('2d'); const r = rng(seed + Math.floor(time * 3));
    x.fillStyle = '#021006'; x.fillRect(0, 0, 256, 192);
    x.strokeStyle = '#6dff9a'; x.fillStyle = '#6dff9a'; x.lineWidth = 3;
    if (kind === 'wave') {
      x.beginPath();
      for (let i = 0; i < 256; i += 2) {
        const y = 96 + 50 * Math.sin(i / 14 + time * 5 + seed) * Math.sin(i / 70 + time * 0.7);
        i ? x.lineTo(i, y) : x.moveTo(i, y);
      }
      x.stroke();
    } else {
      for (let k = 0; k < 9; k++) {
        const len = 40 + r() * 180; x.fillStyle = (k % 4 === 3) ? '#ff4030' : '#6dff9a';
        x.fillRect(16, 14 + k * 19, len, 9);
      }
    }
    for (let y = 0; y < 192; y += 3) { x.fillStyle = 'rgba(0,0,0,0.35)'; x.fillRect(0, y, 256, 1); }
    t.needsUpdate = true;
  }
  function particles(count, spread, color, size, seed, opacity = 0.6) {
    const r = rng(seed); const g = new THREE.BufferGeometry(); const p = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) { p[i * 3] = (r() - 0.5) * spread[0]; p[i * 3 + 1] = r() * spread[1]; p[i * 3 + 2] = (r() - 0.5) * spread[2]; }
    g.setAttribute('position', new THREE.BufferAttribute(p, 3));
    const m = new THREE.PointsMaterial({ color, size, map: softDot(), transparent: true, opacity, depthWrite: false, sizeAttenuation: true,
      blending: size < 0.5 ? THREE.AdditiveBlending : THREE.NormalBlending });
    return new THREE.Points(g, m);
  }
  let _dot = null;
  function softDot() {
    if (_dot) return _dot;
    const cv = document.createElement('canvas'); cv.width = cv.height = 64; const x = cv.getContext('2d');
    const g = x.createRadialGradient(32, 32, 0, 32, 32, 32); g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(0.4, 'rgba(255,255,255,0.5)'); g.addColorStop(1, 'rgba(255,255,255,0)');
    x.fillStyle = g; x.fillRect(0, 0, 64, 64); _dot = new THREE.CanvasTexture(cv); return _dot;
  }
  function animParticles(pts, dt, fall, wind, top) {
    const a = pts.geometry.attributes.position;
    for (let i = 0; i < a.count; i++) {
      let y = a.getY(i) - fall * dt; let x = a.getX(i) + wind * dt;
      if (y < 0) y += top; a.setY(i, y); a.setX(i, x);
    }
    a.needsUpdate = true;
  }
  function wire(g, from, to, m, sag = 0.4) {
    const mid = from.clone().lerp(to, 0.5); mid.y -= sag;
    const curve = new THREE.QuadraticBezierCurve3(from, mid, to);
    const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 20, 0.015, 5), m); g.add(tube); return tube;
  }
  function makeSky(scene, top, bottom) {
    const geo = new THREE.SphereGeometry(400, 32, 16);
    const m = new THREE.ShaderMaterial({
      side: THREE.BackSide, depthWrite: false, fog: false,
      uniforms: { top: { value: new THREE.Color(top) }, bottom: { value: new THREE.Color(bottom) } },
      vertexShader: 'varying vec3 vp; void main(){ vp = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0);}',
      fragmentShader: 'uniform vec3 top; uniform vec3 bottom; varying vec3 vp; void main(){ float h = clamp(vp.y*1.6+0.15,0.0,1.0); gl_FragColor = vec4(mix(bottom, top, h),1.0);}'
    });
    scene.add(new THREE.Mesh(geo, m));
  }
  function moon(scene, x, y, z, r = 6, c = 0xffd8b0) {
    const m = new THREE.Mesh(new THREE.SphereGeometry(r, 24, 16), new THREE.MeshBasicMaterial({ color: c, fog: false }));
    m.position.set(x, y, z); scene.add(m);
    const halo = new THREE.Mesh(new THREE.SphereGeometry(r * 2.2, 24, 16), new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: 0.08, fog: false }));
    halo.position.copy(m.position); scene.add(halo);
  }
  function dirLight(scene, c, i, pos, shadow = true) {
    const l = new THREE.DirectionalLight(c, i); l.position.set(...pos); l.castShadow = shadow;
    l.shadow.mapSize.set(1024, 1024); const s = l.shadow.camera; s.left = s.bottom = -25; s.right = s.top = 25; s.far = 120;
    scene.add(l); return l;
  }
  function point(scene, c, i, d, pos, shadow = false) {
    const l = new THREE.PointLight(c, i, d, 1.6); l.position.set(...pos); l.castShadow = shadow;
    if (shadow) l.shadow.mapSize.set(512, 512); scene.add(l); return l;
  }

  // ------------------------------------------------------------ scenes
  const BUILD = {};

  BUILD.bunker = (sc, r) => {
    sc.fog = new THREE.FogExp2(0x0b0807, 0.07);
    const concrete = texMat('#4a4641', 90, [3, 2], 11);
    box(sc, 14, 0.2, 14, texMat('#2e2a26', 70, [4, 4], 12), 0, -0.1, 0, false);
    box(sc, 14, 6, 0.3, concrete, 0, 3, -4);
    box(sc, 0.3, 6, 14, concrete, -4, 3, 0); box(sc, 0.3, 6, 14, concrete, 4, 3, 0);
    box(sc, 14, 0.3, 14, concrete, 0, 4.2, 0);
    for (const x of [-3, 0, 3]) box(sc, 0.35, 0.35, 14, mat(0x2a2522), x, 3.9, 0);
    const desk = mat(0x3a2a1c, { roughness: 0.7 });
    box(sc, 2.6, 0.12, 1.2, desk, 0, 1.0, -2.9); for (const [x, z] of [[-1.2, -3.4], [1.2, -3.4], [-1.2, -2.4], [1.2, -2.4]]) box(sc, 0.1, 1, 0.1, desk, x, 0.5, z);
    const radio = box(sc, 1.5, 0.9, 0.6, mat(0x3b3d38, { metalness: 0.6, roughness: 0.5 }), 0, 1.52, -3.2);
    const scr = crtTex(r() * 99 | 0, 'wave'); const sm = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.5), new THREE.MeshBasicMaterial({ map: scr }));
    sm.position.set(-0.2, 1.6, -2.89); sc.add(sm);
    for (let i = 0; i < 3; i++) cyl(sc, 0.08, 0.08, 0.06, mat(0x111111, { metalness: 0.5 }), 0.4 + i * 0.0, 1.75 - i * 0.22, -2.87).rotation.x = Math.PI / 2;
    const glow = point(sc, 0x4dff88, 1.6, 5, [-0.2, 1.6, -2.5]);
    // hanging bulb
    const cord = cyl(sc, 0.01, 0.01, 1.6, mat(0x111111), 0, 3.3, -1.5, 4);
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.09, 12, 8), emis(0xffb060, 4)); sc.add(bulb);
    const bl = point(sc, 0xffa050, 9, 12, [0, 2.4, -1.5], true);
    // chair + coat + helmet
    box(sc, 0.6, 0.08, 0.6, desk, 1.6, 0.6, -1.7); box(sc, 0.6, 0.8, 0.08, desk, 1.6, 1.0, -1.4);
    const helm = new THREE.Mesh(new THREE.SphereGeometry(0.22, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2), mat(0x353b2a, { metalness: 0.4 }));
    helm.position.set(0.9, 1.08, -2.9); helm.castShadow = true; sc.add(helm);
    for (let i = 0; i < 4; i++) wire(sc, new THREE.Vector3(0.7, 1.4, -3.3), new THREE.Vector3(2.5 + i * 0.3, 4.0, -3.8), mat(0x111111), 0.5 + i * 0.2);
    sc.add(new THREE.AmbientLight(0x30201a, 0.6));
    const dust = particles(500, [8, 4, 8], 0xffd0a0, 0.025, 3, 0.5); sc.add(dust);
    return {
      cam: [[0.6, 1.9, 2.6], [0.1, 1.7, 0.4]], look: [[0, 1.4, -3], [-0.1, 1.5, -3]],
      tick(t, dt) {
        const sw = Math.sin(t * 1.3) * 0.25; bulb.position.set(Math.sin(sw) * 0.8, 2.5 - (1 - Math.cos(sw)) * 0.8, -1.5);
        cord.position.set(bulb.position.x / 2, 3.3, -1.5); cord.rotation.z = -sw * 0.6;
        bl.position.copy(bulb.position); bl.intensity = 9 * (Math.random() < 0.04 ? 0.25 : 1);
        glow.intensity = 1.4 + Math.sin(t * 9) * 0.3; drawCrt(scr, t); animParticles(dust, dt, 0.05, 0.03, 4);
      }
    };
  };

  BUILD.radio = (sc, r) => {
    sc.fog = new THREE.FogExp2(0x070605, 0.12);
    box(sc, 10, 0.2, 10, texMat('#3a2a1c', 60, [3, 3], 21, {}, true), 0, -0.1, 0, false);
    box(sc, 10, 6, 0.3, texMat('#3c3a36', 80, [3, 2], 22), 0, 3, -1.4);
    const body = mat(0x2f322c, { metalness: 0.7, roughness: 0.45 });
    box(sc, 2.4, 1.5, 0.9, body, 0, 0.75, -0.6);
    const scr = crtTex(r() * 99 | 0, 'wave'); const sm = new THREE.Mesh(new THREE.PlaneGeometry(1.3, 0.6), new THREE.MeshBasicMaterial({ map: scr }));
    sm.position.set(-0.25, 1.05, -0.14); sc.add(sm);
    const dials = [];
    for (let i = 0; i < 3; i++) {
      const d = cyl(sc, 0.14, 0.15, 0.08, mat(0x151515, { metalness: 0.6, roughness: 0.3 }), -0.7 + i * 0.55, 0.42, -0.12, 24); d.rotation.x = Math.PI / 2;
      const n = box(sc, 0.02, 0.12, 0.02, emis(0xff3020, 3), -0.7 + i * 0.55, 0.42, -0.07, false); dials.push(n);
    }
    const tube = []; for (let i = 0; i < 4; i++) { const v = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.3, 12), emis(0xff7020, 2)); v.position.set(0.7 + (i % 2) * 0.2, 1.3, -0.3 - (i >> 1) * 0.2); sc.add(v); tube.push(v); }
    const ant = cyl(sc, 0.015, 0.015, 2.2, mat(0x777777, { metalness: 0.9 }), 1.0, 2.2, -0.8, 6); ant.rotation.z = -0.3;
    const mic = cyl(sc, 0.09, 0.07, 0.25, mat(0x222222, { metalness: 0.7 }), 1.0, 0.13, 0.4, 16);
    const lamp = point(sc, 0x55ff99, 2.5, 4, [-0.25, 1.0, 0.5]);
    const warm = point(sc, 0xff7a30, 3, 6, [1.6, 1.8, 1.2], true);
    sc.add(new THREE.AmbientLight(0x201510, 0.5));
    const dust = particles(400, [5, 3, 4], 0xffd0a0, 0.02, 4, 0.5); sc.add(dust);
    return {
      cam: [[-1.2, 1.3, 2.6], [-0.4, 1.1, 1.7]], look: [[0, 0.8, -0.4], [-0.2, 0.9, -0.3]],
      tick(t, dt) {
        drawCrt(scr, t); dials.forEach((d, i) => { d.rotation.z = Math.sin(t * (0.6 + i * 0.4) + i) * 1.2; });
        tube.forEach((v, i) => v.material.emissiveIntensity = 1.6 + Math.sin(t * 13 + i * 2) * 0.4);
        lamp.intensity = 2.2 + Math.sin(t * 7) * 0.5; warm.intensity = 3 * (Math.random() < 0.03 ? 0.3 : 1);
        animParticles(dust, dt, 0.04, 0.02, 3);
      }
    };
  };

  BUILD.trench = (sc, r) => {
    makeSky(sc, 0x05060a, 0x2a1410); sc.fog = new THREE.FogExp2(0x1c120e, 0.06);
    const mud = texMat('#3b2d22', 70, [6, 20], 31);
    box(sc, 3, 0.2, 60, mud, 0, -0.1, -20, false);
    const plank = texMat('#5a4330', 60, [1, 1], 32, {}, true);
    for (const s of [-1, 1]) {
      box(sc, 0.4, 2.6, 60, mud, s * 1.6, 1.3, -20);
      for (let z = 4; z > -48; z -= 1.1) box(sc, 0.08, 2.4, 1.0, plank, s * 1.38, 1.2, z + (r() - 0.5) * 0.1);
      for (let z = 3; z > -48; z -= 3.3) box(sc, 0.15, 2.8, 0.15, mat(0x2a1e14), s * 1.33, 1.3, z);
    }
    for (let z = 3; z > -48; z -= 0.9) box(sc, 1.2, 0.06, 0.25, plank, 0, 0.05, z, false);
    for (const s of [-1, 1]) box(sc, 30, 0.3, 60, mud, s * 16.6, 2.55, -20, false);
    // barbed wire posts on the parapet
    const wm = mat(0x1a1a1a, { metalness: 0.6 });
    for (let z = 2; z > -40; z -= 4) for (const s of [-1, 1]) {
      const px = s * (2.4 + r()); cyl(sc, 0.05, 0.05, 1.4, mat(0x2a1e14), px, 3.4, z, 6);
      wire(sc, new THREE.Vector3(px, 3.9, z), new THREE.Vector3(px, 3.9, z - 4), wm, 0.15);
      wire(sc, new THREE.Vector3(px, 3.4, z), new THREE.Vector3(px, 3.4, z - 4), wm, 0.1);
    }
    const flare = new THREE.Mesh(new THREE.SphereGeometry(0.25, 12, 8), new THREE.MeshBasicMaterial({ color: 0xff5030 })); sc.add(flare);
    const fl = point(sc, 0xff4a30, 400, 80, [0, 20, -18], true);
    const lantern = point(sc, 0xffaa55, 12, 10, [1.1, 1.8, -2], true);
    sc.add(new THREE.Mesh(new THREE.SphereGeometry(0.07, 8, 6), emis(0xffaa55, 4)).translateX(1.1).translateY(1.8).translateZ(-2));
    sc.add(new THREE.HemisphereLight(0x504060, 0x201008, 1.0));
    const rain = particles(2500, [12, 12, 50], 0xaaaaaa, 0.03, 5, 0.4); rain.position.z = -18; sc.add(rain);
    return {
      cam: [[0.2, 1.6, 4], [0, 1.5, -6]], look: [[0, 1.4, -20], [0.1, 1.5, -30]],
      tick(t, dt) {
        const fy = 22 - ((t * 1.3) % 14); flare.position.set(4, fy, -18); fl.position.copy(flare.position);
        fl.intensity = 400 + Math.sin(t * 20) * 60; animParticles(rain, dt, 9, -0.5, 12);
        lantern.intensity = 12 + Math.sin(t * 8) * 1.5;
      }
    };
  };

  BUILD.screen = (sc, r) => {
    sc.fog = new THREE.FogExp2(0x050806, 0.09);
    box(sc, 12, 0.2, 12, texMat('#2a2824', 60, [4, 4], 41), 0, -0.1, 0, false);
    box(sc, 12, 6, 0.3, texMat('#33312d', 70, [3, 2], 42), 0, 3, -3);
    const shell = mat(0x3d3a33, { metalness: 0.5, roughness: 0.5 }); const scrs = [];
    for (let row = 0; row < 3; row++) for (let col = -2; col <= 2; col++) {
      const x = col * 1.15, y = 0.9 + row * 0.95, z = -2.4 + Math.abs(col) * 0.25;
      const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = -col * 0.18; sc.add(g);
      box(g, 1.05, 0.85, 0.8, shell, 0, 0, 0);
      const tex = crtTex(r() * 999 | 0, (row + col) % 3 === 0 ? 'wave' : 'text');
      const m = new THREE.Mesh(new THREE.PlaneGeometry(0.85, 0.64), new THREE.MeshBasicMaterial({ map: tex })); m.position.z = 0.41; g.add(m); scrs.push(tex);
    }
    const gl = point(sc, 0x40ff80, 6, 8, [0, 1.8, -0.8]);
    const red = point(sc, 0xff2010, 0, 8, [0, 3, 0]);
    box(sc, 4, 0.1, 1.2, mat(0x2a2017), 0, 0.85, -0.6);
    sc.add(new THREE.AmbientLight(0x101810, 0.4));
    return {
      cam: [[0, 1.6, 3.4], [0, 1.8, 1.0]], look: [[0, 1.7, -2.5], [0, 1.9, -2.5]],
      tick(t) { scrs.forEach((s, i) => drawCrt(s, t + i * 0.3)); gl.intensity = 5 + Math.sin(t * 6) * 1; red.intensity = (Math.sin(t * 2.5) > 0.7) ? 6 : 0; }
    };
  };

  BUILD.walker = (sc, r) => {
    makeSky(sc, 0x090a10, 0x3a1a12); sc.fog = new THREE.FogExp2(0x2a1812, 0.035);
    box(sc, 200, 0.2, 200, texMat('#2b231d', 60, [30, 30], 51), 0, -0.1, -40, false);
    const steel = mat(0x26241f, { metalness: 0.75, roughness: 0.55 }); const W_ = new THREE.Group(); sc.add(W_); W_.position.set(0, 0, -22);
    box(W_, 6, 2.4, 9, steel, 0, 9, 0); box(W_, 3, 1.6, 3, steel, 0, 10.8, 3.4);
    const eye = new THREE.Mesh(new THREE.SphereGeometry(0.45, 16, 12), emis(0xff2010, 6)); eye.position.set(0, 10.8, 4.95); W_.add(eye);
    const gun = cyl(W_, 0.3, 0.3, 6, steel, 2.2, 10.5, 5, 10); gun.rotation.x = Math.PI / 2;
    const legs = [];
    for (const [x, z] of [[-3, -3.5], [3, -3.5], [-3, 3.5], [3, 3.5]]) {
      const up = new THREE.Group(); up.position.set(x, 8.5, z); W_.add(up);
      const a = box(up, 0.7, 5, 0.7, steel, 0, -2.3, 0); const lo = new THREE.Group(); lo.position.set(0, -4.6, 0); up.add(lo);
      box(lo, 0.6, 4.6, 0.6, steel, 0, -2.1, 0); box(lo, 1.4, 0.4, 1.8, steel, 0, -4.3, 0.2); legs.push([up, lo]);
    }
    const spot = new THREE.SpotLight(0xfff0d0, 120, 60, 0.3, 0.6, 1.4); spot.position.set(0, 10.8, -17); spot.castShadow = true; sc.add(spot); sc.add(spot.target);
    const ember = particles(500, [40, 20, 40], 0xff6a30, 0.12, 6, 0.8); ember.position.z = -20; sc.add(ember);
    const smoke = particles(300, [30, 12, 30], 0x4a3a32, 1.4, 7, 0.18); smoke.position.z = -25; sc.add(smoke);
    for (let i = 0; i < 9; i++) { const x = (r() - 0.5) * 50; box(sc, 2 + r() * 4, 3 + r() * 8, 2 + r() * 3, mat(0x15110e), x, 2, -40 - r() * 30); }
    dirLight(sc, 0xff5a30, 2.2, [-20, 30, -60]); dirLight(sc, 0x8090c0, 0.8, [20, 15, 20], false); sc.add(new THREE.HemisphereLight(0x302838, 0x100806, 0.5));
    return {
      cam: [[-5, 1.2, 8], [-3, 1.0, 3]], look: [[0, 7, -30], [0, 8.5, -26]],
      tick(t, dt) {
        W_.position.z = -32 + t * 0.4; W_.position.y = Math.abs(Math.sin(t * 1.4)) * 0.3;
        legs.forEach(([u, l], i) => { const ph = t * 1.4 + (i % 3 ? Math.PI : 0); u.rotation.x = Math.sin(ph) * 0.25; l.rotation.x = Math.max(0, -Math.cos(ph)) * 0.4; });
        spot.position.set(W_.position.x, 10.8 + W_.position.y, W_.position.z + 5);
        spot.target.position.set(Math.sin(t * 0.5) * 8, 0, W_.position.z + 25);
        eye.material.emissiveIntensity = 5 + Math.sin(t * 6) * 2; animParticles(ember, dt, -1.2, 0.8, 20); animParticles(smoke, dt, -0.3, 0.4, 12);
      }
    };
  };

  BUILD.tunnel = (sc, r) => {
    sc.fog = new THREE.FogExp2(0x0a0705, 0.06);
    const chalk = texMat('#8a8070', 90, [2, 12], 61);
    box(sc, 2.4, 0.2, 60, texMat('#3a3026', 60, [2, 20], 62), 0, -0.1, -25, false);
    for (const s of [-1, 1]) box(sc, 0.3, 3, 60, chalk, s * 1.2, 1.4, -25);
    box(sc, 2.4, 0.3, 60, chalk, 0, 2.6, -25);
    const wood = texMat('#4a3522', 60, [1, 1], 63, {}, true); const lamps = [];
    for (let z = 3; z > -50; z -= 2.5) {
      for (const s of [-1, 1]) box(sc, 0.18, 2.5, 0.18, wood, s * 0.98, 1.25, z);
      box(sc, 2.1, 0.2, 0.2, wood, 0, 2.4, z);
      if (Math.round((3 - z) / 2.5) % 2 === 0) {
        const b = new THREE.Mesh(new THREE.SphereGeometry(0.06, 8, 6), emis(0xffb060, 4)); b.position.set(0, 2.15, z); sc.add(b);
        lamps.push([point(sc, 0xff9a40, 9, 12, [0, 2.1, z], lamps.length < 2), b]);
      }
    }
    // rails
    for (const s of [-1, 1]) box(sc, 0.05, 0.06, 60, mat(0x5a5048, { metalness: 0.8 }), s * 0.35, 0.03, -25, false);
    const dust = particles(400, [2, 2.4, 30], 0xeedcc0, 0.02, 8, 0.5); dust.position.z = -12; sc.add(dust);
    sc.add(new THREE.AmbientLight(0x2a1c12, 0.8));
    const torch = point(sc, 0xffc080, 4, 6, [0.3, 1.4, 3]);
    return {
      cam: [[0.1, 1.5, 3], [0, 1.4, -6]], look: [[0, 1.3, -20], [0, 1.3, -30]],
      tick(t, dt) {
        lamps.forEach(([l, b], i) => { const f = (Math.random() < 0.05 && i === 1) ? 0.1 : 1; l.intensity = 9 * f; b.material.emissiveIntensity = 4 * f; });
        animParticles(dust, dt, 0.03, 0.01, 2.4);
        torch.position.set(0.3, 1.3, 3 - t * 0.9);
      }
    };
  };

  BUILD.sea = (sc, r) => {
    makeSky(sc, 0x060912, 0x3a1a14); sc.fog = new THREE.FogExp2(0x1a1012, 0.018);
    const geo = new THREE.PlaneGeometry(240, 240, 110, 110); geo.rotateX(-Math.PI / 2);
    const water = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x08131c, roughness: 0.5, metalness: 0.35, flatShading: true }));
    water.receiveShadow = true; sc.add(water); const base = geo.attributes.position.array.slice();
    const isl = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2), mat(0x15120e, { roughness: 1 }));
    isl.scale.set(16, 4.5, 9); isl.position.set(0, -0.6, -34); isl.receiveShadow = true; sc.add(isl);
    // glowing "roads" across the island, like lines on a palm
    const roadM = emis(0xff2a14, 3.5); const roads = [];
    for (let k = 0; k < 7; k++) {
      const pts = []; const a0 = k * 0.9 + 0.3;
      for (let j = 0; j <= 12; j++) {
        const u = j / 12; const ang = a0 + Math.sin(u * 3 + k) * 0.35; const rad = 0.15 + u * 0.8;
        const x = Math.cos(ang) * rad, z = Math.sin(ang) * rad * 0.9 - 0.1;
        const y = Math.sqrt(Math.max(0, 1 - x * x - z * z));
        pts.push(new THREE.Vector3(x * 16, y * 4.5 - 0.55, z * 9 - 34));
      }
      const tube = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 40, 0.08, 5), roadM); sc.add(tube); roads.push(tube);
    }
    const palms = [];
    for (let i = 0; i < 6; i++) {
      const g = new THREE.Group(); const x = -9 + i * 3.4 + r(); g.position.set(x, 2.6 - Math.abs(x) * 0.12, -36 + r() * 2); sc.add(g); palms.push(g);
      const tr = cyl(g, 0.12, 0.22, 5, mat(0x0a0807), 0, 2.5, 0, 6); tr.rotation.z = (r() - 0.5) * 0.35;
      for (let k = 0; k < 7; k++) { const f = box(g, 2.6, 0.05, 0.35, mat(0x0a0807), Math.cos(k) * 1.1, 4.9, Math.sin(k) * 1.1); f.rotation.y = k; f.rotation.z = -0.45; }
    }
    moon(sc, -40, 38, -200, 9);
    dirLight(sc, 0xffc8a0, 0.9, [-60, 40, 10]);
    const glow = point(sc, 0xff3020, 40, 40, [0, 5, -32]);
    sc.add(new THREE.HemisphereLight(0x354060, 0x100806, 0.5));
    const mist = particles(200, [80, 3, 40], 0x9a7a80, 5, 15, 0.06); mist.position.z = -30; sc.add(mist);
    return {
      cam: [[-2, 8, 12], [-0.5, 6, -6]], look: [[0, 1.5, -34], [0, 1.8, -36]],
      tick(t) {
        const p = geo.attributes.position;
        for (let i = 0; i < p.count; i++) { const x = base[i * 3], z = base[i * 3 + 2]; p.array[i * 3 + 1] = Math.sin(x * 0.15 + t * 1.2) * 0.3 + Math.cos(z * 0.2 + t * 0.9) * 0.25; }
        p.needsUpdate = true; geo.computeVertexNormals();
        roadM.emissiveIntensity = 3 + Math.sin(t * 2.2) * 1.5; glow.intensity = 35 + Math.sin(t * 2.2) * 15; mist.rotation.y = t * 0.01;
      }
    };
  };

  BUILD.sky = (sc, r) => {
    makeSky(sc, 0x04050a, 0x1e1a2a); sc.fog = new THREE.FogExp2(0x15131c, 0.012);
    const hull = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16), mat(0x403a33, { metalness: 0.4, roughness: 0.6 }));
    hull.scale.set(6, 6, 26); hull.position.set(0, 10, -40); hull.castShadow = true; sc.add(hull);
    const gond = new THREE.Group(); gond.position.set(0, 3.2, -36); sc.add(gond); box(gond, 3, 1.6, 8, mat(0x2a2620, { metalness: 0.6 }), 0, 0, 0);
    for (let i = 0; i < 6; i++) { const w = new THREE.Mesh(new THREE.PlaneGeometry(0.6, 0.5), emis(0xffc070, 3)); w.position.set(1.51, 0.1, -3 + i * 1.2); w.rotation.y = Math.PI / 2; gond.add(w); }
    for (const z of [-60, -22]) for (const s of [-1, 1]) { const f = box(sc, 0.2, 5, 4, mat(0x3a332c), s * 4, 10, z); f.rotation.z = s * 0.8; }
    const stars = particles(800, [500, 200, 50], 0xffffff, 0.9, 9, 0.8); stars.position.set(0, 60, -300); sc.add(stars);
    const clouds = particles(600, [140, 10, 140], 0x6a6070, 9, 10, 0.12); clouds.position.set(0, -12, -40); sc.add(clouds);
    const bl = point(sc, 0xff2020, 0, 30, [0, 16, -40]);
    moon(sc, -60, 50, -250, 10, 0xe8e8ff); dirLight(sc, 0xc8ccff, 2.2, [-60, 50, -200]); dirLight(sc, 0xff7a50, 1.4, [40, -10, 10], false); sc.add(new THREE.HemisphereLight(0x303050, 0x050505, 0.5));
    return {
      cam: [[22, -2, 18], [16, 1, 8]], look: [[0, 9, -40], [0, 11, -40]],
      tick(t) { hull.position.y = 10 + t * 0.15; gond.position.y = 3.2 + t * 0.15; bl.intensity = (Math.sin(t * 3) > 0.8) ? 30 : 0; clouds.rotation.y = t * 0.01; }
    };
  };

  BUILD.train = (sc, r) => {
    makeSky(sc, 0x0a0c12, 0x2a2224); sc.fog = new THREE.FogExp2(0x1e1c22, 0.04);
    box(sc, 200, 0.2, 200, texMat('#c8c8cc', 40, [30, 30], 71), 0, -0.1, -30, false);
    for (const s of [-1, 1]) box(sc, 0.08, 0.1, 200, mat(0x4a4440, { metalness: 0.8 }), s * 0.7, 0.05, -30, false);
    const steel = mat(0x2c2a26, { metalness: 0.7, roughness: 0.5 }); const cars = new THREE.Group(); sc.add(cars);
    for (let k = 0; k < 5; k++) {
      const z = -8 - k * 9; box(cars, 2.8, 2.6, 8.2, steel, 0, 1.8, z);
      for (let j = 0; j < 4; j++) { const w = new THREE.Mesh(new THREE.PlaneGeometry(0.5, 0.35), emis((j + k) % 3 ? 0xffb060 : 0x401010, 2.5)); w.position.set(1.41, 2.2, z - 3 + j * 2); w.rotation.y = Math.PI / 2; cars.add(w); }
      for (const dz of [-3, 3]) for (const s of [-1, 1]) { const wh = cyl(cars, 0.5, 0.5, 0.2, mat(0x111111, { metalness: 0.7 }), s * 1.1, 0.5, z + dz, 16); wh.rotation.z = Math.PI / 2; }
    }
    cyl(cars, 0.4, 0.5, 1.4, steel, 0, 3.7, -8.5, 10); const head = point(sc, 0xfff0c0, 0, 40, [0, 2, -2]);
    const hl = new THREE.SpotLight(0xfff0d0, 300, 60, 0.4, 0.5, 1.2); hl.position.set(0, 2.2, -3.8); hl.target.position.set(0, 0, 20); sc.add(hl, hl.target);
    const snow = particles(3000, [30, 15, 60], 0xffffff, 0.06, 11, 0.8); snow.position.z = -20; sc.add(snow);
    const smoke = particles(200, [4, 10, 30], 0x5a5458, 1.8, 12, 0.2); smoke.position.set(0, 4, -25); sc.add(smoke);
    for (let i = 0; i < 40; i++) { const x = (r() > 0.5 ? 1 : -1) * (6 + r() * 30); cyl(sc, 0, 1.2, 5 + r() * 4, mat(0x101412), x, 2.5, -r() * 120 + 20, 7); }
    dirLight(sc, 0x9aa8c8, 1.0, [20, 40, 10]); sc.add(new THREE.HemisphereLight(0x404860, 0x202024, 0.6));
    return {
      cam: [[5, 1.4, 6], [4, 2.0, -4]], look: [[0, 2, -20], [0, 2, -24]],
      tick(t, dt) { cars.position.z = 6 - t * 1.5; hl.position.z = cars.position.z - 3.8; hl.target.position.z = cars.position.z + 20; animParticles(snow, dt, 1.5, 3, 15); animParticles(smoke, dt, -1, 0.5, 10); }
    };
  };

  BUILD.ruins = (sc, r) => {
    makeSky(sc, 0x08060a, 0x4a1c10); sc.fog = new THREE.FogExp2(0x2a140c, 0.035);
    box(sc, 200, 0.2, 200, texMat('#2a2420', 60, [30, 30], 81), 0, -0.1, -30, false);
    const brick = texMat('#4a3a32', 80, [2, 4], 82); const fires = [];
    for (let i = 0; i < 26; i++) {
      const s = i % 2 ? 1 : -1; const x = s * (5 + r() * 10); const z = -i * 4 + r() * 2; const h = 4 + r() * 12;
      const b = box(sc, 3 + r() * 3, h, 3 + r() * 3, brick, x, h / 2, z); b.rotation.y = (r() - 0.5) * 0.3;
      if (r() < 0.4) for (let k = 0; k < 4; k++) { const w = new THREE.Mesh(new THREE.PlaneGeometry(0.6, 0.9), emis(0xff6020, 2 + r() * 2)); w.position.set(x - s * 1.6, 1 + r() * (h - 2), z + (r() - 0.5) * 2); w.rotation.y = s * Math.PI / 2; sc.add(w); }
      if (r() < 0.25) fires.push(point(sc, 0xff5a20, 15, 20, [x * 0.6, 1, z], fires.length < 1));
    }
    for (let i = 0; i < 30; i++) box(sc, 0.5 + r(), 0.3 + r() * 0.5, 0.5 + r(), brick, (r() - 0.5) * 6, 0.2, -r() * 80);
    const ember = particles(800, [30, 20, 80], 0xff7a30, 0.1, 13, 0.8); ember.position.z = -30; sc.add(ember);
    dirLight(sc, 0xff6a3a, 0.9, [10, 30, -80]); sc.add(new THREE.HemisphereLight(0x302030, 0x100806, 0.5));
    return {
      cam: [[0.5, 1.7, 6], [0, 1.6, -8]], look: [[0, 3, -40], [0, 3, -50]],
      tick(t, dt) { fires.forEach((f, i) => f.intensity = 12 + Math.sin(t * 13 + i) * 4 + Math.random() * 3); animParticles(ember, dt, -1.5, 0.6, 20); }
    };
  };

  BUILD.forest = (sc, r) => {
    makeSky(sc, 0x040506, 0x10161a); sc.fog = new THREE.FogExp2(0x0e1418, 0.07);
    box(sc, 200, 0.2, 200, texMat('#1c1a16', 60, [30, 30], 91), 0, -0.1, -30, false);
    const bark = texMat('#2a2420', 70, [1, 6], 92, {}, true);
    for (let i = 0; i < 140; i++) { const x = (r() - 0.5) * 40, z = -r() * 60 + 4; if (Math.abs(x) < 1.2 && z > -30) continue; const t = cyl(sc, 0.15 + r() * 0.2, 0.3 + r() * 0.25, 18, bark, x, 9, z, 7); t.rotation.z = (r() - 0.5) * 0.08; }
    const eyes = new THREE.Group(); eyes.position.set(0.3, 1.6, -22); sc.add(eyes);
    for (const x of [-0.12, 0.12]) { const e = new THREE.Mesh(new THREE.SphereGeometry(0.04, 8, 6), emis(0xff2010, 8)); e.position.x = x; eyes.add(e); }
    const torch = new THREE.SpotLight(0xfff2d0, 120, 40, 0.3, 0.6, 1.3); torch.castShadow = true; sc.add(torch, torch.target);
    const mist = particles(300, [30, 3, 50], 0x8090a0, 4, 14, 0.07); mist.position.z = -20; sc.add(mist);
    sc.add(new THREE.HemisphereLight(0x203040, 0x050505, 0.35));
    return {
      cam: [[0, 1.6, 4], [0.2, 1.6, -4]], look: [[0, 1.5, -22], [0.2, 1.5, -22]],
      tick(t, dt, cam) {
        torch.position.copy(cam.position).add(new THREE.Vector3(0.3, -0.3, 0));
        torch.target.position.set(Math.sin(t * 0.7) * 4, 1, cam.position.z - 15);
        eyes.visible = Math.sin(t * 1.7) > -0.6; mist.rotation.y = t * 0.02;
      }
    };
  };

  BUILD.hospital = (sc, r) => {
    sc.fog = new THREE.FogExp2(0x0a0908, 0.07);
    box(sc, 8, 0.2, 40, texMat('#5a5a52', 50, [4, 20], 101), 0, -0.1, -15, false);
    const wall = texMat('#6a6858', 60, [6, 2], 102);
    for (const s of [-1, 1]) box(sc, 0.3, 4, 40, wall, s * 3.5, 2, -15); box(sc, 8, 0.3, 40, wall, 0, 4, -15);
    const sheet = mat(0xc8c0a8, { roughness: 0.9 }); const frame = mat(0x3a3a38, { metalness: 0.7 }); const lamps = [];
    for (let k = 0; k < 7; k++) for (const s of [-1, 1]) {
      const z = 2 - k * 3.2; box(sc, 1.0, 0.25, 2.1, sheet, s * 2.4, 0.8, z); box(sc, 1.0, 0.7, 0.06, frame, s * 2.4, 0.9, z - 1.05);
      for (const dz of [-1, 1]) box(sc, 0.05, 0.7, 0.05, frame, s * 2.4 + 0.45, 0.35, z + dz);
      if ((k + (s > 0)) % 3 === 0) { const lump = new THREE.Mesh(new THREE.SphereGeometry(0.35, 12, 8), sheet); lump.scale.set(1, 0.45, 2.2); lump.position.set(s * 2.4, 1.0, z); lump.castShadow = true; sc.add(lump); }
    }
    for (let k = 0; k < 5; k++) { const z = 1 - k * 5; const b = new THREE.Mesh(new THREE.SphereGeometry(0.1, 8, 6), emis(0xfff0c0, 4)); b.position.set(0, 3.6, z); sc.add(b); lamps.push([point(sc, 0xffe8c0, 4, 8, [0, 3.5, z], k < 2), b]); }
    const curtain = box(sc, 0.05, 3, 2.5, mat(0x7a7a60, { transparent: true, opacity: 0.85 }), 1.2, 1.9, -9);
    sc.add(new THREE.AmbientLight(0x1a1810, 0.4));
    return {
      cam: [[0, 1.7, 5], [0, 1.6, -3]], look: [[0, 1.2, -20], [0, 1.2, -25]],
      tick(t) { lamps.forEach(([l, b], i) => { const f = (i === 2 && Math.random() < 0.15) ? 0.05 : 1; l.intensity = 4 * f; b.material.emissiveIntensity = 4 * f; }); curtain.rotation.y = Math.sin(t * 0.8) * 0.15; }
    };
  };

  BUILD.end = BUILD.bunker;

  // ------------------------------------------------------------ api
  window.setupScene = function (name, seed) {
    const r = rng(seed * 7919 + 13);
    const scene = new THREE.Scene(); scene.background = new THREE.Color(0x000000);
    const def = (BUILD[name] || BUILD.bunker)(scene, r);
    const cam = new THREE.PerspectiveCamera(name === 'sky' || name === 'walker' ? 55 : 50, W / H, 0.05, 900);
    S = { scene, def, cam, last: 0, seed, r };
    return true;
  };
  const ease = (p) => p * p * (3 - 2 * p);
  window.drawFrame = function (t, dur) {
    const { scene, def, cam } = S; const p = ease(Math.min(1, t / Math.max(1, dur)));
    const a = def.cam[0], b = def.cam[1], la = def.look[0], lb = def.look[1];
    cam.position.set(a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p, a[2] + (b[2] - a[2]) * p);
    cam.position.x += Math.sin(t * 0.7 + S.seed) * 0.04; cam.position.y += Math.sin(t * 1.1) * 0.03;
    cam.lookAt(la[0] + (lb[0] - la[0]) * p, la[1] + (lb[1] - la[1]) * p + Math.sin(t * 0.5) * 0.03, la[2] + (lb[2] - la[2]) * p);
    const dt = Math.max(0, t - S.last); S.last = t;
    def.tick(t, dt, cam);
    renderer.render(scene, cam);
    return true;
  };
  window.ready = true;
})();
