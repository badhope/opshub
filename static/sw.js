/* OpsHub PWA service worker —— network-first，离线时仅回退到本地缓存外壳；不缓存 API 与 WebSocket。 */
const CACHE = 'opshub-shell-v1.19.0';
const ASSETS = [
  '/',
  '/status',
  '/static/status.css?v=1.19.0',
  '/static/status.js?v=1.19.0',
  '/static/app.css?v=1.19.0',
  '/static/app.js?v=1.19.0',
  '/static/opsfx.js?v=1.19.0',
  '/static/ops3d.js?v=1.19.0',
  '/static/vendor/xterm.css?v=5.3.0',
  '/static/vendor/xterm.js?v=5.3.0',
  '/static/vendor/xterm-addon-fit.js?v=0.8.0',
  '/static/vendor/echarts.min.js?v=5.5.1',
  '/static/vendor/three.module.min.js',
  '/static/vendor/OrbitControls.js',
  '/static/vendor/postprocessing/EffectComposer.js',
  '/static/vendor/postprocessing/RenderPass.js',
  '/static/vendor/postprocessing/ShaderPass.js',
  '/static/vendor/postprocessing/UnrealBloomPass.js',
  '/static/vendor/postprocessing/AlphaBloomOutputPass.js',
  '/static/vendor/postprocessing/Pass.js',
  '/static/vendor/postprocessing/MaskPass.js',
  '/static/vendor/postprocessing/shaders/CopyShader.js',
  '/static/vendor/postprocessing/shaders/LuminosityHighPassShader.js',
  '/static/vendor/fuse.min.js?v=7.1.0',
  '/favicon.svg?v=1.19.0',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE).then(cache => cache.addAll(ASSETS)).catch(() => {}).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname === '/sw.js' || url.pathname === '/manifest.webmanifest') return;

  event.respondWith(
    fetch(req)
      .then(res => {
        if (res && res.ok && (url.pathname.startsWith('/static/') || url.pathname === '/' || url.pathname === '/favicon.svg')) {
          const copy = res.clone();
          caches.open(CACHE).then(cache => cache.put(req, copy)).catch(() => {});
        }
        return res;
      })
      .catch(async () => {
        const cached = await caches.match(req);
        if (cached) return cached;
        if (req.mode === 'navigate') {
          const shell = await caches.match('/');
          if (shell) return shell;
        }
        return new Response('离线 · 请检查网络后重试', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
      })
  );
});
