/* OpsHub · 全站动态背景：天空高清层（视差）+ 观测轨道弧 + 物理浮尘（指针斥力/阻尼/回位）
   轻量 2D canvas，无依赖；支持 reduced-motion 静态帧与后台暂停。 */
(function () {
  'use strict';
  const canvas = document.getElementById('ambient-fx');
  const bg = document.getElementById('bg-scene');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let W = 0, H = 0, DPR = 1;
  let particles = [];
  let raf = 0, t0 = performance.now();
  const pointer = { x: -9999, y: -9999, tx: -9999, ty: -9999, px: 0, py: 0, active: false };
  const smooth = { x: 0, y: 0, vx: 0, vy: 0 };

  function resize() {
    DPR = Math.min(window.devicePixelRatio || 1, 1.5);
    W = window.innerWidth; H = window.innerHeight;
    canvas.width = Math.max(1, Math.floor(W * DPR)); canvas.height = Math.max(1, Math.floor(H * DPR));
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    const want = W < 760 ? 26 : Math.min(74, Math.round(W * H / 26000));
    if (particles.length !== want) {
      particles = [];
      for (let i = 0; i < want; i++) {
        particles.push({
          x: Math.random() * W, y: Math.random() * H,
          vx: (Math.random() - 0.5) * 0.10, vy: -0.05 - Math.random() * 0.14,
          r: 0.7 + Math.random() * 1.8, a: 0.12 + Math.random() * 0.28,
          hue: i % 5 === 0 ? 'mint' : (i % 3 === 0 ? 'ink' : 'gold'), seed: Math.random() * 100,
        });
      }
    }
  }

  function draw(now) {
    const t = (now - t0) / 1000;
    // 平滑弹簧视差
    const targetX = pointer.active ? (pointer.x / Math.max(1, W) - 0.5) * 2 : 0;
    const targetY = pointer.active ? (pointer.y / Math.max(1, H) - 0.5) * 2 : 0;
    smooth.vx += (targetX - smooth.x) * 10 * 0.016 - smooth.vx * 4.5 * 0.016;
    smooth.vy += (targetY - smooth.y) * 10 * 0.016 - smooth.vy * 4.5 * 0.016;
    smooth.x += smooth.vx * 0.016; smooth.y += smooth.vy * 0.016;
    if (bg) bg.style.transform = `translate3d(${(smooth.x * -9).toFixed(2)}px, ${(smooth.y * -7).toFixed(2)}px, 0) scale(1.045)`;

    ctx.clearRect(0, 0, W, H);
    // 缓慢旋转的观测轨道弧（右上方与左下方各一组）
    const cx = W * 0.80, cy = H * 0.26;
    const groups = [
      { x: cx, y: cy, base: 260 + Math.min(W, H) * 0.12, color: 'rgba(185,123,19,0.22)', dash: [2, 12], speed: 0.018, squeeze: 0.62 },
      { x: cx, y: cy, base: 360 + Math.min(W, H) * 0.16, color: 'rgba(15,157,130,0.17)', dash: [1, 9], speed: -0.012, squeeze: 0.58 },
      { x: W * 0.10, y: H * 0.78, base: 190 + Math.min(W, H) * 0.08, color: 'rgba(185,123,19,0.14)', dash: [3, 14], speed: 0.024, squeeze: 0.55 },
    ];
    groups.forEach((g, gi) => {
      const ox = g.x + smooth.x * (16 + gi * 9), oy = g.y + smooth.y * (12 + gi * 7);
      for (let k = 0; k < 2; k++) {
        const r = g.base + k * 54;
        ctx.save(); ctx.translate(ox, oy); ctx.rotate(g.speed * t + gi * 1.3 + k * 0.6); ctx.scale(1, g.squeeze);
        ctx.beginPath(); ctx.setLineDash(g.dash); ctx.lineWidth = k ? 0.8 : 1.1; ctx.strokeStyle = g.color;
        ctx.arc(0, 0, r, 0.2 + gi * 0.4, Math.PI * 1.35 + gi * 0.3); ctx.stroke(); ctx.restore();
      }
      // 一个缓慢运行的小信号点
      const ang = g.speed * 2.2 * t + gi * 2.1;
      const rx = g.base, ry = g.base * g.squeeze;
      const px = ox + Math.cos(ang) * rx, py = oy + Math.sin(ang) * ry;
      ctx.beginPath(); ctx.fillStyle = gi === 1 ? 'rgba(15,157,130,0.42)' : 'rgba(227,161,38,0.46)';
      ctx.arc(px, py, 2.2, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.fillStyle = gi === 1 ? 'rgba(15,157,130,0.10)' : 'rgba(227,161,38,0.11)';
      ctx.arc(px, py, 11, 0, Math.PI * 2); ctx.fill();
    });

    // 物理浮尘：指针斥力 + 阻尼 + 缓慢上升回卷
    pointer.x += (pointer.tx - pointer.x) * 0.18;
    pointer.y += (pointer.ty - pointer.y) * 0.18;
    const dark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches; // 默认亮色，不改主题
    for (const p of particles) {
      if (pointer.active) {
        const dx = p.x - pointer.x, dy = p.y - pointer.y;
        const d2 = dx * dx + dy * dy;
        if (d2 < 150 * 150 && d2 > 0.01) {
          const d = Math.sqrt(d2); const force = (1 - d / 150) * 0.34;
          p.vx += (dx / d) * force; p.vy += (dy / d) * force;
        }
      }
      p.vx *= 0.985; p.vy *= 0.985;
      // 回到缓慢漂移的基准速度
      p.vx += (0.06 * Math.sin(p.seed + t * 0.12) - p.vx) * 0.008;
      p.vy += (-0.11 - p.vy) * 0.008;
      p.x += p.vx; p.y += p.vy;
      if (p.x < -20) p.x = W + 20; else if (p.x > W + 20) p.x = -20;
      if (p.y < -20) { p.y = H + 15; p.x = Math.random() * W; } else if (p.y > H + 20) p.y = -20;
      const tw = 0.65 + 0.35 * Math.sin(t * 0.9 + p.seed);
      const col = p.hue === 'mint' ? `rgba(15,157,130,${(p.a * tw).toFixed(3)})` : p.hue === 'ink' ? `rgba(12,29,40,${(p.a * tw * 0.65).toFixed(3)})` : `rgba(201,139,32,${(p.a * tw).toFixed(3)})`;
      ctx.beginPath(); ctx.fillStyle = col; ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill();
      if (p.r > 1.8) { ctx.beginPath(); ctx.fillStyle = p.hue === 'mint' ? 'rgba(15,157,130,0.07)' : 'rgba(227,161,38,0.07)'; ctx.arc(p.x, p.y, p.r * 4.2, 0, Math.PI * 2); ctx.fill(); }
    }
    return dark;
  }

  function loop(now) {
    if (document.hidden) { raf = 0; return; }
    draw(now);
    raf = requestAnimationFrame(loop);
  }
  function start() { if (!raf && !reduce) raf = requestAnimationFrame(loop); }
  function stop() { if (raf) { cancelAnimationFrame(raf); raf = 0; } }

  window.addEventListener('resize', () => { resize(); if (reduce) draw(performance.now()); }, { passive: true });
  window.addEventListener('pointermove', e => { pointer.active = true; pointer.tx = e.clientX; pointer.ty = e.clientY; if (pointer.x < -1000) { pointer.x = pointer.tx; pointer.y = pointer.ty; } }, { passive: true });
  window.addEventListener('pointerleave', () => { pointer.active = false; }, { passive: true });
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); else start(); });
  if (window.matchMedia) {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (mq.addEventListener) mq.addEventListener('change', () => location.reload());
  }
  resize();
  if (reduce) draw(performance.now()); else start();
  window.OpsFX = { refresh: () => { resize(); if (reduce) draw(performance.now()); } };
})();
