/* OpsHub · 观测核心 3D（three.js r160 本地模块；PBR 高清贴图 + 真实状态绑定 + 弹簧/惯性物理）
   暴露 window.Ops3D，供零构建 app.js 调用：
   mountFleet(el, servers, opts) / mountNode(el, detail, opts) / mountBeacon(el)
   refreshFleet(servers) / refreshNode(detail) / unmountAll() / state() */
(function () {
  'use strict';
  if (typeof window === 'undefined' || !window.WebGLRenderingContext) return;
  let THREE = null;
  let threePromise = null;
  let Orbit = null;
  let orbitPromise = null;
  let Post = null;
  let postPromise = null;
  const registry = new Map();
  const pending = new Map();
  const TEX = {
    sky: '/static/textures/sky.jpg',
    ceramic: '/static/textures/ceramic.jpg', ceramicN: '/static/textures/ceramic-normal.jpg',
    gold: '/static/textures/gold.jpg', goldN: '/static/textures/gold-normal.jpg',
    vent: '/static/textures/vent.jpg', ventN: '/static/textures/vent-normal.jpg',
  };
  const COLORS = { mint: 0x12a98c, gold: 0xd99a24, coral: 0xd95349, ink: 0x142a36, cream: 0xf4c76b, sky: 0x66c9b8 };
  const TAU = Math.PI * 2;

  function reduced() {
    return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }
  function webglOK() {
    if (reduced()) return false;
    if (window.innerWidth < 760) return false;
    try {
      const c = document.createElement('canvas');
      return !!(c.getContext('webgl2') || c.getContext('webgl'));
    } catch (e) { return false; }
  }
  async function loadThree() {
    if (THREE) return THREE;
    if (!threePromise) threePromise = import('/static/vendor/three.module.min.js');
    THREE = await threePromise;
    return THREE;
  }
  async function loadOrbit() {
    if (Orbit) return Orbit;
    if (!orbitPromise) orbitPromise = import('/static/vendor/OrbitControls.js').catch(() => null);
    const m = await orbitPromise;
    if (m) Orbit = m.OrbitControls || m.default || null;
    return Orbit;
  }
  async function loadPost() {
    if (Post) return Post;
    if (!postPromise) {
      postPromise = Promise.all([
        import('/static/vendor/postprocessing/EffectComposer.js'),
        import('/static/vendor/postprocessing/RenderPass.js'),
        import('/static/vendor/postprocessing/UnrealBloomPass.js'),
        import('/static/vendor/postprocessing/AlphaBloomOutputPass.js'),
      ]).then(([ec, rp, ub, op]) => ({
        EffectComposer: ec.EffectComposer, RenderPass: rp.RenderPass,
        UnrealBloomPass: ub.UnrealBloomPass, AlphaBloomOutputPass: op.AlphaBloomOutputPass,
      })).catch(() => null);
    }
    Post = await postPromise;
    return Post;
  }

  function hdrColor(hex, k) {
    const c = new THREE.Color(hex);
    if (k && k > 1) c.multiplyScalar(k);
    return c;
  }
  function hexToRgb(hex) { return { r: (hex >> 16) & 255, g: (hex >> 8) & 255, b: hex & 255 }; }
  function cssHex(hex) { return '#' + hex.toString(16).padStart(6, '0'); }

  function radialTexture(rgb) {
    const c = document.createElement('canvas'); c.width = c.height = 128;
    const g = c.getContext('2d');
    const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    grd.addColorStop(0, 'rgba(255,255,255,0.95)');
    grd.addColorStop(0.25, `rgba(${rgb.r},${rgb.g},${rgb.b},0.72)`);
    grd.addColorStop(0.6, `rgba(${rgb.r},${rgb.g},${rgb.b},0.22)`);
    grd.addColorStop(1, `rgba(${rgb.r},${rgb.g},${rgb.b},0)`);
    g.fillStyle = grd; g.fillRect(0, 0, 128, 128);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  }
  function dotTexture() {
    const c = document.createElement('canvas'); c.width = c.height = 64;
    const g = c.getContext('2d');
    const grd = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    grd.addColorStop(0, 'rgba(255,255,255,1)');
    grd.addColorStop(0.35, 'rgba(255,244,214,0.8)');
    grd.addColorStop(1, 'rgba(255,226,160,0)');
    g.fillStyle = grd; g.fillRect(0, 0, 64, 64);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  }
  function roundRectPath(g, x, y, w, h, r) {
    g.beginPath(); g.moveTo(x + r, y); g.lineTo(x + w - r, y); g.quadraticCurveTo(x + w, y, x + w, y + r);
    g.lineTo(x + w, y + h - r); g.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    g.lineTo(x + r, y + h); g.quadraticCurveTo(x, y + h, x, y + h - r);
    g.lineTo(x, y + r); g.quadraticCurveTo(x, y, x + r, y); g.closePath();
  }
  function labelTexture(line1, line2, accent) {
    const c = document.createElement('canvas'); c.width = 512; c.height = 160;
    const g = c.getContext('2d');
    g.clearRect(0, 0, 512, 160);
    roundRectPath(g, 18, 22, 476, 116, 28);
    g.fillStyle = 'rgba(255,253,248,0.93)'; g.fill();
    g.lineWidth = 2.5; g.strokeStyle = 'rgba(12,29,40,0.16)'; g.stroke();
    g.textAlign = 'center'; g.textBaseline = 'middle';
    let fs = 46; g.font = `600 ${fs}px "Noto Sans CJK SC","PingFang SC","Microsoft YaHei",sans-serif`;
    while (g.measureText(line1).width > 420 && fs > 26) { fs -= 2; g.font = `600 ${fs}px "Noto Sans CJK SC","PingFang SC","Microsoft YaHei",sans-serif`; }
    g.fillStyle = '#0c1d28'; g.fillText(line1, 256, 64);
    g.font = '600 28px "JetBrains Mono","DejaVu Sans Mono",monospace';
    g.fillStyle = accent || '#b97b13'; g.fillText(line2, 256, 108);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
  }
  function roundedBoxGeometry(shapeW, shapeH, depth, radius) {
    const s = new THREE.Shape(); const x = -shapeW / 2, y = -shapeH / 2, r = Math.min(radius, shapeW / 2, shapeH / 2);
    s.moveTo(x + r, y); s.lineTo(x + shapeW - r, y); s.quadraticCurveTo(x + shapeW, y, x + shapeW, y + r);
    s.lineTo(x + shapeW, y + shapeH - r); s.quadraticCurveTo(x + shapeW, y + shapeH, x + shapeW - r, y + shapeH);
    s.lineTo(x + r, y + shapeH); s.quadraticCurveTo(x, y + shapeH, x, y + shapeH - r);
    s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y); s.closePath();
    const geo = new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: true, bevelSegments: 2, steps: 1, bevelSize: 0.022, bevelThickness: 0.022, curveSegments: 5 });
    geo.translate(0, 0, -depth / 2); geo.computeVertexNormals(); return geo;
  }
  function latheBaseGeometry() {
    const pts = [
      new THREE.Vector2(0.0, 0.0), new THREE.Vector2(1.38, 0.0), new THREE.Vector2(1.58, 0.06),
      new THREE.Vector2(1.63, 0.16), new THREE.Vector2(1.58, 0.25), new THREE.Vector2(1.30, 0.31),
      new THREE.Vector2(0.80, 0.34), new THREE.Vector2(0.0, 0.34),
    ];
    return new THREE.LatheGeometry(pts, 72);
  }

  async function buildAssets(renderer) {
    const loader = new THREE.TextureLoader();
    const one = async (u, srgb) => {
      try {
        const t = await loader.loadAsync(u);
        if (srgb) t.colorSpace = THREE.SRGBColorSpace;
        t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
        return t;
      } catch (e) { return null; }
    };
    const [sky, ceramic, ceramicN, gold, goldN, vent, ventN] = await Promise.all([
      one(TEX.sky, true), one(TEX.ceramic, true), one(TEX.ceramicN), one(TEX.gold, true), one(TEX.goldN), one(TEX.vent, true), one(TEX.ventN),
    ]);
    let env = null;
    if (sky) {
      sky.mapping = THREE.EquirectangularReflectionMapping;
      try {
        const pmrem = new THREE.PMREMGenerator(renderer);
        env = pmrem.fromEquirectangular(sky).texture;
        pmrem.dispose();
      } catch (e) { env = null; }
    }
    const tile = (t, x, y) => { if (!t) return null; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(x, y); t.needsUpdate = true; return t; };
    const ceramicMat = new THREE.MeshPhysicalMaterial({
      map: tile(ceramic, 2.2, 2.2), normalMap: tile(ceramicN, 2.2, 2.2), normalScale: new THREE.Vector2(0.28, 0.28),
      color: ceramic ? 0xfbfcfc : 0xeef3f4, roughness: 0.38, metalness: 0.28, clearcoat: 0.55, clearcoatRoughness: 0.24, envMapIntensity: 1.05,
    });
    const goldMat = new THREE.MeshStandardMaterial({
      map: tile(gold, 2, 2), normalMap: tile(goldN, 2, 2), normalScale: new THREE.Vector2(0.3, 0.3),
      color: gold ? 0xffffff : 0xd8a340, roughness: 0.28, metalness: 0.94, envMapIntensity: 1.35,
    });
    const ventMat = new THREE.MeshStandardMaterial({
      map: vent, normalMap: tile(ventN, 1, 1), normalScale: new THREE.Vector2(0.55, 0.55),
      color: vent ? 0xffffff : 0x263a45, roughness: 0.46, metalness: 0.68, envMapIntensity: 1.0,
    });
    const glassMat = new THREE.MeshPhysicalMaterial({
      color: 0xe8f8f5, roughness: 0.06, metalness: 0.08, transparent: true, opacity: 0.26,
      clearcoat: 1.0, clearcoatRoughness: 0.06, envMapIntensity: 1.4, depthWrite: false,
    });
    const textures = [sky, ceramic, ceramicN, gold, goldN, vent, ventN].filter(Boolean);
    return { env, ceramicMat, goldMat, ventMat, glassMat, textures, glow: {
      mint: radialTexture(hexToRgb(COLORS.mint)), gold: radialTexture(hexToRgb(COLORS.gold)), coral: radialTexture(hexToRgb(COLORS.coral)),
    }, dot: dotTexture() };
  }

  function makeRenderer(THREE, canvas) {
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
    renderer.setClearColor(0x000000, 0);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.06;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    return renderer;
  }
  function setupLights(scene) {
    scene.add(new THREE.HemisphereLight(0xffffff, 0xe2ebee, 1.35));
    const key = new THREE.DirectionalLight(0xffebc8, 2.1); key.position.set(5, 8, 6); scene.add(key);
    const rim = new THREE.DirectionalLight(0xa7deff, 1.25); rim.position.set(-6, 3.5, -4); scene.add(rim);
    const fill = new THREE.PointLight(0xffd28a, 1.0, 12); fill.position.set(0, 1.6, 2.2); scene.add(fill);
    return { key, rim, fill };
  }

  function baseInstance(kind, el, renderer, scene, camera) {
    const canvas = renderer.domElement;
    canvas.className = 'ops3d-canvas';
    canvas.setAttribute('aria-hidden', 'true');
    const tip = document.createElement('div'); tip.className = 'ops3d-tip'; tip.hidden = true;
    const inst = {
      kind, el: null, renderer, scene, camera, canvas, tip, raf: 0, disposed: false,
      visible: true, ro: null, io: null, clock: null, last: 0, listeners: [],
      adopt(node) {
        this.el = node;
        if (this.canvas.parentElement !== node) { node.appendChild(this.canvas); node.appendChild(this.tip); }
        if (!this.ro) this.ro = new ResizeObserver(() => this.resize());
        else this.ro.disconnect();
        this.ro.observe(node);
        if (!this.io) this.io = new IntersectionObserver(entries => { this.visible = entries.some(e => e.isIntersecting); }, { threshold: 0.02 });
        else this.io.disconnect();
        this.io.observe(node);
        this.resize();
      },
      resize() {
        if (!this.el) return;
        const w = Math.max(20, Math.floor(this.el.clientWidth)), h = Math.max(20, Math.floor(this.el.clientHeight));
        if (w === this._w && h === this._h) return;
        this._w = w; this._h = h;
        this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        this.renderer.setSize(w, h, false);
        this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
        if (this.composer) {
          this.composer.setPixelRatio(this.renderer.getPixelRatio());
          this.composer.setSize(w, h);
        }
      },
      bind(target, type, fn, opts) { target.addEventListener(type, fn, opts); this.listeners.push([target, type, fn, opts]); },
      startLoop(fn) {
        this.clock = new THREE.Clock();
        let frames = 0, slow = 0, downgraded = false;
        const loop = () => {
          if (this.disposed) return;
          this.raf = requestAnimationFrame(loop);
          if (!this.visible || document.hidden) { this.clock.getDelta(); return; }
          const raw = this.clock.getDelta();
          const dt = Math.min(raw, 0.05);
          // 连续慢帧（约 90 帧中过半超 45ms）自动降像素比，保交互流畅
          if (!downgraded) {
            frames++; if (raw > 0.045) slow++;
            if (frames >= 40) {
              if (slow > 22) {
                if (this.renderer.getPixelRatio() > 1.01) {
                  this.renderer.setPixelRatio(1);
                  if (this._w && this._h) {
                    this.renderer.setSize(this._w, this._h, false);
                    if (this.composer) { this.composer.setPixelRatio(1); this.composer.setSize(this._w, this._h); }
                  }
                } else if (this.composer) {
                  this.bloomEnabled = false;
                }
                downgraded = true;
              }
              frames = 0; slow = 0;
            }
          }
          fn(dt, this.clock.elapsedTime);
        };
        this.raf = requestAnimationFrame(loop);
      },
      dispose() {
        if (this.disposed) return;
        this.disposed = true;
        cancelAnimationFrame(this.raf);
        if (this.ro) this.ro.disconnect();
        if (this.io) this.io.disconnect();
        if (this.controls) { try { this.controls.dispose(); } catch (e) {} this.controls = null; }
        if (this.composer) { try { this.composer.dispose(); } catch (e) {} this.composer = null; this.bloomPass = null; }
        this.listeners.forEach(([t, ty, fn, op]) => t.removeEventListener(ty, fn, op));
        this.tip.remove();
        try { this.renderer.dispose(); } catch (e) {}
        if (this.canvas.parentElement) this.canvas.remove();
      },
    };
    return inst;
  }

  function makeControls(inst, opts) {
    const C = Orbit;
    if (!C) return null;
    const c = new C(inst.camera, inst.canvas);
    c.enableDamping = true;
    c.dampingFactor = opts.dampingFactor || 0.08;
    c.enablePan = false;
    c.rotateSpeed = opts.rotateSpeed || 0.65;
    c.zoomSpeed = opts.zoomSpeed || 0.72;
    c.minDistance = opts.minDistance;
    c.maxDistance = opts.maxDistance;
    c.minPolarAngle = opts.minPolarAngle;
    c.maxPolarAngle = opts.maxPolarAngle;
    c.target.set(opts.target[0], opts.target[1], opts.target[2]);
    c.autoRotateSpeed = opts.autoRotateSpeed || 0.38;
    c.autoRotate = !!opts.autoRotate;
    c.update();
    c.saveState();
    inst.controls = c;
    return c;
  }

  function makeComposer(inst, opts) {
    const P = Post;
    if (!P) return null;
    try {
      const comp = new P.EffectComposer(inst.renderer);
      comp.setPixelRatio(inst.renderer.getPixelRatio());
      comp.addPass(new P.RenderPass(inst.scene, inst.camera));
      const bloom = new P.UnrealBloomPass(
        new THREE.Vector2(inst._w || 512, inst._h || 512),
        opts.strength, opts.radius, opts.threshold,
      );
      bloom.blendToInput = false;
      comp.addPass(bloom);
      const outPass = new P.AlphaBloomOutputPass(bloom);
      if (opts.opacity != null) outPass.uniforms.bloomOpacity.value = opts.opacity;
      comp.addPass(outPass);
      inst.outPass = outPass;
      inst.composer = comp;
      inst.bloomPass = bloom;
      inst.bloomEnabled = true;
      // Final pass applies tone mapping; low-exposure linear keeps gold/mint accents saturated instead of ACES-desaturated
      inst.renderer.toneMapping = THREE.LinearToneMapping;
      inst.renderer.toneMappingExposure = opts.exposure != null ? opts.exposure : 0.82;
      return comp;
    } catch (e) {
      console.warn('Ops3D bloom init failed:', e && e.message ? e.message : e);
      return null;
    }
  }

  function renderScene(inst) {
    if (inst.composer && inst.bloomEnabled !== false) {
      try { inst.composer.render(); return; } catch (e) { inst.bloomEnabled = false; }
    }
    inst.renderer.render(inst.scene, inst.camera);
  }

  function stateColor(online, value) {
    if (!online) return COLORS.coral;
    if (value != null && value >= 88) return COLORS.coral;
    if (value != null && value >= 72) return COLORS.gold;
    return COLORS.mint;
  }
  function colorKey(hex) { return hex === COLORS.mint ? 'mint' : hex === COLORS.coral ? 'coral' : 'gold'; }

  // =========================================================================
  // 总览 · 机群观测核心（真实服务器数据 + 可拖拽/点击）
  // =========================================================================
  async function createFleet(el, servers, opts) {
    await loadThree();
    await loadOrbit();
    await loadPost();
    const canvas = document.createElement('canvas');
    const renderer = makeRenderer(THREE, canvas);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
    camera.position.set(0, 4.3, 7.5);
    const assets = await buildAssets(renderer);
    scene.environment = assets.env;
    setupLights(scene);
    const inst = baseInstance('fleet', el, renderer, scene, camera);
    const controls = makeControls(inst, {
      target: [0, 0.55, 0], minDistance: 5.0, maxDistance: 11.5,
      minPolarAngle: 0.55, maxPolarAngle: 1.38, autoRotate: true, autoRotateSpeed: 0.38,
      rotateSpeed: 0.6, zoomSpeed: 0.75,
    });
    const root = new THREE.Group(); scene.add(root);
    makeComposer(inst, { strength: 0.30, radius: 0.42, threshold: 1.85, opacity: 0.5, exposure: 0.82 });
    const bloomOn = !!inst.composer;
    // 底座
    const base = new THREE.Mesh(latheBaseGeometry(), assets.goldMat); base.position.y = -0.02; root.add(base);
    const baseTop = new THREE.Mesh(new THREE.CylinderGeometry(1.16, 1.28, 0.12, 72), assets.ceramicMat); baseTop.position.y = 0.34; root.add(baseTop);
    const baseGlow = new THREE.Mesh(new THREE.TorusGeometry(1.18, 0.026, 10, 120), new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.cream, bloomOn ? 1.9 : 1), transparent: true, opacity: 0.85 }));
    baseGlow.rotation.x = Math.PI / 2; baseGlow.position.y = 0.405; root.add(baseGlow);
    const orbitRing = new THREE.Mesh(new THREE.TorusGeometry(2.36, 0.017, 8, 180), assets.goldMat);
    orbitRing.rotation.x = Math.PI / 2; orbitRing.scale.y = 0.83; orbitRing.position.y = 0.12; root.add(orbitRing);
    const orbitRing2 = new THREE.Mesh(new THREE.TorusGeometry(2.72, 0.011, 8, 180), new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.gold, bloomOn ? 3.0 : 1), transparent: true, opacity: 0.34 }));
    orbitRing2.rotation.x = Math.PI / 2; orbitRing2.scale.y = 0.83; orbitRing2.position.y = 0.10; root.add(orbitRing2);

    // 中央信标
    const coreGroup = new THREE.Group(); coreGroup.position.y = 1.14; root.add(coreGroup);
    const coreMat = new THREE.MeshPhysicalMaterial({ color: 0xffe7b5, emissive: 0xffb84a, emissiveIntensity: bloomOn ? 1.7 : 1.25, roughness: 0.18, metalness: 0.22, clearcoat: 1, flatShading: true });
    const core = new THREE.Mesh(new THREE.IcosahedronGeometry(0.42, 2), coreMat); coreGroup.add(core);
    const shell = new THREE.Mesh(new THREE.SphereGeometry(0.56, 36, 26), assets.glassMat); coreGroup.add(shell);
    const coreHalo = new THREE.Sprite(new THREE.SpriteMaterial({ map: assets.glow.gold, transparent: true, opacity: 0.75, depthWrite: false, blending: THREE.AdditiveBlending }));
    coreHalo.scale.set(2.4, 2.4, 1); coreGroup.add(coreHalo);
    const ring1 = new THREE.Mesh(new THREE.TorusGeometry(0.86, 0.022, 10, 100), assets.goldMat); ring1.rotation.x = 1.1; ring1.rotation.y = 0.3; coreGroup.add(ring1);
    const ring2 = new THREE.Mesh(new THREE.TorusGeometry(1.06, 0.014, 8, 100), new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.mint, bloomOn ? 4.0 : 1), transparent: true, opacity: 0.7 })); ring2.rotation.x = 0.5; ring2.rotation.z = 0.7; coreGroup.add(ring2);
    const antenna = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.04, 0.5, 12), assets.goldMat); antenna.position.y = 0.65; coreGroup.add(antenna);
    const tipBall = new THREE.Mesh(new THREE.SphereGeometry(0.075, 18, 14), new THREE.MeshBasicMaterial({ color: hdrColor(0xfff2cf, bloomOn ? 2.3 : 1) })); tipBall.position.y = 0.92; coreGroup.add(tipBall);

    // 节点
    const nodes = [];
    const nodeGroup = new THREE.Group(); root.add(nodeGroup);
    const PICK = [];
    function clearNodes() {
      nodes.forEach(n => {
        nodeGroup.remove(n.group); root.remove(n.line);
        n.group.traverse(o => { if (o.geometry) o.geometry.dispose(); });
        [n.stripMat, n.haloMat, n.labelMat].forEach(m => { try { m.dispose(); } catch (e) {} });
        if (n.labelMat.map) { try { n.labelMat.map.dispose(); } catch (e) {} }
        try { n.lineGeo.dispose(); n.line.material.dispose(); } catch (e) {}
      });
      nodes.length = 0; PICK.length = 0;
    }
    function buildNode(s, i, total) {
      const g = new THREE.Group();
      const angle = -Math.PI / 2 + (i / Math.max(1, total)) * TAU;
      const rx = 2.32, rz = 1.92;
      const baseX = Math.cos(angle) * rx, baseZ = Math.sin(angle) * rz;
      const baseY = 0.22 + Math.cos(angle) * 0.05;
      const rotY = Math.sin(angle) * 0.20;
      // 陶瓷刀片机身
      const body = new THREE.Mesh(roundedBoxGeometry(0.78, 1.12, 0.14, 0.12), assets.ceramicMat);
      body.position.y = 0.70; body.userData.nodeIndex = i; g.add(body); PICK.push(body);
      const capTop = new THREE.Mesh(new THREE.BoxGeometry(0.80, 0.05, 0.17), assets.goldMat); capTop.position.y = 1.28; capTop.userData.nodeIndex = i; g.add(capTop); PICK.push(capTop);
      const capBot = new THREE.Mesh(new THREE.BoxGeometry(0.80, 0.05, 0.17), assets.goldMat); capBot.position.y = 0.12; capBot.userData.nodeIndex = i; g.add(capBot); PICK.push(capBot);
      // 散热前板
      const panel = new THREE.Mesh(roundedBoxGeometry(0.56, 0.66, 0.028, 0.06), assets.ventMat);
      panel.position.set(0, 0.80, 0.086); panel.userData.nodeIndex = i; g.add(panel); PICK.push(panel);
      // 状态灯条（真实状态/CPU 驱动）
      const stripMat = new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.mint, bloomOn ? 4.5 : 1) });
      const strip = new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.032, 0.022), stripMat);
      strip.position.set(0, 1.12, 0.094); strip.userData.nodeIndex = i; g.add(strip); PICK.push(strip);
      const ledMat = new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.gold, bloomOn ? 4.2 : 1) });
      [-0.18, 0, 0.18].forEach(x => { const led = new THREE.Mesh(new THREE.SphereGeometry(0.018, 8, 6), ledMat); led.position.set(x, 0.38, 0.088); g.add(led); });
      // 光晕
      const haloMat = new THREE.SpriteMaterial({ map: assets.glow.mint, transparent: true, opacity: 0.4, depthWrite: false, blending: THREE.AdditiveBlending });
      const halo = new THREE.Sprite(haloMat); halo.scale.set(1.5, 1.5, 1); halo.position.set(0, 0.72, -0.12); g.add(halo);
      // 铭牌
      const labelMat = new THREE.SpriteMaterial({ transparent: true, depthWrite: false, depthTest: false });
      const label = new THREE.Sprite(labelMat); label.scale.set(1.28, 0.40, 1); label.position.set(0, 1.73, 0.06); g.add(label);
      g.position.set(baseX, baseY, baseZ); g.rotation.y = rotY;
      nodeGroup.add(g);
      // 弹性连线
      const lineGeo = new THREE.BufferGeometry();
      const arr = new Float32Array(16 * 3); lineGeo.setAttribute('position', new THREE.BufferAttribute(arr, 3));
      const lineMat = new THREE.LineBasicMaterial({ color: COLORS.gold, transparent: true, opacity: 0.28 });
      const line = new THREE.Line(lineGeo, lineMat); root.add(line);
      const node = { data: s, group: g, baseX, baseY, baseZ, angle, phase: i * 1.37, lift: 0, liftV: 0, hoverTarget: 0, hovered: false,
        stripMat, haloMat, labelMat, label, panel, body, line, linePos: arr, lineGeo, labelKey: '', colorHex: stateColor(s.online, s.cpu) };
      nodes.push(node);
    }
    function updateNodes(list, rebuild) {
      if (rebuild) { clearNodes(); (list || []).forEach((s, i) => buildNode(s, i, (list || []).length)); }
      nodes.forEach((n, i) => {
        const s = (list || [])[i] || n.data; n.data = s;
        const col = stateColor(s.online, s.cpu);
        n.stripMat.color.setHex(col); if (bloomOn) n.stripMat.color.multiplyScalar(4.5);
        n.colorHex = col;
        n.haloMat.color.setHex(col);
        const key = `${s.short || s.name}|${s.online ? Math.round(s.cpu || 0) : 'off'}|${col}`;
        if (key !== n.labelKey) {
          n.labelKey = key;
          if (n.labelMat.map) n.labelMat.map.dispose();
          const shortName = String(s.short || s.name || s.id).slice(0, 10);
          const sub = s.online ? `${Math.round(s.cpu || 0)}% · ${s.latency_ms != null ? s.latency_ms + 'ms' : 'ON'}` : 'OFFLINE';
          n.labelMat.map = labelTexture(shortName, sub, s.online ? cssHex(col) : '#a5322a');
          n.labelMat.needsUpdate = true;
        }
      });
    }
    updateNodes(servers, true);
    let key = (servers || []).map(s => s.id).join('|');

    // 轨道浮尘（弹簧回位物理）
    const PCOUNT = 130;
    const pPos = new Float32Array(PCOUNT * 3), pCol = new Float32Array(PCOUNT * 3);
    const parts = [];
    const mintRgb = hexToRgb(COLORS.mint), goldRgb = hexToRgb(COLORS.gold), inkRgb = hexToRgb(COLORS.ink);
    for (let i = 0; i < PCOUNT; i++) {
      const c = i % 5 === 0 ? mintRgb : (i % 3 === 0 ? inkRgb : goldRgb);
      const bright = 0.55 + Math.random() * 0.45;
      pCol[i * 3] = (c.r / 255) * bright; pCol[i * 3 + 1] = (c.g / 255) * bright; pCol[i * 3 + 2] = (c.b / 255) * bright;
      parts.push({ a: Math.random() * TAU, r: 2.15 + Math.random() * 1.85, y0: 0.05 + Math.random() * 2.5, y: 0, vy: 0, w: 0.10 + Math.random() * 0.28, ph: Math.random() * TAU, amp: 0.05 + Math.random() * 0.12 });
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
    pGeo.setAttribute('color', new THREE.BufferAttribute(pCol, 3));
    const pts = new THREE.Points(pGeo, new THREE.PointsMaterial({ size: 0.075, map: assets.dot, vertexColors: true, transparent: true, opacity: 0.62, depthWrite: false, blending: THREE.AdditiveBlending }));
    root.add(pts);

    // 悬停 / 点击 / 相机轨道（three.js OrbitControls：拖拽旋转、滚轮缩放、阻尼）
    let lastInteract = performance.now();
    let down = null;
    const raycaster = new THREE.Raycaster(); const ndc = new THREE.Vector2();
    let hoverIndex = -1;
    const optsRef = { onSelect: opts && opts.onSelect };
    if (controls) {
      controls.addEventListener('start', () => { lastInteract = performance.now(); inst.canvas.style.cursor = 'grabbing'; });
      controls.addEventListener('end', () => { lastInteract = performance.now(); inst.canvas.style.cursor = hoverIndex >= 0 ? 'pointer' : 'grab'; });
    }
    function pickAt(clientX, clientY) {
      const r = inst.canvas.getBoundingClientRect();
      if (!r.width || !r.height) return -1;
      ndc.x = ((clientX - r.left) / r.width) * 2 - 1;
      ndc.y = -((clientY - r.top) / r.height) * 2 + 1;
      raycaster.setFromCamera(ndc, inst.camera);
      const hits = raycaster.intersectObjects(PICK, false);
      return hits.length ? hits[0].object.userData.nodeIndex : -1;
    }
    function setHover(idx) {
      if (idx === hoverIndex) return;
      hoverIndex = idx;
      nodes.forEach((n, i) => { n.hovered = i === idx; });
      inst.canvas.style.cursor = idx >= 0 ? 'pointer' : 'grab';
      if (idx >= 0) {
        const s = nodes[idx].data;
        const state = s.online ? '<span class="pill ok"><span class="dot ok"></span>运行中</span>' : '<span class="pill bad"><span class="dot bad"></span>离线</span>';
        inst.tip.innerHTML = `<div class="ops3d-tip-head"><b>${(s.name || s.id).replace(/[<>&]/g, '')}</b>${state}</div>
          <div class="ops3d-tip-meta mono">${(s.host || '').replace(/[<>&]/g, '')}${s.region ? ' · ' + String(s.region).replace(/[<>&]/g, '') : ''}</div>
          ${s.online ? `<div class="ops3d-tip-metrics"><span>CPU <b>${s.cpu != null ? Math.round(s.cpu * 10) / 10 + '%' : '—'}</b></span><span>内存 <b>${s.mem_pct != null ? Math.round(s.mem_pct * 10) / 10 + '%' : '—'}</b></span><span>磁盘 <b>${s.disk_pct != null ? Math.round(s.disk_pct * 10) / 10 + '%' : '—'}</b></span></div>` : `<div class="ops3d-tip-metrics"><span>最后采集 ${s.ts ? timeAgoShort(s.ts) : '未知'}</span></div>`}
          <div class="ops3d-tip-hint">拖拽 · 滚轮缩放 · 双击复位 · 点击进入</div>`;
        inst.tip.hidden = false;
      } else inst.tip.hidden = true;
    }
    function timeAgoShort(ts) { const d = Math.max(0, Math.floor(Date.now() / 1000 - ts)); return d < 60 ? '刚刚' : d < 3600 ? Math.floor(d / 60) + ' 分钟前' : Math.floor(d / 3600) + ' 小时前'; }
    inst.bind(inst.canvas, 'pointermove', e => { if (e.buttons) return; setHover(pickAt(e.clientX, e.clientY)); });
    inst.bind(inst.canvas, 'pointerleave', () => { if (!down) setHover(-1); });
    inst.bind(inst.canvas, 'dblclick', () => { if (controls) { controls.reset(); lastInteract = performance.now(); } });
    inst.bind(inst.canvas, 'pointerdown', e => {
      if (e.button != null && e.button !== 0) return;
      down = { x: e.clientX, y: e.clientY, t: performance.now() };
    });
    inst.bind(inst.canvas, 'pointerup', e => {
      if (!down) return;
      const moved = Math.abs(e.clientX - down.x) + Math.abs(e.clientY - down.y);
      const held = performance.now() - down.t;
      down = null;
      if (moved < 6 && held < 600) {
        const idx = pickAt(e.clientX, e.clientY);
        if (idx >= 0 && nodes[idx]) {
          const s = nodes[idx].data;
          if (optsRef.onSelect) optsRef.onSelect(s); else window.location.hash = '#/server/' + encodeURIComponent(s.id);
        }
      }
    });
    inst.canvas.style.cursor = 'grab';

    inst.update = (list, nextOpts) => {
      if (nextOpts && nextOpts.onSelect) optsRef.onSelect = nextOpts.onSelect;
      const newKey = (list || []).map(s => s.id).join('|');
      updateNodes(list || [], newKey !== key);
      key = newKey;
    };
    inst.startLoop((dt, t) => {
      if (controls) {
        controls.autoRotate = hoverIndex < 0 && performance.now() - lastInteract > 1400;
        controls.update();
      }
      // 中央信标呼吸
      core.rotation.y += dt * 0.35; core.rotation.x += dt * 0.12;
      coreMat.emissiveIntensity = bloomOn ? 1.65 + Math.sin(t * 1.8) * 0.3 : 1.15 + Math.sin(t * 1.8) * 0.28;
      coreHalo.material.opacity = 0.62 + Math.sin(t * 1.8) * 0.12;
      ring1.rotation.z += dt * 0.42; ring2.rotation.z -= dt * 0.3;
      baseGlow.material.opacity = 0.65 + Math.sin(t * 1.4) * 0.18;
      orbitRing2.rotation.z += dt * 0.03;
      const tipPos = inst.tip.hidden ? null : { x: 0, y: 0 };
      nodes.forEach((n, i) => {
        // 弹簧阻尼：悬停抬升
        const target = n.hovered ? 1 : 0;
        n.liftV += (target - n.lift) * 150 * dt - n.liftV * 16 * dt;
        n.lift += n.liftV * dt;
        const bob = Math.sin(t * 1.15 + n.phase) * 0.035;
        n.group.position.y = n.baseY + bob + n.lift * 0.16;
        n.group.rotation.y = Math.sin(n.angle) * 0.20 + Math.sin(t * 0.7 + n.phase) * 0.045;
        n.group.scale.setScalar(1 + n.lift * 0.055);
        n.label.position.y = 1.73 + n.lift * 0.06;
        n.haloMat.opacity = 0.30 + 0.12 * Math.sin(t * 1.5 + n.phase) + n.lift * 0.3;
        // 弹性连线（从信标到节点）
        const ax = 0, ay = 1.02, az = 0;
        const bx = n.group.position.x, by = n.group.position.y + 0.5, bz = n.group.position.z;
        const N = n.linePos.length / 3;
        for (let k = 0; k < N; k++) {
          const f = k / (N - 1);
          const sag = Math.sin(f * Math.PI) * (0.16 - n.lift * 0.05);
          n.linePos[k * 3] = ax + (bx - ax) * f;
          n.linePos[k * 3 + 1] = ay + (by - ay) * f - sag;
          n.linePos[k * 3 + 2] = az + (bz - az) * f;
        }
        n.lineGeo.attributes.position.needsUpdate = true;
        if (n.hovered && tipPos) {
          const v = new THREE.Vector3(bx, by + 0.95, bz).applyMatrix4(root.matrixWorld).project(inst.camera);
          tipPos.x = (v.x * 0.5 + 0.5) * (inst._w || 1); tipPos.y = (-v.y * 0.5 + 0.5) * (inst._h || 1);
        }
      });
      if (tipPos) {
        const w = inst._w || 400, h = inst._h || 320;
        const tw = inst.tip.offsetWidth || 220, th = inst.tip.offsetHeight || 112;
        const half = Math.min(tw / 2 + 8, w / 2);
        const tx = Math.max(half, Math.min(w - half, tipPos.x));
        const ty = Math.max(th + 12, Math.min(h - 12, tipPos.y));
        inst.tip.style.left = tx + 'px'; inst.tip.style.top = ty + 'px';
      }
      // 浮尘：轨道角速度 + 竖直弹簧回位 + 微幅漂移
      for (let i = 0; i < PCOUNT; i++) {
        const p = parts[i];
        p.vy += (p.y0 - p.y) * 1.3 * dt - p.vy * 2.0 * dt;
        p.y += p.vy * dt;
        const a = p.a + t * p.w;
        const r = p.r + Math.sin(t * 0.6 + p.ph) * p.amp;
        const y = p.y + Math.sin(t * 0.9 + p.ph) * 0.09;
        pPos[i * 3] = Math.cos(a) * r * 0.94;
        pPos[i * 3 + 1] = y;
        pPos[i * 3 + 2] = Math.sin(a) * r * 0.80;
      }
      pGeo.attributes.position.needsUpdate = true;
      renderScene(inst);
    });
    inst.dispose = ((orig) => function () {
      orig.call(this);
      clearNodes();
      [base, baseTop, orbitRing, orbitRing2, core, shell, ring1, ring2, antenna, tipBall].forEach(m => { if (m.geometry) m.geometry.dispose(); });
      [baseGlow, coreHalo, pts, coreMat, assets.ceramicMat, assets.goldMat, assets.ventMat, assets.glassMat].forEach(o => { try { o.dispose && o.dispose(); } catch (e) {} });
      Object.values(assets.glow).forEach(t => t.dispose()); assets.dot.dispose();
      assets.textures.forEach(t => { try { t.dispose(); } catch (e) {} });
      pGeo.dispose();
    })(inst.dispose);
    inst.state = () => ({
      kind: 'fleet', active: true, blades: nodes.length, servers: nodes.map(n => ({ id: n.data.id, online: !!n.data.online, cpu: n.data.cpu, color: '#' + (n.colorHex != null ? n.colorHex.toString(16).padStart(6, '0') : n.stripMat.color.getHexString()) })),
      rotation: controls ? controls.getAzimuthalAngle() : 0,
      distance: controls ? inst.camera.position.distanceTo(controls.target) : 0,
      orbit: !!controls, bloom: !!(inst.composer && inst.bloomEnabled !== false), canvas: [inst.canvas.width, inst.canvas.height],
    });
    return inst;
  }

  // =========================================================================
  // 服务器详情 · 单节点核心（三环 = CPU / 内存 / 磁盘）
  // =========================================================================
  async function createNode(el, detail) {
    await loadThree();
    await loadOrbit();
    await loadPost();
    const canvas = document.createElement('canvas');
    const renderer = makeRenderer(THREE, canvas);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 80);
    camera.position.set(0, 2.3, 6.7);
    const assets = await buildAssets(renderer);
    scene.environment = assets.env; setupLights(scene);
    const inst = baseInstance('node', el, renderer, scene, camera);
    const controls = makeControls(inst, {
      target: [0, 1.5, 0], minDistance: 4.2, maxDistance: 9.5,
      minPolarAngle: 0.78, maxPolarAngle: 1.54, autoRotate: true, autoRotateSpeed: 0.55,
      rotateSpeed: 0.65, zoomSpeed: 0.75, dampingFactor: 0.085,
    });
    const root = new THREE.Group(); scene.add(root);
    makeComposer(inst, { strength: 0.28, radius: 0.38, threshold: 1.55, opacity: 0.45, exposure: 0.82 });
    const bloomOn = !!inst.composer;
    const base = new THREE.Mesh(latheBaseGeometry(), assets.goldMat); base.scale.setScalar(1.02); root.add(base);
    const baseTop = new THREE.Mesh(new THREE.CylinderGeometry(0.98, 1.06, 0.10, 64), assets.ceramicMat); baseTop.position.y = 0.35; root.add(baseTop);
    const baseGlow = new THREE.Mesh(new THREE.TorusGeometry(1.0, 0.024, 8, 100), new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.cream, bloomOn ? 1.9 : 1), transparent: true, opacity: 0.8 }));
    baseGlow.rotation.x = Math.PI / 2; baseGlow.position.y = 0.41; root.add(baseGlow);
    // 中央塔
    const tower = new THREE.Group(); root.add(tower);
    const body = new THREE.Mesh(roundedBoxGeometry(1.02, 2.08, 0.26, 0.16), assets.ceramicMat); body.position.y = 1.44; tower.add(body);
    const capTop = new THREE.Mesh(new THREE.BoxGeometry(1.06, 0.055, 0.30), assets.goldMat); capTop.position.y = 2.51; tower.add(capTop);
    const capBot = new THREE.Mesh(new THREE.BoxGeometry(1.06, 0.055, 0.30), assets.goldMat); capBot.position.y = 0.38; tower.add(capBot);
    const panel = new THREE.Mesh(roundedBoxGeometry(0.72, 1.04, 0.035, 0.08), assets.ventMat); panel.position.set(0, 1.58, 0.158); tower.add(panel);
    const panel2 = new THREE.Mesh(roundedBoxGeometry(0.72, 0.28, 0.03, 0.05), assets.ventMat); panel2.position.set(0, 0.82, 0.158); tower.add(panel2);
    const stripMat = new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.mint, bloomOn ? 5.0 : 1) });
    const strip = new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.04, 0.026), stripMat); strip.position.set(0, 2.24, 0.166); tower.add(strip);
    const ledMat = new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.gold, bloomOn ? 4.8 : 1) });
    [-0.22, -0.07, 0.08, 0.23].forEach(x => { const led = new THREE.Mesh(new THREE.SphereGeometry(0.024, 10, 8), ledMat); led.position.set(x, 0.64, 0.165); tower.add(led); });
    const haloMat = new THREE.SpriteMaterial({ map: assets.glow.mint, transparent: true, opacity: 0.42, depthWrite: false, blending: THREE.AdditiveBlending });
    const halo = new THREE.Sprite(haloMat); halo.scale.set(3.0, 3.6, 1); halo.position.set(0, 1.5, -0.35); tower.add(halo);
    const antenna = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.05, 0.48, 12), assets.goldMat); antenna.position.y = 2.78; tower.add(antenna);
    const tipMat = new THREE.MeshBasicMaterial({ color: hdrColor(0xfff0cb, bloomOn ? 2.4 : 1) }); const tipBall = new THREE.Mesh(new THREE.SphereGeometry(0.085, 18, 14), tipMat); tipBall.position.y = 3.04; tower.add(tipBall);
    // 数据环（真实 CPU / 内存 / 磁盘百分比）
    const ringDefs = [
      { key: 'cpu', radius: 1.02, y: 1.10, tube: 0.032, color: COLORS.gold, tilt: 0.18, spin: 0.25 },
      { key: 'mem_pct', radius: 1.26, y: 1.34, tube: 0.026, color: COLORS.mint, tilt: -0.22, spin: -0.18 },
      { key: 'disk_pct', radius: 1.50, y: 1.58, tube: 0.022, color: COLORS.sky, tilt: 0.12, spin: 0.12 },
    ];
    const rings = ringDefs.map((def, i) => {
      const holder = new THREE.Group(); holder.position.y = def.y; holder.rotation.x = Math.PI / 2 + def.tilt; holder.rotation.y = i * 0.8; root.add(holder);
      const track = new THREE.Mesh(new THREE.TorusGeometry(def.radius, def.tube * 0.55, 6, 96), new THREE.MeshBasicMaterial({ color: 0x9fb3bd, transparent: true, opacity: 0.22 }));
      track.rotation.x = Math.PI / 2; holder.add(track);
      const arcMat = new THREE.MeshBasicMaterial({ color: def.color, transparent: true, opacity: 0.92 });
      const arc = new THREE.Mesh(new THREE.TorusGeometry(def.radius, def.tube, 8, 96, TAU * 0.25), arcMat);
      arc.rotation.x = Math.PI / 2; holder.add(arc);
      const bead = new THREE.Mesh(new THREE.SphereGeometry(def.tube * 1.5, 10, 8), arcMat);
      holder.add(bead);
      return { holder, arc, arcMat, bead, track, def, key: def.key, value: 0, pct: 0 };
    });
    // 浮尘
    const PCOUNT = 72; const pPos = new Float32Array(PCOUNT * 3), pCol = new Float32Array(PCOUNT * 3); const parts = [];
    const goldRgb = hexToRgb(COLORS.gold), mintRgb = hexToRgb(COLORS.mint), inkRgb = hexToRgb(COLORS.ink);
    for (let i = 0; i < PCOUNT; i++) {
      const c = i % 4 === 0 ? mintRgb : i % 3 === 0 ? inkRgb : goldRgb; const b = 0.5 + Math.random() * 0.5;
      pCol[i * 3] = c.r / 255 * b; pCol[i * 3 + 1] = c.g / 255 * b; pCol[i * 3 + 2] = c.b / 255 * b;
      parts.push({ a: Math.random() * TAU, r: 1.35 + Math.random() * 1.3, y0: 0.1 + Math.random() * 2.8, y: 0.1 + Math.random() * 2.8, vy: 0, w: 0.08 + Math.random() * 0.22, ph: Math.random() * TAU });
    }
    const pGeo = new THREE.BufferGeometry(); pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3)); pGeo.setAttribute('color', new THREE.BufferAttribute(pCol, 3));
    const pts = new THREE.Points(pGeo, new THREE.PointsMaterial({ size: 0.07, map: assets.dot, vertexColors: true, transparent: true, opacity: 0.58, depthWrite: false, blending: THREE.AdditiveBlending }));
    root.add(pts);

    let hover = 0, hoverV = 0;
    let sid = detail ? detail.id : '';
    let lastInteract = performance.now();
    const raycaster = new THREE.Raycaster(); const ndc = new THREE.Vector2(); let hovered = false;
    if (controls) {
      controls.addEventListener('start', () => { lastInteract = performance.now(); });
      controls.addEventListener('end', () => { lastInteract = performance.now(); });
    }
    inst.canvas.style.cursor = 'grab';
    inst.bind(inst.canvas, 'pointermove', e => {
      if (e.buttons) { if (hovered) { hovered = false; inst.tip.hidden = true; } return; }
      const r = inst.canvas.getBoundingClientRect(); if (!r.width) return;
      ndc.x = ((e.clientX - r.left) / r.width) * 2 - 1; ndc.y = -((e.clientY - r.top) / r.height) * 2 + 1;
      raycaster.setFromCamera(ndc, inst.camera);
      hovered = raycaster.intersectObjects([body, panel, panel2, capTop, capBot], false).length > 0;
      inst.canvas.style.cursor = hovered ? 'pointer' : 'grab';
      if (hovered && detail) {
        inst.tip.innerHTML = `<div class="ops3d-tip-head"><b>${String(detail.name || detail.id).replace(/[<>&]/g, '')}</b><span class="pill ${detail.online ? 'ok' : 'bad'}"><span class="dot ${detail.online ? 'ok' : 'bad'}"></span>${detail.online ? '运行中' : '离线'}</span></div>
          <div class="ops3d-tip-metrics"><span>CPU <b>${detail.cpu != null ? Math.round(detail.cpu * 10) / 10 + '%' : '—'}</b></span><span>内存 <b>${detail.mem_pct != null ? Math.round(detail.mem_pct * 10) / 10 + '%' : '—'}</b></span><span>磁盘 <b>${detail.disk_pct != null ? Math.round(detail.disk_pct * 10) / 10 + '%' : '—'}</b></span></div>
          <div class="ops3d-tip-hint">拖拽 · 滚轮缩放 · 双击复位 · 圆环 = 实时占用</div>`;
        inst.tip.hidden = false;
      } else inst.tip.hidden = true;
    });
    inst.bind(inst.canvas, 'pointerleave', () => { hovered = false; inst.tip.hidden = true; });
    inst.bind(inst.canvas, 'dblclick', () => { if (controls) { controls.reset(); lastInteract = performance.now(); } });

    function setRing(ring, pctVal) {
      const pct = Math.max(0, Math.min(100, Number(pctVal) || 0));
      const arcLen = pct <= 0 ? 0.0001 : TAU * (pct / 100);
      ring.arc.geometry.dispose();
      ring.arc.geometry = new THREE.TorusGeometry(ring.def.radius, ring.def.tube, 8, 96, arcLen);
      // torus 在 XY 平面，环面已绕 X 轴转 90°；珠子放在弧末尾
      const ang = arcLen;
      ring.bead.position.set(Math.cos(ang) * ring.def.radius, 0, Math.sin(ang) * ring.def.radius);
      ring.value = pct;
    }
    function updateDetail(d) {
      detail = d || detail; if (!detail) return;
      const online = !!detail.online;
      const col = stateColor(online, detail.cpu);
      stripMat.color.setHex(col); if (bloomOn) stripMat.color.multiplyScalar(5.0);
      const key = colorKey(col);
      haloMat.map = assets.glow[key]; haloMat.color.setHex(col); haloMat.needsUpdate = true;
      setRing(rings[0], detail.cpu); setRing(rings[1], detail.mem_pct); setRing(rings[2], detail.disk_pct);
      ringDefs.forEach((def, i) => { rings[i].arcMat.color.setHex(!online ? 0xa9b7be : def.color); if (bloomOn && online) rings[i].arcMat.color.multiplyScalar(i === 0 ? 3.2 : i === 2 ? 3.4 : 3.8); });
    }
    updateDetail(detail);
    inst.update = (d) => { if (!d) return; updateDetail(d); };
    inst.sid = sid;
    inst.startLoop((dt, t) => {
      if (controls) {
        controls.autoRotate = !hovered && performance.now() - lastInteract > 1400;
        controls.update();
      }
      hoverV += ((hovered ? 1 : 0) - hover) * 140 * dt - hoverV * 15 * dt; hover += hoverV * dt;
      tower.position.y = Math.sin(t * 1.05) * 0.025 + hover * 0.08;
      tower.scale.setScalar(1 + hover * 0.035);
      haloMat.opacity = 0.34 + Math.sin(t * 1.5) * 0.10 + hover * 0.25;
      coreHaloPulse(t);
      rings.forEach((r, i) => { r.holder.rotation.z = Math.sin(t * 0.42 + i) * 0.06; r.holder.rotation.y = i * 0.8 + t * r.def.spin; r.arcMat.opacity = 0.78 + Math.sin(t * 1.7 + i) * 0.12; });
      baseGlow.material.opacity = 0.62 + Math.sin(t * 1.3) * 0.16;
      for (let i = 0; i < PCOUNT; i++) {
        const p = parts[i]; p.vy += (p.y0 - p.y) * 1.4 * dt - p.vy * 2.1 * dt; p.y += p.vy * dt;
        const a = p.a + t * p.w; const rr = p.r + Math.sin(t * 0.8 + p.ph) * 0.07;
        pPos[i * 3] = Math.cos(a) * rr; pPos[i * 3 + 1] = p.y + Math.sin(t + p.ph) * 0.07; pPos[i * 3 + 2] = Math.sin(a) * rr;
      }
      pGeo.attributes.position.needsUpdate = true;
      if (hovered && detail) {
        const w = inst._w || 300, h = inst._h || 260;
        const v = new THREE.Vector3(0, 2.9, 0).applyMatrix4(root.matrixWorld).project(inst.camera);
        const tw = inst.tip.offsetWidth || 220, th = inst.tip.offsetHeight || 112;
        const half = Math.min(tw / 2 + 8, w / 2);
        const tx = Math.max(half, Math.min(w - half, (v.x * 0.5 + 0.5) * w));
        const ty = Math.max(th + 12, Math.min(h - 12, (-v.y * 0.5 + 0.5) * h));
        inst.tip.style.left = tx + 'px';
        inst.tip.style.top = ty + 'px';
      }
      renderScene(inst);
    });
    function coreHaloPulse(t) { tipMat.color.setHSL(0.11, 0.8, 0.82 + Math.sin(t * 2) * 0.06); if (bloomOn) tipMat.color.multiplyScalar(2.4); }
    inst.dispose = ((orig) => function () {
      orig.call(this);
      rings.forEach(r => { r.arc.geometry.dispose(); r.track.geometry.dispose(); r.arcMat.dispose(); r.track.material.dispose(); r.bead.geometry.dispose(); });
      [body, panel, panel2, capTop, capBot, base, baseTop, baseGlow, antenna, tipBall].forEach(m => m.geometry.dispose());
      [stripMat, ledMat, haloMat, tipMat, assets.ceramicMat, assets.goldMat, assets.ventMat, assets.glassMat].forEach(m => { try { m.dispose && m.dispose(); } catch (e) {} });
      Object.values(assets.glow).forEach(x => x.dispose()); assets.dot.dispose(); assets.textures.forEach(x => { try { x.dispose(); } catch (e) {} });
      pGeo.dispose();
    })(inst.dispose);
    inst.state = () => ({
      kind: 'node', active: true, serverId: detail && detail.id, online: !!(detail && detail.online), cpu: detail && detail.cpu, mem_pct: detail && detail.mem_pct, disk_pct: detail && detail.disk_pct,
      rotation: controls ? controls.getAzimuthalAngle() : 0, distance: controls ? inst.camera.position.distanceTo(controls.target) : 0, orbit: !!controls, bloom: !!(inst.composer && inst.bloomEnabled !== false), hover: hover,
      rings: rings.map(r => ({ key: r.key, pct: Math.round(r.value * 10) / 10 })), canvas: [inst.canvas.width, inst.canvas.height],
    });
    return inst;
  }

  // =========================================================================
  // 登录页 · 观测信标
  // =========================================================================
  async function createBeacon(el) {
    await loadThree();
    await loadPost();
    const canvas = document.createElement('canvas');
    const renderer = makeRenderer(THREE, canvas);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(33, 1, 0.1, 80);
    camera.position.set(0, 1.6, 10.4); camera.lookAt(0, 1.32, 0);
    const assets = await buildAssets(renderer);
    scene.environment = assets.env; setupLights(scene);
    const inst = baseInstance('login', el, renderer, scene, camera);
    const root = new THREE.Group(); scene.add(root);
    makeComposer(inst, { strength: 0.36, radius: 0.46, threshold: 1.4, opacity: 0.5, exposure: 0.82 });
    const bloomOn = !!inst.composer;
    root.position.set(0, -0.10, 0); root.scale.setScalar(0.9);
    // 底座
    const base = new THREE.Mesh(latheBaseGeometry(), assets.goldMat); base.scale.setScalar(0.95); root.add(base);
    const baseTop = new THREE.Mesh(new THREE.CylinderGeometry(0.92, 1.02, 0.1, 64), assets.ceramicMat); baseTop.position.y = 0.35; root.add(baseTop);
    const baseGlow = new THREE.Mesh(new THREE.TorusGeometry(0.96, 0.024, 8, 100), new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.cream, bloomOn ? 1.9 : 1), transparent: true, opacity: 0.85 }));
    baseGlow.rotation.x = Math.PI / 2; baseGlow.position.y = 0.41; root.add(baseGlow);
    // 中央信标
    const coreGroup = new THREE.Group(); coreGroup.position.y = 1.55; root.add(coreGroup);
    const coreMat = new THREE.MeshPhysicalMaterial({ color: 0xffc970, emissive: 0xff9b2e, emissiveIntensity: bloomOn ? 1.25 : 1.15, roughness: 0.22, metalness: 0.42, clearcoat: 1, flatShading: true });
    const core = new THREE.Mesh(new THREE.IcosahedronGeometry(0.56, 2), coreMat); coreGroup.add(core);
    const shell = new THREE.Mesh(new THREE.SphereGeometry(0.74, 40, 28), assets.glassMat); coreGroup.add(shell);
    const haloMat = new THREE.SpriteMaterial({ map: assets.glow.gold, transparent: true, opacity: 0.8, depthWrite: false, blending: THREE.AdditiveBlending });
    const halo = new THREE.Sprite(haloMat); halo.scale.set(3.2, 3.2, 1); coreGroup.add(halo);
    const gimbal1 = new THREE.Mesh(new THREE.TorusGeometry(1.06, 0.034, 12, 120), assets.goldMat); gimbal1.rotation.x = 1.15; gimbal1.rotation.y = 0.2; coreGroup.add(gimbal1);
    const gimbal2 = new THREE.Mesh(new THREE.TorusGeometry(1.30, 0.022, 8, 120), assets.goldMat); gimbal2.rotation.x = 0.45; gimbal2.rotation.z = 0.85; coreGroup.add(gimbal2);
    const gimbal3 = new THREE.Mesh(new THREE.TorusGeometry(1.52, 0.014, 8, 120), new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.mint, bloomOn ? 3.5 : 1), transparent: true, opacity: 0.72 })); gimbal3.rotation.x = 1.5; gimbal3.rotation.z = 0.3; coreGroup.add(gimbal3);
    const gimbal4 = new THREE.Mesh(new THREE.TorusGeometry(1.76, 0.010, 6, 120), new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.gold, bloomOn ? 2.8 : 1), transparent: true, opacity: 0.35 })); gimbal4.rotation.x = 0.25; gimbal4.rotation.y = 0.7; coreGroup.add(gimbal4);
    // 垂直陶瓷立柱
    const pillar = new THREE.Mesh(roundedBoxGeometry(0.44, 1.58, 0.2, 0.1), assets.ceramicMat); pillar.position.y = 0.95; root.add(pillar);
    const pillarPanel = new THREE.Mesh(roundedBoxGeometry(0.26, 0.66, 0.025, 0.045), assets.ventMat); pillarPanel.position.set(0, 1.02, 0.115); root.add(pillarPanel);
    const stripMat = new THREE.MeshBasicMaterial({ color: hdrColor(COLORS.mint, bloomOn ? 4.0 : 1) });
    const strip = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.03, 0.02), stripMat); strip.position.set(0, 1.8, 0.13); root.add(strip);
    const antenna = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.055, 0.58, 12), assets.goldMat); antenna.position.y = 2.8; root.add(antenna);
    const tipBall = new THREE.Mesh(new THREE.SphereGeometry(0.095, 18, 14), new THREE.MeshBasicMaterial({ color: hdrColor(0xfff2cf, bloomOn ? 2.2 : 1) })); tipBall.position.y = 3.12; root.add(tipBall);
    const tipHalo = new THREE.Sprite(new THREE.SpriteMaterial({ map: assets.glow.gold, transparent: true, opacity: 0.75, depthWrite: false, blending: THREE.AdditiveBlending })); tipHalo.scale.set(1.2, 1.2, 1); tipHalo.position.y = 3.12; root.add(tipHalo);

    // 轨道粒子
    const PCOUNT = 110; const pPos = new Float32Array(PCOUNT * 3), pCol = new Float32Array(PCOUNT * 3); const parts = [];
    const goldRgb = hexToRgb(COLORS.gold), mintRgb = hexToRgb(COLORS.mint), inkRgb = hexToRgb(COLORS.ink);
    for (let i = 0; i < PCOUNT; i++) {
      const c = i % 4 === 0 ? mintRgb : i % 3 === 0 ? inkRgb : goldRgb; const b = 0.5 + Math.random() * 0.5;
      pCol[i * 3] = c.r / 255 * b; pCol[i * 3 + 1] = c.g / 255 * b; pCol[i * 3 + 2] = c.b / 255 * b;
      parts.push({ a: Math.random() * TAU, r: 1.5 + Math.random() * 1.7, y0: 0.2 + Math.random() * 3.2, y: 0.2 + Math.random() * 3.2, vy: 0, w: 0.08 + Math.random() * 0.25, ph: Math.random() * TAU });
    }
    const pGeo = new THREE.BufferGeometry(); pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3)); pGeo.setAttribute('color', new THREE.BufferAttribute(pCol, 3));
    const pts = new THREE.Points(pGeo, new THREE.PointsMaterial({ size: 0.075, map: assets.dot, vertexColors: true, transparent: true, opacity: 0.65, depthWrite: false, blending: THREE.AdditiveBlending }));
    root.add(pts);

    let px = 0, py = 0, tx = 0, ty = 0, vx = 0, vy = 0;
    inst.bind(window, 'pointermove', e => { tx = (e.clientX / Math.max(1, window.innerWidth) - 0.5) * 2; ty = (e.clientY / Math.max(1, window.innerHeight) - 0.5) * 2; });
    inst.startLoop((dt, t) => {
      // 指针视差 + 弹簧阻尼
      vx += (tx - px) * 12 * dt - vx * 5 * dt; px += vx * dt;
      vy += (ty - py) * 12 * dt - vy * 5 * dt; py += vy * dt;
      root.rotation.y = Math.sin(t * 0.22) * 0.26 + px * 0.18;
      root.rotation.x = Math.sin(t * 0.17) * 0.05 + py * 0.09;
      core.rotation.y += dt * 0.32; core.rotation.x += dt * 0.10;
      coreMat.emissiveIntensity = bloomOn ? 1.3 + Math.sin(t * 1.7) * 0.32 : 1.32 + Math.sin(t * 1.7) * 0.3;
      haloMat.opacity = 0.68 + Math.sin(t * 1.7) * 0.12;
      gimbal1.rotation.z += dt * 0.38; gimbal2.rotation.z -= dt * 0.26; gimbal3.rotation.z += dt * 0.16; gimbal4.rotation.z -= dt * 0.1;
      baseGlow.material.opacity = 0.66 + Math.sin(t * 1.4) * 0.17;
      stripMat.color.setHSL(0.46, 0.72, 0.42 + Math.sin(t * 1.5) * 0.06); if (bloomOn) stripMat.color.multiplyScalar(4.0);
      tipHalo.material.opacity = 0.55 + Math.sin(t * 2.1) * 0.2;
      for (let i = 0; i < PCOUNT; i++) {
        const p = parts[i]; p.vy += (p.y0 - p.y) * 1.2 * dt - p.vy * 2.0 * dt; p.y += p.vy * dt;
        const a = p.a + t * p.w; const rr = p.r + Math.sin(t * 0.7 + p.ph) * 0.08;
        pPos[i * 3] = Math.cos(a) * rr; pPos[i * 3 + 1] = p.y + Math.sin(t * 0.9 + p.ph) * 0.08; pPos[i * 3 + 2] = Math.sin(a) * rr;
      }
      pGeo.attributes.position.needsUpdate = true;
      renderScene(inst);
    });
    inst.dispose = ((orig) => function () {
      orig.call(this);
      [base, baseTop, baseGlow, core, shell, gimbal1, gimbal2, gimbal3, gimbal4, pillar, pillarPanel, antenna, tipBall, halo, tipHalo].forEach(m => { if (m.geometry) m.geometry.dispose(); });
      [coreMat, haloMat, tipHalo.material, stripMat, assets.ceramicMat, assets.goldMat, assets.ventMat, assets.glassMat].forEach(m => { try { m.dispose && m.dispose(); } catch (e) {} });
      Object.values(assets.glow).forEach(x => x.dispose()); assets.dot.dispose(); assets.textures.forEach(x => { try { x.dispose(); } catch (e) {} });
      pGeo.dispose();
    })(inst.dispose);
    inst.state = () => ({ kind: 'login', active: true, bloom: !!(inst.composer && inst.bloomEnabled !== false), canvas: [inst.canvas.width, inst.canvas.height] });
    return inst;
  }

  // =========================================================================
  // 公共挂载 API
  // =========================================================================
  async function ensure(kind, el, createFn) {
    if (!el || !webglOK()) return false;
    const existing = registry.get(kind);
    if (existing) { existing.adopt(el); return true; }
    if (pending.has(kind)) { await pending.get(kind); const again = registry.get(kind); if (again) { again.adopt(el); return true; } return false; }
    const p = (async () => {
      const inst = await createFn();
      if (!el.isConnected) { inst.dispose(); return; }
      registry.set(kind, inst);
      inst.adopt(el);
    })();
    pending.set(kind, p);
    try { await p; } catch (e) { console.warn('Ops3D init failed:', e && e.message ? e.message : e); return false; } finally { pending.delete(kind); }
    const ok = registry.has(kind);
    if (ok) { el.closest('.ops3d-host') && el.closest('.ops3d-host').classList.add('has-3d'); }
    return ok;
  }
  async function mountFleet(el, servers, opts) {
    if (registry.has('fleet')) { const i = registry.get('fleet'); i.adopt(el); i.update(servers, opts); el.closest('.ops3d-host') && el.closest('.ops3d-host').classList.add('has-3d'); return true; }
    const ok = await ensure('fleet', el, () => createFleet(el, servers, opts));
    if (ok) { el.closest('.ops3d-host') && el.closest('.ops3d-host').classList.add('has-3d'); }
    return ok;
  }
  async function mountNode(el, detail, opts) {
    const ex = registry.get('node');
    if (ex) {
      if (ex.sid === (detail && detail.id)) { ex.adopt(el); ex.update(detail); el.closest('.ops3d-host') && el.closest('.ops3d-host').classList.add('has-3d'); return true; }
      ex.dispose(); registry.delete('node');
    }
    const ok = await ensure('node', el, () => createNode(el, detail));
    if (ok) { el.closest('.ops3d-host') && el.closest('.ops3d-host').classList.add('has-3d'); }
    return ok;
  }
  async function mountBeacon(el) {
    const ok = await ensure('login', el, () => createBeacon(el));
    if (ok) { el.closest('.ops3d-host') && el.closest('.ops3d-host').classList.add('has-3d'); }
    return ok;
  }
  function unmount(kind) { const i = registry.get(kind); if (i) { try { i.dispose(); } catch (e) {} registry.delete(kind); } }
  function unmountAll() { Array.from(registry.keys()).forEach(unmount); }
  function refreshFleet(servers, opts) { const i = registry.get('fleet'); if (i && i.update) i.update(servers, opts); }
  function refreshNode(detail) { const i = registry.get('node'); if (i && i.update) i.update(detail); }
  function state() { const out = {}; registry.forEach((v, k) => { if (v.state) out[k] = v.state(); }); return out; }
  window.Ops3D = { supported: webglOK, mountFleet, mountNode, mountBeacon, unmount, unmountAll, refreshFleet, refreshNode, state };
})();
