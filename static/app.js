/* OpsHub 前端 —— 零构建；使用本地 vendor 的 xterm.js、ECharts、three.js。所有交互通过事件委托绑定。 */
'use strict';

// ==========================================================================
// 图标
// ==========================================================================
const ICON_PATHS = {
  dashboard: '<rect x="3" y="3" width="7.5" height="7.5" rx="1.8"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="1.8"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="1.8"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.8"/>',
  server: '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01M11 7.5h6M11 16.5h6"/>',
  service: '<path d="M22 12h-4l-3 8L9 4l-3 8H2"/>',
  bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>',
  audit: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M9 12l2 2 4-4"/>',
  settings: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
  terminal: '<path d="M4 17l6-6-6-6"/><path d="M12 19h8"/>',
  refresh: '<path d="M23 4v6h-6"/><path d="M1 20v-6h6"/><path d="M3.5 9a9 9 0 0 1 14.9-3.4L23 10"/><path d="M1 14l4.6 4.4A9 9 0 0 0 20.5 15"/>',
  cpu: '<rect x="6" y="6" width="12" height="12" rx="2"/><rect x="10" y="10" width="4" height="4"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
  memory: '<rect x="3" y="7" width="18" height="10" rx="2"/><path d="M7 7v10M11 7v10M15 7v10"/>',
  disk: '<path d="M22 12H2"/><path d="M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/><path d="M6 16h.01M10 16h.01"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/>',
  menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
  x: '<path d="M18 6L6 18M6 6l12 12"/>',
  restart: '<path d="M1 4v6h6"/><path d="M23 20v-6h-6"/><path d="M20.49 9A9 9 0 0 0 5.64 5.64L1 10"/><path d="M23 14l-4.64 4.36A9 9 0 0 1 3.51 15"/>',
  play: '<path d="M6 4l14 8-14 8V4z"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.35-4.35"/>',
  external: '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><path d="M15 3h6v6"/><path d="M10 14L21 3"/>',
  chevron: '<path d="M9 6l6 6-6 6"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  key: '<path d="M21 2l-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4"/>',
  zap: '<path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
  container: '<path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/><path d="M12 13v8"/>',
  command: '<path d="M9 6l6 6-6 6"/><circle cx="5" cy="12" r="2"/><path d="M7 12h2"/>',
  compass: '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5 5-2z"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
  history: '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/><path d="M12 7v5l3 2"/>',
  tasks: '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4h6v3H9z"/><path d="M9 12l2 2 4-4"/><path d="M9 17h6"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 12l9 5 9-5"/><path d="M3 16l9 5 9-5"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
};

function icon(name, size = 18, extra = '') {
  const p = ICON_PATHS[name] || '';
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" class="${extra}" aria-hidden="true">${p}</svg>`;
}

const LOGO_MARK = `<svg class="logo-mark" viewBox="0 0 64 64" aria-hidden="true"><rect x="3" y="3" width="58" height="58" rx="15" fill="#0c1a29"/><rect x="3" y="3" width="58" height="58" rx="15" fill="none" stroke="rgba(240,168,58,.55)" stroke-width="1.5"/><circle cx="32" cy="38" r="4.8" fill="#f6e8cf"/><path d="M22.5 31.5a13 13 0 0 1 19 0" fill="none" stroke="#f0a83a" stroke-width="3.6" stroke-linecap="round"/><path d="M16.5 25a21.5 21.5 0 0 1 31 0" fill="none" stroke="#f0a83a" stroke-width="3.6" stroke-linecap="round" opacity=".6"/><path d="M25.5 46h13" stroke="#3fb8a4" stroke-width="3.6" stroke-linecap="round"/></svg>`;

// ==========================================================================
// 状态与工具
// ==========================================================================
const S = {
  me: null, overview: null, route: null, detail: null, audit: null, services: null, events: null,
  srvFilter: 'all', srvQuery: '', metricHours: 1, eventFilter: '', twofaPending: null,
  terminal: null, pollTimer: null, lastUpdated: 0, _polling: false,
  fileServerId: '', filePath: '/', fileSeq: 0, filePreviewSeq: 0,
  vault: null, vaultSecrets: {}, vaultFilter: 'all', vaultQuery: '', auditQuery: '',
  containers: null, containerServerId: '', containerSeq: 0, diagSeq: 0,
  notifications: null, alerts: null, maintenance: null, catalog: null, catalogQuery: '', catalogGroup: '',
  incidents: null, incidentStatus: 'all', incidentKind: '', tasks: null, taskRuns: null,
  srvSelected: new Set(), stackFilter: '', logTerm: null, containerLog: null, journalSeq: 0, svcTag: '', srvTag: '', ctrSub: 'containers', ctrSubData: null, hostSub: 'firewall', hostData: null, toolSub: 'files', toolServerId: '', toolData: null, toolRoots: null,
  paletteOpen: false, paletteItems: [], paletteIndex: 0, paletteSeq: 0, srvGroup: '', sessions: [], showSessions: false,
  teamUsers: null, tokens: null, _newToken: '', probes: null,
  site: { name: 'OpsHub' },
};
function siteName() { return (S.site && S.site.name) || 'OpsHub'; }
function isAdmin() { return !!(S.me && S.me.permissions && S.me.permissions.admin); }
function canOperate() { return !!(S.me && S.me.permissions && S.me.permissions.operate); }
function guardOperate() { if (canOperate()) return true; toast('当前账号为只读访客，无法执行此操作', 'err'); return false; }
function guardAdmin() { if (isAdmin()) return true; toast('仅管理员可执行此操作', 'err'); return false; }
function roleTone(role) { return role === 'admin' ? 'warn' : role === 'operator' ? 'ok' : 'neutral'; }
function fmtBps(v) { if (v == null) return '—'; if (v < 1024) return Math.round(v) + ' B/s'; if (v < 1024 * 1024) return (v / 1024).toFixed(1) + ' KB/s'; return (v / 1024 / 1024).toFixed(1) + ' MB/s'; }
function applySiteMeta() {
  document.title = `${siteName()} · 服务器管理中心`;
}

function esc(v) {
  return String(v == null ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function safeHttpUrl(v) {
  const raw = String(v || '').trim();
  if (!/^https?:\/\//i.test(raw)) return '';
  try {
    const u = new URL(raw);
    return (u.protocol === 'http:' || u.protocol === 'https:') ? raw : '';
  } catch (e) { return ''; }
}
function serverHref(id, tab) {
  return '#/server/' + encodeURIComponent(id) + (tab ? '?tab=' + encodeURIComponent(tab) : '');
}
function pad2(n) { return n < 10 ? '0' + n : '' + n; }
function fmtTime(ts) {
  if (!ts) return '—';
  const d = new Date(ts * 1000);
  return `${d.getMonth() + 1}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
}
function fmtClock(ts) {
  if (!ts) return '—';
  const d = new Date(ts * 1000);
  return `${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
}
function timeAgo(ts) {
  if (!ts) return '—';
  const s = Math.max(0, Math.floor(Date.now() / 1000 - ts));
  if (s < 45) return '刚刚';
  if (s < 3600) return Math.floor(s / 60) + ' 分钟前';
  if (s < 86400) return Math.floor(s / 3600) + ' 小时前';
  if (s < 86400 * 7) return Math.floor(s / 86400) + ' 天前';
  return fmtTime(ts);
}
function fmtUptime(sec) {
  if (sec == null) return '—';
  sec = Math.max(0, Math.floor(sec));
  const d = Math.floor(sec / 86400), h = Math.floor((sec % 86400) / 3600), m = Math.floor((sec % 3600) / 60);
  if (d > 0) return `${d} 天 ${h} 小时`;
  if (h > 0) return `${h} 小时 ${m} 分`;
  return `${m} 分钟`;
}
function fmtKB(kb) {
  if (kb == null) return '—';
  if (kb >= 1024 * 1024) return (kb / 1024 / 1024).toFixed(1).replace(/\.0$/, '') + ' GB';
  if (kb >= 1024) return (kb / 1024).toFixed(0) + ' MB';
  return kb + ' KB';
}
function pct(v) { return v == null ? '—' : (Math.round(v * 10) / 10) + '%'; }
function fmtBytes(n) {
  if (n == null) return '—';
  if (n < 1024) return n + ' B';
  if (n < 1024 * 1024) return (n / 1024).toFixed(1).replace(/\.0$/, '') + ' KB';
  return (n / 1024 / 1024).toFixed(1).replace(/\.0$/, '') + ' MB';
}
function barCls(v) { return v == null ? '' : v >= 88 ? 'bad' : v >= 72 ? 'warn' : ''; }
function bar(v) { const w = Math.max(0, Math.min(100, v || 0)); return `<div class="progress ${barCls(v)}"><i style="width:${w}%"></i></div>`; }
function truncate(s, n) { s = String(s || ''); return s.length > n ? s.slice(0, n - 1) + '…' : s; }
function fuzzyFilter(items, query, keys, threshold = 0.42) {
  const q = String(query || '').trim();
  if (!q) return items;
  if (typeof Fuse === 'undefined') {
    const low = q.toLowerCase();
    return items.filter(it => keys.some(k => String(it[k] || '').toLowerCase().includes(low)));
  }
  return new Fuse(items, { keys, threshold, ignoreLocation: true, minMatchCharLength: 1 }).search(q).map(r => r.item);
}
function cnNum(n) {
  const map = ['零', '一', '两', '三', '四', '五', '六', '七', '八', '九', '十'];
  return n >= 0 && n <= 10 ? map[n] : String(n);
}
function sparkSvg(rows, key, color) {
  const vals = (rows || []).map(p => p && p[key]).filter(v => v != null && Number.isFinite(Number(v))).map(Number);
  if (vals.length < 2) return '<div class="spark spark-empty">等待采样</div>';
  const min = Math.min(...vals), max = Math.max(...vals), span = max - min || 1;
  const pts = vals.map((v, i) => [i * (100 / (vals.length - 1)), 30 - ((v - min) / span) * 20 - 4]);
  return `<svg class="spark" viewBox="0 0 100 34" preserveAspectRatio="none" role="img" aria-label="最近 ${vals.length} 次采样：当前 ${pct(vals[vals.length - 1])}，最低 ${pct(min)}，最高 ${pct(max)}"><polyline points="${pts.map(q => q.map(v => v.toFixed(1)).join(',')).join(' ')}" fill="none" stroke="${color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" opacity=".85"/></svg>`;
}
function loginSkySvg() {
  let seed = 7; const dots = [];
  for (let i = 0; i < 64; i++) {
    seed = (seed * 9301 + 49297) % 233280; const x = seed / 233280 * 835;
    seed = (seed * 9301 + 49297) % 233280; const y = seed / 233280 * 900;
    seed = (seed * 9301 + 49297) % 233280; const r = 0.4 + seed / 233280 * 1.2;
    dots.push(`<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(2)}" fill="#35525f" opacity="${(0.10 + seed / 233280 * 0.28).toFixed(2)}"/>`);
  }
  return `<svg viewBox="0 0 835 900" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <g fill="none" stroke="rgba(185,123,19,.30)" stroke-width="1"><circle cx="628" cy="432" r="238" stroke-dasharray="2 10"/><circle cx="628" cy="432" r="172"/><circle cx="628" cy="432" r="106" stroke-dasharray="1 8"/><circle cx="628" cy="432" r="56" stroke="rgba(15,157,130,.34)"/></g>
    <g stroke="rgba(185,123,19,.5)" stroke-width="1"><line x1="628" y1="146" x2="628" y2="176"/><line x1="628" y1="688" x2="628" y2="718"/><line x1="342" y1="432" x2="372" y2="432"/><line x1="884" y1="432" x2="854" y2="432"/></g>
    ${dots.join('')}
    <circle cx="628" cy="432" r="74" fill="rgba(227,161,38,.13)"/>
    <circle cx="628" cy="432" r="20" fill="#e3a126" style="filter:drop-shadow(0 0 20px rgba(227,161,38,.55))"/>
    <circle cx="628" cy="432" r="6" fill="#fbf7ec"/>
    <g fill="#0f9d82"><circle cx="764" cy="304" r="4"/><circle cx="502" cy="338" r="3.2"/></g>
    <g fill="#d2921f"><circle cx="806" cy="522" r="3"/><circle cx="478" cy="562" r="2.6"/></g>
    <g fill="#35525f" opacity=".7"><circle cx="724" cy="624" r="2.2"/><circle cx="530" cy="236" r="2"/></g>
  </svg>`;
}
function orbitSvg(servers) {
  const pos = [[72, 96, 'start'], [288, 82, 'end'], [318, 206, 'end'], [244, 288, 'start'], [86, 268, 'start'], [150, 28, 'start']];
  const list = (servers || []).slice(0, 6);
  const nodes = list.map((s, i) => {
    const p = pos[i % pos.length];
    const raw = String(s.id || s.name || '?');
    const label = s.short || raw.split(/[-_]/)[0].slice(0, 2).toUpperCase();
    const sub = !s.online ? '离线' : (s.cpu != null ? (Math.round(s.cpu * 10) / 10) + '%' : '在线');
    const col = !s.online ? '#d74b41' : (s.cpu != null && s.cpu >= 48 ? '#d2921f' : '#0f9d82');
    return { x: p[0], y: p[1], side: p[2], label, sub, col };
  });
  return `<svg viewBox="0 0 360 330" aria-hidden="true">
    <defs><radialGradient id="hcore" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#ffe1a0" stop-opacity=".95"/><stop offset=".4" stop-color="#e3a126" stop-opacity=".28"/><stop offset="1" stop-color="#e3a126" stop-opacity="0"/></radialGradient></defs>
    <g fill="none" stroke="rgba(12,29,40,.13)" stroke-width="1"><circle cx="187" cy="166" r="60"/><circle cx="187" cy="166" r="112" stroke-dasharray="2 6"/><circle cx="187" cy="166" r="160" stroke-dasharray="1 8"/><line x1="10" y1="166" x2="350" y2="166" stroke="rgba(12,29,40,.06)"/><line x1="187" y1="8" x2="187" y2="324" stroke="rgba(12,29,40,.06)"/></g>
    <circle cx="187" cy="166" r="74" fill="url(#hcore)"/>
    <g fill="none" stroke="rgba(185,123,19,.28)" stroke-width="1">${nodes.map(n => `<path d="M187 166 Q${(187 + n.x) / 2 + 8} ${(166 + n.y) / 2 - 14} ${n.x} ${n.y}" stroke-dasharray="2 5"/>`).join('')}</g>
    ${nodes.map(n => `<g><circle cx="${n.x}" cy="${n.y}" r="13" fill="#fffdf8" stroke="rgba(12,29,40,.16)"/><circle cx="${n.x}" cy="${n.y}" r="3.6" fill="${n.col}" style="filter:drop-shadow(0 0 5px ${n.col})"/><text x="${n.x + (n.side === 'end' ? -22 : 22)}" y="${n.y - 1}" text-anchor="${n.side}" font-size="10.5" fill="#0c1d28" font-family="Noto Sans CJK SC, PingFang SC, sans-serif" font-weight="600">${esc(n.label)}</text><text x="${n.x + (n.side === 'end' ? -22 : 22)}" y="${n.y + 11}" text-anchor="${n.side}" font-size="8.5" fill="#6b808b" font-family="DejaVu Sans Mono, monospace">${esc(n.sub)}</text></g>`).join('')}
    <circle cx="187" cy="166" r="6" fill="#fff3d2" style="filter:drop-shadow(0 0 12px #e3a126)"/><circle cx="187" cy="166" r="16" fill="none" stroke="rgba(185,123,19,.5)" stroke-width="1"/><circle cx="187" cy="166" r="30" fill="none" stroke="rgba(185,123,19,.22)" stroke-width="1" stroke-dasharray="3 7"/>
    <text x="187" y="215" text-anchor="middle" font-size="8" letter-spacing="2" fill="#8a7853" font-family="DejaVu Sans Mono, monospace">BEACON · ONLINE</text>
  </svg>`;
}
function $(sel, root) { return (root || document).querySelector(sel); }
function $$(sel, root) { return Array.from((root || document).querySelectorAll(sel)); }

class ApiError extends Error { constructor(status, message, data) { super(message); this.status = status; this.data = data; } }

async function api(path, opts = {}) {
  const headers = Object.assign({}, opts.headers || {});
  if (opts.body !== undefined) headers['Content-Type'] = 'application/json';
  if (opts.method && opts.method !== 'GET' && S.me && S.me.csrf_token) headers['X-CSRF-Token'] = S.me.csrf_token;
  let res;
  try {
    res = await fetch(path, { method: opts.method || 'GET', headers, body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined, credentials: 'same-origin', cache: 'no-store' });
  } catch (e) {
    throw new ApiError(0, '网络连接失败，请检查网络');
  }
  let data = null;
  try { data = await res.json(); } catch (e) { /* ignore */ }
  if (res.status === 401) {
    if (S.me) { S.me = null; renderLogin('登录已过期，请重新登录'); }
    throw new ApiError(401, (data && data.detail) || '未登录');
  }
  if (!res.ok) throw new ApiError(res.status, (data && data.detail) || `请求失败（${res.status}）`, data);
  return data;
}

// ==========================================================================
// Toast / Modal
// ==========================================================================
function toast(msg, type = '') {
  const t = document.createElement('div');
  t.className = 'toast ' + type;
  t.textContent = msg;
  $('#toasts').appendChild(t);
  setTimeout(() => { t.style.transition = 'opacity .3s'; t.style.opacity = '0'; setTimeout(() => t.remove(), 320); }, 3200);
}

function disposeLogTerm() {
  if (S.logTerm) { try { S.logTerm.dispose(); } catch (e) {} S.logTerm = null; }
}

function closeModal() { S.filePreviewSeq += 1; disposeLogTerm(); $('#modal-root').innerHTML = ''; if (S._modalResolve) { S._modalResolve(false); S._modalResolve = null; } }

function openModal({ title = '', html = '', foot = '', wide = false }) {
  disposeLogTerm();
  $('#modal-root').innerHTML = `<div class="modal-mask" data-modal-mask>
    <div class="modal ${wide ? 'wide' : ''}" role="dialog" aria-modal="true">
      <div class="modal-head"><h3>${esc(title)}</h3><button class="icon-btn" data-action="close-modal" aria-label="关闭">${icon('x', 16)}</button></div>
      <div class="modal-body">${html}</div>
      ${foot ? `<div class="modal-foot">${foot}</div>` : ''}
    </div></div>`;
}

function confirmDialog({ title, message, okText = '确认', danger = false }) {
  return new Promise(resolve => {
    S._modalResolve = resolve;
    openModal({
      title,
      html: `<p style="padding-bottom:10px">${message}</p>`,
      foot: `<button class="btn" data-action="modal-cancel">取消</button><button class="btn ${danger ? 'danger' : 'primary'}" data-action="modal-ok">${esc(okText)}</button>`,
    });
  });
}

function outputModal(title, output, ok = true) {
  openModal({
    title,
    wide: true,
    html: `<div style="padding-bottom:8px">${ok ? '<span class="pill ok">执行成功</span>' : '<span class="pill bad">执行失败</span>'}</div><pre class="output-block">${esc(output || '（无输出）')}</pre>`,
    foot: `<button class="btn primary" data-action="close-modal">关闭</button>`,
  });
}

function logModal(title, metaHtml, text) {
  openModal({
    title, wide: true,
    html: `${metaHtml}<div id="ctr-log-term" class="ctr-log-term"></div>`,
    foot: `<button class="btn primary" data-action="close-modal">关闭</button>`,
  });
  const el = $('#ctr-log-term');
  if (!el) return;
  if (typeof Terminal === 'undefined') {
    el.className = '';
    el.innerHTML = `<pre class="output-block ctr-logs">${esc(text || '（暂无日志输出）')}</pre>`;
    return;
  }
  const term = new Terminal({
    convertEol: true, disableStdin: true, cursorBlink: false, fontSize: 12, lineHeight: 1.25, scrollback: 5000,
    theme: {
      background: '#06101a', foreground: '#d9e6eb', cursor: '#f2b441', selectionBackground: 'rgba(242,180,68,.26)',
      black: '#06101a', red: '#ff7b70', green: '#63e2c1', yellow: '#f2b441', blue: '#7ab8ff',
      magenta: '#c7a5ff', cyan: '#6fe0e6', white: '#d9e6eb', brightBlack: '#5f7684', brightRed: '#ff9d93',
      brightGreen: '#8ff0da', brightYellow: '#ffd580', brightBlue: '#a4d0ff', brightMagenta: '#dfc7ff', brightCyan: '#9beef2', brightWhite: '#f4f8fa',
    },
  });
  const fit = new FitAddon.FitAddon();
  term.loadAddon(fit); term.open(el);
  const fitNow = () => { try { fit.fit(); } catch (e) {} };
  setTimeout(fitNow, 30);
  term.write('\x1b[?25l' + (text || '（暂无日志输出）\r\n'));
  const onResize = () => fitNow();
  window.addEventListener('resize', onResize);
  S.logTerm = { dispose: () => { window.removeEventListener('resize', onResize); try { term.dispose(); } catch (e) {} } };
}

// ==========================================================================
// 登录页
// ==========================================================================
function renderLogin(msg) {
  cleanupPage();
  if (S.pollTimer) { clearInterval(S.pollTimer); S.pollTimer = null; }
  S.me = null; S.overview = null; S.detail = null;
  $('#modal-root').innerHTML = '';
  const features = [
    ['service', '实时遥测', 'CPU、内存、磁盘与负载，20 秒一轮'],
    ['terminal', 'Web 终端', '浏览器里直接连上任意一台服务器'],
    ['restart', '服务开关', '一键重启、启动、停止 systemd 单元'],
    ['bell', '事件警灯', '服务失联、证书临期自动亮灯记录'],
  ];
  $('#app').innerHTML = `<div class="login-wrap">
    <section class="login-art ops3d-host">
      <div class="login-sky">${loginSkySvg()}</div>
      <div class="login-beam"></div>
      <div class="login-3d" id="login-3d"></div>
      <div class="login-brand">${LOGO_MARK}<b id="login-brand-name">${esc(siteName())}</b><em>夜间观测站 · NIGHT OBSERVATORY</em></div>
      <div class="login-copy">
        <div class="eyebrow">NIGHT OBSERVATORY / EST. 2026</div>
        <h1>让每一台机器，<br>都有<em>一盏灯</em>照着。</h1>
        <p class="lead">散落在不同机房的服务器，都亮在这间观测站里：谁在运转、谁在休息、谁需要被照看，一眼就知道。</p>
        <div class="login-stats">
          <div><b>20 秒</b><span>METRICS INTERVAL</span></div>
          <div><b>Argon2id</b><span>PASSWORD HASH</span></div>
          <div><b>90 天</b><span>AUDIT RETENTION</span></div>
        </div>
      </div>
      <div class="login-feats">
        ${features.map((f, i) => `<div class="login-feat"><div class="n">0${i + 1}</div><b>${f[1]}</b><span>${f[2]}</span></div>`).join('')}
      </div>
      <div class="login-foot">${esc(siteName().toUpperCase())} · UNIFIED SERVER OBSERVATORY · 仅授权管理员可访问 · <a href="/status" style="color:inherit;text-decoration:underline;text-underline-offset:2px">服务状态 ↗</a></div>
    </section>
    <section class="login-panel">
      <div class="login-card">
        <div class="eyebrow">WELCOME BACK · 夜间观测</div>
        <h2>进入观测站</h2>
        <p class="sub">使用管理员账号，推门进入观测站。</p>
        <form class="login-form" id="login-form" autocomplete="off">
          <div class="login-error ${msg ? 'show' : ''}" id="login-error">${esc(msg || '')}</div>
          <div class="field"><label for="login-user">用户名 / OPERATOR</label><div class="box">${icon('user', 15)}<input id="login-user" name="username" type="text" placeholder="admin" autocomplete="username" required></div></div>
          <div class="field"><label for="login-pass">登录密码 / PASSPHRASE</label><div class="box">${icon('lock', 15)}<input id="login-pass" name="password" type="password" placeholder="请输入登录密码" autocomplete="current-password" required></div></div>
          <div class="field" id="login-code-field" style="display:none"><label for="login-code">二次验证码</label><div class="box">${icon('shield', 15)}<input id="login-code" name="code" type="text" inputmode="numeric" maxlength="6" placeholder="6 位动态验证码" autocomplete="one-time-code"></div></div>
          <div class="login-row"><label><input type="checkbox" id="login-remember"> 记住这台设备</label><span style="color:var(--faint)" class="mono">7 天内免登录</span></div>
          <button class="btn-login" type="submit" id="login-submit">进入控制台 ${icon('arrow', 16)}</button>
        </form>
        <div class="login-meta"><span id="login-version">${esc(siteName())}</span><span>HTTPS · SESSION ENCRYPTED</span></div>
        <div class="login-note">${icon('shield', 12)} 仅限授权管理员访问，所有操作都会留痕审计。</div>
      </div>
    </section>
  </div>`;
  $('#login-form').addEventListener('submit', onLoginSubmit);
  if (window.Ops3D && window.innerWidth >= 1360) window.Ops3D.mountBeacon($('#login-3d'));
  fetch('/api/site').then(r => r.json()).then(j => {
    if (j && j.name) {
      S.site = Object.assign({}, S.site, { name: j.name });
      applySiteMeta();
      const brand = $('#login-brand-name'); if (brand) brand.textContent = siteName();
    }
    const el = $('#login-version');
    if (el && j && j.version) el.textContent = siteName() + ' v' + j.version;
  }).catch(() => {});
}

async function onLoginSubmit(ev) {
  ev.preventDefault();
  const btn = $('#login-submit');
  const errEl = $('#login-error');
  const username = $('#login-user').value.trim();
  const password = $('#login-pass').value;
  const code = $('#login-code').value.trim();
  const remember = $('#login-remember').checked;
  btn.disabled = true; btn.textContent = '正在验证…'; errEl.classList.remove('show');
  try {
    const res = await fetch('/api/login', {
      method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password, code, remember }),
    });
    let data = null; try { data = await res.json(); } catch (e) {}
    if (!res.ok) {
      const detail = (data && data.detail) || '登录失败';
      if (detail.includes('二次验证')) {
        $('#login-code-field').style.display = '';
        if (detail.includes('请输入')) $('#login-code').focus();
      }
      errEl.textContent = detail; errEl.classList.add('show');
      btn.disabled = false; btn.textContent = '进入控制台';
      return;
    }
    S.me = { username: data.username, csrf_token: data.csrf_token, totp_enabled: data.totp_enabled, version: data.version, site: data.site || {} };
    if (data.site && data.site.name) S.site = Object.assign({}, S.site, { name: data.site.name });
    applySiteMeta();
    await enterApp();
  } catch (e) {
    errEl.textContent = '网络异常，请稍后再试'; errEl.classList.add('show');
    btn.disabled = false; btn.textContent = '进入控制台';
  }
}

// ==========================================================================
// 框架渲染
// ==========================================================================
const NAV_ITEMS = [
  { key: 'dashboard', label: '总览', icon: 'dashboard', href: '#/dashboard', n: '01' },
  { key: 'servers', label: '云服务器', icon: 'server', href: '#/servers', n: '02' },
  { key: 'services', label: '服务状态', icon: 'service', href: '#/services', n: '03' },
  { key: 'probes', label: '网络质量', icon: 'globe', href: '#/probes', n: '04' },
  { key: 'catalog', label: '服务目录', icon: 'compass', href: '#/catalog', n: '05' },
  { key: 'events', label: '事件告警', icon: 'bell', href: '#/events', n: '06' },
  { key: 'incidents', label: '告警历史', icon: 'history', href: '#/incidents', n: '07' },
  { key: 'tasks', label: '任务中心', icon: 'tasks', href: '#/tasks', n: '08' },
  { key: 'toolbox', label: '工具箱', icon: 'layers', href: '#/toolbox', n: '09' },
  { key: 'audit', label: '操作审计', icon: 'audit', href: '#/audit', n: '10' },
  { key: 'vault', label: '凭据库', icon: 'key', href: '#/vault', n: '11' },
  { key: 'team', label: '团队与令牌', icon: 'users', href: '#/team', n: '12' },
  { key: 'settings', label: '设置', icon: 'settings', href: '#/settings', n: '13' },
];

function visibleNavItems() {
  return NAV_ITEMS.filter(n => n.key !== 'vault' || isAdmin()).map(n => n.key === 'team'
    ? Object.assign({}, n, { label: isAdmin() ? '团队与令牌' : 'API 令牌' }) : n);
}

function renderShell() {
  const initial = (S.me.username || 'A').slice(0, 1).toUpperCase();
  $('#app').innerHTML = `<div class="shell">
    <aside class="sidebar" id="sidebar">
      <div class="side-brand">${LOGO_MARK}<div class="brand-text"><b>${esc(siteName())}</b><span>NIGHT OBSERVATORY</span></div></div>
      <div class="side-label">CONSOLE · 控制台</div>
      <nav class="side-nav">
        ${visibleNavItems().map(n => `<a class="side-link" data-nav="${n.key}" href="${n.href}">${icon(n.icon, 17)}<span>${n.label}</span><span class="n">${n.n}</span></a>`).join('')}
      </nav>
      <div class="side-bottom">
        <div class="side-user"><span class="avatar">${esc(initial)}</span><div><b>${esc(S.me.username)}</b><span>${esc((S.me.role_label || '管理员') + ' · ' + (S.me.role || 'admin').toUpperCase())}</span></div></div>
        <button class="side-logout" data-action="logout">${icon('logout', 15)} 退出登录</button>
      </div>
    </aside>
    <div class="sidebar-mask" id="sidebar-mask" data-action="close-sidebar" hidden></div>
    <div class="main">
      <header class="topbar">
        <button class="top-menu-btn" data-action="toggle-sidebar" aria-label="菜单">${icon('menu', 18)}</button>
        <div class="top-crumb" id="top-crumb"></div>
        <div class="top-right">
          <span class="top-status" id="top-status"><span class="dot ok"></span><span id="top-status-text">加载中…</span></span>
          <span class="top-updated" id="top-updated"></span>
          <button class="icon-btn palette-btn" data-action="open-palette" title="搜索与跳转（Ctrl+K）" aria-label="搜索与跳转">${icon('search', 15)}<span class="palette-label">搜索</span><span class="kbd-hint">Ctrl K</span></button>
          <button class="icon-btn" data-action="refresh-all" title="刷新数据" aria-label="刷新数据">${icon('refresh', 16)}</button>
        </div>
      </header>
      <main class="content" id="page"></main>
    </div>
  </div>`;
  updateTopbar();
}

function updateTopbar() {
  const ov = S.overview;
  if (!ov) return;
  const s = ov.summary;
  const certWarn = s.cert_min_days != null && s.cert_min_days < 14 ? 1 : 0;
  const directBad = (s.servers_total - s.servers_online) + (s.services_total - s.services_ok) + certWarn;
  const bad = Math.max(directBad, Number(s.incidents_active) || 0);
  const el = $('#top-status');
  if (!el) return;
  if (bad <= 0) {
    el.className = 'top-status';
    el.innerHTML = `<span class="dot ok"></span><span id="top-status-text">${s.servers_online} / ${s.servers_total} 在线 · 一切平稳</span>`;
  } else {
    el.className = 'top-status warn';
    el.innerHTML = `<span class="dot warn"></span><span id="top-status-text">${bad} 项需要关注${s.maintenance_active ? ` · ${s.maintenance_active} 项维护中` : ''}</span>`;
  }
  const up = $('#top-updated');
  if (up) up.textContent = 'SYNC · ' + fmtClock(S.lastUpdated || Math.floor(Date.now() / 1000));
}

function updateNav(r) {
  const activeKey = r.name === 'server' ? 'servers' : r.name;
  $$('.side-link').forEach(a => a.classList.toggle('active', a.dataset.nav === activeKey));
  const crumb = $('#top-crumb');
  if (!crumb) return;
  const titles = { dashboard: '总览', servers: '云服务器', services: '服务状态', probes: '网络质量', catalog: '服务目录', events: '事件告警', incidents: '告警历史', tasks: '任务中心', audit: '操作审计', vault: '凭据库', team: isAdmin() ? '团队与令牌' : 'API 令牌', settings: '设置' };
  if (r.name === 'server') crumb.innerHTML = `<a href="#/servers" style="color:var(--muted)">云服务器</a>${icon('chevron', 12)}<b>${esc(S.detail ? S.detail.name : r.id)}</b>`;
  else crumb.innerHTML = `<b>${titles[r.name] || esc(siteName())}</b>`;
}

function parseRoute() {
  const raw = location.hash.replace(/^#\/?/, '') || 'dashboard';
  const [p, q = ''] = raw.split('?');
  const params = new URLSearchParams(q);
  const seg = p.split('/').filter(Boolean);
  const name = seg[0] || 'dashboard';
  let tab = params.get('tab') || 'overview';
  if (name === 'server' && !['overview', 'monitor', 'services', 'containers', 'host', 'files', 'diagnostics', 'logs', 'terminal', 'audit'].includes(tab)) tab = 'overview';
  return { name, id: seg[1] || '', tab, params, raw: p };
}

function cleanupPage() {
  if (S.terminal) {
    try { S.terminal.dispose && S.terminal.dispose(); } catch (e) {}
    S.terminal = null;
  }
  if (S.logTerm) { try { S.logTerm.dispose && S.logTerm.dispose(); } catch (e) {} S.logTerm = null; }
  S.containerLog = null;
  S.journalSeq += 1;
  disposeMonitorChart();
  if (window.Ops3D) { try { window.Ops3D.unmountAll(); } catch (e) {} }
  if (S.paletteOpen) closePalette();
  S.fileSeq += 1;
  S.containerSeq += 1;
  S.diagSeq += 1;
  S.vaultSecrets = {};
  S.srvSelected = new Set();
  S.stackFilter = '';
}

let chartSeq = 0;

function disposeMonitorChart() {
  chartSeq += 1;
  if (S._chartHandler) {
    window.removeEventListener('resize', S._chartHandler);
    S._chartHandler = null;
  }
  if (S._monitorChart) {
    try { S._monitorChart.dispose(); } catch (e) {}
    S._monitorChart = null;
  }
  if (S._netChart) {
    try { S._netChart.dispose(); } catch (e) {}
    S._netChart = null;
  }
  if (S._diskChart) {
    try { S._diskChart.dispose(); } catch (e) {}
    S._diskChart = null;
  }
}

async function enterApp() {
  try { S.me = Object.assign({}, S.me, await api('/api/me')); } catch (e) { if (e.status === 401) return; }
  renderShell();
  await onRoute();
  if (!S.pollTimer) S.pollTimer = setInterval(pollTick, 10000);
}

let navSeq = 0;

async function onRoute() {
  if (!S.me) return;
  const seq = ++navSeq;
  cleanupPage();
  closeModal();
  const r = parseRoute();
  if (r.name !== 'settings') S.twofaPending = null;
  S.route = r;
  updateNav(r);
  window.scrollTo(0, 0);
  $('#sidebar') && $('#sidebar').classList.remove('open');
  $('#sidebar-mask') && ($('#sidebar-mask').hidden = true);
  const page = $('#page');
  if (!page) return;
  const alive = () => seq === navSeq;
  try {
    if (r.name === 'dashboard') {
      if (!S.overview) { const ov = await api('/api/overview'); if (!alive()) return; S.overview = ov; }
      S.lastUpdated = Math.floor(Date.now() / 1000);
      page.innerHTML = dashboardHtml();
      initDashboard3D();
      updateTopbar();
      loadDashboardWidgets();
    } else if (r.name === 'servers') {
      if (!S.overview) { const ov = await api('/api/overview'); if (!alive()) return; S.overview = ov; }
      page.innerHTML = serversPageHtml();
      initServersPage();
      updateNav(r);
    } else if (r.name === 'server') {
      await renderServerPage(r, alive);
    } else if (r.name === 'services') {
      page.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
      const [svcRes, ovRes] = await Promise.all([api('/api/services'), S.overview ? Promise.resolve(S.overview) : api('/api/overview')]);
      if (!alive()) return;
      S.services = svcRes; S.overview = ovRes;
      page.innerHTML = servicesPageHtml();
      updateNav(r);
    } else if (r.name === 'probes') {
      page.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
      const pr = await api('/api/probes');
      if (!alive()) return;
      S.probes = pr;
      page.innerHTML = probesPageHtml();
      updateNav(r);
    } else if (r.name === 'catalog') {
      page.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
      const cat = await api('/api/catalog');
      if (!alive()) return;
      S.catalog = cat;
      page.innerHTML = catalogPageHtml();
      initCatalogPage();
      updateNav(r);
    } else if (r.name === 'incidents') {
      page.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
      const inc = await api('/api/incidents?limit=300');
      if (!alive()) return;
      S.incidents = inc;
      page.innerHTML = incidentsPageHtml();
      updateNav(r);
    } else if (r.name === 'tasks') {
      page.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
      const tk = await api('/api/tasks');
      if (!alive()) return;
      S.tasks = tk;
      page.innerHTML = tasksPageHtml();
      updateNav(r);
    } else if (r.name === 'events') {
      page.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
      const ev = await api('/api/events' + (S.eventFilter ? '?level=' + encodeURIComponent(S.eventFilter) : ''));
      if (!alive()) return;
      S.events = ev;
      page.innerHTML = eventsPageHtml();
      updateNav(r);
    } else if (r.name === 'audit') {
      page.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
      const au = await api('/api/audit?limit=150');
      if (!alive()) return;
      S.audit = au;
      page.innerHTML = auditPageHtml();
      initAuditPage();
      updateNav(r);
    } else if (r.name === 'vault') {
      if (!isAdmin()) { page.innerHTML = `<div class="card"><div class="empty"><b>仅管理员可访问凭据库</b>当前账号为 ${esc(S.me.role_label || S.me.role || '只读访客')}，如需查看凭据请联系管理员。</div></div>`; updateNav(r); return; }
      page.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
      const va = await api('/api/vault');
      if (!alive()) return;
      S.vault = va;
      page.innerHTML = vaultPageHtml();
      initVaultPage();
      updateNav(r);
    } else if (r.name === 'team') {
      page.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
      try {
        const [us, tk, ss] = await Promise.all([isAdmin() ? api('/api/users') : Promise.resolve(null), api('/api/tokens'), isAdmin() ? api('/api/sessions') : Promise.resolve(null)]);
        if (!alive()) return;
        S.teamUsers = us; S.tokens = tk; S.sessions = (ss && ss.sessions) || [];
        page.innerHTML = teamPageHtml();
        bindTokenForm();
      } catch (e) { if (e.status !== 401 && alive()) page.innerHTML = `<div class="card card-pad"><div class="empty"><b>加载失败</b>${esc(e.message)}</div></div>`; }
      updateNav(r);
    } else if (r.name === 'toolbox') {
      await renderToolboxPage(alive);
      updateNav(r);
    } else if (r.name === 'settings') {
      try {
        const [nt, al, mt] = await Promise.all([api('/api/notifications'), api('/api/alerts'), api('/api/maintenance')]);
        if (!alive()) return;
        S.notifications = nt.notifications || []; S.notifyLogs = nt.logs || []; S.notifyGroups = nt.groups || []; S.silences = nt.silences || []; S.alerts = al; S.maintenance = mt;
      }
      catch (e) { if (!alive()) return; S.notifications = S.notifications || []; S.alerts = S.alerts || null; S.maintenance = S.maintenance || null; }
      if (!alive()) return;
      page.innerHTML = settingsPageHtml();
      initSettingsPage();
      updateNav(r);
    } else {
      location.hash = '#/dashboard';
    }
  } catch (e) {
    if (e.status !== 401 && alive()) page.innerHTML = `<div class="card card-pad"><div class="empty"><b>加载失败</b>${esc(e.message)}</div></div>`;
  }
}

async function pollTick() {
  if (!S.me || document.hidden || S._polling) return;
  S._polling = true;
  try {
    let ov;
    try { ov = await api('/api/overview'); } catch (e) { return; }
    S.overview = ov; S.lastUpdated = Math.floor(Date.now() / 1000); updateTopbar();
    const r = S.route;
    if (!r) return;
    if (document.querySelector('.modal-mask')) return;
    const ae = document.activeElement;
    if (ae && (ae.tagName === 'INPUT' || ae.tagName === 'TEXTAREA' || ae.tagName === 'SELECT')) return;
    if (r.name === 'dashboard') {
      if (!updateDashboardLive()) {
        const page = $('#page'); if (!page) return;
        page.innerHTML = dashboardHtml(); initDashboard3D();
      }
    } else if (r.name === 'servers') {
      const page = $('#page');
      if (!page) return;
      const y = window.scrollY;
      page.innerHTML = serversPageHtml();
      initServersPage();
      window.scrollTo(0, y);
    } else if (r.name === 'server' && r.tab === 'overview' && S.detail && S.detail.id === r.id) {
      try {
        const d = await api(`/api/servers/${encodeURIComponent(r.id)}`);
        if (S.route !== r || !S.detail || S.detail.id !== r.id) return;
        if (JSON.stringify(d) === JSON.stringify(S.detail)) return;
        S.detail = d;
        const page = $('#page');
        if (!page) return;
        const y = window.scrollY;
        cleanupPageKeepDom();
        page.innerHTML = serverDetailHtml(d, 'overview', null);
        initServer3D(d);
        updateNav(r);
        window.scrollTo(0, y);
      } catch (e) {}
    }
  } finally {
    S._polling = false;
  }
}

// ==========================================================================
// 总览
// ==========================================================================
function serverCard(s) {
  const online = s.online;
  const osName = (s.os || 'Linux').replace(' GNU/Linux', '').replace(' LTS', '');
  const region = (s.provider || s.region || '').split(' · ')[0];
  const body = online ? `
    <div class="srv-metrics">
      <div><div class="sm-k"><span>CPU</span><b>${pct(s.cpu)}</b></div><div class="sm-b">${bar(s.cpu)}</div></div>
      <div><div class="sm-k"><span>内存</span><b>${pct(s.mem_pct)}</b></div><div class="sm-b">${bar(s.mem_pct)}</div></div>
      <div><div class="sm-k"><span>磁盘</span><b>${pct(s.disk_pct)}</b></div><div class="sm-b">${bar(s.disk_pct)}</div></div>
    </div>
    <div class="srv-foot"><span>运行 ${fmtUptime(s.uptime_s)}</span><span class="lat mono">${s.services_total ? `服务 ${s.services_ok}/${s.services_total}` : ''}${s.latency_ms != null ? ` · ${s.latency_ms} ms` : ''}${s.reboot_required ? ' · 待重启' : ''}</span></div>
    ${(s.reboot_required || (s.pending_updates || 0) > 0 || (s.temp_max != null && s.temp_max >= 75) || s.smart_ok === 0 || s.zfs_ok === 0) ? `<div class="srv-fact-chips">${s.reboot_required ? '<span class="chip chip-warn">待重启</span>' : ''}${(s.pending_updates || 0) > 0 ? `<span class="chip">${s.pending_updates} 个软件包可更新</span>` : ''}${(s.temp_max != null && s.temp_max >= 75) ? `<span class="chip chip-warn">${Math.round(s.temp_max)}°C</span>` : ''}${s.smart_ok === 0 ? '<span class="chip chip-bad">SMART 异常</span>' : ''}${s.zfs_ok === 0 ? '<span class="chip chip-bad">ZFS 异常</span>' : ''}</div>` : ''}`
    : `<div class="srv-err">${esc(truncate(s.error || '无法连接服务器', 64))}</div>
       <div class="srv-foot"><span>最后数据 ${s.ts ? timeAgo(s.ts) : '无'}</span><span class="lat">离线</span></div>`;
  return `<a class="srv-card ${online ? '' : 'offline'}" href="${serverHref(s.id)}">
    <div class="srv-top">
      <div class="srv-name"><span class="dot ${online ? 'ok' : 'bad'}"></span>${esc(s.name)}</div>
      <span class="srv-region">${esc(region)}</span>
    </div>
    <div class="srv-host">${esc(s.host)} · ${esc(osName)}</div>
    ${body}
  </a>`;
}

function healthItem(item) {
  const ok = item.ok === true;
  const cls = ok ? 'ok' : item.ok === false ? 'bad' : '';
  const right = item.ok == null ? '待检查' : ok ? `${item.latency_ms != null ? item.latency_ms + ' ms' : '正常'}` : (item.status_code ? 'HTTP ' + item.status_code : '异常');
  return `<div class="svc-row"><span class="dot ${cls}"></span><div class="nm"><b>${esc(item.name)}</b><span>${esc(item.server_name)}</span></div><span class="lat">${esc(right)}</span></div>`;
}

function certItem(c) {
  const days = c.days_left;
  const cls = days == null ? 'bad' : days < 7 ? 'bad' : days < 21 ? 'warn' : '';
  const label = days == null ? '检查失败' : days <= 0 ? '已过期' : `${days} 天`;
  return `<div class="cert-row ${cls}"><span class="dot ${cls || 'ok'}"></span><span class="dm">${esc(c.host)}</span><span class="days">${label}</span></div>`;
}

function eventDot(level) { return level === 'critical' ? 'bad' : level === 'warning' ? 'warn' : 'ok'; }

function heroTitleHtml(sm) {
  const offline = sm.servers_total - sm.servers_online;
  return offline === 0
    ? `灯火通明，<br><em>${cnNum(sm.servers_total)}台机器</em>都在岗。`
    : `还有 <em>${offline} 台</em>，<br>需要被照看。`;
}
function heroKpisHtml(sm) {
  return `<div class="hero-kpi"><b>${sm.servers_online}<small>/${sm.servers_total}</small></b><span>服务器在线</span></div>
    <div class="hero-kpi mint"><b>${sm.services_ok}<small>/${sm.services_total}</small></b><span>服务健康</span></div>
    <div class="hero-kpi gold"><b>${sm.cert_min_days == null ? '—' : sm.cert_min_days}<small>天</small></b><span>证书最早到期</span></div>`;
}
function dashServicesHtml(ov) {
  const sm = ov.summary;
  const svcs = (ov.services || []).slice().sort((a, b) => (b.ok === false ? 1 : 0) - (a.ok === false ? 1 : 0));
  return { meta: `${sm.services_ok} / ${sm.services_total} 正常`, list: svcs.length ? svcs.map(healthItem).join('') : '<div class="mini-empty">还没有配置健康检查</div>' };
}
function dashCertHtml(ov) {
  const certs = ov.certs || [];
  return { meta: `${certs.length} 个域名`, list: certs.length ? certs.map(certItem).join('') : '<div class="mini-empty">证书检查中…</div>' };
}
function dashboardHtml() {
  const ov = S.overview;
  if (!ov) return `<div class="loading-wrap"><div class="spinner"></div></div>`;
  const sm = ov.summary;
  const servers = ov.servers || [];
  const latestTs = servers.reduce((m, x) => Math.max(m, x.ts || 0), 0);
  const svc = dashServicesHtml(ov), cert = dashCertHtml(ov);
  return `
  <div class="page-head">
    <div><div class="eyebrow">OVERVIEW · 实时值守</div><h1>总览</h1><p class="sub">整座机房的呼吸，一屏之内。每 10 秒自动刷新。</p></div>
    <div class="head-actions"><a class="btn" href="#/catalog">${icon('compass', 15)} 服务目录</a><button class="btn" data-action="refresh-all">${icon('refresh', 15)} 刷新</button></div>
  </div>
  ${maintBannerHtml(ov.maintenance || [])}
  <div class="dash-top">
    <div class="dash-left">
      <section class="card hero ops3d-host">
        <div class="hero-left">
          <div class="eyebrow">NETWORK PULSE · 实时</div>
          <div class="hero-title" id="hero-title">${heroTitleHtml(sm)}</div>
          <div class="hero-sub" id="hero-sub">${latestTs ? `最后采集于 ${fmtClock(latestTs)}` : '等待首次采集'} · 每 20 秒一轮 · 自动刷新</div>
          <div class="hero-kpis" id="hero-kpis">${heroKpisHtml(sm)}</div>
        </div>
        <div class="hero-3d" id="fleet-3d"><span class="hero-3d-cap">3D OBSERVATORY · 拖拽旋转 · 滚轮缩放 · 双击复位 · 点击节点进入</span></div>
        <div class="orbit">${orbitSvg(servers)}</div>
        <a class="more hero-foot-link" href="#/servers">查看观测网络 →</a>
      </section>
      <div class="servers-section">
        <div class="sec-head"><h2>云服务器 <small>${sm.servers_online} / ${sm.servers_total} ONLINE</small></h2><a class="more" href="#/servers">查看全部 →</a></div>
        <div class="srv-grid" id="dash-srv-grid">${servers.map(serverCard).join('')}</div>
      </div>
    </div>
    <aside class="dash-side">
      <div class="card side-card svc-card">
        <div class="card-head"><h3>${icon('service', 15)} 服务健康</h3><span class="meta" id="dash-svc-meta">${svc.meta}</span></div>
        <div class="h-list" id="dash-svc-list">${svc.list}</div>
      </div>
      <div class="card side-card cert-card">
        <div class="card-head"><h3>${icon('lock', 15)} 证书有效期</h3><span class="meta" id="dash-cert-meta">${cert.meta}</span></div>
        <div id="dash-cert-list">${cert.list}</div>
      </div>
    </aside>
  </div>`;
}

function initDashboard3D() {
  const el = $('#fleet-3d');
  if (!el || !window.Ops3D) return;
  const servers = (S.overview && S.overview.servers) || [];
  const opts = { onSelect: s => { location.hash = serverHref(s.id); } };
  window.Ops3D.mountFleet(el, servers, opts).then(ok => {
    const host = el.closest('.ops3d-host');
    if (host) host.classList.toggle('has-3d', !!ok);
  }).catch(() => {});
}

function updateDashboardLive() {
  const ov = S.overview;
  if (!ov || !$('#dash-srv-grid')) return false;
  const sm = ov.summary;
  const servers = ov.servers || [];
  const latestTs = servers.reduce((m, x) => Math.max(m, x.ts || 0), 0);
  const ht = $('#hero-title'); if (ht) ht.innerHTML = heroTitleHtml(sm);
  const hs = $('#hero-sub'); if (hs) hs.textContent = `${latestTs ? `最后采集于 ${fmtClock(latestTs)}` : '等待首次采集'} · 每 20 秒一轮 · 自动刷新`;
  const hk = $('#hero-kpis'); if (hk) hk.innerHTML = heroKpisHtml(sm);
  const g = $('#dash-srv-grid'); if (g) g.innerHTML = servers.map(serverCard).join('');
  const svc = dashServicesHtml(ov), cert = dashCertHtml(ov);
  const sl = $('#dash-svc-list'); if (sl) sl.innerHTML = svc.list;
  const sme = $('#dash-svc-meta'); if (sme) sme.textContent = svc.meta;
  const cl = $('#dash-cert-list'); if (cl) cl.innerHTML = cert.list;
  const cme = $('#dash-cert-meta'); if (cme) cme.textContent = cert.meta;
  if (window.Ops3D) window.Ops3D.refreshFleet(servers, { onSelect: s => { location.hash = serverHref(s.id); } });
  return true;
}

// ==========================================================================
// 云服务器列表
// ==========================================================================
function filteredServers() {
  const list = ((S.overview && S.overview.servers) || []).filter(s => {
    if (S.srvFilter === 'online' && !s.online) return false;
    if (S.srvFilter === 'offline' && s.online) return false;
    if (S.srvTag && !(s.tags || []).includes(S.srvTag)) return false;
    if (S.srvGroup) {
      const g = (((S.overview && S.overview.groups) || []).find(x => x.name === S.srvGroup));
      if (!g || !(g.server_ids || []).includes(s.id)) return false;
    }
    return true;
  });
  return fuzzyFilter(list, S.srvQuery, ['name', 'host', 'hostname', 'provider', 'region', 'os', 'desc', 'tags'], 0.55);
}

function serversTableView(list) {
  if (!list.length) return `<div class="card"><div class="empty"><b>没有匹配的服务器</b>换个关键词或筛选条件试试</div></div>`;
  const allChecked = list.length > 0 && list.every(s => S.srvSelected.has(s.id));
  const rows = list.map(s => `<tr>
    <td class="srv-check-cell"><input type="checkbox" class="srv-check" data-action="srv-select" data-id="${esc(s.id)}" ${S.srvSelected.has(s.id) ? 'checked' : ''} aria-label="选择 ${esc(s.name)}"></td>
    <td><div class="cell-instance"><span class="dot ${s.online ? 'ok' : 'bad'}"></span><div><a class="inst-name" href="${serverHref(s.id)}">${esc(s.name)}</a><div class="inst-host">${esc(s.hostname || s.host)}</div></div></div></td>
    <td><span class="chip">${esc(s.provider || '')}${s.region ? ' · ' + esc(s.region) : ''}</span></td>
    <td class="ip-cell">${esc(s.host)}${s.port && s.port !== 22 ? ':' + s.port : ''}</td>
    <td>${s.online ? '<span class="pill ok"><span class="dot ok"></span>运行中</span>' : '<span class="pill bad"><span class="dot bad"></span>离线</span>'}</td>
    <td><div class="metric-cell">${s.online ? bar(s.cpu) + `<span>${pct(s.cpu)}</span>` : '<span style="color:var(--faint)">—</span>'}</div></td>
    <td><div class="metric-cell">${s.online ? bar(s.mem_pct) + `<span>${pct(s.mem_pct)}</span>` : '<span style="color:var(--faint)">—</span>'}</div></td>
    <td><div class="metric-cell">${s.online ? bar(s.disk_pct) + `<span>${pct(s.disk_pct)}</span>` : '<span style="color:var(--faint)">—</span>'}</div></td>
    <td class="nowrap" style="color:var(--muted);font-size:12px">${s.online ? fmtUptime(s.uptime_s) : '—'}</td>
    <td><div class="ops-cell"><a class="btn sm" href="${serverHref(s.id)}">详情</a><a class="btn sm primary" href="${serverHref(s.id, 'terminal')}">${icon('terminal', 13)} 终端</a></div></td>
  </tr>`).join('');
  return `<div class="table-wrap desk-only"><table class="data-table">
    <thead><tr><th class="srv-check-cell"><input type="checkbox" class="srv-check" data-action="srv-select-all" ${allChecked ? 'checked' : ''} aria-label="全选当前列表"></th><th>实例</th><th>机房</th><th>公网 IP</th><th>状态</th><th>CPU</th><th>内存</th><th>磁盘</th><th>运行时长</th><th>操作</th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    <div class="mobile-list">${list.map(s => `<div class="srv-m-select ${S.srvSelected.has(s.id) ? 'selected' : ''}"><label class="srv-check-m"><input type="checkbox" class="srv-check" data-action="srv-select" data-id="${esc(s.id)}" ${S.srvSelected.has(s.id) ? 'checked' : ''} aria-label="选择 ${esc(s.name)}"><span>选择</span></label>${serverCard(s)}</div>`).join('')}</div>`;
}

function batchBarHtml() {
  if (!canOperate()) return `<div class="batch-bar" id="batch-bar"><div class="batch-info">当前账号为只读访客（${esc(S.me.role_label || '只读访客')}），仅可查看数据、日志与详情。</div></div>`;
  const ids = Array.from(S.srvSelected);
  const n = ids.length;
  return `<div class="batch-bar ${n ? 'active' : ''}" id="batch-bar">
    <div class="batch-info">${n ? `已选 <b>${n}</b> 台服务器` : '勾选服务器后可批量刷新数据、只读巡检，或按白名单批量重启服务'}</div>
    <div class="batch-actions">
      <button class="btn sm" data-action="batch-refresh" ${n ? '' : 'disabled'}>${icon('refresh', 13)} 批量刷新</button>
      <button class="btn sm" data-action="batch-diagnose" ${n ? '' : 'disabled'}>${icon('cpu', 13)} 批量只读巡检</button>
      <button class="btn sm danger" data-action="batch-units" ${n ? '' : 'disabled'}>${icon('restart', 13)} 批量重启 / 操作服务</button>
      ${n ? `<button class="btn sm" data-action="batch-clear">清空选择</button>` : ''}
    </div>
  </div>`;
}

function updateBatchBar() {
  const bar = $('#batch-bar'); if (!bar) return;
  const tmp = document.createElement('div'); tmp.innerHTML = batchBarHtml(); bar.replaceWith(tmp.firstElementChild);
  $$('.srv-check[data-action="srv-select"]').forEach(el => {
    const on = S.srvSelected.has(el.dataset.id);
    el.checked = on;
    const wrap = el.closest('.srv-m-select'); if (wrap) wrap.classList.toggle('selected', on);
  });
  const list = filteredServers();
  const all = $('[data-action="srv-select-all"]');
  if (all) all.checked = list.length > 0 && list.every(s => S.srvSelected.has(s.id));
}

async function reloadServersOverview() {
  try { S.overview = await api('/api/overview'); S.lastUpdated = Math.floor(Date.now() / 1000); updateTopbar(); } catch (e) {}
  if (S.route && S.route.name === 'servers') {
    const y = window.scrollY;
    $('#page').innerHTML = serversPageHtml(); initServersPage(); window.scrollTo(0, y);
  }
}

async function openBatchUnitsModal() {
  const ids = Array.from(S.srvSelected);
  if (!ids.length) return;
  let details;
  try { details = await Promise.all(ids.map(id => api(`/api/servers/${encodeURIComponent(id)}`))); }
  catch (e) { toast(e.message, 'err'); return; }
  const entries = [];
  details.forEach(d => (d.units || []).filter(u => u.control !== false).forEach(u => entries.push({
    sid: d.id, sname: d.name, unit: u.name, scope: u.scope, label: u.label || '', state: u.state || 'unknown',
  })));
  if (!entries.length) { toast('所选服务器没有可控制的白名单单元', 'err'); return; }
  S._batchUnits = entries;
  const items = entries.map((u, i) => `<label class="bu-item"><input type="checkbox" data-bu-idx="${i}"><span class="dot ${u.state === 'active' ? 'ok' : u.state === 'failed' ? 'bad' : ''}"></span><span class="bu-sname">${esc(u.sname)}</span><span class="mono">${esc(u.unit)}</span><span class="bu-label">${esc(u.label || '')}</span><span class="bu-state">${esc(u.state)}</span></label>`).join('');
  openModal({
    title: '批量操作 · 白名单服务', wide: true,
    html: `<div class="batch-units-intro">从已选 ${ids.length} 台服务器中找到 <b>${entries.length}</b> 个可控制的白名单单元。勾选要操作的项，输入确认词后执行；每台服务器会分别记入操作审计。</div>
      <div class="bu-toolbar"><label>动作 <select id="bu-action"><option value="restart">重启服务</option><option value="start">启动服务</option><option value="stop">停止服务</option></select></label><button type="button" class="btn sm" id="bu-check-all">全选</button><button type="button" class="btn sm" id="bu-check-none">清空</button></div>
      <form id="batch-units-form" class="batch-units-form">
        <div class="bu-list" id="bu-list">${items}</div>
        <div class="field bu-confirm-field"><label for="bu-confirm">输入确认词 <span class="mono" id="bu-confirm-word">RESTART</span> 后执行</label><input id="bu-confirm" autocomplete="off" spellcheck="false" placeholder="RESTART"></div>
      </form>`,
    foot: `<button class="btn" data-action="close-modal">取消</button><button class="btn danger" type="submit" form="batch-units-form" id="bu-submit">执行批量操作</button>`,
  });
  const actionEl = $('#bu-action'), wordEl = $('#bu-confirm-word'), confirmEl = $('#bu-confirm');
  const syncWord = () => {
    const word = (actionEl.value || 'restart').toUpperCase();
    if (wordEl) wordEl.textContent = word;
    if (confirmEl) { confirmEl.placeholder = word; confirmEl.value = ''; }
  };
  if (actionEl) actionEl.addEventListener('change', syncWord);
  const checkAll = $('#bu-check-all'), checkNone = $('#bu-check-none');
  if (checkAll) checkAll.addEventListener('click', () => $$('#bu-list input[type="checkbox"]').forEach(x => { x.checked = true; }));
  if (checkNone) checkNone.addEventListener('click', () => $$('#bu-list input[type="checkbox"]').forEach(x => { x.checked = false; }));
  const form = $('#batch-units-form');
  if (form) form.addEventListener('submit', async ev => {
    ev.preventDefault();
    const action = actionEl.value || 'restart';
    const word = action.toUpperCase();
    if ((confirmEl.value || '').trim().toUpperCase() !== word) { toast(`请输入确认词 ${word}`, 'err'); confirmEl.focus(); return; }
    const picked = $$('#bu-list input[type="checkbox"]:checked').map(x => entries[Number(x.dataset.buIdx)]).filter(Boolean);
    if (!picked.length) { toast('请至少勾选一个服务单元', 'err'); return; }
    const btn = $('#bu-submit'); if (btn) { btn.disabled = true; btn.textContent = '正在执行…'; }
    try {
      const res = await api('/api/batch/units/action', { method: 'POST', body: {
        confirm: word,
        items: picked.map(u => ({ server_id: u.sid, unit: u.unit, scope: u.scope, action })),
      } });
      const label = { restart: '重启', start: '启动', stop: '停止' }[action] || action;
      const text = (res.items || []).map(x => `${x.ok ? '✓' : '✗'} ${x.server_name} · ${x.unit}${x.ok ? ' → ' + (x.state || '已执行') : ' → 失败（退出码 ' + x.rc + '）'}\n${truncate(x.output || '', 200)}`).join('\n\n');
      closeModal();
      outputModal(`批量${label}结果（成功 ${res.ok_count}/${res.total}）`, text || '（无输出）', res.ok_count === res.total);
      await reloadServersOverview();
    } catch (e) {
      toast(e.message, 'err');
      if (btn) { btn.disabled = false; btn.textContent = '执行批量操作'; }
    }
  });
}

function serversPageHtml() {
  const all = (S.overview && S.overview.servers) || [];
  const onlineN = all.filter(s => s.online).length;
  const list = filteredServers();
  const onlineList = all.filter(s => s.online);
  const avgCpu = onlineList.length ? (onlineList.reduce((a, s) => a + (s.cpu || 0), 0) / onlineList.length) : null;
  const latList = onlineList.map(s => s.latency_ms).filter(v => v != null);
  const avgLat = latList.length ? latList.reduce((a, b) => a + b, 0) / latList.length : null;
  const sm = (S.overview && S.overview.summary) || {};
  return `
  <div class="page-head">
    <div><div class="eyebrow">FLEET · 机群</div><h1>云服务器</h1><p class="sub">共 ${all.length} 台 · ${onlineN} 台在线 · 点击实例查看详情或打开终端</p></div>
    <div class="head-actions"><button class="btn" data-action="refresh-all">${icon('refresh', 15)} 刷新</button></div>
  </div>
  <div class="stat-row">
    <div class="stat-box"><div><div class="lab">在线服务器</div><div class="val mint">${onlineN} <small>/ ${all.length} 台</small></div></div>${icon('server', 21)}</div>
    <div class="stat-box"><div><div class="lab">服务健康</div><div class="val">${sm.services_ok ?? '—'} <small>/ ${sm.services_total ?? '—'} 个</small></div></div>${icon('service', 21)}</div>
    <div class="stat-box"><div><div class="lab">平均 CPU 负载</div><div class="val">${avgCpu == null ? '—' : (Math.round(avgCpu * 10) / 10)}<small>%</small></div></div>${icon('cpu', 21)}</div>
    <div class="stat-box"><div><div class="lab">平均采集延迟</div><div class="val gold">${avgLat == null ? '—' : (avgLat >= 1000 ? (avgLat / 1000).toFixed(1) + '<small>s</small>' : Math.round(avgLat) + '<small>ms</small>')}</div></div>${icon('clock', 21)}</div>
  </div>
  <div class="toolbar">
    <div class="search-box">${icon('search', 15)}<input id="srv-search" type="search" placeholder="搜索名称、IP、机房、标签…" value="${esc(S.srvQuery)}" autocomplete="off"></div>
    <div class="filter-chips">
      <button class="filter-chip ${S.srvFilter === 'all' ? 'active' : ''}" data-action="srv-filter" data-filter="all">全部 <span class="n">${all.length}</span></button>
      <button class="filter-chip ${S.srvFilter === 'online' ? 'active' : ''}" data-action="srv-filter" data-filter="online">运行中 <span class="n">${onlineN}</span></button>
      <button class="filter-chip ${S.srvFilter === 'offline' ? 'active' : ''}" data-action="srv-filter" data-filter="offline">离线 <span class="n">${all.length - onlineN}</span></button>
    </div>
    <div class="toolbar-right">显示 ${list.length} 台</div>
  </div>
  ${(() => { const tags = [...new Set(all.flatMap(s => s.tags || []))]; if (!tags.length) return ''; if (S.srvTag && !tags.includes(S.srvTag)) S.srvTag = ''; return `<div class="tag-filter-row"><span class="tag-filter-label">标签</span><button class="filter-chip ${!S.srvTag ? 'active' : ''}" data-action="srv-tag" data-tag="">全部</button>${tags.map(t => `<button class="filter-chip ${S.srvTag === t ? 'active' : ''}" data-action="srv-tag" data-tag="${esc(t)}">#${esc(t)}</button>`).join('')}${S.srvTag && canOperate() ? `<button class="btn sm" data-action="srv-tag-select">按 #${esc(S.srvTag)} 全选</button>` : ''}</div>`; })()}
  ${(() => { const gs = (S.overview && S.overview.groups) || []; if (!gs.length) return ''; if (S.srvGroup && !gs.some(g => g.name === S.srvGroup)) S.srvGroup = ''; return `<div class="tag-filter-row"><span class="tag-filter-label">分组</span><button class="filter-chip ${!S.srvGroup ? 'active' : ''}" data-action="srv-group" data-group="">全部</button>${gs.map(g => `<button class="filter-chip ${S.srvGroup === g.name ? 'active' : ''}" data-action="srv-group" data-group="${esc(g.name)}">${esc(g.name)} (${(g.server_ids || []).length})</button>`).join('')}</div>`; })()}
  ${batchBarHtml()}
  <div id="srv-list">${serversTableView(list)}</div>`;
}

function refreshServerList() {
  const el = $('#srv-list');
  if (el) el.innerHTML = serversTableView(filteredServers());
}

function initServersPage() {
  const input = $('#srv-search');
  if (input) {
    input.addEventListener('input', () => { S.srvQuery = input.value; refreshServerList(); });
  }
}

// ==========================================================================
// 服务器详情
// ==========================================================================
function statePill(state) {
  if (state === 'active') return `<span class="pill ok"><span class="dot ok"></span>运行中</span>`;
  if (state === 'failed') return `<span class="pill bad">失败</span>`;
  if (state === 'activating' || state === 'reloading') return `<span class="pill warn">启动中</span>`;
  if (state === 'inactive' || state === 'dead') return `<span class="pill neutral">未运行</span>`;
  if (state === 'unknown' || !state) return `<span class="pill neutral">未知</span>`;
  return `<span class="pill neutral">${esc(state)}</span>`;
}

function healthPill(h) {
  if (h.ok === true) return `<span class="pill ok"><span class="dot ok"></span>${esc(h.detail || '正常')} · ${h.latency_ms != null ? h.latency_ms + ' ms' : ''}</span>`;
  if (h.ok === false) return `<span class="pill bad"><span class="dot bad"></span>${esc(h.detail || '异常')}</span>`;
  return `<span class="pill neutral">待检查</span>`;
}

async function renderServerPage(r, alive = () => true) {
  const page = $('#page');
  page.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
  let d;
  try {
    d = await api(`/api/servers/${encodeURIComponent(r.id)}`);
  } catch (e) {
    if (e.status !== 401 && alive()) page.innerHTML = `<div class="crumb"><a href="#/servers">云服务器</a> / ${esc(r.id)}</div><div class="card"><div class="empty"><b>找不到这台服务器</b>${esc(e.message)}</div></div>`;
    return;
  }
  if (!alive()) return;
  S.detail = d;
  let auditItems = null;
  if (r.tab === 'audit') {
    try { auditItems = (await api(`/api/audit?server_id=${encodeURIComponent(r.id)}&limit=60`)).items; } catch (e) { auditItems = []; }
    if (!alive()) return;
  }
  page.innerHTML = serverDetailHtml(d, r.tab, auditItems);
  updateNav(r);
  if (r.tab === 'overview') initServer3D(d);
  if (r.tab === 'monitor') loadMonitorChart(d, S.metricHours);
  if (r.tab === 'containers') initContainersPage(d);
  if (r.tab === 'host') initHostPage(d);
  if (r.tab === 'files') initFilesPage(d);
  if (r.tab === 'diagnostics') initDiagnosticsPage(d);
  if (r.tab === 'logs') initJournalPage(d);
  if (r.tab === 'terminal') initTerminalPage(d);
}

function initServer3D(d) {
  const el = $('#node-3d');
  if (!el || !window.Ops3D || !d) return;
  window.Ops3D.mountNode(el, d, {}).then(ok => {
    const host = el.closest('.ops3d-host');
    if (host) host.classList.toggle('has-3d', !!ok);
  }).catch(() => {});
}

function serverDetailHtml(d, tab, auditItems) {
  const online = d.online;
  const tabs = [['overview', '概览'], ['monitor', '监控'], ['services', '服务'], ['containers', '容器'], ['host', '主机'], ['files', '文件'], ['diagnostics', '巡检'], ['logs', '日志'], ['terminal', '终端'], ['audit', '操作记录']].filter(t => t[0] !== 'terminal' || canOperate());
  const tabHtml = {
    overview: overviewTabHtml(d), monitor: monitorTabHtml(d), services: servicesTabHtml(d), containers: containersTabHtml(d), host: hostTabHtml(d),
    files: filesTabHtml(d), diagnostics: diagnosticsTabHtml(d), logs: journalTabHtml(d), terminal: terminalTabHtml(d), audit: auditTabHtml(d, auditItems),
  }[tab] || overviewTabHtml(d);
  return `
  <div class="crumb"><a href="#/servers">云服务器</a>${icon('chevron', 11)}<b>${esc(d.name)}</b></div>
  <div class="srv-hero card ${online ? '' : 'offline'}">
    <div class="hero-icon">${icon('server', 26)}</div>
    <div class="hero-main">
      <h1>${esc(d.name)} ${online ? '<span class="pill ok"><span class="dot ok"></span>运行中</span>' : '<span class="pill bad"><span class="dot bad"></span>离线</span>'}</h1>
      <div class="hero-desc">${esc(d.desc || '')}</div>
      <div class="hero-meta">
        ${(d.provider || d.region) ? `<span class="chip">${esc(d.provider || '')}${d.region ? (d.provider ? ' · ' : '') + esc(d.region) : ''}</span>` : ''}
        <span class="chip mono">${esc(d.host)}${d.port && d.port !== 22 ? ':' + d.port : ''}</span>
        <span class="chip">${esc((d.os || d.os_hint || 'Linux').replace(' LTS', ''))}</span>
        ${d.spec ? `<span class="chip">${esc(d.spec)}</span>` : ''}
        ${(d.tags || []).map(t => `<span class="chip">#${esc(t)}</span>`).join('')}
      </div>
    </div>
    <div class="hero-actions">
      ${canOperate() ? `<button class="btn" data-action="refresh-server">${icon('refresh', 15)} 刷新</button>
      <a class="btn primary" href="${serverHref(d.id, 'terminal')}">${icon('terminal', 15)} 打开终端</a>` : '<span class="pill neutral">只读模式</span>'}
    </div>
  </div>
  <div class="tabs">${tabs.map(t => `<a class="tab-link ${t[0] === tab ? 'active' : ''}" href="${serverHref(d.id, t[0])}">${t[1]}</a>`).join('')}</div>
  <div id="detail-tab">${tabHtml}</div>`;
}

function nodeFallbackSvg(d) {
  const val = v => Math.max(0, Math.min(100, Number(v) || 0));
  const rings = [[val(d.cpu), '#d99a24', 92], [val(d.mem_pct), '#12a98c', 72], [val(d.disk_pct), '#5aa7b8', 52]];
  const arcs = rings.map(([v, col, r]) => {
    const C = +(2 * Math.PI * r).toFixed(1);
    const len = +(C * v / 100).toFixed(1);
    return `<circle cx="120" cy="120" r="${r}" fill="none" stroke="rgba(12,29,40,.08)" stroke-width="5"/><circle cx="120" cy="120" r="${r}" fill="none" stroke="${col}" stroke-width="5" stroke-linecap="round" stroke-dasharray="${len} ${C}" transform="rotate(-90 120 120)" opacity="${d.online ? '.92' : '.32'}"/>`;
  }).join('');
  const short = esc(String(d.short || d.name || d.id || '').slice(0, 10));
  return `<svg class="node3d-fallback-svg" viewBox="0 0 240 240" role="img" aria-label="节点资源环">
    <defs><radialGradient id="ncore" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#fff2d2"/><stop offset=".55" stop-color="#e8b14a" stop-opacity=".55"/><stop offset="1" stop-color="#e3a126" stop-opacity="0"/></radialGradient></defs>
    <circle cx="120" cy="120" r="108" fill="none" stroke="rgba(185,123,19,.18)" stroke-dasharray="2 7"/>
    <circle cx="120" cy="120" r="50" fill="url(#ncore)"/>${arcs}
    <rect x="102" y="76" width="36" height="88" rx="12" fill="#fbfcfc" stroke="rgba(12,29,40,.18)"/><rect x="111" y="88" width="18" height="42" rx="4" fill="#263a45" opacity=".82"/><rect x="111" y="140" width="18" height="4" rx="2" fill="${d.online ? '#12a98c' : '#d95349'}"/>
    <text x="120" y="176" text-anchor="middle" font-size="10" font-family="DejaVu Sans Mono, monospace" fill="#5f7581">${short}</text>
  </svg>`;
}

function overviewTabHtml(d) {
  const memSub = d.mem_total_kb ? `${fmtKB(d.mem_used_kb)} / ${fmtKB(d.mem_total_kb)}` : '—';
  const diskSub = d.disk_total_kb ? `${fmtKB(d.disk_used_kb)} / ${fmtKB(d.disk_total_kb)}` : '—';
  const info = [
    ['主机名', d.hostname || '—'], ['操作系统', d.os || d.os_hint || '—'],
    ['内核版本', d.kernel || '—'], ['CPU 核心', d.cores != null ? d.cores + ' 核' : '—'],
    ['内存', d.mem_total_kb ? fmtKB(d.mem_total_kb) : '—'], ['磁盘', d.disk_total_kb ? fmtKB(d.disk_total_kb) : '—'],
    ['运行时长', d.online ? fmtUptime(d.uptime_s) : '—'], ['采集延迟', d.latency_ms != null ? d.latency_ms + ' ms' : '—'],
    ['公网地址', `${d.host}${d.port && d.port !== 22 ? ':' + d.port : ''}`], ['SSH 用户', d.user || 'root'],
    ['平均负载', d.online ? `${d.load1 ?? '—'} / ${d.load5 ?? '—'} / ${d.load15 ?? '—'}` : '—'],
    ['最近采集', d.ts ? fmtTime(d.ts) : '—'],
  ];
  const svcRows = (d.services || []).map(s => `<div class="svc-row">
      <span class="dot ${s.ok === true ? 'ok' : s.ok === false ? 'bad' : ''}"></span>
      <div class="s-info"><div class="s-name">${esc(s.name)} ${(s.type || 'http') !== 'http' || s.health_url ? `<span class="chip mono">${esc((s.type || 'http').toUpperCase())}</span>` : ''} ${safeHttpUrl(s.link) ? `<a href="${esc(safeHttpUrl(s.link))}" target="_blank" rel="noopener">访问 ↗</a>` : ''}</div><div class="s-desc">${esc(s.desc || '')}${s.type && s.type !== 'http' && s.target ? ` · <span class="mono">${esc(s.target)}</span>` : ''}</div></div>
      <div>${healthPill(s)}</div>
    </div>`).join('');
  const quick = canOperate() ? (d.quick_commands || []).map((q, i) => `<button class="btn sm" data-action="quick-run" data-index="${i}">${esc(q.label)}</button>`).join('') : '';
  const factStrip = `<div class="facts-strip">
    <div class="fact-item"><span>${icon('layers', 12)} Swap</span><b>${pct(d.swap_pct)}</b></div>
    <div class="fact-item"><span>${icon('globe', 12)} 网络 ↓ / ↑</span><b>${fmtBps(d.net_rx_bps)} / ${fmtBps(d.net_tx_bps)}</b></div>
    <div class="fact-item"><span>${icon('disk', 12)} 磁盘读写</span><b>${fmtBps(d.disk_read_bps)} / ${fmtBps(d.disk_write_bps)}</b></div>
    <div class="fact-item ${d.temp_max != null && d.temp_max >= 75 ? 'warn' : ''}"><span>${icon('cpu', 12)} 温度 / 电池</span><b>${d.temp_max != null ? Math.round(d.temp_max) + '°C' : '—'}${d.battery_pct != null ? ' · ' + Math.round(d.battery_pct) + '%' : ''}</b></div>
    <div class="fact-item"><span>${icon('tasks', 12)} 待更新软件包</span><b>${d.facts_ts ? (d.pending_updates == null ? '不支持' : d.pending_updates + ' 个') : '采集中…'}</b>${d.pkg_manager ? `<em>${esc(d.pkg_manager)}</em>` : ''}</div>
    <div class="fact-item ${d.reboot_required ? 'warn' : ''}"><span>${icon('restart', 12)} 系统重启</span><b>${d.facts_ts ? (d.reboot_required ? '建议尽快重启' : '无需重启') : '采集中…'}</b>${d.reboot_required ? '<em class="pill bad">需要重启</em>' : ''}</div>
  </div>`;
  const hwCard = hardwareCardHtml(d);
  const events = (d.events || []).map(e => `<div class="ev-item"><span class="dot ${eventDot(e.level)}"></span><div class="ev-msg">${esc(e.message)}</div><div class="ev-time">${timeAgo(e.ts)}</div></div>`).join('');
  return `<div class="metric-tiles">
      <div class="metric-tile"><div class="mt-top">${icon('cpu', 14)}<span>CPU 使用率</span></div><div class="mt-val">${pct(d.cpu)}</div><div class="mt-sub">${d.cores ? d.cores + ' 核心 · ' : ''}负载 ${d.load1 ?? '—'}</div>${sparkSvg(d.spark, 'cpu', '#d2921f')}${bar(d.cpu)}</div>
      <div class="metric-tile"><div class="mt-top">${icon('memory', 14)}<span>内存</span></div><div class="mt-val">${pct(d.mem_pct)}</div><div class="mt-sub">${memSub}</div>${sparkSvg(d.spark, 'mem_pct', '#0f9d82')}${bar(d.mem_pct)}</div>
      <div class="metric-tile"><div class="mt-top">${icon('disk', 14)}<span>磁盘</span></div><div class="mt-val">${pct(d.disk_pct)}</div><div class="mt-sub">${diskSub}</div>${sparkSvg(d.spark, 'disk_pct', '#8ea2ad')}${bar(d.disk_pct)}</div>
    </div>
    ${factStrip}
    <div class="detail-grid">
      <div class="detail-main">
        <div class="card info-card">
          <h3>${icon('server', 15)} 系统信息</h3>
          <div class="info-grid">${info.map(r => `<div class="info-row"><dt>${r[0]}</dt><dd>${esc(r[1])}</dd></div>`).join('')}</div>
        </div>
        ${hwCard}
        <div class="card">
          <div class="card-head"><h3>${icon('service', 15)} 运行的服务</h3><a class="more" href="${serverHref(d.id, 'services')}">管理服务 →</a></div>
          <div class="svc-list">${svcRows || '<div class="mini-empty">未配置应用服务</div>'}</div>
        </div>
      </div>
      <div class="detail-side">
        <div class="card node3d-card ops3d-host">
          <div class="card-head node3d-head"><h3>${icon('cpu', 15)} 节点核心</h3><span class="meta">${d.online ? 'LIVE · ONLINE' : 'OFFLINE'}</span></div>
          <div class="node3d-stage" id="node-3d"><div class="node3d-fallback">${nodeFallbackSvg(d)}<span>3D 核心 · 实时资源环</span></div></div>
          <div class="node3d-legend">
            <div><i style="background:#d99a24"></i><span>CPU</span><b>${pct(d.cpu)}</b></div>
            <div><i style="background:#12a98c"></i><span>内存</span><b>${pct(d.mem_pct)}</b></div>
            <div><i style="background:#5aa7b8"></i><span>磁盘</span><b>${pct(d.disk_pct)}</b></div>
          </div>
        </div>
        ${quick ? `<div class="card info-card"><h3>${icon('zap', 15)} 快捷命令</h3><div style="display:flex;flex-wrap:wrap;gap:7px;margin-top:10px">${quick}</div><div class="text-note" style="margin-top:10px">只读诊断命令，点击立即在服务器上执行并展示输出。</div></div>` : ''}
        <div class="card side-card"><div class="card-head"><h3>${icon('bell', 15)} 最近事件</h3><a class="more" href="#/events">全部 →</a></div><div class="ev-list">${events || '<div class="mini-empty">暂无事件</div>'}</div></div>
      </div>
    </div>`;
}

function hardwareCardHtml(d) {
  const smart = Array.isArray(d.smart_detail) ? d.smart_detail : [];
  const zfs = Array.isArray(d.zfs_detail) ? d.zfs_detail : [];
  const cores = Array.isArray(d.cpu_per_core) ? d.cpu_per_core : [];
  const ifaces = Array.isArray(d.net_ifaces) ? d.net_ifaces : [];
  const smartPill = d.smart_ok === 1 ? '<span class="pill ok">健康</span>' : d.smart_ok === 0 ? '<span class="pill bad">异常</span>' : '<span class="pill neutral">未检测</span>';
  const zfsPill = d.zfs_ok === 1 ? '<span class="pill ok">ONLINE</span>' : d.zfs_ok === 0 ? '<span class="pill bad">异常</span>' : '<span class="pill neutral">未安装</span>';
  const smartRows = smart.length ? smart.map(x => `<div class="hw-line"><span class="dot ${x.ok === true ? 'ok' : x.ok === false ? 'bad' : ''}"></span><b class="mono">${esc(x.device)}</b><span>${x.ok === true ? 'PASSED' : x.ok === false ? 'FAILED' : '未知'}${x.temp_c != null ? ' · ' + esc(x.temp_c) + '°C' : ''}${x.power_on_hours != null ? ' · ' + esc(x.power_on_hours) + ' h' : ''}</span></div>`).join('') : '<div class="mini-empty">未检测到 SMART 数据（需要 smartctl 与磁盘权限）</div>';
  const zfsRows = zfs.length ? zfs.map(x => `<div class="hw-line"><span class="dot ${String(x.state).toUpperCase() === 'ONLINE' ? 'ok' : 'warn'}"></span><b class="mono">${esc(x.name)}</b><span>${esc(x.state)}</span></div>`).join('') : '<div class="mini-empty">未检测到 ZFS 存储池</div>';
  const coreBars = cores.length ? `<div class="core-bars">${cores.map((v, i) => `<div class="core-bar" title="core ${i} · ${pct(v)}"><span>${i}</span><div class="progress ${barCls(v)}"><i style="width:${Math.max(0, Math.min(100, Number(v) || 0))}%"></i></div><em>${pct(v)}</em></div>`).join('')}</div>` : '<div class="mini-empty">暂无每核 CPU 数据</div>';
  const ifRows = ifaces.length ? ifaces.map(x => `<div class="hw-line"><span class="dot ok"></span><b class="mono">${esc(x.name)}</b><span>↓ ${fmtBps(x.rx_bps)} · ↑ ${fmtBps(x.tx_bps)}</span></div>`).join('') : '<div class="mini-empty">暂无网卡数据</div>';
  return `<div class="card hw-card">
    <div class="card-head"><h3>${icon('cpu', 15)} 存储与硬件</h3><span class="meta">温度 ${d.temp_max != null ? Math.round(d.temp_max) + '°C' : '—'} · 磁盘 IO ${fmtBps(d.disk_read_bps)} / ${fmtBps(d.disk_write_bps)}</span></div>
    <div class="hw-grid">
      <div class="hw-block"><div class="hw-title">SMART ${smartPill}</div>${smartRows}</div>
      <div class="hw-block"><div class="hw-title">ZFS 存储池 ${zfsPill}</div>${zfsRows}</div>
      <div class="hw-block"><div class="hw-title">每核 CPU</div>${coreBars}</div>
      <div class="hw-block"><div class="hw-title">网络接口吞吐</div>${ifRows}</div>
    </div>
  </div>`;
}

function monitorTabHtml(d) {
  const ranges = [['1', '1 小时'], ['6', '6 小时'], ['24', '24 小时'], ['72', '72 小时'], ['168', '7 天'], ['720', '30 天'], ['2160', '90 天'], ['4320', '180 天']];
  return `<div class="card chart-card">
    <div class="chart-head">
      <div><div style="font-size:14px;font-weight:650">资源使用率</div><div style="font-size:11.5px;color:var(--muted);margin-top:2px">原始数据 7 天 · 小时降采样 180 天 · 天降采样 730 天</div></div>
      <div class="chart-legend"><span><i style="background:#d2921f"></i>CPU</span><span><i style="background:#0f9d82"></i>内存</span><span><i style="background:#8ea2ad"></i>磁盘</span><span><i style="background:#a879c7"></i>Swap</span></div>
      <div class="filter-chips">${ranges.map(r => `<button class="filter-chip ${String(S.metricHours) === r[0] ? 'active' : ''}" data-action="metric-range" data-range="${r[0]}">${r[1]}</button>`).join('')}</div>
    </div>
    <div class="chart-box" id="chart-box"><div class="loading-wrap"><div class="spinner"></div></div></div>
    <div class="chart-stats" id="chart-stats"></div>
    <div class="net-head"><div><b>${icon('globe', 14)} 网络吞吐</b><span>网卡累计字节差分 · 不含 lo 回环 · 单位 bytes/s</span></div><span class="chart-legend"><span><i style="background:#3b82c4"></i>下行 RX</span><span><i style="background:#d2713f"></i>上行 TX</span></span></div>
    <div class="chart-box chart-box-net" id="net-chart-box"><div class="loading-wrap"><div class="spinner"></div></div></div>
    <div class="net-head"><div><b>${icon('disk', 14)} 磁盘吞吐</b><span>整盘读写字节差分 · 单位 bytes/s</span></div><span class="chart-legend"><span><i style="background:#7c8cf8"></i>读取</span><span><i style="background:#d28b3f"></i>写入</span></span></div>
    <div class="chart-box chart-box-net" id="diskio-chart-box"><div class="loading-wrap"><div class="spinner"></div></div></div>
  </div>`;
}

async function loadMonitorChart(d, hours) {
  const box = $('#chart-box');
  if (!box) return;
  disposeMonitorChart();
  const seq = chartSeq;
  let data;
  try { data = await api(`/api/servers/${encodeURIComponent(d.id)}/metrics?hours=${hours}`); } catch (e) { if (seq === chartSeq && document.body.contains(box)) box.innerHTML = `<div class="empty">${esc(e.message)}</div>`; return; }
  if (seq !== chartSeq || !document.body.contains(box)) return;
  const pts = data.points || [];
  if (!pts.length) {
    box.innerHTML = `<div class="empty"><b>暂无监控样本</b>稍等 20 秒，采集器会写入第一组数据</div>`;
    $('#chart-stats').innerHTML = '';
    return;
  }
  box.innerHTML = `<div id="monitor-chart" style="width:100%;height:100%" role="img" aria-label="资源使用率图表"></div>`;
  const vals = k => pts.map(p => p[k]).filter(v => v != null);
  const avg = a => a.length ? (a.reduce((x, y) => x + y, 0) / a.length) : null;
  const max = a => a.length ? Math.max(...a) : null;
  const stat = (label, a) => `<span>${label} 当前<b>${pct(a.length ? a[a.length - 1] : null)}</b> 平均<b>${pct(avg(a))}</b> 峰值<b>${pct(max(a))}</b></span>`;
  const srcLabel = data.source === 'hour' ? '小时降采样' : data.source === 'day' ? '天降采样' : '原始数据';
  const lastOf = k => { const a = pts.map(p => p[k]).filter(v => v != null); return a.length ? a[a.length - 1] : null; };
  $('#chart-stats').innerHTML = stat('CPU', vals('cpu')) + stat('内存', vals('mem_pct')) + stat('磁盘', vals('disk_pct')) + stat('Swap', vals('swap_pct')) + `<span>磁盘 IO 当前<b>${fmtBps(lastOf('disk_read_bps'))} / ${fmtBps(lastOf('disk_write_bps'))}</b></span>` + `<span style="margin-left:auto">${srcLabel} · 样本 ${pts.length} 个</span>`;

  const axisLabel = ts => {
    const dt = new Date(ts * 1000);
    if (hours <= 1) return `${pad2(dt.getHours())}:${pad2(dt.getMinutes())}`;
    if (hours >= 168) return `${dt.getMonth() + 1}/${dt.getDate()}`;
    return `${dt.getMonth() + 1}/${dt.getDate()} ${pad2(dt.getHours())}:${pad2(dt.getMinutes())}`;
  };
  const palette = { CPU: '#d2921f', '内存': '#0f9d82', '磁盘': '#8ea2ad', 'Swap': '#a879c7' };
  const mkSeries = (name, key, opt = {}) => ({
    name, type: 'line', smooth: false, showSymbol: pts.length <= 2, symbol: 'circle', symbolSize: 7,
    connectNulls: true,
    lineStyle: { width: 2, color: palette[name] },
    itemStyle: { color: palette[name], borderColor: '#ffffff', borderWidth: 2 },
    emphasis: { focus: 'series', scale: 1.4 },
    areaStyle: opt.area ? { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
      { offset: 0, color: 'rgba(210,146,31,0.24)' }, { offset: 1, color: 'rgba(210,146,31,0)' },
    ]) } : undefined,
    data: pts.map(p => p[key]),
  });

  const chart = echarts.init($('#monitor-chart'));
  S._monitorChart = chart;
  chart.setOption({
    animationDuration: 320,
    textStyle: { fontFamily: 'inherit' },
    grid: { left: 44, right: 16, top: 14, bottom: 26 },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(12,29,40,.94)', borderWidth: 0, padding: [9, 11],
      textStyle: { color: '#fff', fontSize: 11.5 },
      axisPointer: { type: 'line', lineStyle: { color: '#9cafb8', type: 'dashed', width: 1 } },
      formatter: params => {
        if (!params || !params.length) return '';
        const idx = params[0].dataIndex;
        return `<div style="font-weight:600;margin-bottom:3px;color:#e6d7b8">${fmtTime(pts[idx].ts)}</div>` +
          params.map(x => `<div>${x.marker}${x.seriesName} <b>${pct(x.value)}</b></div>`).join('');
      },
    },
    xAxis: {
      type: 'category', boundaryGap: false, data: pts.map(p => p.ts),
      axisLine: { lineStyle: { color: '#cfdcdf' } }, axisTick: { show: false },
      axisLabel: { color: '#7d919b', fontSize: 10, hideOverlap: true, formatter: v => axisLabel(Number(v)) },
    },
    yAxis: {
      type: 'value', min: 0, max: 100, interval: 25,
      axisLabel: { color: '#7d919b', fontSize: 10, formatter: '{value}%' },
      splitLine: { lineStyle: { color: 'rgba(12,29,40,.075)' } },
    },
    series: [
      mkSeries('CPU', 'cpu', { area: true }),
      mkSeries('内存', 'mem_pct'),
      mkSeries('磁盘', 'disk_pct'),
      mkSeries('Swap', 'swap_pct'),
    ],
  });
  const netBox = $('#net-chart-box');
  if (netBox) {
    const netPts = pts.filter(p => p.net_rx_bps != null || p.net_tx_bps != null);
    if (!netPts.length) {
      netBox.innerHTML = '<div class="empty" style="height:160px;font-size:12px">暂无网络速率样本（需要至少两个采集点计算差分）</div>';
    } else {
      netBox.innerHTML = `<div id="net-chart" style="width:100%;height:100%" role="img" aria-label="网络吞吐图表"></div>`;
      const nchart = echarts.init($('#net-chart'));
      S._netChart = nchart;
      const netSeries = (name, key, color) => ({ name, type: 'line', smooth: false, showSymbol: netPts.length <= 2, symbol: 'circle', symbolSize: 6, connectNulls: true, lineStyle: { width: 2, color }, itemStyle: { color, borderColor: '#fff', borderWidth: 2 }, data: netPts.map(p => p[key]) });
      nchart.setOption({
        animationDuration: 320, textStyle: { fontFamily: 'inherit' },
        grid: { left: 66, right: 16, top: 12, bottom: 24 },
        tooltip: { trigger: 'axis', backgroundColor: 'rgba(12,29,40,.94)', borderWidth: 0, padding: [9, 11], textStyle: { color: '#fff', fontSize: 11.5 }, axisPointer: { type: 'line', lineStyle: { color: '#9cafb8', type: 'dashed', width: 1 } },
          formatter: params => { if (!params || !params.length) return ''; const idx = params[0].dataIndex; return `<div style="font-weight:600;margin-bottom:3px;color:#e6d7b8">${fmtTime(netPts[idx].ts)}</div>` + params.map(x => `<div>${x.marker}${x.seriesName} <b>${fmtBps(x.value)}</b></div>`).join(''); } },
        xAxis: { type: 'category', boundaryGap: false, data: netPts.map(p => p.ts), axisLine: { lineStyle: { color: '#cfdcdf' } }, axisTick: { show: false }, axisLabel: { color: '#7d919b', fontSize: 10, hideOverlap: true, formatter: v => axisLabel(Number(v)) } },
        yAxis: { type: 'value', min: 0, axisLabel: { color: '#7d919b', fontSize: 10, formatter: v => fmtBps(v) }, splitLine: { lineStyle: { color: 'rgba(12,29,40,.075)' } } },
        series: [netSeries('下行 RX', 'net_rx_bps', '#3b82c4'), netSeries('上行 TX', 'net_tx_bps', '#d2713f')],
      });
    }
  }
  const diskBox = $('#diskio-chart-box');
  if (diskBox) {
    const dPts = pts.filter(p => p.disk_read_bps != null || p.disk_write_bps != null);
    if (!dPts.length) {
      diskBox.innerHTML = '<div class="empty" style="height:160px;font-size:12px">暂无磁盘吞吐样本（需要至少两个采集点计算差分）</div>';
    } else {
      diskBox.innerHTML = `<div id="diskio-chart" style="width:100%;height:100%" role="img" aria-label="磁盘吞吐图表"></div>`;
      const dchart = echarts.init($('#diskio-chart'));
      S._diskChart = dchart;
      const dSeries = (name, key, color) => ({ name, type: 'line', smooth: false, showSymbol: dPts.length <= 2, symbol: 'circle', symbolSize: 6, connectNulls: true, lineStyle: { width: 2, color }, itemStyle: { color, borderColor: '#fff', borderWidth: 2 }, data: dPts.map(p => p[key]) });
      dchart.setOption({
        animationDuration: 320, textStyle: { fontFamily: 'inherit' },
        grid: { left: 66, right: 16, top: 12, bottom: 24 },
        tooltip: { trigger: 'axis', backgroundColor: 'rgba(12,29,40,.94)', borderWidth: 0, padding: [9, 11], textStyle: { color: '#fff', fontSize: 11.5 }, axisPointer: { type: 'line', lineStyle: { color: '#9cafb8', type: 'dashed', width: 1 } },
          formatter: params => { if (!params || !params.length) return ''; const idx = params[0].dataIndex; return `<div style="font-weight:600;margin-bottom:3px;color:#e6d7b8">${fmtTime(dPts[idx].ts)}</div>` + params.map(x => `<div>${x.marker}${x.seriesName} <b>${fmtBps(x.value)}</b></div>`).join(''); } },
        xAxis: { type: 'category', boundaryGap: false, data: dPts.map(p => p.ts), axisLine: { lineStyle: { color: '#cfdcdf' } }, axisTick: { show: false }, axisLabel: { color: '#7d919b', fontSize: 10, hideOverlap: true, formatter: v => axisLabel(Number(v)) } },
        yAxis: { type: 'value', min: 0, axisLabel: { color: '#7d919b', fontSize: 10, formatter: v => fmtBps(v) }, splitLine: { lineStyle: { color: 'rgba(12,29,40,.075)' } } },
        series: [dSeries('读取', 'disk_read_bps', '#7c8cf8'), dSeries('写入', 'disk_write_bps', '#d28b3f')],
      });
    }
  }
  const onResize = () => { if (S._monitorChart) { try { S._monitorChart.resize(); } catch (e) {} } if (S._netChart) { try { S._netChart.resize(); } catch (e) {} } if (S._diskChart) { try { S._diskChart.resize(); } catch (e) {} } };
  window.addEventListener('resize', onResize);
  S._chartHandler = onResize;
}

function unitButtons(d, u, size = 'sm') {
  if (!u.control || !canOperate()) return '';
  const base = `data-action="unit-action" data-server="${esc(d.id)}" data-unit="${esc(u.name)}" data-scope="${esc(u.scope)}" data-label="${esc(u.label || u.name)}"`;
  let html = '';
  if (u.state === 'active' || u.state === 'activating' || u.state === 'reloading') {
    html += `<button class="btn sm" ${base} data-act="restart" title="重启">${icon('restart', 12)} 重启</button>`;
    html += `<button class="btn sm danger" ${base} data-act="stop" title="停止">${icon('stop', 12)} 停止</button>`;
  } else {
    html += `<button class="btn sm" ${base} data-act="start" title="启动">${icon('play', 12)} 启动</button>`;
    if (u.state === 'failed') html += `<button class="btn sm" ${base} data-act="restart" title="重启">${icon('restart', 12)} 重启</button>`;
  }
  return html;
}

function servicesTabHtml(d) {
  const svcRows = (d.services || []).map(s => {
    const unit = (d.units || []).find(u => u.name === s.unit && u.scope === (s.unit_scope || 'system'));
    const rawKind = s.type || 'http';
    const kind = rawKind === 'http' && !s.health_url ? 'info' : rawKind;
    const pushUrl = s.push_path ? `${location.origin}${s.push_path}` : '';
    return `<div class="svc-row">
      <div class="s-info"><div class="s-name">${esc(s.name)} <span class="chip mono">${esc(kind === 'info' ? '仅登记' : kind.toUpperCase())}</span>${rawKind !== 'http' && s.target ? ` <span class="mono s-target">${esc(s.target)}</span>` : ''} ${safeHttpUrl(s.link) ? `<a href="${esc(safeHttpUrl(s.link))}" target="_blank" rel="noopener" style="font-weight:500;font-size:11.5px">${icon('external', 11)} 打开</a>` : ''}</div><div class="s-desc">${esc(s.desc || '')}${s.unit ? ` · <span class="mono">${esc(s.unit)}</span>` : ''}</div>${pushUrl ? `<div class="push-url-line">心跳地址 <code>${esc(pushUrl)}</code><button type="button" class="btn sm" data-action="copy-text" data-text="${esc(pushUrl)}">${icon('copy', 11)} 复制</button></div>` : ''}</div>
      <div>${healthPill(s)}</div>
      ${unit ? `<div>${statePill(unit.state)}</div><div class="s-actions">${unitButtons(d, unit)}</div>` : ''}
    </div>`;
  }).join('');
  const unitRows = (d.units || []).map(u => `<div class="unit-row">
      <div class="u-info"><div class="u-name">${esc(u.name)}</div><div class="u-label">${esc(u.label || '')}${u.scope === 'user' ? ' · 用户级单元' : ''}${u.service_id ? ' · 关联服务' : ''}${u.control ? '' : ' · 只读'}</div></div>
      <div class="u-state">${statePill(u.state)}</div>
      <div class="u-actions">${unitButtons(d, u)}</div>
    </div>`).join('');
  return `<div class="card" style="margin-bottom:14px">
      <div class="card-head" style="padding-bottom:10px"><h3>${icon('service', 15)} 应用服务</h3><span class="meta">健康检查每 40 秒一轮</span></div>
      <div class="svc-list">${svcRows || '<div class="mini-empty">这台服务器还没有配置应用服务</div>'}</div>
    </div>
    <div class="card">
      <div class="card-head" style="padding-bottom:10px"><h3>${icon('server', 15)} systemd 单元</h3><span class="meta">重启 / 启动 / 停止会先弹出确认</span></div>
      <div class="unit-rows">${unitRows || '<div class="mini-empty">没有登记需要监控的 systemd 单元</div>'}</div>
    </div>`;
}

function containerState(c) {
  const st = (c.state || '').toLowerCase();
  if (st === 'running') return { cls: 'ok', label: '运行中', dot: 'ok' };
  if (st === 'paused') return { cls: 'warn', label: '已暂停', dot: 'warn' };
  if (st === 'restarting') return { cls: 'warn', label: '重启中', dot: 'warn' };
  if (st === 'dead') return { cls: 'bad', label: '异常', dot: 'bad' };
  return { cls: 'neutral', label: st === 'exited' ? '已停止' : st === 'created' ? '已创建' : (st || '未知'), dot: '' };
}

const LOG_TERM_THEME = {
  background: '#06101a', foreground: '#d9e6eb', cursor: '#f2b441', selectionBackground: 'rgba(242,180,68,.26)',
  black: '#06101a', red: '#ff7b70', green: '#63e2c1', yellow: '#f2b441', blue: '#7ab8ff',
  magenta: '#c7a5ff', cyan: '#6fe0e6', white: '#d9e6eb', brightBlack: '#5f7684', brightRed: '#ff9d93',
  brightGreen: '#8ff0da', brightYellow: '#ffd580', brightBlue: '#a4d0ff', brightMagenta: '#dfc7ff', brightCyan: '#9beef2', brightWhite: '#f4f8fa',
};
function stripAnsi(text) { return String(text || '').replace(/\x1b\[[0-9;?]*[ -/]*[@-~]/g, ''); }
function writeLogTerm(text) {
  const el = $('#ctr-log-term');
  if (!el) return;
  if (S.logTerm) { try { S.logTerm.dispose(); } catch (e) {} S.logTerm = null; }
  if (typeof Terminal === 'undefined') {
    el.innerHTML = `<pre class="output-block ctr-logs">${esc(text || '（暂无日志输出）')}</pre>`;
    return;
  }
  const term = new Terminal({ convertEol: true, disableStdin: true, cursorBlink: false, fontSize: 12, lineHeight: 1.25, scrollback: 5000, theme: LOG_TERM_THEME });
  const fit = new FitAddon.FitAddon();
  term.loadAddon(fit); term.open(el);
  const fitNow = () => { try { fit.fit(); } catch (e) {} };
  setTimeout(fitNow, 30);
  term.write('\x1b[?25l' + (text || '（暂无日志输出）\r\n'));
  const onResize = () => fitNow();
  window.addEventListener('resize', onResize);
  S.logTerm = { dispose: () => { window.removeEventListener('resize', onResize); try { term.dispose(); } catch (e) {} } };
}
function openContainerLogsModal(cid, cname) {
  if (!S.detail) return;
  const sid = S.detail.id;
  S.containerLog = { sid, cid, cname, tail: 200, grep: '', raw: '', text: '', seq: 0, totalLines: 0, shownLines: 0, meta: null };
  openModal({
    title: `容器日志 · ${cname}`, wide: true,
    html: `<div class="log-tools">
      <label class="log-tail">tail <select id="ctr-log-tail"><option value="50">50 行</option><option value="100">100 行</option><option value="200" selected>200 行</option><option value="500">500 行</option></select></label>
      <div class="search-box log-grep">${icon('search', 14)}<input id="ctr-log-grep" type="search" placeholder="按关键词过滤日志…" autocomplete="off"></div>
      <button type="button" class="btn sm" id="ctr-log-refresh">${icon('refresh', 13)} 刷新</button>
      <button type="button" class="btn sm" id="ctr-log-download">下载 .log</button>
      <span class="chip" id="ctr-log-meta">加载中…</span>
    </div><div id="ctr-log-term" class="ctr-log-term"></div>`,
    foot: `<button class="btn primary" data-action="close-modal">关闭</button>`,
  });
  const updateMeta = () => {
    const st = S.containerLog, m = $('#ctr-log-meta'); if (!st || !m || !st.meta) return;
    const needle = st.grep.trim();
    m.textContent = `tail ${st.meta.tail}${st.meta.truncated ? ' · 仅显示最近 96 KB' : ''} · ${needle ? `匹配 ${st.shownLines}/${st.totalLines} 行` : `${st.totalLines} 行`}`;
  };
  const paint = () => {
    const st = S.containerLog; if (!st) return;
    const needle = st.grep.trim().toLowerCase();
    const raw = st.raw || '';
    const lines = raw ? raw.replace(/\n$/, '').split('\n') : [];
    const picked = needle ? lines.filter(l => stripAnsi(l).toLowerCase().includes(needle)) : lines;
    st.totalLines = lines.length;
    st.shownLines = picked.length;
    st.text = picked.join('\n');
    writeLogTerm(st.text || (needle ? '（没有匹配的日志行）' : '（暂无日志输出）'));
    updateMeta();
  };
  const load = async () => {
    const st = S.containerLog; if (!st) return;
    const seq = ++st.seq;
    const meta = $('#ctr-log-meta'); if (meta) meta.textContent = '读取中…';
    try {
      const res = await api(`/api/servers/${encodeURIComponent(st.sid)}/containers/${encodeURIComponent(st.cid)}/logs?tail=${st.tail}`);
      if (seq !== st.seq || !$('#ctr-log-term')) return;
      st.raw = res.text || '';
      st.meta = { tail: res.tail, truncated: !!res.truncated };
      paint();
    } catch (e) {
      if (seq !== st.seq || !$('#ctr-log-term')) return;
      st.meta = null;
      const metaEl = $('#ctr-log-meta'); if (metaEl) metaEl.textContent = '读取失败';
      writeLogTerm(`读取日志失败：${e.message}`);
    }
  };
  const tailEl = $('#ctr-log-tail'); if (tailEl) tailEl.addEventListener('change', () => { if (S.containerLog) { S.containerLog.tail = Number(tailEl.value) || 200; load(); } });
  const grepEl = $('#ctr-log-grep'); if (grepEl) {
    let timer = null;
    grepEl.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => { if (S.containerLog) { S.containerLog.grep = grepEl.value; paint(); } }, 180); });
  }
  const ref = $('#ctr-log-refresh'); if (ref) ref.addEventListener('click', load);
  const dl = $('#ctr-log-download'); if (dl) dl.addEventListener('click', () => {
    const st = S.containerLog; if (!st) return;
    const blob = new Blob([st.text || ''], { type: 'text/plain;charset=utf-8' });
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `${String(st.cname || 'container').replace(/[^\w.-]+/g, '_')}-tail${st.tail}.log`;
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1500);
  });
  load();
}

function openContainerInspectModal(cid, cname) {
  if (!S.detail) return;
  const sid = S.detail.id;
  openModal({ title: `容器详情 · ${cname}`, wide: true, html: `<div class="loading-wrap"><div class="spinner"></div></div>`, foot: `<button class="btn primary" data-action="close-modal">关闭</button>` });
  api(`/api/servers/${encodeURIComponent(sid)}/containers/${encodeURIComponent(cid)}/inspect`).then(info => {
    const body = $('.modal-body'); if (!body) return;
    const kv = (k, v) => `<div class="insp-item"><span>${esc(k)}</span><b>${esc(v == null || v === '' ? '—' : v)}</b></div>`;
    const mounts = (info.mounts || []).length ? `<div class="insp-list">${info.mounts.map(m => `<div class="insp-row"><span class="pill neutral">${esc(m.type || 'mount')}</span><span class="mono">${esc(m.source)}</span>${icon('arrow', 12)}<span class="mono">${esc(m.destination)}</span><span class="chip">${m.rw ? '读写' : '只读'}</span></div>`).join('')}</div>` : '<div class="mini-empty">没有挂载</div>';
    const ports = (info.ports || []).length ? `<div class="insp-list">${info.ports.map(p => `<div class="insp-row mono">${esc(p)}</div>`).join('')}</div>` : '<div class="mini-empty">没有端口映射</div>';
    const nets = (info.networks || []).length ? `<div class="chip-row">${info.networks.map(n => `<span class="chip">${esc(n.name)}${n.ip ? ' · ' + esc(n.ip) : ''}</span>`).join('')}</div>` : '<div class="mini-empty">没有网络</div>';
    const envs = (info.env_keys || []).length ? `<div class="chip-row mono">${info.env_keys.map(k => `<span class="chip">${esc(k)}</span>`).join('')}</div><div class="text-note" style="margin-top:6px">仅展示环境变量键名，变量值不会离开服务器。</div>` : '<div class="mini-empty">没有环境变量</div>';
    const labels = Object.keys(info.labels || {}).length ? `<div class="chip-row">${Object.entries(info.labels).map(([k, v]) => `<span class="chip">${esc(k)}: ${esc(v)}</span>`).join('')}</div>` : '';
    body.innerHTML = `<div class="insp-grid">
        ${kv('状态', info.state + (info.health ? ' · health ' + info.health : ''))}
        ${kv('镜像', info.image)}
        ${kv('重启策略', (info.restart_policy && info.restart_policy.name) || 'no')}
        ${kv('重启次数', info.restart_count)}
        ${kv('退出码', info.exit_code)}
        ${kv('日志驱动', info.log_driver)}
        ${kv('创建时间', info.created)}
        ${kv('启动时间', info.started_at)}
      </div>
      <h4 class="insp-h">端口映射</h4>${ports}
      <h4 class="insp-h">挂载</h4>${mounts}
      <h4 class="insp-h">网络</h4>${nets}
      <h4 class="insp-h">环境变量键（值已隐藏）</h4>${envs}
      ${labels ? `<h4 class="insp-h">标签</h4>${labels}` : ''}`;
  }).catch(e => { const body = $('.modal-body'); if (body) body.innerHTML = `<div class="empty"><b>读取容器详情失败</b>${esc(e.message)}</div>`; });
}

function openContainerExecModal(cid, cname) {
  if (!S.detail) return;
  S.containerExec = { sid: S.detail.id, cid, cname };
  const presets = ['hostname', 'id', 'pwd && ls -la', 'df -h', 'ps aux', 'cat /etc/os-release'];
  openModal({
    title: `容器内执行 · ${cname}`, wide: true,
    html: `<div class="ce-presets">${presets.map(c => `<button type="button" class="btn sm" data-action="ce-preset" data-cmd="${esc(c)}">${esc(c)}</button>`).join('')}</div>
      <form id="ce-form" class="set-form">
        <div class="field"><label for="ce-cmd">命令（在容器内 <span class="mono">sh -lc</span> 执行，20 秒超时，写审计）</label>
          <div class="ce-row"><input id="ce-cmd" maxlength="500" autocomplete="off" spellcheck="false" placeholder="例如 hostname 或 cat /etc/os-release" required><button class="btn primary" type="submit" id="ce-run">${icon('play', 13)} 执行</button></div>
        </div>
      </form>
      <div id="ce-result"><div class="mini-empty">执行结果会显示在这里</div></div>`,
    foot: `<button class="btn primary" data-action="close-modal">关闭</button>`,
  });
  const cmdEl = $('#ce-cmd'); if (cmdEl) cmdEl.focus();
  const form = $('#ce-form');
  if (form) form.addEventListener('submit', async ev => {
    ev.preventDefault();
    const st = S.containerExec, cmd = (cmdEl.value || '').trim();
    if (!st || !cmd) { toast('请输入要执行的命令', 'err'); return; }
    const btn = $('#ce-run'); if (btn) { btn.disabled = true; btn.textContent = '执行中…'; }
    const box = $('#ce-result'); if (box) box.innerHTML = `<div class="loading-wrap" style="height:80px"><div class="spinner"></div></div>`;
    try {
      const res = await api(`/api/servers/${encodeURIComponent(st.sid)}/containers/${encodeURIComponent(st.cid)}/exec`, { method: 'POST', body: { cmd } });
      if (box) box.innerHTML = `<div style="padding:8px 0 10px">${res.ok ? '<span class="pill ok"><span class="dot ok"></span>执行成功</span>' : '<span class="pill bad"><span class="dot bad"></span>执行失败 · 退出码 ' + esc(res.rc) + '</span>'}</div><pre class="output-block">${esc(res.output || '（无输出）')}</pre>`;
    } catch (e) {
      if (box) box.innerHTML = `<div class="empty"><b>执行失败</b>${esc(e.message)}</div>`;
    }
    if (btn) { btn.disabled = false; btn.innerHTML = `${icon('play', 13)} 执行`; }
  });
}

const HOST_SUBS = [['firewall', '防火墙'], ['storage', '存储'], ['smart', 'SMART'], ['users', '用户与 SSH'], ['network', '网络'], ['packages', '软件包'], ['timers', 'Timers / SELinux']];

function hostTabHtml(d) {
  const sub = S.hostSub || 'firewall';
  const nav = `<div class="ctr-subnav">${HOST_SUBS.map(([k, label]) => `<button type="button" class="filter-chip ${sub === k ? 'active' : ''}" data-action="host-sub" data-sub="${k}">${label}</button>`).join('')}</div>`;
  return `${nav}<div class="card ctr-card">
    <div class="ctr-bar">
      <div><div class="ctr-title">${icon('cpu', 16)} Cockpit 主机管理</div><div class="ctr-sub">${esc(d.name)} · 只读为主；防火墙白名单/公钥/软件包写操作需确认词并写审计</div></div>
      <div class="ctr-summary" id="host-summary"></div>
      <button type="button" class="btn sm" data-action="host-refresh">${icon('refresh', 13)} 刷新</button>
    </div>
    <div id="host-body"><div class="loading-wrap"><div class="spinner"></div></div></div>
  </div>`;
}

function initHostPage(d) {
  if (S.hostServerId !== d.id) { S.hostServerId = d.id; S.hostData = null; }
  loadHostSub(d, false);
}

function reloadHostTab() {
  if (!S.detail || S.route.name !== 'server') return;
  $('#page').innerHTML = serverDetailHtml(S.detail, 'host', S.audit);
  initHostPage(S.detail);
}

async function loadHostSub(d, silent) {
  const sub = S.hostSub || 'firewall';
  const box = $('#host-body'); if (!box) return;
  if (!silent) box.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
  const urls = { firewall: `/api/servers/${encodeURIComponent(d.id)}/host/firewall`, storage: `/api/servers/${encodeURIComponent(d.id)}/host/storage`, smart: `/api/servers/${encodeURIComponent(d.id)}/host/smart`, users: `/api/servers/${encodeURIComponent(d.id)}/host/users`, network: `/api/servers/${encodeURIComponent(d.id)}/host/network`, packages: `/api/servers/${encodeURIComponent(d.id)}/host/packages`, timers: `/api/servers/${encodeURIComponent(d.id)}/host/timers` };
  try {
    const data = await api(urls[sub]);
    S.hostData = data;
    if (!document.body.contains(box)) return;
    renderHostSub(sub, data);
  } catch (e) {
    if (document.body.contains(box)) box.innerHTML = `<div class="empty"><b>读取主机信息失败</b>${esc(e.message)}</div>`;
  }
}

function renderHostSub(sub, data) {
  const box = $('#host-body'), sum = $('#host-summary'); if (!box) return;
  const pre = (txt, cls = '') => `<pre class="output-block ${cls}" style="max-height:260px;overflow:auto">${esc(txt || '（无数据）')}</pre>`;
  if (sub === 'firewall') {
    const ufw = data.ufw || {};
    if (sum) sum.innerHTML = `<span class="pill ${data.backend === 'none' ? 'neutral' : 'ok'}">${esc(data.backend || 'none')}</span>`;
    const rules = (ufw.rules || []).map(r => `<tr><td>${r.num}</td><td class="mono" style="font-size:12px">${esc(r.rule)}</td></tr>`).join('');
    box.innerHTML = `<div class="text-note" style="margin:0 0 10px">当前防火墙后端：<b>${esc(data.backend || 'none')}</b>；${ufw.default ? '默认策略：' + esc(ufw.default) : '未检测到 ufw 规则'}。只允许按端口添加/删除白名单规则（可限来源 IP），不接受任意 iptables 链写入。</div>
      ${rules ? `<div class="table-wrap"><table class="data-table"><thead><tr><th>#</th><th>规则</th></tr></thead><tbody>${rules}</tbody></table></div>` : (data.firewalld ? pre(data.firewalld) : (data.nftables ? pre(data.nftables) : (data.iptables_raw ? pre(data.iptables_raw) : '<div class="mini-empty">未找到 ufw / firewalld / nftables / iptables 规则</div>')))}
      <div class="sub-card-title">白名单端口变更</div>
      ${canOperate() ? `<div class="ctr-subtoolbar"><select id="fw-action" class="inp" style="max-width:110px"><option value="allow">允许</option><option value="delete">删除</option></select><input id="fw-port" class="inp" placeholder="端口，如 8080 或 443/tcp" style="max-width:180px"><select id="fw-proto" class="inp" style="max-width:100px"><option value="tcp">tcp</option><option value="udp">udp</option></select><input id="fw-source" class="inp" placeholder="来源 IP（可选）" style="max-width:180px"><button class="btn sm" data-action="fw-preview">预览命令</button><button class="btn sm primary" data-action="fw-apply">应用</button><button class="btn sm" data-action="fw-rollback">回滚上次</button></div><div id="fw-preview-box"></div>` : '<div class="mini-empty">只读访客仅可查看防火墙规则</div>'}`;
    return;
  }
  if (sub === 'storage') {
    if (sum) sum.innerHTML = `<span class="chip">${(data.mounts || []).length} 个挂载点</span>${(data.high_mounts || []).length ? `<span class="pill warn">${data.high_mounts.length} 个 ≥85%</span>` : ''}`;
    const rows = (data.mounts || []).map(m => `<tr><td class="mono" style="font-size:12px">${esc(m.device)}</td><td>${esc(m.mount)}</td><td>${fmtBytes(m.size)}</td><td>${fmtBytes(m.used)}</td><td>${fmtBytes(m.avail)}</td><td><span class="pill ${m.use_pct >= 90 ? 'bad' : m.use_pct >= 85 ? 'warn' : 'ok'}">${m.use_pct}%</span></td></tr>`).join('');
    box.innerHTML = `<div class="sub-card-title">挂载点用量</div><div class="table-wrap">${rows ? `<table class="data-table"><thead><tr><th>设备</th><th>挂载点</th><th>容量</th><th>已用</th><th>可用</th><th>使用率</th></tr></thead><tbody>${rows}</tbody></table>` : '<div class="mini-empty">无挂载数据</div>'}</div>
      <div class="compose-grid"><div><div class="sub-card-title">lsblk</div>${pre(data.lsblk_raw)}</div><div><div class="sub-card-title">LVM / ZFS</div>${pre((data.lvm || '') + (data.zfs ? '\n' + data.zfs : ''))}</div></div>`;
    return;
  }
  if (sub === 'smart') {
    if (sum) sum.innerHTML = data.available ? `<span class="chip">${data.devices.length} 块磁盘</span>` : '';
    if (!data.available) { box.innerHTML = `<div class="empty"><b>${esc(data.reason || 'SMART 不可用')}</b></div>`; return; }
    box.innerHTML = `<div class="stat-row">${data.devices.map(dv => `<div class="stat-box"><div><div class="lab mono">${esc(dv.device)}</div><div class="val ${dv.health === 'healthy' ? 'mint' : 'red'}">${dv.health === 'healthy' ? '健康' : dv.health === 'failing' ? '告警' : '未知'}</div></div><div style="font-size:11px;color:var(--muted);text-align:right">温度 ${dv.temperature_c != null ? dv.temperature_c + '°C' : '—'}<br>通电 ${dv.power_on_hours != null ? dv.power_on_hours + 'h' : '—'}<br>重映射 ${dv.reallocated_sectors ?? '—'} · 待映射 ${dv.pending_sectors ?? '—'}</div></div>`).join('')}</div>
      ${canOperate() ? `<div class="ctr-subtoolbar"><select id="smart-device" class="inp" style="max-width:220px">${data.devices.map(dv => `<option value="${esc(dv.device)}">${esc(dv.device)}</option>`).join('')}</select><button class="btn sm" data-action="smart-test">触发短自检（需管理员）</button></div>` : ''}
      ${data.devices.map(dv => `<details style="margin-top:8px"><summary class="sub-card-title">${esc(dv.device)} 原始摘要</summary>${pre(dv.raw_excerpt)}</details>`).join('')}`;
    return;
  }
  if (sub === 'users') {
    if (sum) sum.innerHTML = `<span class="chip">${(data.users || []).length} 个用户</span>`;
    const urows = (data.users || []).map(u => `<tr><td><b>${esc(u.name)}</b></td><td>${esc(u.uid)}</td><td class="mono" style="font-size:11px">${esc(u.home)}</td><td class="mono" style="font-size:11px">${esc(u.shell)}</td></tr>`).join('');
    const krows = (data.key_summary || []).map(k => `<tr><td>${esc(k.user)}</td><td>${k.count}</td><td class="mono" style="font-size:11px">${esc(k.path)}</td></tr>`).join('');
    box.innerHTML = `<div class="sub-card-title">系统用户</div><div class="table-wrap"><table class="data-table"><thead><tr><th>用户</th><th>UID</th><th>家目录</th><th>Shell</th></tr></thead><tbody>${urows}</tbody></table></div>
      <div class="sub-card-title">authorized_keys 摘要</div><div class="table-wrap">${krows ? `<table class="data-table"><thead><tr><th>用户</th><th>公钥数</th><th>文件</th></tr></thead><tbody>${krows}</tbody></table>` : '<div class="mini-empty">未读取到用户 authorized_keys</div>'}</div>
      ${(data.groups || []).length ? `<div class="sub-card-title">关键用户组</div><div class="chips">${data.groups.map(g => `<span class="chip">${esc(g.name)} (${g.gid})${g.members.length ? ' · ' + esc(g.members.join(',')) : ''}</span>`).join('')}</div>` : ''}
      <div class="sub-card-title">最近登录</div>${pre((data.last || []).join('\n'))}
      ${(S.me && S.me.role === 'admin') ? `<div class="sub-card-title">SSH 公钥管理（先备份再写入，需确认词）</div><div class="ctr-subtoolbar"><input id="key-user" class="inp" placeholder="用户名" style="max-width:130px"><input id="key-pub" class="inp" placeholder="ssh-ed25519 AAAA... 注释" style="flex:1 1 320px"><button class="btn sm primary" data-action="key-add">添加公钥</button><input id="key-rm-user" class="inp" placeholder="用户名" style="max-width:120px"><input id="key-rm-index" class="inp" placeholder="行号" style="max-width:80px"><button class="btn sm danger" data-action="key-remove">按行号删除</button></div>` : '<div class="mini-empty">仅管理员可管理 SSH 公钥</div>'}`;
    return;
  }
  if (sub === 'network') {
    if (sum) sum.innerHTML = `<span class="chip">${(data.interfaces || []).length} 个接口</span>`;
    const ifs = (data.interfaces || []).map(i => `<div class="stack-card"><span class="stack-ico">${icon('network', 15)}</span><span><b>${esc(i.name)}</b><em>${esc(i.state)} · ${esc(i.mac || '—')} · ${esc((i.addrs || []).join(', ') || '无地址')}</em></span></div>`).join('');
    box.innerHTML = `<div class="sub-card-title">网络接口</div><div class="stack-strip">${ifs || '<div class="mini-empty">无接口数据</div>'}</div>
      <div class="compose-grid"><div><div class="sub-card-title">路由表</div>${pre((data.routes || []).join('\n'))}</div><div><div class="sub-card-title">DNS</div>${pre((data.dns || []).join('\n'))}</div></div>
      <div class="sub-card-title">监听端口</div>${pre((data.listen || []).join('\n'))}`;
    return;
  }
  if (sub === 'packages') {
    if (sum) sum.innerHTML = `<span class="chip">${esc(data.manager || 'unknown')}</span><span class="pill ${data.upgradable_count ? 'warn' : 'ok'}">${data.upgradable_count} 个可更新</span>`;
    const ups = (data.upgradable || []).map(p => `<tr><td><b>${esc(p.name)}</b></td><td>${esc(p.installed || '—')}</td><td>${esc(p.new_version)}</td><td>${esc(p.repo || '')}</td><td>${canOperate() ? `<button class="btn sm" data-action="pkg-upgrade" data-name="${esc(p.name)}">升级</button>` : ''}</td></tr>`).join('');
    const inst = (data.installed || []).slice(0, 80).map(p => `<span class="chip mono">${esc(p.name)} ${esc(p.version)}</span>`).join('');
    box.innerHTML = `${canOperate() ? `<div class="ctr-subtoolbar"><input id="pkg-search" class="inp" placeholder="搜索已安装包名…" value="${esc(data.query || '')}"><button class="btn sm" data-action="pkg-search">搜索</button>${(S.me && S.me.role === 'admin') ? `<button class="btn sm danger" data-action="pkg-upgrade-all">全量升级（需确认）</button>` : ''}</div>` : ''}
      <div class="sub-card-title">可更新软件包</div><div class="table-wrap">${ups ? `<table class="data-table"><thead><tr><th>包名</th><th>当前版本</th><th>新版本</th><th>仓库</th><th>操作</th></tr></thead><tbody>${ups}</tbody></table>` : '<div class="mini-empty">没有可更新的软件包</div>'}</div>
      <div class="sub-card-title">已安装（${data.installed_count} 条，显示前 80）</div><div class="chips">${inst || '<div class="mini-empty">无已安装包列表</div>'}</div>`;
    return;
  }
  if (sub === 'timers') {
    if (sum) sum.innerHTML = `<span class="chip">${(data.timers || []).length} 行 timer</span>`;
    box.innerHTML = `<div class="compose-grid"><div><div class="sub-card-title">systemd timers</div>${pre((data.timers || []).join('\n'))}</div><div><div class="sub-card-title">SELinux</div>${pre(data.selinux)}<div class="sub-card-title">kdump</div>${pre(data.kdump)}</div></div>`;
  }
}

const TOOL_SUBS = [['files', '文件管理'], ['sites', '网站配置'], ['ssl', 'SSL 证书'], ['db', '数据库备份'], ['remote', '远程备份'], ['templates', 'Compose 模板']];

async function renderToolboxPage(alive) {
  const page = $('#page');
  page.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
  if (!S.overview) { try { S.overview = await api('/api/overview'); } catch (e) { if (alive()) page.innerHTML = `<div class="card"><div class="empty"><b>加载失败</b>${esc(e.message)}</div></div>`; return; } }
  if (!alive()) return;
  const servers = (S.overview && S.overview.servers) || [];
  if (!S.toolServerId && servers.length) S.toolServerId = servers[0].id;
  if (S.toolServerId && !servers.some(x => x.id === S.toolServerId)) S.toolServerId = servers.length ? servers[0].id : '';
  page.innerHTML = toolboxPageHtml(servers);
  const sel = $('#tool-server');
  if (sel) sel.addEventListener('change', () => { S.toolServerId = sel.value; S.toolRoots = null; S.toolFilePath = ''; renderToolboxPage(() => true); });
  if (!S.toolServerId) return;
  try {
    if (!S.toolRoots || S.toolRoots._sid !== S.toolServerId) {
      S.toolRoots = await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/roots`);
      S.toolRoots._sid = S.toolServerId;
    }
  } catch (e) { if (alive()) { const b = $('#tool-body'); if (b) b.innerHTML = `<div class="empty"><b>读取受管目录失败</b>${esc(e.message)}</div>`; } return; }
  if (!alive()) return;
  await loadToolSub(false);
}

function toolboxPageHtml(servers) {
  const sub = S.toolSub || 'files';
  const opts = servers.map(s => `<option value="${esc(s.id)}" ${s.id === S.toolServerId ? 'selected' : ''}>${esc(s.name)}</option>`).join('');
  return `<div class="page-head"><div><div class="eyebrow">TOOLBOX · 1PANEL</div><h1>主机工具箱</h1><p class="sub">受管文件、Nginx 站点、SSL 证书、数据库备份/恢复、远程备份与 Compose 模板；所有写操作写审计。</p></div><div class="head-actions"><select id="tool-server" class="inp" style="min-width:180px">${opts || '<option value="">暂无服务器</option>'}</select></div></div>
    <div class="ctr-subnav">${TOOL_SUBS.map(([k, label]) => `<button type="button" class="filter-chip ${sub === k ? 'active' : ''}" data-action="tool-sub" data-sub="${k}">${label}</button>`).join('')}</div>
    <div class="card ctr-card"><div class="ctr-bar"><div><div class="ctr-title">${icon('layers', 16)} ${TOOL_SUBS.find(x => x[0] === sub)?.[1] || ''}</div><div class="ctr-sub">全部操作限定在对应受管根目录内</div></div><div class="ctr-summary" id="tool-summary"></div><button type="button" class="btn sm" data-action="tool-refresh">${icon('refresh', 13)} 刷新</button></div><div id="tool-body"><div class="loading-wrap"><div class="spinner"></div></div></div></div>`;
}

async function loadToolSub(silent) {
  const sid = S.toolServerId, sub = S.toolSub || 'files', box = $('#tool-body'); if (!box) return;
  if (!sid) { box.innerHTML = '<div class="empty"><b>还没有服务器</b></div>'; return; }
  if (!silent) box.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
  const enc = encodeURIComponent(sid);
  let data;
  try {
    if (sub === 'files') {
      const root = (S.toolRoots && S.toolRoots.file_roots && S.toolRoots.file_roots[0]) || '/opt/opshub/files';
      S.toolFileRoot = S.toolFileRoot || root;
      data = await api(`/api/servers/${enc}/files?path=${encodeURIComponent(S.toolFileRoot + (S.toolFilePath || ''))}`);
      data._root = S.toolFileRoot; data._rel = S.toolFilePath || '';
    } else if (sub === 'sites') data = await api(`/api/servers/${enc}/panel/sites`);
    else if (sub === 'ssl') data = await api(`/api/servers/${enc}/panel/ssl`);
    else if (sub === 'db') data = await api(`/api/servers/${enc}/panel/db/backups`);
    else if (sub === 'remote') data = await api(`/api/servers/${enc}/panel/remote/check`);
    else if (sub === 'templates') data = await api('/api/templates/compose');
    S.toolData = data;
    if (!document.body.contains(box)) return;
    renderToolSub(sub, data);
  } catch (e) { if (document.body.contains(box)) box.innerHTML = `<div class="empty"><b>读取失败</b>${esc(e.message)}</div>`; }
}

function renderToolSub(sub, data) {
  const box = $('#tool-body'), sum = $('#tool-summary'); if (!box) return;
  const op = canOperate();
  const pre = (t) => `<pre class="output-block" style="max-height:240px;overflow:auto">${esc(t || '（空）')}</pre>`;
  if (sub === 'files') {
    const root = data._root, rel = data._rel || '';
    const entries = (data.entries || []).map(e => `<tr><td><span class="mono" style="font-size:12px">${e.is_dir ? '📁' : '📄'} ${esc(e.name)}</span></td><td>${e.is_dir ? '目录' : fmtBytes(e.size || 0)}</td><td class="mono" style="font-size:11px;color:var(--faint)">${esc(e.mode || '')}</td><td>${op ? `<button class="btn sm danger" data-action="tool-fs-del" data-path="${esc((rel ? rel + '/' : '') + e.name)}" data-name="${esc(e.name)}">删除</button>` : ''}</td></tr>`).join('');
    if (sum) sum.innerHTML = `<span class="chip">${esc(root)}</span>`;
    box.innerHTML = `<div class="text-note" style="margin:0 0 10px">根目录：<span class="mono">${esc(root)}</span> / <span class="mono">${esc(rel || '')}</span> · 只能在此受管目录下操作</div>
      <div class="ctr-subtoolbar"><input id="tool-file-name" class="inp" placeholder="新建目录/文件名" style="max-width:220px">${op ? `<button class="btn sm" data-action="tool-fs-mkdir">新建目录</button><button class="btn sm" data-action="tool-fs-write">写入文件（内容在弹窗输入）</button>` : ''}</div>
      <div class="ctr-subtoolbar"><input id="tool-search-q" class="inp" placeholder="在受管根目录搜索文本…"><button class="btn sm" data-action="tool-fs-search">搜索</button></div><div id="tool-search-box"></div>
      <div class="table-wrap">${entries ? `<table class="data-table"><thead><tr><th>名称</th><th>类型/大小</th><th>权限</th><th>操作</th></tr></thead><tbody>${entries}</tbody></table>` : '<div class="mini-empty">目录为空</div>'}</div>`;
    return;
  }
  if (sub === 'sites') {
    const sites = (data.sites || []).map(s => `<tr><td><b>${esc(s.name)}</b></td><td class="mono" style="font-size:11px">${esc(s.path)}</td><td>${op ? `<button class="btn sm danger" data-action="tool-site-del" data-root="${esc(s.root)}" data-name="${esc(s.name)}">删除</button>` : ''}</td></tr>`).join('');
    if (sum) sum.innerHTML = `<span class="chip">${(data.sites || []).length} 个站点配置</span>`;
    box.innerHTML = `${op ? `<div class="compose-editor"><div class="sub-card-title">新建 / 覆盖受管站点配置</div><div class="form-row"><input id="site-name" class="inp" placeholder="站点名（如 app）" maxlength="80"><input id="site-root" class="inp" placeholder="受管目录（留空默认）"></div><textarea id="site-content" class="inp mono" rows="8" placeholder="server {\n    listen 8080;\n    server_name app.example.com;\n    location / { proxy_pass http://127.0.0.1:3000; }\n}"></textarea><div style="margin-top:8px"><button class="btn sm primary" data-action="tool-site-save">保存配置（nginx -t 校验）</button></div></div>` : '<div class="mini-empty">只读访客仅可查看</div>'}
      <div class="sub-card-title">受管站点</div><div class="table-wrap">${sites ? `<table class="data-table"><thead><tr><th>名称</th><th>文件</th><th>操作</th></tr></thead><tbody>${sites}</tbody></table>` : '<div class="mini-empty">还没有受管站点配置</div>'}</div>`;
    return;
  }
  if (sub === 'ssl') {
    if (sum) sum.innerHTML = `<span class="chip">${(data.certificates || []).length} 张证书</span>`;
    const rows = (data.certificates || []).map(c => `<tr><td><b>${esc(c.name)}</b></td><td>${esc(c.subject)}</td><td>${esc(c.issuer)}</td><td class="nowrap">${esc(c.not_after)}</td></tr>`).join('');
    box.innerHTML = `<div class="sub-card-title">受管证书</div><div class="table-wrap">${rows ? `<table class="data-table"><thead><tr><th>名称</th><th>主题</th><th>签发者</th><th>到期</th></tr></thead><tbody>${rows}</tbody></table>` : '<div class="mini-empty">受管证书目录为空</div>'}</div>
      ${op ? `<div class="compose-grid"><div class="compose-editor"><div class="sub-card-title">上传 PEM 证书与私钥</div><input id="ssl-name" class="inp" placeholder="名称（如 app）" maxlength="80"><textarea id="ssl-cert" class="inp mono" rows="4" placeholder="-----BEGIN CERTIFICATE-----"></textarea><textarea id="ssl-key" class="inp mono" rows="4" placeholder="粘贴 PEM 私钥（仅保存在目标机，不回显）"></textarea><div style="margin-top:8px"><button class="btn sm primary" data-action="tool-ssl-upload">保存证书</button></div></div>
      <div class="compose-editor"><div class="sub-card-title">ACME 申请（acme.sh）</div><input id="ssl-domain" class="inp" placeholder="example.com"><input id="ssl-email" class="inp" placeholder="邮箱（可选）"><input id="ssl-webroot" class="inp" value="/var/www/certbot" placeholder="webroot"><div style="margin-top:8px"><button class="btn sm" data-action="tool-ssl-issue">仅生成命令</button><button class="btn sm primary" data-action="tool-ssl-issue-run">执行申请</button></div></div></div>` : ''}`;
    return;
  }
  if (sub === 'db') {
    if (sum) sum.innerHTML = `<span class="chip">${data.total || 0} 个备份 · ${esc(data.root || '')}</span>`;
    const rows = (data.backups || []).map(b => `<tr><td class="mono" style="font-size:12px">${esc(b.name)}</td><td>${fmtBytes(b.size)}</td><td class="nowrap">${fmtTime(b.ts)}</td><td><div class="ops-cell"><a class="btn sm" href="/api/servers/${encodeURIComponent(S.toolServerId)}/panel/download?path=${encodeURIComponent(b.path)}" target="_blank" rel="noopener">下载</a>${op ? `<button class="btn sm" data-action="tool-db-restore" data-name="${esc(b.name)}">恢复</button>` : ''}</div></td></tr>`).join('');
    box.innerHTML = `${op ? `<div class="compose-grid"><div class="compose-editor"><div class="sub-card-title">新建数据库备份</div><div class="form-row"><select id="db-kind" class="inp"><option value="mysql">MySQL</option><option value="postgresql">PostgreSQL</option><option value="redis">Redis</option></select><input id="db-name" class="inp" placeholder="数据库名（redis 可空）"><input id="db-container" class="inp" placeholder="容器名（可选，本机客户端留空）"></div><p class="set-sub" style="margin:6px 0">凭据请使用凭据库 ID 引用，避免在页面明文输入</p><div class="form-row"><input id="db-username" class="inp" placeholder="用户名（可选）"><input id="db-vault" class="inp" type="number" placeholder="凭据库 ID（可选）"><input id="db-password" class="inp" type="password" placeholder="密码（可选，不落日志）"></div><div style="margin-top:8px"><button class="btn sm primary" data-action="tool-db-backup">立即备份</button><button class="btn sm" data-action="tool-db-prune">清理 14 天前备份</button></div></div>
      <div class="compose-editor"><div class="sub-card-title">远程备份目标（rclone）</div><div class="mini-empty">${(S.toolRoots && (S.toolRoots.backup_targets || []).length) ? S.toolRoots.backup_targets.map(t => `<span class="chip">${esc(t.name)} · ${esc(t.type)} · ${esc(t.remote)}</span>`).join(' ') : 'inventory 未配置 backup_targets'}</div></div></div>` : ''}
      <div class="sub-card-title">备份文件（恢复前会自动备份当前库）</div><div class="table-wrap">${rows ? `<table class="data-table"><thead><tr><th>文件</th><th>大小</th><th>时间</th><th>操作</th></tr></thead><tbody>${rows}</tbody></table>` : '<div class="mini-empty">暂无备份文件</div>'}</div>`;
    return;
  }
  if (sub === 'remote') {
    if (sum) sum.innerHTML = data.available ? `<span class="chip">${(data.remotes || []).length} 个 rclone remote</span>` : `<span class="pill warn">rclone 未安装</span>`;
    const targets = (S.toolRoots && S.toolRoots.backup_targets) || [];
    box.innerHTML = `<div class="text-note" style="margin:0 0 10px">${data.available ? '已检测到 rclone remotes：' + esc((data.remotes || []).join('、') || '（空）') : esc(data.reason || 'rclone 不可用')}。上传需要先在目标机配置 rclone remote（s3/webdav/sftp），凭据不保存在 OpsHub。</div>
      <div class="sub-card-title">inventory.backup_targets</div>${targets.length ? targets.map(t => `<div class="cmp-item"><b>${esc(t.name)}</b><span class="chip">${esc(t.type)}</span><span class="mono">${esc(t.remote)}</span><button class="btn sm primary" data-action="tool-remote-upload" data-target="${esc(t.id)}">上传最新备份</button></div>`).join('') : '<div class="mini-empty">inventory 未配置 backup_targets（id/type/remote）</div>'}`;
    return;
  }
  if (sub === 'templates') {
    if (sum) sum.innerHTML = `<span class="chip">${(data.templates || []).length} 个模板</span>`;
    box.innerHTML = `<div class="compose-grid">${(data.templates || []).map(t => `<div class="compose-editor"><div class="sub-card-title">${esc(t.name)}</div><pre class="output-block" style="max-height:180px;overflow:auto">${esc(t.yaml)}</pre><button class="btn sm" data-action="tool-copy-tpl" data-id="${esc(t.id)}">复制 YAML</button></div>`).join('')}</div>`;
  }
}

async function loadDashboardWidgets() {
  const host = $('#page'); if (!host) return;
  let data, bm, ly;
  try { [data, bm, ly] = await Promise.all([api('/api/widgets'), api('/api/bookmarks'), api('/api/layout')]); } catch (e) { return; }
  const layout = (ly && ly.layout) || {};
  document.body.classList.toggle('layout-compact', layout.density === 'compact');
  const ws = (data && data.widgets) || [];
  const marks = (bm && bm.bookmarks) || [];
  if ((!ws.length && !marks.length) || !document.body.contains(host)) return;
  const sec = document.createElement('section');
  sec.className = 'dash-widgets';
  sec.innerHTML = `${ws.length ? `<div class="sec-head" style="margin:18px 0 10px"><h2 style="font-family:var(--serif);font-size:19px">快捷看板</h2><span style="font-size:11px;color:var(--faint)">Widget SDK · ${ws.length} 个卡片</span></div><div class="widget-grid">${ws.map(w => {
    const fields = Object.values(w.fields || {});
    return `<article class="card widget-card"><div class="widget-top"><b>${esc(w.name)}</b>${w.error ? '<span class="pill warn">不可用</span>' : (w.cached ? '<span class="chip">缓存</span>' : '<span class="pill ok">实时</span>')}</div>${w.error ? `<div class="mini-empty">${esc(w.error)}</div>` : `<div class="widget-fields">${fields.length ? fields.map(f => `<div class="widget-field"><span>${esc(f.label)}</span><b>${f.value == null ? '—' : esc(String(f.value))}${f.unit ? `<small>${esc(f.unit)}</small>` : ''}</b></div>`).join('') : '<div class="mini-empty">无字段映射</div>'}</div>`}</article>`;
  }).join('')}</div>` : ''}${marks.length ? `<div class="sec-head" style="margin:18px 0 10px"><h2 style="font-family:var(--serif);font-size:19px">快捷链接</h2><span style="font-size:11px;color:var(--faint)">书签 · ${marks.length} 个</span></div><div class="bookmark-grid">${marks.map(b => `<a class="card bookmark-card" href="${esc(b.url)}" target="_blank" rel="noopener noreferrer"><b>${esc(b.title)}</b><span>${esc(b.group_name || '书签')} ↗</span></a>`).join('')}</div>` : ''}`;
  host.appendChild(sec);
}

function containerCard(c) {
  const st = containerState(c);
  const running = c.state === 'running';
  const actBtn = (act, label, ico, cls = '') => `<button class="btn sm ${cls}" data-action="ctr-action" data-act="${act}" data-cid="${esc(c.id)}" data-name="${esc(c.name)}">${icon(ico, 12)} ${label}</button>`;
  const stats = (c.cpu != null || c.mem_pct != null)
    ? `<div class="ctr-stats"><span>CPU <b>${c.cpu != null ? c.cpu + '%' : '—'}</b></span><span>内存 <b>${c.mem_pct != null ? c.mem_pct + '%' : '—'}</b></span>${c.mem_usage ? `<span class="mono ctr-mem">${esc(truncate(c.mem_usage, 24))}</span>` : ''}</div>`
    : '';
  const composeTag = c.compose_project ? `<div class="ctr-stack-tag">${icon('layers', 11)} <span>${esc(c.compose_project)}${c.compose_service ? ' / ' + esc(c.compose_service) : ''}</span></div>` : '';
  return `<div class="ctr-item ${running ? 'running' : ''}">
    <div class="ctr-top"><span class="dot ${st.dot}"></span><div class="ctr-name"><b title="${esc(c.name)}">${esc(c.name)}</b><span class="mono">${esc(c.short_id || String(c.id || '').slice(0, 12))}</span></div><span class="pill ${st.cls}">${esc(st.label)}</span></div>
    <div class="ctr-image mono" title="${esc(c.image)}">${esc(c.image || '—')}</div>
    ${composeTag}
    <div class="ctr-meta"><span>${esc(c.status || '—')}</span>${c.ports ? `<span class="mono ctr-ports" title="${esc(c.ports)}">${esc(truncate(c.ports, 36))}</span>` : ''}</div>
    ${stats}
    <div class="ctr-actions">
      ${canOperate() ? (running ? actBtn('restart', '重启', 'restart') + actBtn('stop', '停止', 'stop', 'danger') : actBtn('start', '启动', 'play')) : ''}
      <button class="btn sm ctr-log-btn" data-action="ctr-logs" data-cid="${esc(c.id)}" data-name="${esc(c.name)}">${icon('terminal', 12)} 日志</button>
      <button class="btn sm" data-action="ctr-inspect" data-cid="${esc(c.id)}" data-name="${esc(c.name)}">${icon('file', 12)} 详情</button>
      ${canOperate() ? `<button class="btn sm" data-action="ctr-exec" data-cid="${esc(c.id)}" data-name="${esc(c.name)}">${icon('command', 12)} 执行</button>` : ''}
    </div>
    ${canOperate() ? `<div class="ctr-actions ctr-manage">
      ${running ? `<button class="btn sm" data-action="ctr-lifecycle" data-act="pause" data-cid="${esc(c.id)}" data-name="${esc(c.name)}">暂停</button>` : (c.state === 'paused' ? `<button class="btn sm" data-action="ctr-lifecycle" data-act="unpause" data-cid="${esc(c.id)}" data-name="${esc(c.name)}">继续</button>` : '')}
      <button class="btn sm" data-action="ctr-rename" data-cid="${esc(c.id)}" data-name="${esc(c.name)}">重命名</button>
      <button class="btn sm" data-action="ctr-update" data-cid="${esc(c.id)}" data-name="${esc(c.name)}">资源限制</button>
      <button class="btn sm danger" data-action="ctr-lifecycle" data-act="remove" data-cid="${esc(c.id)}" data-name="${esc(c.name)}">删除</button>
    </div>` : ''}
  </div>`;
}

const CTR_SUBS = [['containers', '容器'], ['images', '镜像'], ['volumes', '数据卷'], ['networks', '网络'], ['compose', 'Compose 部署'], ['events', '事件']];

function containersTabHtml(d) {
  const sub = S.ctrSub || 'containers';
  const nav = `<div class="ctr-subnav">${CTR_SUBS.map(([k, label]) => `<button type="button" class="filter-chip ${sub === k ? 'active' : ''}" data-action="ctr-sub" data-sub="${k}">${label}</button>`).join('')}</div>`;
  if (sub === 'containers') {
    return `${nav}<div class="card ctr-card">
    <div class="ctr-bar">
      <div><div class="ctr-title">${icon('container', 16)} Docker 容器</div><div class="ctr-sub">实时读取 ${esc(d.name)} 上的容器状态 · 启停、重命名、资源调整与删除都会记入操作审计</div></div>
      <div class="ctr-summary" id="ctr-summary"><span class="chip">加载中…</span></div>
      ${canOperate() ? `<button type="button" class="btn sm" data-action="batch-containers">${icon('container', 13)} 批量操作容器</button><button type="button" class="btn sm primary" data-action="ctr-create">+ 创建容器</button>` : ''}
      <button type="button" class="btn sm" data-action="ctr-refresh">${icon('refresh', 13)} 刷新</button>
    </div>
    <div id="ctr-list"><div class="loading-wrap"><div class="spinner"></div></div></div>
    <div class="text-note ctr-note">列表来自 <span class="mono">docker ps -a</span> 与 <span class="mono">docker stats</span>；按 Compose 标签自动聚合栈视图。支持启动 / 停止 / 重启、暂停、删除、重命名、资源限制更新、最近 50–500 行日志与过滤下载、只读详情和容器内命令执行（20s 超时）。</div>
  </div>`;
  }
  const titles = { images: '镜像管理', volumes: '数据卷', networks: 'Docker 网络', compose: 'Compose 堆栈部署', events: 'Docker 事件流' };
  return `${nav}<div class="card ctr-card">
    <div class="ctr-bar">
      <div><div class="ctr-title">${icon('container', 16)} ${titles[sub] || ''}</div><div class="ctr-sub">${esc(d.name)} · 所有写操作先确认并写入操作审计</div></div>
      <div class="ctr-summary" id="ctr-summary"></div>
      <button type="button" class="btn sm" data-action="ctr-refresh">${icon('refresh', 13)} 刷新</button>
    </div>
    <div id="ctr-sub-body"><div class="loading-wrap"><div class="spinner"></div></div></div>
  </div>`;
}

function initContainersPage(d) {
  if (S.containerServerId !== d.id) { S.containerServerId = d.id; S.containers = null; S.stackFilter = ''; S.ctrSubData = null; }
  if ((S.ctrSub || 'containers') === 'containers') loadContainers(d, false);
  else loadCtrSub(d, false);
}

function reloadContainersTab() {
  if (!S.detail || S.route.name !== 'server') return;
  $('#page').innerHTML = serverDetailHtml(S.detail, 'containers', S.audit);
  initContainersPage(S.detail);
}

async function loadCtrSub(d, silent) {
  const sub = S.ctrSub || 'containers';
  const box = $('#ctr-sub-body'); if (!box) return;
  if (!silent) box.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
  const urls = { images: `/api/servers/${encodeURIComponent(d.id)}/images`, volumes: `/api/servers/${encodeURIComponent(d.id)}/volumes`, networks: `/api/servers/${encodeURIComponent(d.id)}/networks`, compose: `/api/servers/${encodeURIComponent(d.id)}/compose`, events: `/api/servers/${encodeURIComponent(d.id)}/events?since_minutes=60` };
  try {
    const data = await api(urls[sub]);
    S.ctrSubData = data;
    if (!document.body.contains(box)) return;
    renderCtrSub(sub, data);
  } catch (e) {
    if (document.body.contains(box)) box.innerHTML = `<div class="empty"><b>读取失败</b>${esc(e.message)}</div>`;
  }
}

function renderCtrSub(sub, data) {
  const box = $('#ctr-sub-body'), sum = $('#ctr-summary'); if (!box) return;
  const op = canOperate();
  if (sub === 'images') {
    if (sum) sum.innerHTML = data.available ? `<span class="chip">共 ${data.total} 个镜像</span><span class="chip">dangling ${data.dangling}</span>` : '';
    if (!data.available) { box.innerHTML = `<div class="empty"><b>${esc(data.reason || 'Docker 不可用')}</b></div>`; return; }
    const rows = (data.images || []).map(i => `<tr>
      <td class="mono" style="font-size:11px">${esc(i.short_id)}</td>
      <td><b>${esc(i.dangling ? '<none>' : i.repository)}</b>${i.dangling ? '' : `:${esc(i.tag)}`}</td>
      <td>${i.dangling ? '<span class="pill neutral">悬空镜像</span>' : `<span class="pill ok">可用</span>`}</td>
      <td class="nowrap">${esc(i.size)}</td><td class="nowrap" style="color:var(--muted);font-size:12px">${esc(i.created)}</td>
      <td><div class="ops-cell"><button class="btn sm" data-action="img-inspect" data-ref="${esc(i.dangling ? i.short_id : i.ref)}">详情</button>${op ? `<button class="btn sm danger" data-action="img-remove" data-ref="${esc(i.dangling ? i.id : i.ref)}">删除</button>` : ''}</div></td></tr>`).join('');
    box.innerHTML = `<div class="ctr-subtoolbar"><input id="img-pull-ref" class="inp" placeholder="拉取镜像，如 nginx:latest" autocomplete="off">${op ? `<button class="btn sm primary" data-action="img-pull">拉取</button><button class="btn sm" data-action="img-prune">清理悬空镜像</button>` : ''}<button class="btn sm" data-action="img-updates">检测更新</button></div>
      <div id="img-updates-box"></div>
      <div class="table-wrap">${rows ? `<table class="data-table"><thead><tr><th>ID</th><th>仓库 : 标签</th><th>状态</th><th>大小</th><th>创建</th><th>操作</th></tr></thead><tbody>${rows}</tbody></table>` : '<div class="mini-empty">暂无镜像</div>'}</div>`;
    return;
  }
  if (sub === 'volumes') {
    if (sum) sum.innerHTML = data.available ? `<span class="chip">共 ${data.total} 个卷</span>` : '';
    if (!data.available) { box.innerHTML = `<div class="empty"><b>${esc(data.reason || 'Docker 不可用')}</b></div>`; return; }
    const rows = (data.volumes || []).map(v => `<tr><td><b class="mono">${esc(v.name)}</b></td><td>${esc(v.driver)}</td><td>${esc(v.scope)}</td><td class="mono" style="font-size:11px;color:var(--muted)">${esc(truncate(v.mountpoint || '—', 58))}</td><td><div class="ops-cell"><button class="btn sm" data-action="vol-inspect" data-name="${esc(v.name)}">详情</button>${op ? `<button class="btn sm danger" data-action="vol-remove" data-name="${esc(v.name)}">删除</button>` : ''}</div></td></tr>`).join('');
    box.innerHTML = `<div class="ctr-subtoolbar"><input id="vol-name" class="inp" placeholder="新数据卷名称" maxlength="80" autocomplete="off"><input id="vol-driver" class="inp" value="local" placeholder="驱动" style="max-width:120px"><button class="btn sm primary" data-action="vol-create">创建卷</button>${op ? `<button class="btn sm danger" data-action="vol-prune">清理未使用卷</button>` : ''}</div><div class="table-wrap">${rows ? `<table class="data-table"><thead><tr><th>名称</th><th>驱动</th><th>范围</th><th>挂载点</th><th>操作</th></tr></thead><tbody>${rows}</tbody></table>` : '<div class="mini-empty">暂无数据卷</div>'}</div>`;
    return;
  }
  if (sub === 'networks') {
    if (sum) sum.innerHTML = data.available ? `<span class="chip">共 ${data.total} 个网络</span>` : '';
    if (!data.available) { box.innerHTML = `<div class="empty"><b>${esc(data.reason || 'Docker 不可用')}</b></div>`; return; }
    const rows = (data.networks || []).map(n => `<tr><td><b>${esc(n.name)}</b></td><td>${esc(n.driver)}</td><td>${esc(n.scope)}</td><td class="mono" style="font-size:11px">${esc((n.id || '').slice(0, 12))}</td><td>${n.internal === 'true' ? '<span class="pill warn">内部</span>' : '<span class="pill ok">正常</span>'}</td><td><div class="ops-cell"><button class="btn sm" data-action="net-inspect" data-name="${esc(n.name)}">详情</button>${op && !['bridge', 'host', 'none', 'ingress'].includes(n.name) ? `<button class="btn sm danger" data-action="net-remove" data-name="${esc(n.name)}">删除</button>` : ''}</div></td></tr>`).join('');
    box.innerHTML = `<div class="ctr-subtoolbar"><input id="net-name" class="inp" placeholder="新网络名称" maxlength="80" autocomplete="off"><input id="net-driver" class="inp" value="bridge" placeholder="驱动" style="max-width:120px"><button class="btn sm primary" data-action="net-create">创建网络</button></div><div class="table-wrap">${rows ? `<table class="data-table"><thead><tr><th>名称</th><th>驱动</th><th>范围</th><th>ID</th><th>状态</th><th>操作</th></tr></thead><tbody>${rows}</tbody></table>` : '<div class="mini-empty">暂无网络</div>'}</div>`;
    return;
  }
  if (sub === 'events') {
    if (sum) sum.innerHTML = data.available ? `<span class="chip">最近 ${data.since_minutes} 分钟 · ${data.total} 条</span>` : '';
    if (!data.available) { box.innerHTML = `<div class="empty"><b>${esc(data.reason || 'Docker 不可用')}</b></div>`; return; }
    const rows = (data.events || []).map(e => `<tr><td class="nowrap">${fmtTime(e.time)}</td><td><span class="pill neutral">${esc(e.type)}</span></td><td><b>${esc(e.action)}</b></td><td>${esc(e.name || '—')}</td><td class="mono" style="font-size:11px;color:var(--muted)">${esc(e.actor_id || '—')}</td></tr>`).join('');
    box.innerHTML = rows ? `<div class="table-wrap"><table class="data-table"><thead><tr><th>时间</th><th>类型</th><th>动作</th><th>对象</th><th>Actor</th></tr></thead><tbody>${rows}</tbody></table></div>` : '<div class="empty"><b>最近 60 分钟没有 Docker 事件</b>启动、停止、健康检查与镜像拉取都会记录在这里</div>';
    return;
  }
  if (sub === 'compose') {
    if (sum) sum.innerHTML = `<span class="chip">${(data.managed || []).length} 个受管文件</span>`;
    const managed = (data.managed || []).map(m => `<div class="cmp-item"><span class="mono">${esc(m.path)}</span><span class="chip">${esc(m.stack)}</span><button class="btn sm" data-action="compose-action" data-act="restart" data-stack="${esc(m.stack)}" data-root="${esc(m.root)}">重启</button><button class="btn sm" data-action="compose-action" data-act="rollback" data-stack="${esc(m.stack)}" data-root="${esc(m.root)}">回滚上一版</button></div>`).join('');
    const hist = (data.history || []).map(h => `<tr><td class="nowrap">${fmtTime(h.ts)}</td><td><b>${esc(h.stack)}</b></td><td><span class="chip">${esc(h.action)}</span></td><td>${esc(h.source)}</td><td>${h.ok ? '<span class="pill ok">成功</span>' : '<span class="pill bad">失败</span>'}</td><td class="audit-detail">${esc(truncate(h.detail || '—', 70))}</td><td>${esc(h.username || '—')}</td></tr>`).join('');
    const roots = (data.roots || []).join(', ');
    box.innerHTML = `<div class="text-note" style="margin:0 0 10px">受管目录：<span class="mono">${esc(roots)}</span> · 部署前自动备份上一版，<span class="mono">config</span> 校验失败或 <span class="mono">up</span> 失败会恢复旧文件；支持 YAML 与 Git 源。</div>
      <div class="compose-grid">
        <div class="compose-editor"><div class="sub-card-title">YAML 部署 / 更新</div><div class="form-row"><input id="cp-stack" class="inp" placeholder="栈名（如 web）" maxlength="80"><input id="cp-root" class="inp" placeholder="留空使用默认受管目录" maxlength="180"></div><textarea id="cp-yaml" class="inp mono" rows="9" placeholder="services:
  web:
    image: nginx:latest
    ports:
      - '8080:80'"></textarea><textarea id="cp-env" class="inp mono" rows="2" placeholder="可选 .env 内容（KEY=VALUE）"></textarea><div style="margin-top:8px"><button class="btn sm primary" data-action="compose-deploy">${icon('layers', 13)} 校验并部署</button></div></div>
        <div class="compose-editor"><div class="sub-card-title">Git 源部署</div><div class="form-row"><input id="git-stack" class="inp" placeholder="栈名" maxlength="80"><input id="git-branch" class="inp" value="main" placeholder="分支" maxlength="80"></div><input id="git-repo" class="inp" placeholder="https://example.com/repo.git" maxlength="400"><div class="form-row"><input id="git-subdir" class="inp" placeholder="子目录（可选）" maxlength="160"><input id="git-root" class="inp" placeholder="留空默认目录" maxlength="180"></div><div style="margin-top:8px"><button class="btn sm" data-action="compose-git">${icon('command', 13)} 拉取并部署</button></div></div>
      </div>
      <div class="sub-card-title">受管 Compose 文件</div><div class="cmp-list">${managed || '<div class="mini-empty">受管目录下还没有 compose 文件</div>'}</div>
      <div class="sub-card-title">部署历史</div><div class="table-wrap">${hist ? `<table class="data-table"><thead><tr><th>时间</th><th>栈</th><th>动作</th><th>来源</th><th>结果</th><th>摘要</th><th>操作者</th></tr></thead><tbody>${hist}</tbody></table>` : '<div class="mini-empty">暂无部署记录</div>'}</div>`;
  }
}

function renderContainers(data) {
  const listEl = $('#ctr-list');
  const sumEl = $('#ctr-summary');
  if (sumEl) {
    sumEl.innerHTML = data.available
      ? `<span class="pill ok"><span class="dot ok"></span>${data.counts.running} 运行中</span><span class="chip">共 ${data.counts.total} 个</span>`
      : `<span class="pill neutral">Docker 未启用</span>`;
  }
  if (!listEl) return;
  if (!data.available) {
    listEl.innerHTML = `<div class="empty ctr-empty"><div class="ctr-empty-ico">${icon('container', 28)}</div><b>${esc(data.reason || 'Docker 不可用')}</b><span>在服务器安装并启动 Docker 后，这里会自动显示容器；当前可以通过「服务」或「终端」继续管理。</span></div>`;
    return;
  }
  const all = data.containers || [];
  if (!all.length) {
    listEl.innerHTML = `<div class="empty"><b>这台服务器还没有 Docker 容器</b>使用 docker run 或 compose 启动容器后刷新即可看到。</div>`;
    return;
  }
  const stacks = data.stacks || [];
  if (S.stackFilter && !stacks.some(st => st.name === S.stackFilter)) S.stackFilter = '';
  const shown = S.stackFilter ? all.filter(c => (c.compose_project || '') === S.stackFilter) : all;
  const stackOps = st => canOperate() ? `<span class="stack-ops"><button type="button" class="btn sm" data-action="stack-action" data-stack="${esc(st.name)}" data-act="restart" title="重启整个栈">重启</button>${st.running < st.total ? `<button type="button" class="btn sm" data-action="stack-action" data-stack="${esc(st.name)}" data-act="start" title="启动整个栈">启动</button>` : `<button type="button" class="btn sm danger" data-action="stack-action" data-stack="${esc(st.name)}" data-act="stop" title="停止整个栈">停止</button>`}</span>` : '';
  const stacksHtml = stacks.length ? `<div class="stack-strip">
    <div class="stack-card ${!S.stackFilter ? 'active' : ''}" role="button" tabindex="0" data-action="stack-filter" data-stack=""><span class="stack-ico">${icon('container', 15)}</span><span><b>全部容器</b><em>${data.counts.running} / ${data.counts.total} 运行中</em></span></div>
    ${stacks.map(st => `<div class="stack-card ${S.stackFilter === st.name ? 'active' : ''} ${st.state}" role="button" tabindex="0" data-action="stack-filter" data-stack="${esc(st.name)}"><span class="stack-ico">${icon('layers', 15)}</span><span><b>${esc(st.name)}</b><em>${st.running} / ${st.total} 运行中 · ${st.services.length} 服务</em></span>${stackOps(st)}</div>`).join('')}
  </div>` : '';
  listEl.innerHTML = `${stacksHtml}<div class="ctr-subline">${S.stackFilter ? `栈 <b>${esc(S.stackFilter)}</b> · ${shown.length} 个容器` : `全部 ${all.length} 个容器`}${stacks.length ? ' · 点击栈卡片筛选' : ''}</div>${shown.length ? `<div class="ctr-grid">${shown.map(containerCard).join('')}</div>` : '<div class="empty"><b>该栈下没有容器</b></div>'}`;
}

async function loadContainers(d, silent) {
  const seq = ++S.containerSeq;
  const listEl = $('#ctr-list');
  if (!listEl) return;
  if (!silent) listEl.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
  const sumEl = $('#ctr-summary');
  let data;
  try { data = await api(`/api/servers/${encodeURIComponent(d.id)}/containers`); }
  catch (e) {
    if (seq === S.containerSeq && document.body.contains(listEl)) {
      if (sumEl) sumEl.innerHTML = `<span class="pill bad"><span class="dot bad"></span>读取失败</span>`;
      listEl.innerHTML = `<div class="empty"><b>读取容器失败</b>${esc(e.message)}</div>`;
    }
    return;
  }
  if (seq !== S.containerSeq || !document.body.contains(listEl)) return;
  S.containers = data;
  renderContainers(data);
}

function openBatchContainersModal() {
  if (!S.detail) return;
  const all = ((S.containers && S.containers.containers) || []);
  if (!all.length) { toast('当前服务器没有可操作的容器', 'err'); return; }
  const items = all.map((c, i) => `<label class="bu-item"><input type="checkbox" data-bc-idx="${i}"><span class="dot ${c.state === 'running' ? 'ok' : c.state === 'paused' ? 'warn' : 'bad'}"></span><span class="bu-sname">${esc(c.name)}</span><span class="mono">${esc(c.short_id || c.id)}</span><span class="bu-label">${esc(c.image || '')}</span><span class="bu-state">${esc(c.state || '')}</span></label>`).join('');
  openModal({
    title: `批量操作容器 · ${S.detail.name}`, wide: true,
    html: `<div class="batch-units-intro">在当前服务器选择要操作的容器（共 <b>${all.length}</b> 个），同一批只能执行一种动作，输入确认词后执行并逐台记入审计。</div>
      <div class="bu-toolbar"><label>动作 <select id="bc-action"><option value="restart">重启容器</option><option value="start">启动容器</option><option value="stop">停止容器</option></select></label><button type="button" class="btn sm" id="bc-check-all">全选</button><button type="button" class="btn sm" id="bc-check-none">清空</button></div>
      <form id="batch-containers-form" class="batch-units-form">
        <div class="bu-list" id="bc-list">${items}</div>
        <div class="field bu-confirm-field"><label for="bc-confirm">输入确认词 <span class="mono" id="bc-confirm-word">RESTART</span> 后执行</label><input id="bc-confirm" autocomplete="off" spellcheck="false" placeholder="RESTART"></div>
      </form>`,
    foot: `<button class="btn" data-action="close-modal">取消</button><button class="btn danger" type="submit" form="batch-containers-form" id="bc-submit">执行批量容器操作</button>`,
  });
  const actionEl = $('#bc-action'), wordEl = $('#bc-confirm-word'), confirmEl = $('#bc-confirm');
  const syncWord = () => { const w = (actionEl.value || 'restart').toUpperCase(); if (wordEl) wordEl.textContent = w; if (confirmEl) { confirmEl.placeholder = w; confirmEl.value = ''; } };
  if (actionEl) actionEl.addEventListener('change', syncWord);
  const ca = $('#bc-check-all'), cn = $('#bc-check-none');
  if (ca) ca.addEventListener('click', () => $$('#bc-list input[type="checkbox"]').forEach(x => { x.checked = true; }));
  if (cn) cn.addEventListener('click', () => $$('#bc-list input[type="checkbox"]').forEach(x => { x.checked = false; }));
  const form = $('#batch-containers-form');
  if (form) form.addEventListener('submit', async ev => {
    ev.preventDefault();
    const action = actionEl.value || 'restart', word = action.toUpperCase();
    if ((confirmEl.value || '').trim().toUpperCase() !== word) { toast(`请输入确认词 ${word}`, 'err'); confirmEl.focus(); return; }
    const picked = $$('#bc-list input[type="checkbox"]:checked').map(x => all[Number(x.dataset.bcIdx)]).filter(Boolean);
    if (!picked.length) { toast('请至少勾选一个容器', 'err'); return; }
    const btn = $('#bc-submit'); if (btn) { btn.disabled = true; btn.textContent = '正在执行…'; }
    try {
      const res = await api('/api/batch/containers/action', { method: 'POST', body: { confirm: word, items: picked.map(c => ({ server_id: S.detail.id, cid: c.id, name: c.name, action })) } });
      const label = { restart: '重启', start: '启动', stop: '停止' }[action] || action;
      const text = (res.items || []).map(x => `${x.ok ? '✓' : '✗'} ${x.name}${x.ok ? ' → 已执行' : ' → 失败：' + (x.error || '')}\n${truncate(x.output || '', 160)}`).join('\n\n');
      closeModal();
      outputModal(`批量${label}容器结果（成功 ${res.ok_count}/${res.total}）`, text || '（无输出）', res.ok_count === res.total);
      await loadContainers(S.detail, true);
    } catch (e) { toast(e.message, 'err'); if (btn) { btn.disabled = false; btn.textContent = '执行批量容器操作'; } }
  });
}

function diagnosticsTabHtml(d) {
  return `<div class="card diag-card">
    <div class="ctr-bar">
      <div><div class="ctr-title">${icon('cpu', 16)} 服务器巡检</div><div class="ctr-sub">只读快照：监听端口、CPU 占用最高的进程与磁盘分区 · ${esc(d.name)}</div></div>
      <div class="ctr-summary" id="diag-summary"><span class="chip">读取中…</span></div>
      <button type="button" class="btn sm" data-action="diag-refresh">${icon('refresh', 13)} 刷新</button>
    </div>
    <div id="diag-body"><div class="loading-wrap"><div class="spinner"></div></div></div>
    <div class="text-note ctr-note">数据来自 <span class="mono">ss -tulpnH</span> / <span class="mono">ps</span> / <span class="mono">df -hP</span> 的只读快照，不会修改服务器；过长进程命令行会截断显示。<span class="diag-mobile-hint">小屏可左右滑动表格查看完整列。</span></div>
  </div>`;
}

function initDiagnosticsPage(d) {
  loadDiagnostics(d, false);
}

function renderDiagnostics(data) {
  const sum = $('#diag-summary'), body = $('#diag-body');
  if (!body) return;
  const ports = data.ports || [], procs = data.processes || [], disks = data.disks || [];
  if (sum) sum.innerHTML = `<span class="chip">端口 ${ports.length}${data.ports_truncated ? '+' : ''}</span><span class="chip">进程 ${procs.length}</span><span class="chip">分区 ${disks.length}</span><span class="chip">${fmtClock(data.ts)}</span>`;
  const portRows = ports.length ? ports.map(p => `<tr>
      <td><span class="proto ${p.proto === 'tcp' ? 'tcp' : 'udp'}">${esc(String(p.proto || '').toUpperCase())}</span></td>
      <td class="mono diag-addr">${esc(p.local)}</td>
      <td>${p.state === 'LISTEN' ? '<span class="pill ok"><span class="dot ok"></span>LISTEN</span>' : `<span class="pill neutral">${esc(p.state || '—')}</span>`}</td>
      <td class="mono">${p.pid == null ? '—' : p.pid}</td>
      <td>${esc(p.process || '—')}</td>
    </tr>`).join('') : `<tr><td colspan="5"><div class="mini-empty">没有读取到监听端口（可能需要更高权限，或服务器缺少 ss / netstat）</div></td></tr>`;
  const procRows = procs.length ? procs.map(p => `<tr>
      <td class="mono">${p.pid}</td><td>${esc(p.user)}</td><td class="mono"><b>${p.cpu}%</b></td><td class="mono">${p.mem}%</td><td class="mono">${fmtKB(p.rss_kb)}</td>
      <td><div class="diag-proc"><b>${esc(p.comm)}</b><span class="mono" title="${esc(p.args || '')}">${esc(p.args || '')}</span></div></td>
    </tr>`).join('') : `<tr><td colspan="6"><div class="mini-empty">没有读取到进程信息</div></td></tr>`;
  const diskRows = disks.length ? disks.map(x => `<tr>
      <td class="mono"><b>${esc(x.mount)}</b></td><td class="mono diag-fs">${esc(x.filesystem)}</td>
      <td class="mono">${esc(x.size)}</td><td class="mono">${esc(x.used)}</td><td class="mono">${esc(x.avail)}</td>
      <td><div class="diag-use"><div class="progress ${x.use_pct >= 88 ? 'bad' : x.use_pct >= 72 ? 'warn' : ''}"><i style="width:${Math.max(0, Math.min(100, x.use_pct || 0))}%"></i></div><span class="mono">${x.use_pct == null ? '—' : x.use_pct + '%'}</span></div></td>
    </tr>`).join('') : `<tr><td colspan="6"><div class="mini-empty">没有读取到磁盘分区</div></td></tr>`;
  body.innerHTML = `<div class="diag-grid">
    <section class="diag-panel">
      <div class="diag-head"><h4>${icon('lock', 13)} 监听端口</h4><span class="meta">${ports.length} 条${data.ports_truncated ? '（仅显示前 80 条）' : ''}</span></div>
      <div class="diag-scroll"><table class="diag-table"><thead><tr><th>协议</th><th>本地地址</th><th>状态</th><th>PID</th><th>进程</th></tr></thead><tbody>${portRows}</tbody></table></div>
    </section>
    <section class="diag-panel">
      <div class="diag-head"><h4>${icon('cpu', 13)} Top 进程</h4><span class="meta">按 CPU 倒序 · ${procs.length} 个</span></div>
      <div class="diag-scroll"><table class="diag-table diag-table-proc"><thead><tr><th>PID</th><th>用户</th><th>CPU</th><th>内存</th><th>RSS</th><th>命令</th></tr></thead><tbody>${procRows}</tbody></table></div>
    </section>
    <section class="diag-panel diag-panel-wide">
      <div class="diag-head"><h4>${icon('disk', 13)} 磁盘分区</h4><span class="meta">${disks.length} 个挂载点</span></div>
      <div class="diag-scroll"><table class="diag-table"><thead><tr><th>挂载点</th><th>文件系统</th><th>容量</th><th>已用</th><th>可用</th><th>使用率</th></tr></thead><tbody>${diskRows}</tbody></table></div>
    </section>
  </div>`;
}

async function loadDiagnostics(d, silent) {
  const seq = ++S.diagSeq;
  const body = $('#diag-body');
  if (!body) return;
  if (!silent) body.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
  let data;
  try { data = await api(`/api/servers/${encodeURIComponent(d.id)}/diagnostics`); }
  catch (e) {
    if (seq === S.diagSeq && document.body.contains(body)) {
      const sum = $('#diag-summary'); if (sum) sum.innerHTML = `<span class="pill bad"><span class="dot bad"></span>读取失败</span>`;
      body.innerHTML = `<div class="empty"><b>读取巡检数据失败</b>${esc(e.message)}</div>`;
    }
    return;
  }
  if (seq !== S.diagSeq || !document.body.contains(body)) return;
  renderDiagnostics(data);
}

function journalTabHtml(d) {
  const opts = [];
  const seen = new Set();
  (d.units || []).forEach(u => {
    if (!u || !u.name || seen.has(u.name)) return;
    seen.add(u.name);
    opts.push(`<option value="${esc(u.name)}">${esc(u.label || u.name)}</option>`);
  });
  return `<div class="card journal-card">
    <div class="ctr-bar">
      <div><div class="ctr-title">${icon('terminal', 16)} 系统日志 <span class="meta">journald · 只读</span></div><div class="ctr-sub">读取 ${esc(d.name)} 的系统日志（journalctl），可按 unit、时间和关键词过滤</div></div>
      <div class="ctr-summary" id="journal-meta"><span class="chip">加载中…</span></div>
    </div>
    <div class="journal-toolbar">
      <label class="jf"><span>SYSTEMD 单元</span><select id="journal-unit"><option value="">全部系统日志</option>${opts.join('')}</select></label>
      <label class="jf"><span>时间范围</span><select id="journal-since"><option value="15m">最近 15 分钟</option><option value="1h" selected>最近 1 小时</option><option value="6h">最近 6 小时</option><option value="24h">最近 24 小时</option><option value="7d">最近 7 天</option></select></label>
      <label class="jf"><span>行数</span><select id="journal-lines"><option value="100">100 行</option><option value="200" selected>200 行</option><option value="500">500 行</option></select></label>
      <div class="jf jf-grep"><span>关键词</span><div class="search-box">${icon('search', 14)}<input id="journal-grep" type="search" maxlength="80" placeholder="过滤关键词，回车刷新…" autocomplete="off"></div></div>
      <button type="button" class="btn sm" id="journal-refresh">${icon('refresh', 13)} 刷新</button>
    </div>
    <div id="journal-body"><div class="loading-wrap"><div class="spinner"></div></div></div>
    <div class="text-note ctr-note">只读快照，不修改服务器；关键词在 OpsHub 本地过滤，不会拼进远程 shell。若读取权限不足，可为 OpsHub 运行用户配置 journal 读取权限或对应的 sudo 规则。</div>
  </div>`;
}

function initJournalPage(d) {
  const seq = ++S.journalSeq;
  const load = async () => {
    const body = $('#journal-body'), meta = $('#journal-meta');
    if (!body || seq !== S.journalSeq) return;
    const unit = ($('#journal-unit') && $('#journal-unit').value) || '';
    const since = ($('#journal-since') && $('#journal-since').value) || '1h';
    const lines = ($('#journal-lines') && $('#journal-lines').value) || '200';
    const grep = ($('#journal-grep') && $('#journal-grep').value) || '';
    body.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
    if (meta) meta.innerHTML = '<span class="chip">读取中…</span>';
    try {
      const qs = new URLSearchParams({ unit, since, lines, grep });
      const res = await api(`/api/servers/${encodeURIComponent(d.id)}/journal?${qs.toString()}`);
      if (seq !== S.journalSeq || !document.body.contains(body)) return;
      if (meta) meta.innerHTML = `<span class="chip">${esc(res.count)} 条</span><span class="chip">${esc(res.since)}</span>${res.unit ? `<span class="chip mono">${esc(res.unit)}</span>` : ''}${res.truncated ? '<span class="chip">仅显示最近 96 KB</span>' : ''}<span class="chip">${fmtClock(res.ts)}</span>`;
      body.innerHTML = res.text ? `<pre class="journal-view">${esc(res.text)}</pre>` : `<div class="empty"><b>没有匹配的系统日志</b>${grep ? '换个关键词或时间范围试试' : '该时间范围内没有日志记录'}</div>`;
    } catch (e) {
      if (seq !== S.journalSeq || !document.body.contains(body)) return;
      if (meta) meta.innerHTML = `<span class="pill bad"><span class="dot bad"></span>读取失败</span>`;
      body.innerHTML = `<div class="empty"><b>读取系统日志失败</b>${esc(e.message)}</div>`;
    }
  };
  ['journal-unit', 'journal-since', 'journal-lines'].forEach(id => { const el = $('#' + id); if (el) el.addEventListener('change', load); });
  const refresh = $('#journal-refresh'); if (refresh) refresh.addEventListener('click', load);
  const grepEl = $('#journal-grep');
  if (grepEl) {
    let timer = null;
    grepEl.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(load, 350); });
    grepEl.addEventListener('keydown', ev => { if (ev.key === 'Enter') { ev.preventDefault(); clearTimeout(timer); load(); } });
  }
  load();
}

function terminalTabHtml(d) {
  const quick = (d.quick_commands || []).map((q, i) => `<button data-action="quick-run" data-index="${i}">${esc(q.label)}</button>`).join('');
  return `<div class="card term-card">
    <div class="term-bar">
      <div class="term-title"><span class="dot" id="term-dot"></span> Web 终端 <span class="term-state" id="term-state">准备连接…</span></div>
      <span class="spacer"></span>
      <button class="term-btn" data-action="term-reconnect">重新连接</button>
      <button class="term-btn" data-action="term-clear">清屏</button>
    </div>
    <div class="term-note">以 <span class="mono">${esc(d.user)}@${esc(d.host)}${d.port && d.port !== 22 ? ':' + d.port : ''}</span> 身份连接 · 终端会话已接入操作审计 · 断线可点「重新连接」</div>
    <div id="terminal"></div>
    ${quick ? `<div class="term-quick"><span class="q-label">快捷命令</span>${quick}</div>` : ''}
  </div>
  <div style="margin-top:10px;font-size:12px;color:var(--faint);line-height:1.6">提示：终端由浏览器直连本机 WebSocket，经 ${esc(siteName())} 转发到 SSH。移动端建议横屏使用；点按终端可唤起键盘。</div>`;
}

function fileCrumbsHtml(path) {
  const parts = String(path || '/').split('/').filter(Boolean);
  let acc = '';
  const out = ['<button type="button" class="file-crumb" data-action="file-open" data-dir="1" data-path="/">/</button>'];
  parts.forEach(p => {
    acc += '/' + p;
    out.push(`<span class="file-sep">/</span><button type="button" class="file-crumb" data-action="file-open" data-dir="1" data-path="${esc(acc)}">${esc(p)}</button>`);
  });
  return out.join('');
}

function filesTabHtml(d) {
  return `<div class="card file-card">
    <div class="file-bar">
      <button type="button" class="btn sm" id="file-up" data-action="file-up">↑ 上级</button>
      <div class="file-crumbs" id="file-crumbs"><button type="button" class="file-crumb" data-action="file-open" data-dir="1" data-path="/">/</button></div>
      <form id="file-goto-form" class="file-goto">
        <input id="file-goto" type="text" placeholder="/etc/nginx" autocomplete="off" aria-label="跳转到路径">
        <button class="btn sm" type="submit">前往</button>
      </form>
      <button type="button" class="btn sm" data-action="file-refresh">${icon('refresh', 13)} 刷新</button>
    </div>
    <div id="file-list"><div class="loading-wrap"><div class="spinner"></div></div></div>
    <div class="text-note file-note">只读文件浏览：点击目录进入，点击文件预览文本（≤ 192 KB）或下载（≤ 5 MB）；修改文件请使用 Web 终端。</div>
  </div>`;
}

function initFilesPage(d) {
  if (S.fileServerId !== d.id) { S.fileServerId = d.id; S.filePath = '/'; }
  const form = $('#file-goto-form');
  if (form) form.addEventListener('submit', ev => {
    ev.preventDefault();
    const raw = ($('#file-goto').value || '').trim();
    if (!raw) return;
    const p = raw.startsWith('/') ? raw : (S.filePath.replace(/\/$/, '') + '/' + raw);
    loadFiles(d, p);
  });
  loadFiles(d, S.filePath);
}

async function loadFiles(d, path) {
  const seq = ++S.fileSeq;
  const listEl = $('#file-list');
  if (!listEl) return;
  listEl.innerHTML = `<div class="loading-wrap"><div class="spinner"></div></div>`;
  let data;
  try { data = await api(`/api/servers/${encodeURIComponent(d.id)}/files?path=${encodeURIComponent(path)}`); }
  catch (e) {
    if (seq === S.fileSeq && document.body.contains(listEl)) {
      listEl.innerHTML = `<div class="empty"><b>无法打开目录</b>${esc(e.message)}</div>`;
    }
    return;
  }
  if (seq !== S.fileSeq || !document.body.contains(listEl)) return;
  S.filePath = data.path;
  const crumbs = $('#file-crumbs'); if (crumbs) crumbs.innerHTML = fileCrumbsHtml(data.path);
  const up = $('#file-up'); if (up) up.disabled = data.path === '/';
  const input = $('#file-goto'); if (input) input.value = data.path;
  if (!data.entries.length) { listEl.innerHTML = `<div class="empty">空目录</div>`; return; }
  const rows = data.entries.map(e => `<div class="file-row">
    <button type="button" class="file-name ${e.is_dir ? 'dir' : ''}" data-action="file-open" data-dir="${e.is_dir ? '1' : '0'}" data-path="${esc(e.path)}">${icon(e.is_dir ? 'folder' : 'file', 15)}<span>${esc(e.name)}</span>${e.is_link ? '<span class="chip">链接</span>' : ''}</button>
    <span class="file-size">${e.is_dir ? '—' : fmtBytes(e.size)}</span>
    <span class="file-time">${fmtTime(e.mtime)}</span>
    <span class="file-mode mono">${esc(e.mode || '')}</span>
  </div>`).join('');
  listEl.innerHTML = `<div class="file-head"><span>名称</span><span>大小</span><span>修改时间</span><span>权限</span></div>${rows}${data.truncated ? '<div class="text-note" style="padding:10px 14px">目录条目超过 500 个，仅显示前 500 项。</div>' : ''}`;
}

async function openFilePreview(d, path) {
  const seq = ++S.filePreviewSeq;
  openModal({ title: '文件预览', wide: true, html: `<div class="loading-wrap"><div class="spinner"></div></div>` });
  try {
    const res = await api(`/api/servers/${encodeURIComponent(d.id)}/files/preview?path=${encodeURIComponent(path)}`);
    if (seq !== S.filePreviewSeq) return;
    const dl = `/api/servers/${encodeURIComponent(d.id)}/files/download?path=${encodeURIComponent(path)}`;
    const body = res.binary
      ? `<div class="empty"><b>二进制文件</b>无法在网页中预览，请下载后查看</div>`
      : res.highlighted
        ? `<div class="file-preview file-highlight" tabindex="0">${res.highlighted}</div>`
        : `<pre class="output-block file-preview">${esc(res.content || '（空文件）')}</pre>`;
    openModal({ title: res.name, wide: true,
      html: `<div class="file-preview-meta"><span class="chip mono">${esc(res.path)}</span><span class="chip">${fmtBytes(res.size)}</span>${res.syntax ? `<span class="chip">${esc(res.syntax)}</span>` : ''}${res.truncated ? '<span class="chip">仅预览前 192 KB</span>' : ''}${res.binary ? '<span class="chip">二进制</span>' : ''}</div>${body}`,
      foot: `<button class="btn" data-action="close-modal">关闭</button>${canOperate() ? `<a class="btn primary" href="${dl}" download>${icon('arrow', 14)} 下载文件</a>` : ''}`,
    });
  } catch (e) {
    if (seq !== S.filePreviewSeq) return;
    openModal({ title: '文件预览', html: `<div class="empty"><b>无法预览</b>${esc(e.message)}</div>`, foot: `<button class="btn primary" data-action="close-modal">关闭</button>` });
  }
}

function auditTabHtml(d, items) {
  if (!items) return `<div class="loading-wrap"><div class="spinner"></div></div>`;
  if (!items.length) return `<div class="card"><div class="empty"><b>还没有操作记录</b>登录、重启、命令、终端会话都会记在这里</div></div>`;
  return `<div class="table-wrap"><table class="data-table">
    <thead><tr><th>时间</th><th>用户</th><th>操作</th><th>对象</th><th>详情</th><th>IP</th></tr></thead>
    <tbody>${items.map(a => `<tr><td class="nowrap" style="color:var(--muted);font-size:12px">${fmtTime(a.ts)}</td><td>${esc(a.username || '—')}</td><td><span class="pill neutral">${esc(a.action)}</span></td><td style="font-size:12.5px">${esc(truncate(a.target || '', 40))}</td><td class="audit-detail">${esc(truncate(a.detail || '—', 90))}</td><td class="mono" style="color:var(--muted)">${esc(a.ip || '—')}</td></tr>`).join('')}</tbody>
  </table></div>`;
}

function initTerminalPage(d) {
  const el = $('#terminal');
  if (!canOperate()) { if (el) el.innerHTML = `<div class="term-fallback">只读访客账号不能使用 Web 终端</div>`; return; }
  if (!el || typeof Terminal === 'undefined') {
    if (el) el.innerHTML = `<div class="term-fallback">终端组件加载失败，请刷新页面重试</div>`;
    return;
  }
  const term = new Terminal({
    cursorBlink: true, fontSize: 13, lineHeight: 1.25, scrollback: 3000,
    fontFamily: '"JetBrains Mono", "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace',
    theme: {
      background: '#06101a', foreground: '#d9e6eb', cursor: '#f2b441', cursorAccent: '#06101a',
      selectionBackground: 'rgba(242,180,68,.26)', black: '#06101a', red: '#ff7b70', green: '#63e2c1',
      yellow: '#f2b441', blue: '#7ab8ff', magenta: '#c7a5ff', cyan: '#6fe0e6', white: '#d9e6eb',
      brightBlack: '#5f7684', brightRed: '#ff9d93', brightGreen: '#8ff0da', brightYellow: '#ffd580',
      brightBlue: '#a4d0ff', brightMagenta: '#dfc7ff', brightCyan: '#9beef2', brightWhite: '#f4f8fa',
    },
  });
  const fit = new FitAddon.FitAddon();
  term.loadAddon(fit);
  term.open(el);
  setTimeout(() => { try { fit.fit(); } catch (e) {} }, 30);

  const dot = $('#term-dot'), stateEl = $('#term-state');
  let ws = null;
  let closedByUs = false;
  let exited = false;
  const setState = (text, cls) => { if (stateEl) stateEl.textContent = text; if (dot) dot.className = 'dot ' + (cls || ''); };
  const connect = () => {
    if (ws) {
      const old = ws; ws = null;
      old.onopen = old.onmessage = old.onclose = old.onerror = null;
      try { old.close(); } catch (e) {}
    }
    closedByUs = false;
    exited = false;
    setState('正在连接…', 'warn');
    const proto = location.protocol === 'https:' ? 'wss://' : 'ws://';
    const sock = new WebSocket(proto + location.host + `/api/servers/${encodeURIComponent(d.id)}/terminal`);
    ws = sock;
    sock.onopen = () => {
      if (ws !== sock) return;
      setState('已连接', 'ok');
      try { fit.fit(); } catch (e) {}
      sock.send(JSON.stringify({ type: 'resize', cols: term.cols, rows: term.rows }));
    };
    sock.onmessage = ev => {
      if (ws !== sock) return;
      let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
      if (m.type === 'data') term.write(m.data);
      else if (m.type === 'exit') { exited = true; setState(`会话已结束（退出码 ${m.code}）`, m.code === 0 ? '' : 'bad'); }
    };
    sock.onclose = () => { if (ws === sock && !closedByUs && !exited) setState('连接已断开，可点「重新连接」', 'bad'); };
    sock.onerror = () => { if (ws === sock) setState('连接出错', 'bad'); };
  };
  const onData = term.onData(data => { if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: 'input', data })); });
  const onResize = term.onResize(size => { if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: 'resize', cols: size.cols, rows: size.rows })); });
  const onWinResize = () => { try { fit.fit(); } catch (e) {} };
  window.addEventListener('resize', onWinResize);
  connect();
  term.focus();
  S.terminal = {
    term, fit, wsRef: () => ws, onData, onResize, onResizeWin: onWinResize,
    reconnect: () => { closedByUs = true; term.reset(); connect(); term.focus(); },
    dispose: () => {
      closedByUs = true;
      const old = ws; ws = null;
      if (old) { old.onopen = old.onmessage = old.onclose = old.onerror = null; try { old.close(); } catch (e) {} }
      try { onData.dispose(); } catch (e) {}
      try { onResize.dispose(); } catch (e) {}
      window.removeEventListener('resize', onWinResize);
      try { term.dispose(); } catch (e) {}
    },
  };
}

// ==========================================================================
// 服务状态
// ==========================================================================
function serviceHeartbeatHtml(list) {
  const rows = (list || []).map(h => {
    const rate = h.ok_rate;
    let cls = 'hb-none', label = '暂无探测';
    if (h.total > 0) {
      if (rate >= 99.9) { cls = 'hb-ok'; label = `正常 ${rate}%`; }
      else if (rate <= 0) { cls = 'hb-bad'; label = '异常 0%'; }
      else { cls = 'hb-partial'; label = `波动 ${rate}%`; }
    }
    const t = new Date(h.ts * 1000);
    const hm = `${String(t.getHours()).padStart(2, '0')}:${String(t.getMinutes()).padStart(2, '0')}`;
    const title = `${hm} · ${label}${h.total ? `（${h.ok}/${h.total} 次）` : ''}`;
    return `<i class="hb ${cls}" title="${esc(title)}"></i>`;
  }).join('');
  return `<div class="svc-hb" role="img" aria-label="最近 24 小时心跳">${rows || '<span class="mini-empty">暂无心跳数据</span>'}</div><div class="svc-hb-scale"><span>24H 前</span><span>心跳 · 30 分钟 / 格</span><span>现在</span></div>`;
}

function probeSparkSvg(history) {
  const pts = history || [];
  if (pts.length < 2) return '<div class="spark spark-empty">等待更多样本</div>';
  const vals = pts.map(p => p.ok && p.latency_ms != null ? Number(p.latency_ms) : null);
  const okVals = vals.filter(v => v != null);
  const max = okVals.length ? Math.max(...okVals, 1) : 1;
  const w = 220, h = 38;
  const coords = vals.map((v, i) => {
    const x = (i * w) / (vals.length - 1);
    const y = v == null ? h - 4 : h - 4 - (Math.min(v, max) / max) * (h - 10);
    return [x, y, v == null];
  });
  let line = '', dots = '', pen = false;
  coords.forEach(([x, y, bad]) => {
    if (bad) { pen = false; dots += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.2" fill="#d95349"/>`; }
    else { line += `${pen ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)} `; pen = true; }
  });
  return `<svg class="probe-spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" role="img" aria-label="拨测延迟趋势"><path d="${line.trim()}" fill="none" stroke="#2b9f8a" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>${dots}</svg>`;
}

function probesPageHtml() {
  const data = S.probes || { rules: [] };
  const rules = data.rules || [];
  const cells = rules.flatMap(r => r.cells || []);
  const okN = cells.filter(c => c.ok === true).length;
  const badN = cells.filter(c => c.ok === false).length;
  const pendingN = cells.length - okN - badN;
  const cards = rules.map(rule => {
    const targets = {}; (rule.targets || []).forEach(t => { targets[t.id] = t; });
    const sources = {}; (rule.sources || []).forEach(x => { sources[x.id] = x.name; });
    const cellHtml = (rule.cells || []).map(c => {
      const tg = targets[c.target_id] || { name: c.target_id, type: 'tcp' };
      const cls = c.ok === true ? 'ok' : c.ok === false ? 'bad' : 'pending';
      const pill = c.ok === true ? '<span class="pill ok"><span class="dot ok"></span>正常</span>' : c.ok === false ? '<span class="pill bad"><span class="dot bad"></span>异常</span>' : '<span class="pill neutral">待拨测</span>';
      const lat = c.ok === false ? '—' : (c.latency_ms != null ? `${Math.round(Number(c.latency_ms) * 10) / 10}<small>ms</small>` : '—');
      return `<div class="probe-cell ${cls}">
        <div class="probe-head"><div class="probe-route"><b>${esc(tg.name || tg.id)}</b><span>${esc(sources[c.source_id] || c.source_id)} → ${esc(tg.type.toUpperCase())}${tg.host ? ' · ' + esc(tg.host) + (tg.port ? ':' + esc(tg.port) : '') : ''}</span></div>${pill}</div>
        <div class="probe-val">${lat}</div>
        ${probeSparkSvg(c.history)}
        <div class="probe-meta">
          <span>平均 <b>${c.avg_ms != null ? Math.round(c.avg_ms) + ' ms' : '—'}</b></span>
          <span>丢包 <b>${c.loss_pct != null ? c.loss_pct + '%' : '—'}</b></span>
          <span>抖动 <b>${c.jitter_ms != null ? c.jitter_ms + ' ms' : '—'}</b></span>
          <span>24h <b>${c.uptime_24h != null ? c.uptime_24h + '%' : '—'}</b></span>
        </div>
        <div class="probe-foot"><span class="probe-detail" title="${esc(c.detail || '')}">${esc(truncate(c.detail || '尚未拨测', 46))}</span><span>${c.last_ts ? timeAgo(c.last_ts) : '—'}</span></div>
      </div>`;
    }).join('');
    return `<div class="card probe-card">
      <div class="probe-card-head">
        <div><div class="probe-title">${icon('globe', 16)} ${esc(rule.name || rule.id)} ${rule.enabled === false ? '<span class="pill neutral">已停用</span>' : ''}</div>
          <div class="probe-sub">每 ${esc(rule.interval_seconds || 60)} 秒拨测 · ${(rule.sources || []).length} 个源 · ${(rule.targets || []).length} 个目标 · 连续 2 次失败才告警</div></div>
        ${canOperate() ? `<button class="btn sm" data-action="probe-run" data-id="${esc(rule.id)}">${icon('play', 12)} 立即拨测</button>` : '<span class="pill neutral">只读</span>'}
      </div>
      ${(rule.cells || []).length ? `<div class="probe-grid">${cellHtml}</div>` : '<div class="mini-empty" style="padding:16px">尚无拨测结果，等待下一轮采集或点击「立即拨测」</div>'}
    </div>`;
  }).join('');
  return `<div class="page-head">
      <div><div class="eyebrow">NETWORK MESH · 多节点拨测</div><h1>网络质量</h1><p class="sub">从多台源服务器主动探测目标 TCP / Ping / HTTP 的延迟、丢包、抖动与 24 小时可用率。</p></div>
      <div class="head-actions"><button class="btn" data-action="reload-page">${icon('refresh', 15)} 刷新</button></div>
    </div>
    <div class="stat-row">
      <div class="stat-box"><div><div class="lab">拨测组合</div><div class="val">${cells.length}<small>条链路</small></div></div>${icon('globe', 21)}</div>
      <div class="stat-box"><div><div class="lab">正常</div><div class="val mint">${okN}<small>条</small></div></div>${icon('shield', 21)}</div>
      <div class="stat-box"><div><div class="lab">异常</div><div class="val ${badN ? 'gold' : ''}">${badN}<small>条</small></div></div>${icon('bell', 21)}</div>
      <div class="stat-box"><div><div class="lab">待拨测</div><div class="val">${pendingN}<small>条</small></div></div>${icon('clock', 21)}</div>
    </div>
    ${rules.length ? cards : `<div class="card"><div class="empty"><b>还没有配置多节点拨测</b>在 inventory.yml 中添加 probes 规则（sources + targets: tcp / ping / http）后保存，采集器会自动加载。</div></div>`}`;
}

function servicesPageHtml() {
  const allSvcs = (S.services && S.services.services) || [];
  const allTags = [...new Set(allSvcs.flatMap(s => s.tags || []))];
  if (S.svcTag && !allTags.includes(S.svcTag)) S.svcTag = '';
  const svcs = S.svcTag ? allSvcs.filter(s => (s.tags || []).includes(S.svcTag)) : allSvcs;
  const tagStyles = (S.services && S.services.tag_styles) || {};
  const okN = svcs.filter(s => s.ok === true).length;
  const badN = svcs.filter(s => s.ok === false).length;
  const latList = svcs.map(s => s.latency_ms).filter(v => v != null);
  const avgLat = latList.length ? Math.round(latList.reduce((a, b) => a + b, 0) / latList.length) : null;
  const ups = svcs.map(s => s.uptime_24h).filter(v => v != null);
  const minUp = ups.length ? Math.min(...ups) : null;
  const cards = svcs.map(s => `<div class="svc-card ${s.ok === false ? 'bad' : ''}">
      <div class="sc-top"><div><div class="sc-name"><span class="dot ${s.ok === true ? 'ok' : s.ok === false ? 'bad' : ''}"></span>${esc(s.name)}<span class="chip mono sc-type">${esc((s.type || 'http').toUpperCase())}</span></div><div class="sc-server">${esc(s.server_name)}${s.target && (s.type || 'http') !== 'http' ? ' · ' + esc(s.target) : ''}${s.group ? ' · ' + esc(s.group) : ''}</div></div><span class="pill ${s.ok === true ? 'ok' : s.ok === false ? 'bad' : 'neutral'}">${s.ok === true ? '正常' : s.ok === false ? '异常' : '待检查'}</span></div>
      <div class="sc-desc">${esc(s.desc || '')}</div>
      ${serviceHeartbeatHtml(s.heartbeats)}
      <div class="sc-metrics">
        <div class="sc-metric"><div class="k">24H UPTIME</div><div class="v">${s.uptime_24h == null ? '—' : s.uptime_24h + '<small style="font-family:var(--mono);font-size:9px;color:var(--muted);font-weight:400">%</small>'}</div></div>
        <div class="sc-metric"><div class="k">LATENCY</div><div class="v">${s.latency_ms != null ? s.latency_ms + '<small style="font-family:var(--mono);font-size:9px;color:var(--muted);font-weight:400">ms</small>' : '—'}</div></div>
        <div class="sc-metric"><div class="k">CHECK</div><div class="v" style="font-size:12px;font-family:var(--mono);padding-top:4px">${esc(s.detail || '待检查')}</div></div>
      </div>
      <div class="sc-foot"><span>7 天可用率 ${s.uptime_7d == null ? '—' : s.uptime_7d + '%'} · 每 ${esc(s.interval_seconds || 40)} 秒探测 · ${timeAgo(s.ts)}</span>${safeHttpUrl(s.link) ? `<a href="${esc(safeHttpUrl(s.link))}" target="_blank" rel="noopener">访问 ${icon('external', 11)}</a>` : ''}</div>
    </div>`).join('');
  return `<div class="page-head">
      <div><div class="eyebrow">SERVICES · 健康巡检</div><h1>服务状态</h1><p class="sub">共 ${svcs.length} 个服务 · ${okN} 个正常${badN ? ` · <span style="color:var(--coral);font-weight:600">${badN} 个异常</span>` : ''} · 每 40 秒探测一次</p></div>
      <div class="head-actions"><button class="btn" data-action="reload-page">${icon('refresh', 15)} 刷新</button></div>
    </div>
    <div class="stat-row">
      <div class="stat-box"><div><div class="lab">正常服务</div><div class="val mint">${okN} <small>/ ${svcs.length} 个</small></div></div>${icon('service', 21)}</div>
      <div class="stat-box"><div><div class="lab">平均延迟</div><div class="val">${avgLat == null ? '—' : avgLat}<small>ms</small></div></div>${icon('clock', 21)}</div>
      <div class="stat-box"><div><div class="lab">最低 24H 可用率</div><div class="val gold">${minUp == null ? '—' : minUp}<small>%</small></div></div>${icon('shield', 21)}</div>
      <div class="stat-box"><div><div class="lab">检查频率</div><div class="val">40<small>s</small></div></div>${icon('refresh', 21)}</div>
    </div>
    ${allTags.length ? `<div class="tag-filter-row"><span class="tag-filter-label">标签筛选</span><button class="filter-chip ${!S.svcTag ? 'active' : ''}" data-action="svc-tag" data-tag="">全部</button>${allTags.map(t => `<button class="filter-chip ${S.svcTag === t ? 'active' : ''}" data-action="svc-tag" data-tag="${esc(t)}"${tagStyles[t] ? ` style="border-color:${esc(tagStyles[t])}"` : ''}>#${esc(t)}</button>`).join('')}</div>` : ''}
    ${cards ? `<div class="svc-grid">${cards}</div>` : '<div class="card"><div class="empty"><b>还没有可检查的服务</b>在 inventory.yml 里为服务配置 health_url，或使用 type: tcp / ping / dns / push 监控</div></div>'}`;
}

// ==========================================================================
// 服务目录（分组 / 图标 / 快速入口）
// ==========================================================================
function maintBannerHtml(list) {
  const items = list || [];
  if (!items.length) return '';
  return `<div class="maint-banner">${icon('clock', 15)}<div><b>${items.length} 个维护窗口正在生效</b><span>${items.map(w => esc(w.name || w.id) + (w.description ? '：' + esc(w.description) : '')).join(' · ')}</span></div></div>`;
}

function catalogFiltered() {
  let items = (S.catalog && S.catalog.items) || [];
  if (S.catalogGroup) items = items.filter(it => (it.group || '未分组') === S.catalogGroup);
  return fuzzyFilter(items, S.catalogQuery, ['name', 'desc', 'group', 'server_name', 'tags'], 0.4);
}

function catalogCardHtml(it) {
  const ok = it.ok === true, bad = it.ok === false;
  const link = safeHttpUrl(it.link);
  const ico = ICON_PATHS[it.icon] ? icon(it.icon, 20) : esc(String(it.icon || it.name || '?').slice(0, 1).toUpperCase());
  const pill = it.under_maintenance ? '<span class="pill warn"><span class="dot warn"></span>维护中</span>'
    : ok ? '<span class="pill ok"><span class="dot ok"></span>正常</span>'
    : bad ? '<span class="pill bad"><span class="dot bad"></span>异常</span>' : '<span class="pill neutral">待检查</span>';
  return `<article class="cat-card ${bad ? 'bad' : ''}">
    <div class="cat-top"><span class="cat-ico">${ico}</span><div class="cat-title"><b>${esc(it.name)}</b><span>${esc(it.server_name)} · ${esc(it.group || '未分组')}</span></div>${pill}</div>
    <p class="cat-desc">${esc(it.desc || '暂无描述')}</p>
    <div class="cat-tags">${(it.tags || []).map(t => `<span class="chip">#${esc(t)}</span>`).join('')}${it.public ? '<span class="chip">公开状态页</span>' : ''}</div>
    <div class="cat-foot">
      <span class="cat-meta">${it.latency_ms != null ? it.latency_ms + ' ms' : '—'} · 24h ${it.uptime_24h == null ? '—' : it.uptime_24h + '%'}</span>
      <span class="cat-actions"><a class="btn sm" href="${serverHref(it.server_id)}">节点</a>${link ? `<a class="btn sm primary" href="${esc(link)}" target="_blank" rel="noopener">访问 ${icon('external', 11)}</a>` : ''}</span>
    </div>
  </article>`;
}

function catalogListHtml(items) {
  if (!items.length) return `<div class="card"><div class="empty"><b>没有匹配的服务入口</b>在 inventory.yml 的服务里配置 link / group / icon / tags 即可出现在目录</div></div>`;
  const groups = [];
  items.forEach(it => { const g = it.group || '未分组'; if (!groups.includes(g)) groups.push(g); });
  return groups.map(g => `<div class="group-label">${icon('layers', 15)} ${esc(g)}<span class="group-count">${items.filter(x => (x.group || '未分组') === g).length}</span></div><div class="cat-grid">${items.filter(x => (x.group || '未分组') === g).map(catalogCardHtml).join('')}</div>`).join('');
}

function catalogPageHtml() {
  const data = S.catalog || { items: [], groups: [], total: 0, maintenance: [] };
  const items = data.items || [];
  const groups = (data.groups || []).map(g => g.name);
  const list = catalogFiltered();
  const okN = items.filter(x => x.ok === true).length;
  return `<div class="page-head">
      <div><div class="eyebrow">CATALOG · 服务入口</div><h1>服务目录</h1><p class="sub">按分组汇总全部服务入口与实时健康状态，像一张值班台的服务索引 · 共 ${data.total || 0} 个入口</p></div>
      <div class="head-actions"><button class="btn" data-action="reload-page">${icon('refresh', 15)} 刷新</button></div>
    </div>
    ${maintBannerHtml(data.maintenance)}
    <div class="stat-row">
      <div class="stat-box"><div><div class="lab">服务入口</div><div class="val">${data.total || 0}<small>个</small></div></div>${icon('compass', 21)}</div>
      <div class="stat-box"><div><div class="lab">当前健康</div><div class="val mint">${okN}<small>/ ${items.length} 个</small></div></div>${icon('service', 21)}</div>
      <div class="stat-box"><div><div class="lab">分组</div><div class="val">${groups.length}<small>组</small></div></div>${icon('layers', 21)}</div>
      <div class="stat-box"><div><div class="lab">公开状态页</div><div class="val gold">${items.filter(x => x.public).length}<small>个</small></div></div>${icon('shield', 21)}</div>
    </div>
    <div class="toolbar">
      <div class="search-box">${icon('search', 15)}<input id="catalog-search" type="search" placeholder="搜索服务、描述、分组、标签…" value="${esc(S.catalogQuery)}" autocomplete="off"></div>
      <div class="filter-chips">
        <button class="filter-chip ${!S.catalogGroup ? 'active' : ''}" data-action="catalog-group" data-group="">全部 <span class="n">${items.length}</span></button>
        ${groups.map(g => `<button class="filter-chip ${S.catalogGroup === g ? 'active' : ''}" data-action="catalog-group" data-group="${esc(g)}">${esc(g)} <span class="n">${items.filter(x => (x.group || '未分组') === g).length}</span></button>`).join('')}
      </div>
      <div class="toolbar-right" id="catalog-count">显示 ${list.length} / ${items.length} 个</div>
    </div>
    <div id="catalog-list">${catalogListHtml(list)}</div>`;
}

function initCatalogPage() {
  const input = $('#catalog-search');
  if (input) input.addEventListener('input', () => { S.catalogQuery = input.value; refreshCatalogList(); });
}

function refreshCatalogList() {
  const list = catalogFiltered();
  const el = $('#catalog-list'); if (el) el.innerHTML = catalogListHtml(list);
  const n = $('#catalog-count'); if (n) n.textContent = `显示 ${list.length} / ${((S.catalog && S.catalog.items) || []).length} 个`;
  $$('.filter-chip[data-action="catalog-group"]').forEach(b => b.classList.toggle('active', (b.dataset.group || '') === S.catalogGroup));
}

// ==========================================================================
// 告警历史（事件闭环 / MTTR）
// ==========================================================================
const INCIDENT_KIND_LABELS = { server: '服务器', service: '服务', resource: '资源', cert: '证书' };
const INCIDENT_KIND_ICONS = { server: 'server', service: 'service', resource: 'cpu', cert: 'lock' };

function incidentServerName(sid) {
  if (!sid) return '';
  const s = ((S.overview && S.overview.servers) || []).find(x => x.id === sid);
  return s ? s.name : sid;
}

function filteredIncidents() {
  const items = (S.incidents && S.incidents.incidents) || [];
  return items.filter(it => {
    if (S.incidentStatus === 'active' && it.resolved_ts) return false;
    if (S.incidentStatus === 'resolved' && !it.resolved_ts) return false;
    if (S.incidentKind && it.kind !== S.incidentKind) return false;
    return true;
  });
}

function incidentDuration(it) {
  const end = it.resolved_ts || Math.floor(Date.now() / 1000);
  const sec = Math.max(0, end - (it.started_ts || end));
  if (sec < 60) return sec + ' 秒';
  if (sec < 3600) return Math.floor(sec / 60) + ' 分钟';
  if (sec < 86400) return (sec / 3600).toFixed(1).replace(/\.0$/, '') + ' 小时';
  return (sec / 86400).toFixed(1).replace(/\.0$/, '') + ' 天';
}

function incidentMetricHtml(it) {
  if (it.last_value == null && it.peak_value == null) return '';
  const unit = it.unit || '';
  return `<span class="inc-metric">当前 <b>${it.last_value == null ? '—' : it.last_value + unit}</b>${it.peak_value != null ? ` · 峰值 <b>${it.peak_value}${unit}</b>` : ''}${it.threshold != null ? ` · 阈值 ${it.threshold}${unit}` : ''}</span>`;
}

function incidentsListHtml(items) {
  if (!items.length) return `<div class="card"><div class="empty"><b>暂无匹配的告警历史</b>服务器离线、服务异常、资源阈值、证书临期都会自动生成并闭环</div></div>`;
  return `<div class="inc-list">${items.map(it => {
    const active = !it.resolved_ts;
    const dot = it.level === 'critical' ? 'bad' : it.level === 'warning' ? 'warn' : 'ok';
    const kindLabel = INCIDENT_KIND_LABELS[it.kind] || it.kind;
    const sname = incidentServerName(it.server_id);
    return `<article class="card inc-card ${active ? 'active' : ''}">
      <div class="inc-top"><div class="inc-name"><span class="dot ${dot}"></span><span class="inc-kind">${icon(INCIDENT_KIND_ICONS[it.kind] || 'bell', 12)}${esc(kindLabel)}</span><b>${esc(it.title)}</b>${active ? `<span class="pill ${it.level === 'warning' ? 'warn' : 'bad'}"><span class="dot ${it.level === 'warning' ? 'warn' : 'bad'}"></span>进行中</span>` : '<span class="pill ok"><span class="dot ok"></span>已恢复</span>'}</div>
        <div class="inc-time">${fmtTime(it.started_ts)}</div></div>
      ${it.detail ? `<div class="inc-detail">${esc(it.detail)}</div>` : ''}
      <div class="inc-meta">
        ${sname ? `<span class="chip">${esc(sname)}</span>` : ''}${it.rule_id ? `<span class="chip mono">${esc(it.rule_id)}</span>` : ''}
        ${it.acked ? `<span class="chip">已确认${it.ack_by ? ' · ' + esc(it.ack_by) : ''}</span>` : ''}
        ${incidentMetricHtml(it)}
        <span class="inc-dur">持续 ${incidentDuration(it)}${active ? '' : ' · 恢复于 ' + fmtTime(it.resolved_ts)}</span>
        ${active && canOperate() ? `<span class="inc-actions">${it.acked ? '' : `<button class="btn sm" data-action="incident-ack" data-id="${it.id}" data-title="${esc(it.title)}">确认</button>`}<button class="btn sm" data-action="incident-silence" data-id="${it.id}" data-title="${esc(it.title)}">静默 1h</button><button class="btn sm primary" data-action="incident-resolve" data-id="${it.id}" data-title="${esc(it.title)}">手动恢复</button></span>` : ''}
      </div>
    </article>`;
  }).join('')}</div>`;
}

function incidentsPageHtml() {
  const data = S.incidents || { incidents: [], summary: {} };
  const all = data.incidents || [];
  const sm = data.summary || {};
  const list = filteredIncidents();
  const kinds = [['', '全部类型'], ['server', '服务器'], ['service', '服务'], ['resource', '资源'], ['cert', '证书']];
  const statuses = [['all', '全部'], ['active', '进行中'], ['resolved', '已恢复']];
  const mttr = sm.mttr_30d == null ? '—' : sm.mttr_30d < 3600 ? Math.round(sm.mttr_30d / 60) + ' 分钟' : (sm.mttr_30d / 3600).toFixed(1).replace(/\.0$/, '') + ' 小时';
  return `<div class="page-head">
      <div><div class="eyebrow">INCIDENTS · 告警历史</div><h1>告警历史</h1><p class="sub">每一次异常从触发到恢复都有完整记录：服务器 / 服务 / 资源阈值 / 证书，支持查看持续时长与恢复时间。</p></div>
      <div class="head-actions"><a class="btn sm" href="/api/export/incidents" target="_blank" rel="noopener">导出 CSV</a><button class="btn" data-action="reload-page">${icon('refresh', 15)} 刷新</button></div>
    </div>
    <div class="stat-row">
      <div class="stat-box"><div><div class="lab">进行中</div><div class="val ${sm.active ? 'gold' : 'mint'}">${sm.active || 0}<small>项</small></div></div>${icon('bell', 21)}</div>
      <div class="stat-box"><div><div class="lab">近 24 小时新增</div><div class="val">${sm.last_24h || 0}<small>项</small></div></div>${icon('history', 21)}</div>
      <div class="stat-box"><div><div class="lab">30 天平均恢复</div><div class="val">${mttr}</div></div>${icon('clock', 21)}</div>
      <div class="stat-box"><div><div class="lab">累计记录</div><div class="val">${all.length}<small>条</small></div></div>${icon('audit', 21)}</div>
    </div>
    <div class="toolbar">
      <div class="filter-chips">${statuses.map(x => `<button class="filter-chip ${S.incidentStatus === x[0] ? 'active' : ''}" data-action="incident-status" data-status="${x[0]}">${x[1]} <span class="n">${x[0] === 'all' ? all.length : x[0] === 'active' ? all.filter(i => !i.resolved_ts).length : all.filter(i => i.resolved_ts).length}</span></button>`).join('')}</div>
      <div class="filter-chips">${kinds.map(x => `<button class="filter-chip ${S.incidentKind === x[0] ? 'active' : ''}" data-action="incident-kind" data-kind="${x[0]}">${x[1]}</button>`).join('')}</div>
      <div class="toolbar-right">显示 ${list.length} / ${all.length} 条</div>
    </div>
    <div id="inc-list">${incidentsListHtml(list)}</div>`;
}

function initIncidentsPage() {
  // 使用全局 data-action 事件委托处理筛选
}

// ==========================================================================
// 任务中心（定时巡检 / 备份 / 刷新 / 快捷命令）
// ==========================================================================
const TASK_TYPE_LABELS = { backup: '数据库备份', refresh: '刷新采集', diagnose: '只读巡检', quick: '快捷命令' };
const TASK_TYPE_ICONS = { backup: 'disk', refresh: 'refresh', diagnose: 'cpu', quick: 'terminal' };

function taskIntervalText(m) {
  m = Number(m) || 0;
  if (m % 1440 === 0) return `${m / 1440} 天`;
  if (m % 60 === 0) return `${m / 60} 小时`;
  return `${m} 分钟`;
}

function taskTargetText(t) {
  if ((t.server_id || '*') === '*') return '全部服务器';
  const s = ((S.overview && S.overview.servers) || []).find(x => x.id === t.server_id);
  return s ? s.name : t.server_id;
}

function tasksPageHtml() {
  const data = S.tasks || { tasks: [], runs: [] };
  const tasks = data.tasks || [];
  const runs = data.runs || [];
  const okN = tasks.filter(t => t.last_ok === 1 || t.last_ok === true).length;
  const cards = tasks.map(t => {
    const running = !!t.running;
    const stPill = !t.enabled ? '<span class="pill neutral">停用</span>' : running ? '<span class="pill warn"><span class="dot warn"></span>执行中</span>'
      : t.last_ok === 0 ? '<span class="pill bad"><span class="dot bad"></span>上次失败</span>'
      : t.last_ok === 1 ? '<span class="pill ok"><span class="dot ok"></span>上次成功</span>' : '<span class="pill neutral">等待首次周期</span>';
    return `<article class="card task-card">
      <div class="task-top"><div class="task-name"><span class="task-ico">${icon(TASK_TYPE_ICONS[t.type] || 'tasks', 18)}</span><div><b>${esc(t.name || t.id)}</b><span class="mono">${esc(t.id)} · ${esc(TASK_TYPE_LABELS[t.type] || t.type)}</span></div></div>${stPill}</div>
      <div class="task-meta"><span class="chip">${esc(taskTargetText(t))}</span><span class="chip">每 ${esc(taskIntervalText(t.interval_minutes))}</span>${t.type === 'quick' ? `<span class="chip">index ${esc(t.index)}</span>` : ''}${t.enabled ? '' : '<span class="chip">已停用</span>'}</div>
      <div class="task-last">${(!t.latest_run && t.last_summary === '等待首个周期') ? '尚未执行，等待首个周期' : (t.last_run_ts ? `上次 ${fmtTime(t.last_run_ts)}（${timeAgo(t.last_run_ts)}）· ${esc(t.last_summary || '无摘要')}` : '尚未执行，启动后等待首个周期')}</div>
      <div class="task-foot"><span class="task-next">${t.enabled && t.next_run_ts ? '下次约 ' + fmtTime(t.next_run_ts) : (t.enabled ? '下次时间待定' : '任务已停用')}</span>${canOperate() ? `<button class="btn sm primary" data-action="task-run" data-id="${esc(t.id)}" ${running || !t.enabled ? 'disabled' : ''}>${icon('play', 12)} 立即执行</button>` : '<span class="chip">只读账号不可触发</span>'}</div>
    </article>`;
  }).join('');
  const runRows = runs.slice(0, 60).map(r => `<tr>
      <td class="nowrap" style="color:var(--muted);font-size:12px">${fmtTime(r.ts)}</td>
      <td><b style="font-size:12.5px">${esc(r.name || r.task_id)}</b><div class="mono" style="font-size:9.5px;color:var(--faint)">${esc(r.task_id)} · ${esc(TASK_TYPE_LABELS[r.type] || r.type)}</div></td>
      <td>${r.ok ? '<span class="pill ok"><span class="dot ok"></span>成功</span>' : '<span class="pill bad"><span class="dot bad"></span>失败</span>'}</td>
      <td class="mono" style="font-size:11px;color:var(--muted)">${r.duration_ms != null ? r.duration_ms + ' ms' : '—'}</td>
      <td style="font-size:12px">${esc(truncate(r.summary || '', 90))}</td>
      <td><button class="btn sm" data-action="task-run-show" data-id="${r.id}">查看输出</button></td>
    </tr>`).join('');
  return `<div class="page-head">
      <div><div class="eyebrow">TASKS · 定时任务</div><h1>任务中心</h1><p class="sub">定时数据库备份、刷新采集、只读巡检与白名单快捷命令；每次运行都记入历史，可随时手动触发。</p></div>
      <div class="head-actions"><button class="btn" data-action="reload-page">${icon('refresh', 15)} 刷新</button></div>
    </div>
    <div class="stat-row">
      <div class="stat-box"><div><div class="lab">任务总数</div><div class="val">${tasks.length}<small>个</small></div></div>${icon('tasks', 21)}</div>
      <div class="stat-box"><div><div class="lab">启用中</div><div class="val mint">${tasks.filter(t => t.enabled).length}<small>个</small></div></div>${icon('play', 21)}</div>
      <div class="stat-box"><div><div class="lab">上次成功</div><div class="val">${okN}<small>个</small></div></div>${icon('shield', 21)}</div>
      <div class="stat-box"><div><div class="lab">运行记录</div><div class="val gold">${runs.length}<small>条</small></div></div>${icon('history', 21)}</div>
    </div>
    ${tasks.length ? `<div class="task-grid">${cards}</div>` : `<div class="card"><div class="empty"><b>还没有定时任务</b>在 inventory.yml 的 tasks 中配置 backup / refresh / diagnose / quick</div></div>`}
    <div class="card task-runs-card">
      <div class="card-head" style="padding-bottom:8px"><h3>${icon('history', 15)} 最近运行记录</h3><span class="meta">最近 ${Math.min(runs.length, 60)} 条</span></div>
      ${runs.length ? `<div class="table-wrap"><table class="data-table"><thead><tr><th>时间</th><th>任务</th><th>结果</th><th>耗时</th><th>摘要</th><th>输出</th></tr></thead><tbody>${runRows}</tbody></table></div>` : '<div class="mini-empty" style="padding:18px">暂无运行记录，任务首次触发或手动执行后会出现在这里</div>'}
    </div>`;
}

// ==========================================================================
// 事件告警
// ==========================================================================
function eventsPageHtml() {
  const items = (S.events && S.events.events) || [];
  const filters = [['', '全部'], ['critical', '严重'], ['warning', '警告'], ['info', '恢复 / 提示']];
  const badge = l => l === 'critical' ? '<span class="level-badge critical">严重</span>' : l === 'warning' ? '<span class="level-badge warning">警告</span>' : '<span class="level-badge info">恢复 / 提示</span>';
  return `<div class="page-head">
      <div><div class="eyebrow">EVENTS · 警灯</div><h1>事件告警</h1><p class="sub">服务器离线 / 恢复、服务异常 / 恢复、资源阈值告警与证书临期都会记在这里；连续失败防抖 + 持续时长判定，只记录状态变化。</p></div>
      <div class="head-actions"><a class="btn sm" href="/api/export/events" target="_blank" rel="noopener">导出 CSV</a><a class="btn" href="#/incidents">${icon('history', 15)} 告警历史</a><button class="btn" data-action="reload-page">${icon('refresh', 15)} 刷新</button></div>
    </div>
    <div class="toolbar"><div class="filter-chips">${filters.map(f => `<button class="filter-chip ${S.eventFilter === f[0] ? 'active' : ''}" data-action="event-filter" data-level="${f[0]}">${f[1]}</button>`).join('')}</div></div>
    <div class="card events-list">${items.length ? `<div style="padding:4px 18px">${items.map(e => `<div class="ev-item" style="padding:12px 0;gap:12px"><div style="padding-top:3px">${badge(e.level)}</div><div class="ev-msg event-msg" style="font-size:13px;font-weight:550">${esc(e.message)}</div><div class="ev-time" style="font-size:11.5px">${fmtTime(e.ts)}<br>${timeAgo(e.ts)}</div></div>`).join('')}</div>` : `<div class="empty"><b>暂无事件</b>${S.eventFilter ? '换个筛选条件看看' : '系统平稳运行中'}</div>`}</div>`;
}

// ==========================================================================
// 操作审计
// ==========================================================================
function auditFiltered() {
  const all = (S.audit && S.audit.items) || [];
  return fuzzyFilter(all, S.auditQuery, ['username', 'action', 'target', 'detail', 'ip'], 0.3);
}

function auditListHtml(items, total, hasQuery) {
  if (!total) return `<div class="card"><div class="empty"><b>还没有操作记录</b>登录、重启、命令、终端会话都会记在这里</div></div>`;
  if (!items.length) return `<div class="card"><div class="empty"><b>没有匹配的操作记录</b>${hasQuery ? '换个关键词试试' : ''}</div></div>`;
  return `<div class="table-wrap"><table class="data-table">
      <thead><tr><th>时间</th><th>用户</th><th>操作</th><th>对象</th><th>详情</th><th>IP</th></tr></thead>
      <tbody>${items.map(a => `<tr><td class="nowrap" style="color:var(--muted);font-size:12px">${fmtTime(a.ts)}</td><td>${esc(a.username || '—')}</td><td><span class="pill neutral">${esc(a.action)}</span></td><td style="font-size:12.5px">${esc(truncate(a.target || '', 44))}</td><td class="audit-detail">${esc(truncate(a.detail || '—', 130))}</td><td class="mono" style="color:var(--muted)">${esc(a.ip || '—')}</td></tr>`).join('')}</tbody>
    </table></div>`;
}

function auditPageHtml() {
  const all = (S.audit && S.audit.items) || [];
  const items = auditFiltered();
  const hasQuery = !!S.auditQuery.trim();
  return `<div class="page-head">
      <div><div class="eyebrow">AUDIT · 留痕</div><h1>操作审计</h1><p class="sub">登录、重启服务、执行命令、打开终端，每一次动手都留痕 · 最近 ${all.length} 条。</p></div>
      <div class="head-actions"><a class="btn sm" href="/api/export/audit" target="_blank" rel="noopener">导出 CSV</a><button class="btn" data-action="reload-page">${icon('refresh', 15)} 刷新</button></div>
    </div>
    <div class="toolbar">
      <div class="search-box">${icon('search', 15)}<input id="audit-search" type="search" placeholder="搜索用户、操作、对象、详情、IP…" value="${esc(S.auditQuery)}" autocomplete="off"></div>
      <div class="toolbar-right" id="audit-count">显示 ${items.length} / ${all.length} 条</div>
    </div>
    <div id="audit-list">${auditListHtml(items, all.length, hasQuery)}</div>`;
}

function initAuditPage() {
  const input = $('#audit-search');
  if (!input) return;
  input.addEventListener('input', () => {
    S.auditQuery = input.value;
    const all = (S.audit && S.audit.items) || [];
    const items = auditFiltered();
    const list = $('#audit-list'); if (list) list.innerHTML = auditListHtml(items, all.length, !!S.auditQuery.trim());
    const count = $('#audit-count'); if (count) count.textContent = `显示 ${items.length} / ${all.length} 条`;
  });
}

// ==========================================================================
// 凭据库
// ==========================================================================
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; }
  catch (e) {
    try {
      const ta = document.createElement('textarea');
      ta.value = text; ta.style.position = 'fixed'; ta.style.left = '-9999px'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.focus(); ta.select();
      const ok = document.execCommand('copy'); ta.remove(); return ok;
    } catch (e2) { return false; }
  }
}

function vaultFiltered() {
  const v = S.vault;
  if (!v) return [];
  const items = (v.items || []).filter(it => S.vaultFilter === 'all' || it.category === S.vaultFilter);
  return fuzzyFilter(items, S.vaultQuery, ['title', 'category', 'note', 'url'], 0.3);
}

function vaultCardHtml(it) {
  const sec = S.vaultSecrets[it.id];
  const btnText = sec ? '隐藏' : '显示';
  const u = it.has_username
    ? `<div class="cred-field"><span class="cf-k">账号</span><span class="cf-v ${sec ? '' : 'masked'}" data-field="username">${sec ? esc(sec.username || '（空）') : '••••••••'}</span><button class="cf-btn" data-action="vault-copy" data-id="${it.id}" data-field="username">复制</button></div>`
    : `<div class="cred-field"><span class="cf-k">账号</span><span class="cf-v" data-has="0">未记录</span></div>`;
  const p = it.has_password
    ? `<div class="cred-field"><span class="cf-k">密码</span><span class="cf-v ${sec ? '' : 'masked'}" data-field="password">${sec ? esc(sec.password || '（空）') : '••••••••'}</span><button class="cf-btn" data-action="vault-copy" data-id="${it.id}" data-field="password">复制</button></div>`
    : `<div class="cred-field"><span class="cf-k">密码</span><span class="cf-v" data-has="0">未记录（密钥登录）</span></div>`;
  const url = safeHttpUrl(it.url);
  return `<div class="cred-card" data-id="${it.id}">
    <div class="cred-head"><div class="cred-title">${esc(it.title)}</div>
      <div class="cred-actions">
        <button class="btn sm" data-action="vault-edit" data-id="${it.id}">编辑</button>
        <button class="btn sm" data-action="vault-reveal" data-id="${it.id}">${btnText}</button>
        <button class="btn sm danger" data-action="vault-delete" data-id="${it.id}">删除</button>
      </div>
    </div>
    ${it.note ? `<div class="cred-note">${esc(it.note)}</div>` : ''}
    <div class="cred-fields">${u}${p}</div>
    ${url ? `<a class="cred-url" href="${esc(url)}" target="_blank" rel="noopener">${icon('external', 12)} ${esc(url)}</a>` : ''}
  </div>`;
}

function vaultListView() {
  const list = vaultFiltered();
  if (!list.length) return `<div class="card"><div class="empty"><b>没有匹配的凭据</b>换个关键词或分类试试</div></div>`;
  const cats = [];
  list.forEach(it => { if (!cats.includes(it.category)) cats.push(it.category); });
  return cats.map(cat => `<div class="group-label">${icon('key', 15)} ${esc(cat)}<span style="margin-left:auto;font-size:11.5px;color:var(--faint);font-weight:500">${list.filter(x => x.category === cat).length} 条</span></div><div class="cred-grid">${list.filter(x => x.category === cat).map(vaultCardHtml).join('')}</div>`).join('');
}

function vaultPageHtml() {
  const v = S.vault || { items: [], categories: [] };
  const items = v.items || [];
  const cats = v.categories || [];
  const list = vaultFiltered();
  return `<div class="page-head">
      <div><div class="eyebrow">VAULT · 加密凭据</div><h1>凭据库</h1><p class="sub">服务器登录、云平台、站点后台的账号密码 · 共 ${items.length} 条 / ${cats.length} 个分类 · 默认隐藏，查看与复制都会记入操作审计</p></div>
      <div class="head-actions"><button class="btn primary" data-action="vault-new">＋ 新增凭据</button><button class="btn" data-action="reload-page">${icon('refresh', 15)} 刷新</button></div>
    </div>
    <div class="toolbar">
      <div class="search-box">${icon('search', 15)}<input id="vault-search" type="search" placeholder="搜索标题、备注、分类…" value="${esc(S.vaultQuery)}" autocomplete="off"></div>
      <div class="filter-chips">
        <button class="filter-chip ${S.vaultFilter === 'all' ? 'active' : ''}" data-action="vault-filter" data-cat="all">全部 <span class="n">${items.length}</span></button>
        ${cats.map(c => `<button class="filter-chip ${S.vaultFilter === c ? 'active' : ''}" data-action="vault-filter" data-cat="${esc(c)}">${esc(c)} <span class="n">${items.filter(x => x.category === c).length}</span></button>`).join('')}
      </div>
      <div class="toolbar-right">显示 ${list.length} 条</div>
    </div>
    <div id="vault-list">${vaultListView()}</div>`;
}

function initVaultPage() {
  const input = $('#vault-search');
  if (input) input.addEventListener('input', () => { S.vaultQuery = input.value; refreshVaultList(); });
}

function refreshVaultList() {
  const el = $('#vault-list');
  if (el) el.innerHTML = vaultListView();
  $$('.filter-chip[data-action="vault-filter"]').forEach(b => b.classList.toggle('active', b.dataset.cat === S.vaultFilter));
  const n = vaultFiltered().length;
  const tr = document.querySelector('.toolbar-right');
  if (tr) tr.textContent = '显示 ' + n + ' 条';
}

async function reloadVault() {
  try {
    S.vault = await api('/api/vault');
    S.vaultSecrets = {};
    if (S.route && S.route.name === 'vault') {
      const page = $('#page'); if (page) page.innerHTML = vaultPageHtml();
      initVaultPage();
    }
  } catch (e) { toast(e.message, 'err'); }
}

function openVaultForm(item) {
  const isEdit = !!item;
  const cats = ((S.vault && S.vault.categories) || []).map(c => `<option value="${esc(c)}"></option>`).join('');
  openModal({
    title: isEdit ? '编辑凭据' : '新增凭据',
    html: `<form id="vault-form" class="set-form" autocomplete="off">
      <div class="field"><label for="vf-title">名称</label><input id="vf-title" maxlength="120" required value="${esc(isEdit ? item.title : '')}"></div>
      <div class="field"><label for="vf-category">分类</label><input id="vf-category" list="vf-cats" maxlength="60" placeholder="默认：其他" value="${esc(isEdit ? item.category : '')}"><datalist id="vf-cats">${cats}</datalist></div>
      <div class="field"><label for="vf-username">账号</label><input id="vf-username" maxlength="300" placeholder="${isEdit && item.has_username ? '留空则保持原账号不变' : '可选'}"></div>
      <div class="field"><label for="vf-password">密码</label><input id="vf-password" type="password" maxlength="1000" autocomplete="new-password" placeholder="${isEdit && item.has_password ? '留空则保持原密码不变' : '可选'}"></div>
      <div class="field"><label for="vf-url">链接</label><input id="vf-url" type="url" maxlength="500" placeholder="https://..." value="${esc(isEdit ? item.url : '')}"></div>
      <div class="field"><label for="vf-note">备注</label><input id="vf-note" maxlength="300" value="${esc(isEdit ? item.note : '')}"></div>
    </form>`,
    foot: `<button class="btn" data-action="close-modal">取消</button><button class="btn primary" type="submit" form="vault-form">${isEdit ? '保存修改' : '新增凭据'}</button>`,
  });
  $('#vf-title').focus();
  $('#vault-form').addEventListener('submit', async ev => {
    ev.preventDefault();
    const payload = {
      title: $('#vf-title').value.trim(), category: $('#vf-category').value.trim(),
      username: $('#vf-username').value, password: $('#vf-password').value,
      url: $('#vf-url').value.trim(), note: $('#vf-note').value.trim(),
    };
    try {
      if (isEdit) await api(`/api/vault/${item.id}`, { method: 'PUT', body: payload });
      else await api('/api/vault', { method: 'POST', body: payload });
      closeModal();
      toast(isEdit ? '凭据已更新' : '凭据已新增', 'ok');
      if (isEdit) delete S.vaultSecrets[item.id];
      else { S.vaultFilter = 'all'; S.vaultQuery = ''; }
      await reloadVault();
    } catch (e) { toast(e.message, 'err'); }
  });
}

// ==========================================================================
// 设置
// ==========================================================================
function alertRulesCardHtml() {
  const data = S.alerts || { rules: [], states: [] };
  const rules = data.rules || [];
  const states = data.states || [];
  const activeByRule = {};
  states.forEach(st => { if (st.active) { (activeByRule[st.rule_id] = activeByRule[st.rule_id] || []).push(st); } });
  const unit = m => (m === 'cpu' || m === 'mem_pct' || m === 'disk_pct') ? '%' : '';
  const label = m => ({ cpu: 'CPU', mem_pct: '内存', disk_pct: '磁盘', load1: '1m 负载', load5: '5m 负载', load15: '15m 负载' }[m] || m);
  const rows = rules.map(r => {
    const act = activeByRule[r.id] || [];
    const sev = r.level === 'critical' ? 'bad' : 'warn';
    const st = !r.enabled ? '<span class="pill neutral">停用</span>' : act.length ? `<span class="pill ${sev}"><span class="dot ${sev === 'bad' ? 'bad' : 'warn'}"></span>${act.length} 台触发中</span>` : '<span class="pill ok"><span class="dot ok"></span>正常</span>';
    const serverTxt = (r.servers || ['*']).includes('*') ? '全部服务器' : (r.servers || []).join('、');
    return `<div class="alert-rule-row">
      <div class="alert-rule-main"><div class="alert-rule-name"><span class="dot ${r.level === 'critical' ? 'bad' : 'warn'}"></span><b>${esc(r.label || r.id)}</b><span class="chip">${esc(label(r.metric))} ≥ ${esc(r.threshold)}${unit(r.metric)}</span><span class="chip">持续 ${esc(r.sustain)}s</span></div>
        <div class="alert-rule-sub">${esc(r.id)} · ${esc(serverTxt)}${act.length ? ' · 当前触发：' + act.map(x => esc(x.server_id) + ' ' + (x.last_value == null ? '—' : x.last_value) + unit(r.metric)).join('，') : ''}</div></div>
      <div class="alert-rule-state">${st}</div>
    </div>`;
  }).join('');
  return `<div class="card set-card">
    <h3>${icon('shield', 17)} 资源告警规则 <span class="meta" style="margin-left:auto;font-family:var(--mono);font-size:10px;color:var(--faint)">inventory.alerts</span></h3>
    <p class="set-sub">按 CPU / 内存 / 磁盘 / 负载阈值告警：持续超过设定秒数才触发，回落自动恢复；默认内置规则，可在 <span class="mono">inventory.yml</span> 的 <span class="mono">alerts</span> 中调整或设 <span class="mono">alerts: []</span> 关闭。</p>
    <div class="alert-rule-list">${rows || '<div class="mini-empty">未配置资源告警规则</div>'}</div>
  </div>`;
}

function maintenanceCardHtml() {
  const data = S.maintenance || { maintenance: [], quiet_hours: {}, quiet_active: false, active: [] };
  const wins = data.maintenance || [];
  const qh = data.quiet_hours || {};
  const fmtScope = arr => !arr || !arr.length || arr.includes('*') ? '全部' : arr.join('、');
  const rows = wins.map(w => {
    const active = !!w.active;
    const sched = w.start && w.end ? `${fmtTime(w.start ? Math.floor(new Date(w.start).getTime() / 1000) : 0)} → ${fmtTime(w.end ? Math.floor(new Date(w.end).getTime() / 1000) : 0)}`
      : `每日 ${esc(w.daily_start)}–${esc(w.daily_end)}${(w.weekdays || []).length ? ` · 周 ${w.weekdays.join('/')}` : ''}${(w.days_of_month || []).length ? ` · 每月 ${w.days_of_month.join('/')} 日` : ''}`;
    const st = !w.enabled ? '<span class="pill neutral">停用</span>' : active ? '<span class="pill warn"><span class="dot warn"></span>维护中</span>' : '<span class="pill ok"><span class="dot ok"></span>待生效</span>';
    return `<div class="alert-rule-row">
      <div class="alert-rule-main"><div class="alert-rule-name"><span class="dot ${active ? 'warn' : ''}"></span><b>${esc(w.name || w.id)}</b><span class="chip">${sched}</span>${w.public ? '<span class="chip">状态页公开</span>' : ''}</div>
        <div class="alert-rule-sub">${esc(w.id)} · 服务器：${esc(fmtScope(w.servers))} · 服务：${esc(fmtScope(w.services))} · 事件：${esc(fmtScope(w.kinds))}${w.description ? ' · ' + esc(w.description) : ''}</div></div>
      <div class="alert-rule-state">${st}</div>
    </div>`;
  }).join('');
  const qhSummary = qh.enabled ? `每日 ${esc(qh.start)}–${esc(qh.end)}${(qh.weekdays || []).length ? ` · 周 ${qh.weekdays.join('/')}` : ''} · 静默级别：${(qh.levels || ['*']).map(l => l === '*' ? '全部' : l).join(' / ')}` : '未开启';
  return `<div class="card set-card">
    <h3>${icon('clock', 17)} 维护窗口与静默时段 <span class="meta" style="margin-left:auto;font-family:var(--mono);font-size:10px;color:var(--faint)">inventory.maintenance / quiet_hours</span></h3>
    <p class="set-sub">维护窗口生效期间对应服务器 / 服务的事件仍会记录，但通知渠道自动静默；公开状态页会显示维护横幅。静默时段可按事件级别抑制通知。</p>
    <div class="alert-rule-list">${rows || '<div class="mini-empty">尚未配置维护窗口；在 inventory.yml 的 maintenance 中添加单次（start/end）或每日（daily_start/daily_end）窗口</div>'}</div>
    <div class="quiet-row"><span>${icon('bell', 14)} 静默时段</span><b>${qhSummary}</b>${data.quiet_active ? '<span class="pill warn">当前静默中</span>' : ''}</div>
  </div>`;
}

function teamPageHtml() {
  const admin = isAdmin();
  const users = (S.teamUsers && S.teamUsers.users) || [];
  const roles = (S.teamUsers && S.teamUsers.roles) || [{ id: 'admin', label: '管理员' }, { id: 'operator', label: '运维员' }, { id: 'viewer', label: '只读访客' }];
  const tk = S.tokens || { tokens: [], scope: 'own', can_create: true };
  const tokenRows = (tk.tokens || []).map(t => `<tr>
      <td><b>${esc(t.name)}</b><div class="mono" style="font-size:10.5px;color:var(--faint)">${esc(t.prefix)}</div></td>
      ${admin ? `<td>${esc(t.username)} <span class="pill ${roleTone(t.role)}">${esc({ admin: '管理员', operator: '运维员', viewer: '只读访客' }[t.role] || t.role)}</span></td>` : ''}
      <td class="nowrap">${fmtTime(t.created_at)}</td>
      <td class="nowrap">${t.expires_at ? fmtTime(t.expires_at) : '永不过期'}</td>
      <td class="nowrap">${t.last_used_at ? timeAgo(t.last_used_at) : '从未使用'}</td>
      <td>${t.expired ? '<span class="pill bad">已过期</span>' : '<span class="pill ok">有效</span>'}</td>
      <td><button class="btn sm danger" data-action="token-revoke" data-id="${t.id}" data-name="${esc(t.name)}">吊销</button></td>
    </tr>`).join('');
  const tokenCard = `<div class="card set-card">
    <h3>${icon('key', 17)} ${admin ? 'API Token' : '我的 API Token'}</h3>
    <p class="set-sub">用于脚本、CI 或外部监控调用 OpsHub API：请求头加 <span class="mono">Authorization: Bearer opshub_…</span>。令牌跟随创建者的角色权限，可设置过期天数；生成后仅显示一次，请妥善保存。</p>
    ${tk.can_create ? `<form id="token-form" class="token-form">
      <div class="field"><label for="token-name">令牌名称</label><input id="token-name" maxlength="64" placeholder="例如：监控探针 / CI 部署" required autocomplete="off"></div>
      <div class="field"><label for="token-exp">有效期</label><select id="token-exp"><option value="30">30 天</option><option value="90" selected>90 天</option><option value="365">365 天</option><option value="">永不过期</option></select></div>
      <button class="btn primary" type="submit">${icon('plus', 13)} 生成令牌</button>
    </form>` : `<div class="text-note" style="margin-bottom:12px">当前使用 API Token 登录；为安全起见，Token 会话不能创建新令牌，请使用账号密码登录后操作。</div>`}
    <div class="table-wrap" style="margin-top:12px">${(tk.tokens || []).length ? `<table class="data-table token-table"><thead><tr><th>名称</th>${admin ? '<th>所属账号</th>' : ''}<th>创建时间</th><th>到期</th><th>最近使用</th><th>状态</th><th>操作</th></tr></thead><tbody>${tokenRows}</tbody></table>` : '<div class="mini-empty">还没有 API Token</div>'}</div>
  </div>`;
  let usersCard = '';
  if (admin) {
    const rows = users.map(u => `<tr>
      <td><b>${esc(u.username)}</b>${S.me && S.me.user_id === u.id ? ' <span class="chip">当前账号</span>' : ''}</td>
      <td><span class="pill ${roleTone(u.role)}">${esc(u.role_label || u.role)}</span></td>
      <td>${u.active ? '<span class="pill ok"><span class="dot ok"></span>启用</span>' : '<span class="pill neutral">已停用</span>'}</td>
      <td>${u.totp_enabled ? '已开启' : '未开启'}</td>
      <td class="nowrap">${fmtTime(u.created_at)}</td>
      <td><div class="ops-cell">
        <button class="btn sm" data-action="team-reset-pw" data-id="${u.id}" data-name="${esc(u.username)}">重置密码</button>
        <button class="btn sm" data-action="team-toggle" data-id="${u.id}" data-active="${u.active ? '1' : '0'}" data-name="${esc(u.username)}">${u.active ? '停用' : '启用'}</button>
        ${S.me && S.me.user_id === u.id ? '' : `<button class="btn sm danger" data-action="team-delete" data-id="${u.id}" data-name="${esc(u.username)}">删除</button>`}
      </div></td>
    </tr>`).join('');
    usersCard = `<div class="card set-card">
      <div class="set-card-head"><h3>${icon('users', 17)} 成员账号</h3><button class="btn primary sm" data-action="team-add">${icon('plus', 13)} 新增成员</button></div>
      <p class="set-sub">三种角色：管理员（全部功能，含凭据库与账号管理）、运维员（查看全部 + 刷新/启停/容器/任务/通知测试，不能访问凭据库与账号管理）、只读访客（仅可查看与读取日志/详情）。</p>
      <div class="table-wrap"><table class="data-table team-table"><thead><tr><th>用户名</th><th>角色</th><th>状态</th><th>二次验证</th><th>创建时间</th><th>操作</th></tr></thead><tbody>${rows}</tbody></table></div>
    </div>`;
  }
  const sessCard = admin ? `<div class="card set-card team-card" style="margin-top:14px"><h3>${icon('terminal', 17)} 活跃会话</h3><p class="set-sub">当前未过期的登录会话；踢出后该浏览器需要重新登录。</p><div class="table-wrap"><table class="data-table"><thead><tr><th>用户</th><th>角色</th><th>创建时间</th><th>到期</th><th>IP</th><th>操作</th></tr></thead><tbody>${(S.sessions || []).map(x => `<tr><td><b>${esc(x.username || '—')}</b></td><td>${esc(x.role || '—')}</td><td class="nowrap">${fmtTime(x.created_at)}</td><td class="nowrap">${fmtTime(x.expires_at)}</td><td class="mono">${esc(x.ip || '—')}</td><td><button class="btn sm danger" data-action="session-kick" data-id="${esc(x.id)}" data-user="${esc(x.username || '')}">踢出</button></td></tr>`).join('') || '<tr><td colspan="6">暂无活跃会话</td></tr>'}</tbody></table></div></div>` : '';
  return `<div class="page-head"><div><div class="eyebrow">ACCESS · 成员与令牌</div><h1>${admin ? '团队与令牌' : 'API 令牌'}</h1><p class="sub">${admin ? '管理成员角色与 API Token，按最小权限原则分配访问范围。' : '管理你自己的 API Token，用于自动化和外部集成。'}</p></div></div>
  <div class="team-grid">${usersCard}${tokenCard}</div>${sessCard}`;
}

async function reloadTeamPage() {
  try {
    const [us, tk, ss] = await Promise.all([isAdmin() ? api('/api/users') : Promise.resolve(null), api('/api/tokens'), isAdmin() ? api('/api/sessions') : Promise.resolve(null)]);
    S.teamUsers = us; S.tokens = tk; S.sessions = (ss && ss.sessions) || [];
    const page = $('#page');
    if (page && S.route && S.route.name === 'team') { page.innerHTML = teamPageHtml(); bindTokenForm(); updateNav(S.route); }
  } catch (e) { toast(e.message, 'err'); }
}

function bindTokenForm() {
  const f = $('#token-form');
  if (!f) return;
  f.addEventListener('submit', async ev => {
    ev.preventDefault();
    const name = ($('#token-name').value || '').trim();
    const rawExp = $('#token-exp').value;
    const body = { name, expires_days: rawExp ? Number(rawExp) : null };
    const btn = f.querySelector('button[type="submit"]'); if (btn) btn.disabled = true;
    try {
      const res = await api('/api/tokens', { method: 'POST', body });
      S._newToken = res.token;
      await reloadTeamPage();
      openModal({
        title: 'API Token 已生成',
        html: `<div class="text-note" style="margin-bottom:10px">这是唯一一次显示完整令牌，请立即复制保存：</div>
          <div class="token-reveal"><code id="new-token-val">${esc(res.token)}</code></div>
          <div class="token-meta-line">名称 <b>${esc(res.token_info.name)}</b> · 前缀 <span class="mono">${esc(res.token_info.prefix)}</span> · ${res.token_info.expires_at ? '到期 ' + fmtTime(res.token_info.expires_at) : '永不过期'}</div>`,
        foot: `<button class="btn" data-action="token-copy">${icon('copy', 13)} 复制令牌</button><button class="btn primary" data-action="close-modal">我已保存</button>`,
      });
    } catch (e) { toast(e.message, 'err'); }
    if (btn) btn.disabled = false;
  });
}

function settingsPageHtml() {
  const tf = S.twofaPending;
  let tfaHtml;
  if (S.me.totp_enabled) {
    tfaHtml = `<div style="margin-bottom:12px"><span class="pill ok"><span class="dot ok"></span>已开启</span></div>
      <form class="set-form" id="tfa-disable-form">
        <div class="field"><label for="tfa-disable-pass">输入登录密码以关闭</label><input id="tfa-disable-pass" type="password" autocomplete="current-password" required></div>
        <button class="btn danger" type="submit">关闭二次验证</button>
      </form>`;
  } else if (tf) {
    tfaHtml = `<div class="set-sub" style="margin-bottom:10px">用验证器 App（Google Authenticator、Microsoft Authenticator、1Password 等）扫描右侧二维码，或手动添加下面的密钥。</div>
      <div class="tfa-setup">
        <div class="tfa-info">
          <div class="secret-box" style="margin-bottom:8px"><b>密钥：</b>${esc(tf.secret)}</div>
          <div class="secret-box" style="margin-bottom:8px"><b>URI：</b>${esc(tf.uri)}</div>
          <div style="font-size:12px;color:var(--muted);line-height:1.7">添加后每 30 秒生成一个新的 6 位验证码；在下方确认之前不会修改账号安全设置。</div>
        </div>
        ${tf.qr_svg ? `<div class="tfa-qr" aria-label="二次验证二维码">${tf.qr_svg}<span>扫码添加</span></div>` : ''}
      </div>
      <form class="set-form" id="tfa-enable-form">
        <div class="field"><label for="tfa-code">输入 App 上显示的 6 位验证码</label><input id="tfa-code" type="text" inputmode="numeric" maxlength="6" placeholder="000000" required></div>
        <button class="btn primary" type="submit">确认开启</button>
      </form>`;
  } else {
    tfaHtml = `<div style="margin-bottom:12px"><span class="pill neutral">未开启</span></div>
      <p class="set-sub" style="margin-bottom:12px">开启后，登录时除密码外还需要输入手机验证器上的 6 位动态验证码，多一层保险。</p>
      <button class="btn primary" data-action="tfa-init">开启二次验证</button>`;
  }
  const repoUrl = safeHttpUrl(S.me.site && S.me.site.repo_url);
  return `<div class="page-head"><div><div class="eyebrow">SETTINGS · 账号与安全</div><h1>设置</h1><p class="sub">账号安全、二次验证与控制台信息。</p></div></div>
  <div class="settings-grid">
    <div style="display:flex;flex-direction:column;gap:14px">
      <div class="card set-card">
        <h3>${icon('lock', 17)} 修改登录密码</h3>
        <p class="set-sub">修改后所有已登录的会话都会失效，需要用新密码重新登录。</p>
        <form class="set-form" id="pwd-form">
          <div class="field"><label for="pwd-old">当前密码</label><input id="pwd-old" type="password" autocomplete="current-password" required></div>
          <div class="field"><label for="pwd-new">新密码（至少 8 位）</label><input id="pwd-new" type="password" autocomplete="new-password" minlength="8" required></div>
          <div class="field"><label for="pwd-new2">确认新密码</label><input id="pwd-new2" type="password" autocomplete="new-password" minlength="8" required></div>
          <button class="btn primary" type="submit">更新密码</button>
        </form>
      </div>
      <div class="card set-card">
        <h3>${icon('key', 17)} 二次验证（TOTP）</h3>
        ${tfaHtml}
      </div>
    </div>
    <div style="display:flex;flex-direction:column;gap:14px">
      <div class="card set-card">
        <h3>${icon('shield', 17)} 关于 ${esc(siteName())}</h3>
        <p class="set-sub">一台服务器上的小型控制台，用来照看其余所有服务器。</p>
        <div class="kv-list">
          <div class="kv"><span>版本</span><b>v${esc(S.me.version || '—')}</b></div>
          <div class="kv"><span>当前账号</span><b>${esc(S.me.username)} · ${esc(S.me.role_label || S.me.role || '管理员')}</b></div>
          <div class="kv"><span>团队与令牌</span><b><a href="#/team">${isAdmin() ? '管理成员与 API Token' : '管理我的 API Token'} →</a></b></div>
          ${repoUrl ? `<div class="kv"><span>公开仓库</span><b><a href="${esc(repoUrl)}" target="_blank" rel="noopener">${esc(repoUrl.replace(/^https?:\/\//, ''))}</a></b></div>` : ''}
          <div class="kv"><span>公开状态页</span><b><a href="/status" target="_blank" rel="noopener">/status</a></b></div>
          <div class="kv"><span>健康检查</span><b class="mono">/api/health</b></div>
          <div class="kv"><span>管理范围</span><b>仅 inventory.yml 中登记的服务器与白名单操作</b></div>
        </div>
      </div>
      ${alertRulesCardHtml()}
      ${maintenanceCardHtml()}
      <div class="card set-card">
        <h3>${icon('bell', 17)} 事件通知渠道</h3>
        <p class="set-sub">服务器离线、服务异常、资源告警或证书临期时推送；支持 Webhook、飞书、企业微信、钉钉、邮件 SMTP、Bark、Telegram、Server酱、PushPlus、ntfy、Slack、Discord、Teams、Google Chat、Gotify、Pushover、PagerDuty、Opsgenie、Matrix、Mattermost、Rocket.Chat、Nextcloud Talk、Pushbullet、Pushdeer、WxPusher、Resend、LINE，以及标题/正文模板与路由升级组。</p>
        <div class="hook-list">${(S.notifications || []).length ? (S.notifications || []).map(h => `<div class="hook-row">
          <div class="hook-main"><div class="hook-id"><span class="dot ${h.enabled ? 'ok' : ''}"></span><b>${esc(h.id)}</b><span class="pill neutral">${esc(h.type_label || '通用 Webhook')}</span><span class="pill ${h.enabled ? 'ok' : 'neutral'}">${h.enabled ? '启用' : '停用'}</span></div>
            <div class="hook-target mono" title="${esc(h.target)}">${esc(h.target)}</div>
            <div class="hook-events">${(h.events && h.events.length ? h.events : ['全部事件']).map(e => `<span class="chip">${esc(e)}</span>`).join('')}${h.has_headers ? '<span class="chip">已配置鉴权头</span>' : ''}${h.has_secret ? '<span class="chip">已配置密钥</span>' : ''}</div></div>
          <div class="hook-btns">${canOperate() && (h.title_template || h.body_template) ? `<button class="btn sm" data-action="notify-template-preview" data-id="${esc(h.id)}">模板预览</button>` : ''}${canOperate() ? `<button class="btn sm" data-action="notify-test" data-id="${esc(h.id)}">${icon('bell', 12)} 测试</button>` : ''}</div>
        </div>`).join('') : '<div class="mini-empty">尚未在 inventory.yml 的 notifications 中配置 Webhook；配置后可在这里查看并发送测试。</div>'}</div>
        ${(S.notifyGroups || []).length ? `<div class="sub-card-title">通知路由组 / 升级</div><div class="hook-list">${S.notifyGroups.map(g => `<div class="hook-row"><div class="hook-main"><div class="hook-id"><span class="dot ${g.enabled !== false ? 'ok' : ''}"></span><b>${esc(g.name || g.id)}</b><span class="mono" style="font-size:10px;color:var(--faint)">${esc(g.id)}</span></div><div class="hook-target">渠道：${esc((g.hooks || []).join('、'))} · 级别：${esc((g.levels || ['*']).join('/'))}${g.escalate_after_minutes ? ` · ${g.escalate_after_minutes} 分钟后升级至 ${esc((g.escalate_hooks || []).join('、'))}` : ''}</div></div></div>`).join('')}</div>` : ''}
        ${(S.silences || []).length ? `<div class="sub-card-title">当前 / 最近静默</div><div class="hook-list">${S.silences.filter(x => x.until_ts > Math.floor(Date.now() / 1000)).map(x => `<div class="hook-row"><div class="hook-main"><div class="hook-target">${esc(x.rule_id || '规则')} · ${esc(x.server_id || '全部服务器')} · 至 ${fmtTime(x.until_ts)} · 由 ${esc(x.created_by || '—')}</div></div>${canOperate() ? `<button class="btn sm" data-action="silence-del" data-id="${x.id}">解除</button>` : ''}</div>`).join('')}</div>` : ''}
        <div class="sub-card-title">通知发送记录（最近 ${Math.min((S.notifyLogs || []).length, 20)} 条）</div>
        <div class="table-wrap">${(S.notifyLogs || []).length ? `<table class="data-table notify-log-table"><thead><tr><th>时间</th><th>渠道</th><th>事件</th><th>结果</th><th>尝试</th><th>说明</th><th></th></tr></thead><tbody>${(S.notifyLogs || []).slice(0, 20).map(l => `<tr><td class="nowrap">${fmtTime(l.ts)}</td><td>${esc(l.hook_id)}</td><td><span class="chip">${esc(l.event_kind || '—')}</span></td><td>${l.ok ? '<span class="pill ok">成功</span>' : '<span class="pill bad">失败</span>'}</td><td>${esc(l.attempts)}</td><td class="audit-detail">${esc(truncate(l.detail || '—', 50))}</td><td>${canOperate() && !l.ok ? `<button class="btn sm" data-action="notify-retry" data-id="${l.id}">重试</button>` : ''}</td></tr>`).join('')}</tbody></table>` : '<div class="mini-empty">暂无通知发送记录</div>'}</div>
      </div>
      <div class="card set-card">
        <h3>${icon('lock', 17)} 安全与存储</h3>
        <div class="kv-list">
          <div class="kv"><span>密码哈希</span><b>Argon2id</b></div>
          <div class="kv"><span>凭据加密</span><b>Fernet · AES-128-CBC + HMAC</b></div>
          <div class="kv"><span>会话 Cookie</span><b>HttpOnly + Secure + SameSite</b></div>
          <div class="kv"><span>每日备份</span><b>保留 7 天 · 0600</b></div>
          <div class="kv"><span>监控保留</span><b>原始 7 天 · 小时 180 天 · 天 730 天</b></div>
          <div class="kv"><span>定时任务</span><b><a href="#/tasks">任务中心 · 备份 / 巡检 / 刷新</a></b></div>
          <div class="kv"><span>操作审计</span><b>90 天留痕</b></div>
        </div>
        <p class="text-note" style="margin-top:10px">数据保存在本站 SQLite（每日在线备份至 data/backups/）；异地容灾请另行同步数据库与 vault.key。</p>
      </div>
      <div class="card set-card" style="display:flex;align-items:center;justify-content:space-between;gap:12px">
        <div><div style="font-size:12.5px;font-weight:650">退出当前账号</div><div style="font-size:10.5px;color:var(--faint);margin-top:3px">退出后需重新登录</div></div>
        <button class="btn" data-action="logout">${icon('logout', 14)} 退出登录</button>
      </div>
    </div>
  </div>`;
}

function initSettingsPage() {
  const pwdForm = $('#pwd-form');
  if (pwdForm) pwdForm.addEventListener('submit', async ev => {
    ev.preventDefault();
    const oldP = $('#pwd-old').value, n1 = $('#pwd-new').value, n2 = $('#pwd-new2').value;
    if (n1 !== n2) { toast('两次输入的新密码不一致', 'err'); return; }
    try {
      await api('/api/settings/password', { method: 'POST', body: { old: oldP, new: n1 } });
      toast('密码已更新，请重新登录', 'ok');
      S.me = null; renderLogin('密码已更新，请使用新密码重新登录');
    } catch (e) { toast(e.message, 'err'); }
  });
  const enForm = $('#tfa-enable-form');
  if (enForm) enForm.addEventListener('submit', async ev => {
    ev.preventDefault();
    try {
      await api('/api/settings/2fa/enable', { method: 'POST', body: { code: $('#tfa-code').value.trim() } });
      toast('二次验证已开启', 'ok');
      S.twofaPending = null;
      try { S.me = Object.assign({}, S.me, await api('/api/me')); } catch (e) {}
      S.route = parseRoute(); $('#page').innerHTML = settingsPageHtml(); initSettingsPage();
    } catch (e) { toast(e.message, 'err'); }
  });
  const disForm = $('#tfa-disable-form');
  if (disForm) disForm.addEventListener('submit', async ev => {
    ev.preventDefault();
    try {
      await api('/api/settings/2fa/disable', { method: 'POST', body: { password: $('#tfa-disable-pass').value } });
      toast('已关闭二次验证', 'ok');
      S.me.totp_enabled = false;
      $('#page').innerHTML = settingsPageHtml(); initSettingsPage();
    } catch (e) { toast(e.message, 'err'); }
  });
}

// ==========================================================================
// 命令面板（Ctrl / Cmd + K）
// ==========================================================================
function paletteItems(q) {
  const items = [];
  visibleNavItems().forEach(n => items.push({ label: n.label, sub: '页面 · 前往' + n.label, href: n.href, icon: n.icon, tag: 'PAGE' }));
  ((S.overview && S.overview.servers) || []).forEach(s => {
    items.push({ label: s.name, sub: `${s.host} · ${s.online ? '在线 · CPU ' + pct(s.cpu) + ' · 内存 ' + pct(s.mem_pct) : '离线'}`, href: serverHref(s.id), icon: 'server', tag: s.online ? 'ONLINE' : 'OFFLINE' });
  });
  if (S.detail) {
    const tabs = [['overview', '概览'], ['monitor', '监控'], ['services', '服务'], ['containers', '容器'], ['host', '主机'], ['files', '文件'], ['diagnostics', '巡检'], ['logs', '日志'], ['terminal', '终端'], ['audit', '操作记录']];
    tabs.forEach(t => items.push({
      label: `${S.detail.name} · ${t[1]}`, sub: `当前节点 · 打开${t[1]}`, href: serverHref(S.detail.id, t[0]),
      icon: t[0] === 'terminal' ? 'terminal' : t[0] === 'containers' ? 'container' : t[0] === 'files' ? 'folder' : t[0] === 'diagnostics' ? 'cpu' : 'server', tag: 'NODE',
    }));
  }
  items.push({ label: '刷新全部数据', sub: '重新读取服务器总览', action: 'refresh', icon: 'refresh', tag: 'ACTION' });
  items.push({ label: '重新加载当前页', sub: '刷新当前页面内容', action: 'reload', icon: 'refresh', tag: 'ACTION' });
  return fuzzyFilter(items, q, ['label', 'sub', 'tag'], 0.45);
}

function paintPaletteActive(scroll) {
  $$('.palette-item').forEach((el, i) => el.classList.toggle('active', i === S.paletteIndex));
  if (scroll) { const a = $('.palette-item.active'); if (a && a.scrollIntoView) a.scrollIntoView({ block: 'nearest' }); }
}

function renderPaletteDom() {
  const list = $('#palette-list');
  if (!list) return;
  if (S.paletteIndex >= S.paletteItems.length) S.paletteIndex = Math.max(0, S.paletteItems.length - 1);
  if (!S.paletteItems.length) {
    list.innerHTML = `<div class="palette-empty">没有找到匹配的服务器或页面<br><span>试试搜索主机名、IP、书签、告警、任务，或输入「刷新」</span></div>`;
    return;
  }
  list.innerHTML = S.paletteItems.map((it, i) => `<button type="button" class="palette-item ${i === S.paletteIndex ? 'active' : ''}" data-action="palette-pick" data-palette-idx="${i}">
    <span class="pi-ico">${icon(it.icon || 'search', 15)}</span>
    <span class="pi-main"><b>${esc(it.label)}</b><span>${esc(it.sub || '')}</span></span>
    <span class="pi-tag">${esc(it.tag || '')}</span>
  </button>`).join('');
  paintPaletteActive(true);
}

function updatePaletteList(query) {
  S.paletteItems = paletteItems(query);
  const q = String(query || '').trim();
  const seq = ++S.paletteSeq;
  renderPaletteDom();
  if (q.length < 2) return;
  api(`/api/search?q=${encodeURIComponent(q)}`).then(res => {
    if (seq !== S.paletteSeq || !S.paletteOpen) return;
    const seen = new Set(S.paletteItems.map(x => x.href));
    const typeIcon = { server: 'server', service: 'service', bookmark: 'link', incident: 'history', task: 'tasks' };
    (res.results || []).forEach(r => {
      if (seen.has(r.href)) return;
      S.paletteItems.push({ label: r.title, sub: r.sub || r.type, href: r.href, icon: typeIcon[r.type] || 'search', tag: String(r.type || 'API').toUpperCase() });
    });
    renderPaletteDom();
  }).catch(() => {});
}

function openPalette() {
  if (!S.me) return;
  S.paletteOpen = true; S.paletteIndex = 0;
  const root = $('#palette-root'); if (!root) return;
  root.innerHTML = `<div class="palette-mask" data-action="close-palette">
    <div class="palette" role="dialog" aria-modal="true" aria-label="搜索与跳转">
      <div class="palette-top">${icon('search', 16)}<input id="palette-input" type="text" placeholder="搜索服务器、页面、标签或操作…" autocomplete="off" spellcheck="false"><kbd>ESC</kbd></div>
      <div class="palette-list" id="palette-list"></div>
      <div class="palette-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> 选择</span><span><kbd>Enter</kbd> 打开</span><span class="mono">COMMAND PALETTE</span></div>
    </div>
  </div>`;
  const input = $('#palette-input');
  if (input) input.addEventListener('input', () => { S.paletteIndex = 0; updatePaletteList(input.value); });
  updatePaletteList('');
  setTimeout(() => { const el = $('#palette-input'); if (el) el.focus(); }, 30);
}

function closePalette() {
  S.paletteOpen = false;
  const root = $('#palette-root'); if (root) root.innerHTML = '';
}

function runPaletteIndex(idx) {
  const it = S.paletteItems[idx]; if (!it) return;
  closePalette();
  if (it.href) { if (location.hash === it.href) onRoute(); else location.hash = it.href; }
  else if (it.action === 'refresh') { const b = $('[data-action="refresh-all"]'); if (b) b.click(); }
  else if (it.action === 'reload') onRoute();
}

// ==========================================================================
// 全局事件委托
// ==========================================================================
document.addEventListener('click', async ev => {
  const t = ev.target.closest('[data-action]');
  if (!t) return;
  const act = t.dataset.action;

  if (act === 'close-palette') { if (ev.target === t) closePalette(); return; }
  if (act === 'palette-pick') { runPaletteIndex(Number(t.dataset.paletteIdx)); return; }
  if (act === 'open-palette') { openPalette(); return; }
  if (act === 'close-modal') { closeModal(); return; }
  if (act === 'modal-cancel') { closeModal(); return; }
  if (act === 'modal-ok') {
    const r = S._modalResolve; S._modalResolve = null; closeModal(); if (r) r(true); return;
  }
  if (act === 'toggle-sidebar') { $('#sidebar').classList.add('open'); $('#sidebar-mask').hidden = false; return; }
  if (act === 'close-sidebar') { $('#sidebar').classList.remove('open'); $('#sidebar-mask').hidden = true; return; }
  if (act === 'logout') {
    try { await api('/api/logout', { method: 'POST' }); } catch (e) {}
    S.me = null; renderLogin('已安全退出'); return;
  }
  if (act === 'refresh-all') {
    const btn = t; btn.classList.add('spin');
    try {
      S.overview = await api('/api/overview'); S.lastUpdated = Math.floor(Date.now() / 1000);
      updateTopbar();
      if (S.route && S.route.name === 'dashboard') { if (!updateDashboardLive()) { const page = $('#page'); if (page) { page.innerHTML = dashboardHtml(); initDashboard3D(); } } }
      else if (S.route && S.route.name === 'servers') { const y = window.scrollY; $('#page').innerHTML = serversPageHtml(); initServersPage(); window.scrollTo(0, y); }
      else if (S.route && S.route.name === 'server') { await refreshCurrentDetail(); }
      else if (S.route && ['services', 'probes', 'catalog', 'events', 'incidents', 'tasks', 'audit', 'vault'].includes(S.route.name)) { await onRoute(); }
      toast('数据已刷新', 'ok');
    } catch (e) { toast(e.message, 'err'); }
    btn.classList.remove('spin'); return;
  }
  if (act === 'reload-page') {
    S.events = null; S.services = null; S.audit = null; S.vault = null; S.probes = null;
    onRoute(); return;
  }
  if (act === 'srv-filter') { S.srvFilter = t.dataset.filter; $('#page').innerHTML = serversPageHtml(); initServersPage(); return; }
  if (act === 'batch-clear') { S.srvSelected = new Set(); updateBatchBar(); return; }
  if (act === 'batch-refresh') {
    if (!guardOperate()) return;
    const ids = Array.from(S.srvSelected); if (!ids.length) return;
    t.disabled = true; const oldText = t.innerHTML; t.textContent = '刷新中…';
    try {
      const res = await api('/api/batch/refresh', { method: 'POST', body: { server_ids: ids } });
      const lines = res.items.map(x => `${x.online ? '✓' : '✗'} ${x.name} · ${x.online ? '在线' : '离线' + (x.error ? '：' + x.error : '')}`).join('\n');
      outputModal(`批量刷新完成（在线 ${res.ok_count}/${res.total}）`, lines, res.ok_count === res.total);
      await reloadServersOverview();
    } catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'batch-diagnose') {
    if (!guardOperate()) return;
    const ids = Array.from(S.srvSelected); if (!ids.length) return;
    t.disabled = true; const oldText = t.innerHTML; t.textContent = '巡检中…';
    try {
      const res = await api('/api/batch/diagnose', { method: 'POST', body: { server_ids: ids } });
      const lines = res.items.map(x => x.ok
        ? `✓ ${x.name} · 端口 ${x.ports} · 进程 ${x.processes} · 磁盘 ${x.disks}${x.root_disk_pct != null ? ' · 根分区 ' + x.root_disk_pct + '%' : ''}${x.top_proc ? ' · Top 进程 ' + x.top_proc : ''}`
        : `✗ ${x.name} · 巡检失败：${x.error || '未知错误'}`).join('\n');
      outputModal(`批量只读巡检（成功 ${res.ok_count}/${res.total}）`, lines, res.ok_count === res.total);
    } catch (e) { toast(e.message, 'err'); }
    if (t) { t.disabled = false; t.innerHTML = oldText; }
    return;
  }
  if (act === 'batch-units') { if (!guardOperate()) return; openBatchUnitsModal(); return; }
  if (act === 'incident-status') { S.incidentStatus = t.dataset.status || 'all'; const p = $('#page'); if (p) { p.innerHTML = incidentsPageHtml(); } return; }
  if (act === 'incident-kind') { S.incidentKind = t.dataset.kind || ''; const p = $('#page'); if (p) { p.innerHTML = incidentsPageHtml(); } return; }
  if (act === 'catalog-group') { S.catalogGroup = t.dataset.group || ''; refreshCatalogList(); return; }
  if (act === 'task-run') {
    if (!guardOperate()) return;
    const tid = t.dataset.id || '';
    t.disabled = true; const old = t.innerHTML; t.textContent = '执行中…';
    try {
      const res = await api(`/api/tasks/${encodeURIComponent(tid)}/run`, { method: 'POST', body: {} });
      outputModal(`任务结果 · ${res.name || tid}`, `${res.summary || ''}${res.detail ? '\n\n' + res.detail : ''}`, !!res.ok);
      try {
        S.tasks = await api('/api/tasks');
        if (S.route && S.route.name === 'tasks') { $('#page').innerHTML = tasksPageHtml(); }
      } catch (e2) {}
    } catch (e) { toast(e.message, 'err'); t.disabled = false; t.innerHTML = old; }
    return;
  }
  if (act === 'task-run-show') {
    const id = Number(t.dataset.id);
    const r = ((S.tasks && S.tasks.runs) || []).find(x => x.id === id);
    if (r) outputModal(`任务输出 · ${r.name || r.task_id}`, `${r.summary || ''}${r.detail ? '\n\n' + r.detail : ''}`, !!r.ok);
    return;
  }
  if (act === 'metric-range') {
    S.metricHours = Number(t.dataset.range) || 1;
    $$('.filter-chip[data-action="metric-range"]').forEach(b => b.classList.toggle('active', b === t));
    if (S.detail) loadMonitorChart(S.detail, S.metricHours);
    return;
  }
  if (act === 'refresh-server') {
    if (!guardOperate()) return;
    const btn = t; btn.classList.add('spin');
    try {
      const d = await api(`/api/servers/${encodeURIComponent(S.route.id)}/refresh`, { method: 'POST', body: {} });
      S.detail = d;
      await rerenderDetail();
      toast('已重新采集这台服务器的数据', 'ok');
    } catch (e) { toast(e.message, 'err'); }
    btn.classList.remove('spin'); return;
  }
  if (act === 'event-filter') {
    S.eventFilter = t.dataset.level || '';
    try { S.events = await api('/api/events' + (S.eventFilter ? '?level=' + S.eventFilter : '')); $('#page').innerHTML = eventsPageHtml(); } catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'unit-action') {
    if (!guardOperate()) return;
    const sid = t.dataset.server, unit = t.dataset.unit, scope = t.dataset.scope, action = t.dataset.act;
    const actName = { restart: '重启', start: '启动', stop: '停止' }[action] || action;
    const d = S.detail;
    const ok = await confirmDialog({
      title: `确认${actName}服务？`,
      message: `将在 <b>${esc(d ? d.name : sid)}</b> 上执行 <span class="mono">systemctl ${scope === 'user' ? '--user ' : ''}${action} ${esc(unit)}</span>，操作会记录到审计日志。`,
      okText: `确认${actName}`,
      danger: action === 'stop',
    });
    if (!ok) return;
    try {
      const res = await api(`/api/servers/${encodeURIComponent(sid)}/units/action`, { method: 'POST', body: { unit, scope, action } });
      outputModal(`${actName} · ${unit}`, res.output || (res.ok ? '执行成功，当前状态：' + res.state : '执行失败'), res.ok);
      await refreshCurrentDetail();
    } catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'quick-run') {
    if (!guardOperate() || !S.detail) return;
    const idx = Number(t.dataset.index);
    const qc = (S.detail.quick_commands || [])[idx];
    if (!qc) return;
    t.disabled = true;
    try {
      const res = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/run`, { method: 'POST', body: { index: idx } });
      outputModal(`快捷命令 · ${qc.label}`, res.output || '（无输出）', res.ok);
    } catch (e) { toast(e.message, 'err'); }
    t.disabled = false;
    return;
  }
  if (act === 'term-reconnect') {
    if (S.terminal && S.terminal.reconnect) S.terminal.reconnect();
    return;
  }
  if (act === 'term-clear') {
    if (S.terminal && S.terminal.term) S.terminal.term.clear();
    return;
  }
  if (act === 'file-open') {
    if (!S.detail || !S.detail.id) return;
    const path = t.dataset.path || '/';
    if (t.dataset.dir === '1') loadFiles(S.detail, path);
    else openFilePreview(S.detail, path);
    return;
  }
  if (act === 'file-up') {
    if (!S.detail || S.filePath === '/') return;
    const parts = S.filePath.split('/').filter(Boolean); parts.pop();
    loadFiles(S.detail, '/' + parts.join('/'));
    return;
  }
  if (act === 'file-refresh') { if (S.detail) loadFiles(S.detail, S.filePath); return; }
  if (act === 'diag-refresh') { if (S.detail) loadDiagnostics(S.detail, false); return; }
  if (act === 'notify-retry') {
    if (!guardOperate()) return;
    t.disabled = true;
    try {
      const res = await api(`/api/notifications/logs/${Number(t.dataset.id)}/retry`, { method: 'POST', body: {} });
      toast(res.ok ? '通知已重新发送' : '重试失败：' + (res.detail || ''), res.ok ? 'ok' : 'err');
      const nt = await api('/api/notifications'); S.notifyLogs = nt.logs || [];
      if (S.route && S.route.name === 'settings') { $('#page').innerHTML = settingsPageHtml(); initSettingsPage(); }
    } catch (e) { toast(e.message, 'err'); t.disabled = false; }
    return;
  }
  if (act === 'notify-template-preview') {
    const h = (S.notifications || []).find(x => x.id === t.dataset.id);
    if (!h) return;
    try {
      const res = await api('/api/notifications/template-preview', { method: 'POST', body: { title_template: h.title_template || '', body_template: h.body_template || '' } });
      outputModal(`模板预览 · ${h.id}`, `标题：${res.title}

${res.body}`, true);
    } catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'silence-del') {
    if (!guardOperate()) return;
    try { await api(`/api/silences/${Number(t.dataset.id)}`, { method: 'DELETE' }); toast('已解除静默', 'ok'); const nt = await api('/api/notifications'); S.silences = nt.silences || []; if (S.route && S.route.name === 'settings') { $('#page').innerHTML = settingsPageHtml(); initSettingsPage(); } }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'notify-test') {
    if (!guardOperate()) return;
    const id = t.dataset.id || '';
    t.disabled = true;
    try {
      const res = await api(`/api/notifications/${encodeURIComponent(id)}/test`, { method: 'POST', body: {} });
      toast(`测试通知已发送（${res.detail || '成功'}）`, 'ok');
    } catch (e) { toast(e.message, 'err'); }
    t.disabled = false;
    return;
  }
  if (act === 'tool-sub') {
    S.toolSub = t.dataset.sub || 'files'; S.toolData = null;
    if (S.toolSub === 'files') S.toolFilePath = '';
    await renderToolboxPage(() => true); return;
  }
  if (act === 'tool-refresh') { if (S.route && S.route.name === 'toolbox') await renderToolboxPage(() => true); return; }
  if (act === 'tool-fs-mkdir' || act === 'tool-fs-write') {
    if (!guardOperate() || !S.toolServerId) return;
    const name = ($('#tool-file-name') && $('#tool-file-name').value || '').trim();
    if (!name) { toast('请输入名称', 'err'); return; }
    const root = (S.toolRoots && S.toolRoots.file_roots && S.toolRoots.file_roots[0]) || '';
    const rel = ((S.toolFilePath || '').replace(/^\/+/, '') + '/' + name).replace(/^\/+/, '');
    if (act === 'tool-fs-mkdir') {
      try { await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/fs/mkdir`, { method: 'POST', body: { root, path: rel } }); toast('目录已创建', 'ok'); await loadToolSub(true); }
      catch (e) { toast(e.message, 'err'); }
      return;
    }
    openModal({ title: `写入文件 · ${name}`, wide: true, html: `<form id="tool-write-form" class="set-form"><div class="field"><label>文件内容（最多 1MB）</label><textarea id="tool-write-content" class="inp mono" rows="10"></textarea></div></form>`, foot: `<button class="btn" data-action="close-modal">取消</button><button class="btn primary" type="submit" form="tool-write-form" id="tool-write-submit">保存文件</button>` });
    const f = $('#tool-write-form'); if (!f) return;
    f.addEventListener('submit', async ev => {
      ev.preventDefault(); const btn = $('#tool-write-submit'); if (btn) btn.disabled = true;
      try { await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/fs/write`, { method: 'POST', body: { root, path: rel, content: $('#tool-write-content').value } }); closeModal(); toast('文件已写入', 'ok'); await loadToolSub(true); }
      catch (e) { toast(e.message, 'err'); if (btn) btn.disabled = false; }
    });
    return;
  }
  if (act === 'tool-fs-del') {
    if (!guardOperate() || !S.toolServerId) return;
    const name = t.dataset.name || '', rel = t.dataset.path || '', root = (S.toolRoots && S.toolRoots.file_roots && S.toolRoots.file_roots[0]) || '';
    const confirm = window.prompt(`将删除 ${rel}，输入文件名或 DELETE 确认：`); if (confirm === null) return;
    try { await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/fs/delete`, { method: 'POST', body: { root, path: rel, confirm } }); toast('已删除', 'ok'); await loadToolSub(true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'tool-fs-search') {
    if (!S.toolServerId) return;
    const q = ($('#tool-search-q') && $('#tool-search-q').value || '').trim(), root = (S.toolRoots && S.toolRoots.file_roots && S.toolRoots.file_roots[0]) || '', box = $('#tool-search-box');
    try { const r = await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/fs/search?root=${encodeURIComponent(root)}&path=${encodeURIComponent(S.toolFilePath || '.')}&q=${encodeURIComponent(q)}`); if (box) box.innerHTML = `<pre class="output-block" style="max-height:220px;overflow:auto">${esc((r.matches || []).join('\n') || '没有匹配')}</pre>`; }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'tool-site-save') {
    if (!guardOperate() || !S.toolServerId) return;
    const name = ($('#site-name') && $('#site-name').value || '').trim(), content = ($('#site-content') && $('#site-content').value || ''), root = ($('#site-root') && $('#site-root').value || '').trim();
    if (!name || !content.trim()) { toast('请填写站点名与配置内容', 'err'); return; }
    t.disabled = true;
    try { await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/sites/save`, { method: 'POST', body: { root, name, content, reload: false } }); toast('站点配置已保存并通过校验', 'ok'); await loadToolSub(true); }
    catch (e) { toast(e.message, 'err'); }
    t.disabled = false; return;
  }
  if (act === 'tool-site-del') {
    if (!guardOperate() || !S.toolServerId) return;
    const name = t.dataset.name || '', root = t.dataset.root || '';
    const confirm = window.prompt(`将删除站点配置 ${name}，输入站点名确认：`); if (confirm === null) return;
    try { await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/sites/delete`, { method: 'POST', body: { root, name, confirm } }); toast('站点配置已删除', 'ok'); await loadToolSub(true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'tool-ssl-upload') {
    if (!guardOperate() || !S.toolServerId) return;
    const body = { root: '', name: ($('#ssl-name') && $('#ssl-name').value || '').trim(), cert: ($('#ssl-cert') && $('#ssl-cert').value || ''), key: ($('#ssl-key') && $('#ssl-key').value || '') };
    if (!body.name || !body.cert || !body.key) { toast('请填写名称、证书与私钥', 'err'); return; }
    try { const r = await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/ssl/upload`, { method: 'POST', body }); outputModal('SSL 证书已保存', r.output || r.cert_path, true); await loadToolSub(true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'tool-ssl-issue' || act === 'tool-ssl-issue-run') {
    if (!guardOperate() || !S.toolServerId) return;
    const domain = ($('#ssl-domain') && $('#ssl-domain').value || '').trim(), email = ($('#ssl-email') && $('#ssl-email').value || '').trim(), webroot = ($('#ssl-webroot') && $('#ssl-webroot').value || '/var/www/certbot').trim();
    if (!domain) { toast('请输入域名', 'err'); return; }
    const dry = act === 'tool-ssl-issue';
    if (!dry) { const ok = await confirmDialog({ title: `执行 ACME 申请 ${domain}？`, message: '将调用目标机上的 acme.sh 申请证书（需要已安装并配置 acme.sh 与 webroot）。', okText: '执行申请' }); if (!ok) return; }
    try { const r = await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/ssl/issue`, { method: 'POST', body: { domain, email, webroot, dry_run: dry } }); outputModal(dry ? 'ACME 命令预览' : 'ACME 申请结果', (r.command || '') + '\n' + (r.output || ''), true); if (!dry) await loadToolSub(true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'tool-db-backup') {
    if (!guardOperate() || !S.toolServerId) return;
    const kind = ($('#db-kind') && $('#db-kind').value) || 'mysql', database = ($('#db-name') && $('#db-name').value || '').trim(), container = ($('#db-container') && $('#db-container').value || '').trim(), username = ($('#db-username') && $('#db-username').value || '').trim(), password = ($('#db-password') && $('#db-password').value || ''), vid = ($('#db-vault') && $('#db-vault').value) ? Number($('#db-vault').value) : null;
    t.disabled = true;
    try { const r = await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/db/backup`, { method: 'POST', body: { kind, database, container, username, password, vault_id: vid } }); outputModal('数据库备份', `${r.name}（${r.size || '?'}）`, true); await loadToolSub(true); }
    catch (e) { toast(e.message, 'err'); }
    t.disabled = false; return;
  }
  if (act === 'tool-db-restore') {
    if (!guardOperate() || !S.toolServerId) return;
    const filename = t.dataset.name || '';
    const kind = (($('#db-kind') && $('#db-kind').value) || (filename.startsWith('postgresql') ? 'postgresql' : filename.startsWith('redis') ? 'redis' : 'mysql'));
    const database = ($('#db-name') && $('#db-name').value || '').trim();
    if (!database) { toast('请先在左侧填写要恢复到的数据库名', 'err'); return; }
    const confirm = window.prompt(`恢复 ${filename} 到数据库 ${database} 会先自动备份当前库；输入库名确认：`); if (confirm === null) return;
    try { const r = await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/db/restore`, { method: 'POST', body: { kind, database, filename, container: ($('#db-container') && $('#db-container').value || '').trim(), username: ($('#db-username') && $('#db-username').value || '').trim(), password: ($('#db-password') && $('#db-password').value || ''), vault_id: ($('#db-vault') && $('#db-vault').value) ? Number($('#db-vault').value) : null, confirm } }); outputModal('数据库恢复完成', '恢复前备份：' + (r.pre_backup || '—') + '\n' + (r.output || ''), true); await loadToolSub(true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'tool-db-prune') {
    if (!guardOperate() || !S.toolServerId) return;
    const ok = await confirmDialog({ title: '清理 14 天前的备份？', message: '将删除受管备份目录中超过 14 天的 .sql.gz / .rdb / .tar.gz 文件。', okText: '清理', danger: true }); if (!ok) return;
    try { const r = await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/db/prune`, { method: 'POST', body: { days: 14 } }); outputModal('清理过期备份', `已删除 ${r.count} 个文件`, true); await loadToolSub(true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'tool-remote-upload') {
    if (!guardOperate() || !S.toolServerId) return;
    const latest = (S.toolData && S.toolData.backups && S.toolData.backups[0]) || null;
    if (!latest) { toast('请先在「数据库备份」页生成至少一个备份', 'err'); return; }
    try { const r = await api(`/api/servers/${encodeURIComponent(S.toolServerId)}/panel/remote/upload`, { method: 'POST', body: { filename: latest.name, target_id: t.dataset.target || '' } }); outputModal('远程备份上传', `${r.file} → ${r.dest}\n${r.output || ''}`, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'tool-copy-tpl') {
    const tpl = ((S.toolData && S.toolData.templates) || []).find(x => x.id === t.dataset.id);
    if (!tpl) return; const ok = await copyText(tpl.yaml); toast(ok ? '已复制 YAML' : '复制失败', ok ? 'ok' : 'err'); return;
  }
  if (act === 'host-sub') {
    S.hostSub = t.dataset.sub || 'firewall'; S.hostData = null; reloadHostTab(); return;
  }
  if (act === 'host-refresh') { if (S.detail) loadHostSub(S.detail, false); return; }
  if (act === 'fw-preview' || act === 'fw-apply') {
    if (!guardOperate() || !S.detail) return;
    const body = { action: ($('#fw-action') && $('#fw-action').value) || 'allow', port: ($('#fw-port') && $('#fw-port').value || '').trim(), proto: ($('#fw-proto') && $('#fw-proto').value) || 'tcp', source: ($('#fw-source') && $('#fw-source').value || '').trim(), confirm: '' };
    const box = $('#fw-preview-box');
    if (act === 'fw-preview') {
      try { const r = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/host/firewall/preview`, { method: 'POST', body }); if (box) box.innerHTML = `<div class="output-block" style="margin-bottom:8px">将执行：<span class="mono">${esc(r.command)}</span>（后端 ${esc(r.backend)}）</div>`; }
      catch (e) { toast(e.message, 'err'); }
      return;
    }
    const confirm = window.prompt('将变更防火墙白名单，输入确认词 APPLY：'); if (confirm === null) return;
    body.confirm = confirm;
    t.disabled = true;
    try { const r = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/host/firewall/apply`, { method: 'POST', body }); outputModal('防火墙白名单变更', (r.ok ? '已执行：' : '执行失败：') + r.command + '\n' + (r.output || ''), !!r.ok); await loadHostSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    t.disabled = false; return;
  }
  if (act === 'fw-rollback') {
    if (!guardOperate() || !S.detail) return;
    const confirm = window.prompt('输入确认词 APPLY 回滚最近一次防火墙白名单变更：'); if (confirm === null) return;
    try { const r = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/host/firewall/rollback`, { method: 'POST', body: { confirm } }); outputModal('防火墙回滚', (r.ok ? '已回滚：' : '回滚失败：') + (r.reverted ? r.reverted.inverse : '') + '\n' + (r.output || ''), !!r.ok); await loadHostSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'smart-test') {
    if (!guardOperate() || !S.detail) return;
    const device = ($('#smart-device') && $('#smart-device').value) || '';
    const confirm = window.prompt(`将触发 ${device} 短自检，输入确认词 TEST（仅管理员）：`); if (confirm === null) return;
    try { const r = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/host/smart/test`, { method: 'POST', body: { device, confirm } }); outputModal('SMART 短自检', r.output || '已提交', !!r.ok); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'key-add') {
    if (!guardOperate() || !S.detail) return;
    const username = ($('#key-user') && $('#key-user').value || '').trim(), public_key = ($('#key-pub') && $('#key-pub').value || '').trim();
    if (!username || !public_key) { toast('请填写用户名与公钥', 'err'); return; }
    const confirm = window.prompt('将向该用户 authorized_keys 追加公钥（旧文件自动备份），输入确认词 ADDKEY：'); if (confirm === null) return;
    try { const r = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/host/keys/add`, { method: 'POST', body: { username, public_key, confirm } }); outputModal('添加 SSH 公钥', r.output || '已添加', true); await loadHostSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'key-remove') {
    if (!guardOperate() || !S.detail) return;
    const username = ($('#key-rm-user') && $('#key-rm-user').value || '').trim(), index = ($('#key-rm-index') && $('#key-rm-index').value || '').trim();
    if (!username || !index) { toast('请填写用户名与行号', 'err'); return; }
    const confirm = window.prompt('将删除指定行号的公钥（旧文件自动备份），输入确认词 DELKEY：'); if (confirm === null) return;
    try { const r = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/host/keys/remove`, { method: 'POST', body: { username, index, confirm } }); outputModal('删除 SSH 公钥', r.output || '已删除', true); await loadHostSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'pkg-search') {
    if (!S.detail) return;
    const q = ($('#pkg-search') && $('#pkg-search').value || '').trim();
    try { const d = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/host/packages?q=${encodeURIComponent(q)}`); S.hostData = d; renderHostSub('packages', d); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'pkg-upgrade' || act === 'pkg-upgrade-all') {
    if (!guardOperate() || !S.detail) return;
    const all = act === 'pkg-upgrade-all', name = t.dataset.name || '';
    const confirm = window.prompt(all ? '将执行全量系统升级，输入确认词 UPGRADE（建议先做快照）：' : `将升级软件包 ${name}，输入确认词 UPGRADE：`); if (confirm === null) return;
    t.disabled = true;
    try { const r = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/host/packages/upgrade`, { method: 'POST', body: { name, all, security_only: false, confirm } }); outputModal(all ? '全量软件包升级' : `升级软件包 · ${name}`, r.output || '完成', true); await loadHostSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    t.disabled = false; return;
  }
  if (act === 'ctr-sub') {
    S.ctrSub = t.dataset.sub || 'containers';
    S.ctrSubData = null;
    reloadContainersTab();
    return;
  }
  if (act === 'ctr-refresh') { if (S.detail) { if ((S.ctrSub || 'containers') === 'containers') loadContainers(S.detail, false); else loadCtrSub(S.detail, false); } return; }
  if (act === 'img-pull') {
    if (!guardOperate() || !S.detail) return;
    const ref = ($('#img-pull-ref') && $('#img-pull-ref').value || '').trim();
    if (!ref) { toast('请输入镜像名称', 'err'); return; }
    t.disabled = true;
    try { toast(`正在拉取 ${ref}…`, 'ok'); const res = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/images/pull`, { method: 'POST', body: { ref } }); outputModal(`镜像拉取 · ${ref}`, res.output || '拉取完成', true); await loadCtrSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    t.disabled = false;
    return;
  }
  if (act === 'img-remove') {
    if (!guardOperate() || !S.detail) return;
    const ref = t.dataset.ref || '';
    const ok = await confirmDialog({ title: '删除镜像？', message: `将删除镜像 <span class="mono">${esc(ref)}</span>；如被容器占用且未强制删除可能失败。`, okText: '删除镜像', danger: true });
    if (!ok) return;
    try { await api(`/api/servers/${encodeURIComponent(S.detail.id)}/images/remove`, { method: 'POST', body: { ref, force: false } }); toast('镜像已删除', 'ok'); await loadCtrSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'img-prune') {
    if (!guardOperate() || !S.detail) return;
    const confirm = window.prompt('输入确认词 PRUNE 清理悬空镜像：'); if (confirm === null) return;
    try { const res = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/images/prune`, { method: 'POST', body: { all: false, confirm } }); outputModal('清理悬空镜像', res.output || '完成', true); await loadCtrSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'img-inspect') {
    if (!S.detail) return;
    try { const d = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/images/inspect?ref=${encodeURIComponent(t.dataset.ref || '')}`); outputModal(`镜像详情 · ${d.id.slice(0, 19)}`, `仓库标签：${(d.repo_tags || []).join('\n') || '—'}
摘要：${(d.repo_digests || []).join('\n') || '—'}
架构：${d.architecture || '—'} / ${d.os || '—'}
大小：${(d.size / 1048576).toFixed(1)} MB
创建：${d.created || '—'}
环境变量键：${(d.env_keys || []).join(', ') || '—'}`, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'img-updates') {
    if (!S.detail) return;
    const box = $('#img-updates-box'); if (box) box.innerHTML = '<div class="mini-empty">正在对比 registry 摘要…</div>';
    try { const d = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/images/updates`); if (box) box.innerHTML = !d.available ? `<div class="mini-empty">${esc(d.reason || '检测不可用')}</div>` : (d.items && d.items.length ? `<div class="update-list">${d.items.map(x => `<div class="update-row"><span class="pill ${x.status === 'update' ? 'warn' : x.status === 'current' ? 'ok' : 'neutral'}">${{ update: '可更新', current: '最新', unknown: '未知' }[x.status] || x.status}</span><b class="mono">${esc(x.ref)}</b>${x.error ? `<span class="chip">${esc(truncate(x.error, 40))}</span>` : ''}</div>`).join('')}</div>` : '<div class="mini-empty">没有可对比的镜像</div>'); }
    catch (e) { if (box) box.innerHTML = `<div class="mini-empty">${esc(e.message)}</div>`; }
    return;
  }
  if (act === 'vol-create') {
    if (!guardOperate() || !S.detail) return;
    const name = ($('#vol-name') && $('#vol-name').value || '').trim(), driver = ($('#vol-driver') && $('#vol-driver').value || 'local').trim();
    if (!name) { toast('请输入数据卷名称', 'err'); return; }
    try { await api(`/api/servers/${encodeURIComponent(S.detail.id)}/volumes/create`, { method: 'POST', body: { name, driver } }); toast('数据卷已创建', 'ok'); await loadCtrSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'vol-remove') {
    if (!guardOperate() || !S.detail) return;
    const name = t.dataset.name || '';
    const confirm = window.prompt(`将删除数据卷 ${name}，输入卷名确认：`); if (confirm === null) return;
    try { await api(`/api/servers/${encodeURIComponent(S.detail.id)}/volumes/remove`, { method: 'POST', body: { name, confirm } }); toast('数据卷已删除', 'ok'); await loadCtrSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'vol-prune') {
    if (!guardOperate() || !S.detail) return;
    const confirm = window.prompt('输入确认词 PRUNE 清理未使用卷：'); if (confirm === null) return;
    try { const res = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/volumes/prune`, { method: 'POST', body: { confirm } }); outputModal('清理数据卷', res.output || '完成', true); await loadCtrSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'vol-inspect') {
    if (!S.detail) return;
    try { const d = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/volumes/inspect?name=${encodeURIComponent(t.dataset.name || '')}`); outputModal(`数据卷 · ${d.name}`, `驱动：${d.driver}
范围：${d.scope}
挂载点：${d.mountpoint}
创建：${d.created}`, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'net-create') {
    if (!guardOperate() || !S.detail) return;
    const name = ($('#net-name') && $('#net-name').value || '').trim(), driver = ($('#net-driver') && $('#net-driver').value || 'bridge').trim();
    if (!name) { toast('请输入网络名称', 'err'); return; }
    try { await api(`/api/servers/${encodeURIComponent(S.detail.id)}/networks/create`, { method: 'POST', body: { name, driver } }); toast('网络已创建', 'ok'); await loadCtrSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'net-remove') {
    if (!guardOperate() || !S.detail) return;
    const name = t.dataset.name || '';
    const confirm = window.prompt(`将删除网络 ${name}，输入网络名确认：`); if (confirm === null) return;
    try { await api(`/api/servers/${encodeURIComponent(S.detail.id)}/networks/remove`, { method: 'POST', body: { name, confirm } }); toast('网络已删除', 'ok'); await loadCtrSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'net-inspect') {
    if (!S.detail) return;
    try { const d = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/networks/inspect?name=${encodeURIComponent(t.dataset.name || '')}`); outputModal(`网络 · ${d.name}`, `驱动：${d.driver}
子网：${d.subnet || '—'}
网关：${d.gateway || '—'}
内部：${d.internal ? '是' : '否'}
容器：${(d.containers || []).map(x => `${x.name} (${x.ipv4})`).join('、') || '—'}`, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'compose-deploy') {
    if (!guardOperate() || !S.detail) return;
    const stack = ($('#cp-stack') && $('#cp-stack').value || '').trim(), yaml = ($('#cp-yaml') && $('#cp-yaml').value || ''), env = ($('#cp-env') && $('#cp-env').value || ''), root = ($('#cp-root') && $('#cp-root').value || '').trim();
    if (!stack || !yaml.trim()) { toast('请填写栈名与 compose YAML', 'err'); return; }
    const ok = await confirmDialog({ title: `部署 Compose 栈 ${stack}？`, message: '将在受管目录写入新版本、校验并执行 <span class="mono">docker compose up -d</span>；失败会自动回滚上一版文件。', okText: '校验并部署' });
    if (!ok) return;
    t.disabled = true;
    try { toast('正在校验并部署…', 'ok'); const res = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/compose/deploy`, { method: 'POST', body: { root, stack, yaml, env, action: 'up' } }); outputModal(`Compose 部署 · ${stack}`, res.output || '部署完成', true); await loadCtrSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    t.disabled = false;
    return;
  }
  if (act === 'compose-action') {
    if (!guardOperate() || !S.detail) return;
    const stack = t.dataset.stack || '', root = t.dataset.root || '', action = t.dataset.act || '';
    const label = { restart: '重启', rollback: '回滚上一版', down: '停止并移除', pull: '拉取最新镜像' }[action] || action;
    const ok = await confirmDialog({ title: `${label} Compose 栈 ${stack}？`, message: `将在 <b>${esc(S.detail.name)}</b> 上对栈 <span class="mono">${esc(stack)}</span> 执行 <span class="mono">${esc(action)}</span>，并写入部署历史与审计。`, okText: label, danger: action === 'down' || action === 'rollback' });
    if (!ok) return;
    t.disabled = true;
    try { const res = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/compose/action`, { method: 'POST', body: { root, stack, action } }); outputModal(`Compose ${label} · ${stack}`, res.output || '完成', true); await loadCtrSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    t.disabled = false;
    return;
  }
  if (act === 'compose-git') {
    if (!guardOperate() || !S.detail) return;
    const stack = ($('#git-stack') && $('#git-stack').value || '').trim(), repo_url = ($('#git-repo') && $('#git-repo').value || '').trim(), branch = ($('#git-branch') && $('#git-branch').value || 'main').trim(), subdir = ($('#git-subdir') && $('#git-subdir').value || '').trim(), root = ($('#git-root') && $('#git-root').value || '').trim();
    if (!stack || !repo_url) { toast('请填写栈名与仓库地址', 'err'); return; }
    const ok = await confirmDialog({ title: `Git 源部署 ${stack}？`, message: `将拉取 <span class="mono">${esc(repo_url)}</span>（${esc(branch)}）到受管目录并执行 compose up；部署记录写入历史。`, okText: '拉取并部署' });
    if (!ok) return;
    t.disabled = true;
    try { const res = await api(`/api/servers/${encodeURIComponent(S.detail.id)}/compose/git`, { method: 'POST', body: { root, stack, repo_url, branch, subdir } }); outputModal(`Git 源部署 · ${stack}${res.commit ? ' @ ' + res.commit : ''}`, res.output || '部署完成', true); await loadCtrSub(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    t.disabled = false;
    return;
  }
  if (act === 'ctr-create') {
    if (!guardOperate() || !S.detail) return;
    openModal({ title: `创建容器 · ${S.detail.name}`, wide: true, html: `<form id="ctr-create-form" class="set-form">
      <div class="form-row"><div class="field"><label for="cc-image">镜像 *</label><input id="cc-image" placeholder="nginx:latest" required></div><div class="field"><label for="cc-name">容器名 *</label><input id="cc-name" placeholder="web" required></div></div>
      <div class="form-row"><div class="field"><label for="cc-ports">端口映射（逗号分隔，如 8080:80,8443:443）</label><input id="cc-ports" placeholder="8080:80"></div><div class="field"><label for="cc-network">网络（可选）</label><input id="cc-network" placeholder="bridge"></div></div>
      <div class="field"><label for="cc-env">环境变量（每行 KEY=VALUE，值仅写入容器不落日志）</label><textarea id="cc-env" rows="3" class="mono" placeholder="TZ=Asia/Shanghai"></textarea></div>
      <div class="field"><label for="cc-volumes">挂载卷（逗号分隔，如 /data/web:/usr/share/nginx/html:ro）</label><input id="cc-volumes" placeholder="/data/web:/data:ro"></div>
      <div class="form-row"><div class="field"><label for="cc-restart">重启策略</label><select id="cc-restart"><option value="unless-stopped" selected>unless-stopped</option><option value="always">always</option><option value="on-failure:5">on-failure:5</option><option value="no">no</option></select></div><div class="field"><label for="cc-cpus">CPU 限制（可选）</label><input id="cc-cpus" type="number" step="0.01" min="0.01" placeholder="1.0"></div><div class="field"><label for="cc-mem">内存 MB（可选）</label><input id="cc-mem" type="number" min="16" placeholder="512"></div></div>
      <div class="field"><label for="cc-health">健康检查命令（可选）</label><input id="cc-health" placeholder="curl -fsS http://127.0.0.1/ || exit 1"></div>
    </form>`, foot: `<button class="btn" data-action="close-modal">取消</button><button class="btn primary" type="submit" form="ctr-create-form" id="cc-submit">创建并启动</button>` });
    const f = $('#ctr-create-form'); if (!f) return;
    f.addEventListener('submit', async ev => {
      ev.preventDefault(); const btn = $('#cc-submit'); if (btn) btn.disabled = true;
      const parseEnv = txt => { const out = {}; String(txt || '').split(/\r?\n/).forEach(line => { const i = line.indexOf('='); if (i > 0) out[line.slice(0, i).trim()] = line.slice(i + 1); }); return out; };
      const env = parseEnv($('#cc-env').value);
      const body = { image: $('#cc-image').value.trim(), name: $('#cc-name').value.trim(), ports: $('#cc-ports').value.split(',').map(x => x.trim()).filter(Boolean), env, vault_env: {}, volumes: $('#cc-volumes').value.split(',').map(x => x.trim()).filter(Boolean), network: $('#cc-network').value.trim(), restart: $('#cc-restart').value, cpus: $('#cc-cpus').value ? Number($('#cc-cpus').value) : null, memory_mb: $('#cc-mem').value ? Number($('#cc-mem').value) : null, labels: {}, health_cmd: $('#cc-health').value.trim() };
      try { await api(`/api/servers/${encodeURIComponent(S.detail.id)}/containers/create`, { method: 'POST', body }); closeModal(); toast('容器已创建并启动', 'ok'); await loadContainers(S.detail, true); }
      catch (e) { toast(e.message, 'err'); if (btn) btn.disabled = false; }
    });
    return;
  }
  if (act === 'ctr-lifecycle') {
    if (!guardOperate() || !S.detail) return;
    const cid = t.dataset.cid || '', cname = t.dataset.name || cid, op = t.dataset.act || '';
    const label = { pause: '暂停', unpause: '恢复', kill: '终止进程', remove: '删除' }[op] || op;
    let confirm = '';
    if (op === 'remove') { const v = window.prompt(`将删除容器 ${cname}，输入 REMOVE 确认：`); if (v === null) return; confirm = v; }
    else { const ok = await confirmDialog({ title: `确认${label}容器？`, message: `将在 <b>${esc(S.detail.name)}</b> 上对容器 <span class="mono">${esc(cname)}</span> 执行 ${esc(label)}。`, okText: `确认${label}`, danger: true }); if (!ok) return; }
    try { await api(`/api/servers/${encodeURIComponent(S.detail.id)}/containers/${encodeURIComponent(cid)}/lifecycle`, { method: 'POST', body: { action: op, force: false, confirm } }); toast(`容器已${label}`, 'ok'); await loadContainers(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'ctr-rename') {
    if (!guardOperate() || !S.detail) return;
    const cid = t.dataset.cid || '', old = t.dataset.name || cid;
    const name = window.prompt('新容器名：', old); if (!name || name.trim() === old) return;
    try { await api(`/api/servers/${encodeURIComponent(S.detail.id)}/containers/${encodeURIComponent(cid)}/rename`, { method: 'POST', body: { name: name.trim() } }); toast('容器已重命名', 'ok'); await loadContainers(S.detail, true); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'ctr-update') {
    if (!guardOperate() || !S.detail) return;
    const cid = t.dataset.cid || '', cname = t.dataset.name || cid;
    openModal({ title: `更新资源限制 · ${cname}`, html: `<form id="ctr-update-form" class="set-form"><div class="form-row"><div class="field"><label for="cu-cpus">CPU 限制（留空不修改）</label><input id="cu-cpus" type="number" step="0.01" min="0.01" placeholder="1.0"></div><div class="field"><label for="cu-mem">内存 MB（留空不修改）</label><input id="cu-mem" type="number" min="16" placeholder="512"></div></div><div class="form-row"><div class="field"><label for="cu-restart">重启策略（留空不修改）</label><select id="cu-restart"><option value="">不修改</option><option value="no">no</option><option value="always">always</option><option value="unless-stopped">unless-stopped</option><option value="on-failure:5">on-failure:5</option></select></div><div class="field"><label for="cu-pids">PIDs 限制（可选）</label><input id="cu-pids" type="number" min="1" placeholder="256"></div></div></form>`, foot: `<button class="btn" data-action="close-modal">取消</button><button class="btn primary" type="submit" form="ctr-update-form" id="cu-submit">更新限制</button>` });
    const f = $('#ctr-update-form'); if (!f) return;
    f.addEventListener('submit', async ev => {
      ev.preventDefault(); const btn = $('#cu-submit'); if (btn) btn.disabled = true;
      const body = { cpus: $('#cu-cpus').value ? Number($('#cu-cpus').value) : null, memory_mb: $('#cu-mem').value ? Number($('#cu-mem').value) : null, restart_policy: $('#cu-restart').value, pids_limit: $('#cu-pids').value ? Number($('#cu-pids').value) : null };
      try { await api(`/api/servers/${encodeURIComponent(S.detail.id)}/containers/${encodeURIComponent(cid)}/update`, { method: 'POST', body }); closeModal(); toast('容器资源限制已更新', 'ok'); await loadContainers(S.detail, true); }
      catch (e) { toast(e.message, 'err'); if (btn) btn.disabled = false; }
    });
    return;
  }
  if (act === 'ctr-action') {
    if (!guardOperate() || !S.detail) return;
    const sid = S.detail.id, cid = t.dataset.cid || '', cname = t.dataset.name || cid, action = t.dataset.act;
    const actName = { restart: '重启', start: '启动', stop: '停止' }[action] || action;
    const ok = await confirmDialog({
      title: `确认${actName}容器？`,
      message: `将在 <b>${esc(S.detail.name)}</b> 上执行 <span class="mono">docker ${esc(action)} ${esc(cid)}</span>（${esc(cname)}），操作会记入审计日志。`,
      okText: `确认${actName}`, danger: action === 'stop',
    });
    if (!ok) return;
    t.disabled = true;
    try {
      await api(`/api/servers/${encodeURIComponent(sid)}/containers/${encodeURIComponent(cid)}/action`, { method: 'POST', body: { action } });
      toast(`容器已${actName}`, 'ok');
      await loadContainers(S.detail, true);
    } catch (e) { toast(e.message, 'err'); }
    t.disabled = false;
    return;
  }
  if (act === 'ctr-logs') {
    if (!S.detail) return;
    openContainerLogsModal(t.dataset.cid || '', t.dataset.name || t.dataset.cid || '');
    return;
  }
  if (act === 'ctr-inspect') { openContainerInspectModal(t.dataset.cid || '', t.dataset.name || t.dataset.cid || ''); return; }
  if (act === 'ctr-exec') { if (!guardOperate()) return; openContainerExecModal(t.dataset.cid || '', t.dataset.name || t.dataset.cid || ''); return; }
  if (act === 'ce-preset') {
    const el = $('#ce-cmd'); if (el) { el.value = t.dataset.cmd || ''; el.focus(); }
    return;
  }
  if (act === 'stack-filter') {
    S.stackFilter = t.dataset.stack || '';
    if (S.containers) renderContainers(S.containers);
    return;
  }
  if (act === 'srv-group') {
    S.srvGroup = t.dataset.group || '';
    if (S.route && S.route.name === 'servers') { $('#page').innerHTML = serversPageHtml(); }
    return;
  }
  if (act === 'srv-tag') {
    S.srvTag = t.dataset.tag || '';
    if (S.route && S.route.name === 'servers') { $('#page').innerHTML = serversPageHtml(); }
    return;
  }
  if (act === 'srv-tag-select') {
    if (!guardOperate()) return;
    ((S.overview && S.overview.servers) || []).forEach(s => { if ((s.tags || []).includes(S.srvTag)) S.srvSelected.add(s.id); });
    if (S.route && S.route.name === 'servers') { $('#page').innerHTML = serversPageHtml(); }
    return;
  }
  if (act === 'svc-tag') {
    S.svcTag = t.dataset.tag || '';
    if (S.route && S.route.name === 'services') { $('#page').innerHTML = servicesPageHtml(); }
    return;
  }
  if (act === 'incident-ack') {
    if (!guardOperate()) return;
    const id = Number(t.dataset.id);
    const ok = await confirmDialog({ title: '确认此告警？', message: `将 <b>${esc(t.dataset.title || '#' + id)}</b> 标记为已确认（仍保持进行中，不停止探测）。`, okText: '确认' });
    if (!ok) return;
    try { await api(`/api/incidents/${id}/ack`, { method: 'POST', body: { note: '' } }); toast('告警已确认', 'ok'); S.incidents = await api('/api/incidents?limit=300'); if (S.route && S.route.name === 'incidents') $('#page').innerHTML = incidentsPageHtml(); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'incident-silence') {
    if (!guardOperate()) return;
    const id = Number(t.dataset.id);
    const ok = await confirmDialog({ title: '临时静默 1 小时？', message: `此规则在 1 小时内不再发送通知，事件仍会记录在告警历史中：<b>${esc(t.dataset.title || '#' + id)}</b>`, okText: '静默 60 分钟' });
    if (!ok) return;
    try { await api(`/api/incidents/${id}/silence`, { method: 'POST', body: { minutes: 60, note: '' } }); toast('已静默 60 分钟', 'ok'); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'incident-resolve') {
    if (!guardOperate()) return;
    const id = Number(t.dataset.id);
    const ok = await confirmDialog({ title: '手动恢复告警？', message: `将把 <b>${esc(t.dataset.title || '#' + id)}</b> 标记为已恢复并写入审计。`, okText: '确认恢复', danger: true });
    if (!ok) return;
    try { await api(`/api/incidents/${id}/resolve`, { method: 'POST', body: { note: '' } }); toast('告警已手动恢复', 'ok'); S.incidents = await api('/api/incidents?limit=300'); if (S.route && S.route.name === 'incidents') $('#page').innerHTML = incidentsPageHtml(); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'probe-run') {
    if (!guardOperate()) return;
    const id = t.dataset.id || '';
    t.disabled = true; const oldHtml = t.innerHTML; t.textContent = '拨测中…';
    try {
      const res = await api(`/api/probes/${encodeURIComponent(id)}/run`, { method: 'POST', body: {} });
      S.probes = res.payload;
      if (S.route && S.route.name === 'probes') { $('#page').innerHTML = probesPageHtml(); updateNav(S.route); }
      toast(`拨测完成：${(res.results || []).length} 条链路`, 'ok');
    } catch (e) { toast(e.message, 'err'); t.disabled = false; t.innerHTML = oldHtml; }
    return;
  }
  if (act === 'stack-action') {
    if (!guardOperate() || !S.detail) return;
    const sid = S.detail.id, stack = t.dataset.stack || '', action = t.dataset.act || 'restart';
    const actName = { restart: '重启', start: '启动', stop: '停止' }[action] || action;
    const ok = await confirmDialog({
      title: `确认${actName}整个 Compose 栈？`,
      message: `将对 <b>${esc(S.detail.name)}</b> 上 Compose 栈 <span class="mono">${esc(stack)}</span> 的全部容器执行 <span class="mono">${esc(action)}</span>，并逐台记入审计日志。`,
      okText: `确认${actName}`, danger: action === 'stop',
    });
    if (!ok) return;
    t.disabled = true;
    try {
      const res = await api(`/api/servers/${encodeURIComponent(sid)}/stacks/${encodeURIComponent(stack)}/action`, { method: 'POST', body: { action } });
      const lines = (res.items || []).map(x => `${x.ok ? '✓' : '✗'} ${x.name}${x.ok ? ' → 已执行' : ' → 失败：' + (x.error || '')}`).join('\n');
      outputModal(`栈 ${stack} · ${actName}结果（成功 ${res.ok_count}/${res.total}）`, lines || '（无结果）', res.ok_count === res.total);
      await loadContainers(S.detail, true);
    } catch (e) { toast(e.message, 'err'); }
    t.disabled = false;
    return;
  }
  if (act === 'batch-containers') {
    if (!guardOperate()) return;
    openBatchContainersModal();
    return;
  }
  if (act === 'copy-text') {
    const ok = await copyText(t.dataset.text || '');
    toast(ok ? '已复制到剪贴板' : '复制失败，请手动选中复制', ok ? 'ok' : 'err');
    return;
  }
  if (act === 'token-copy') {
    if (!S._newToken) { toast('没有可复制的令牌', 'err'); return; }
    const ok = await copyText(S._newToken);
    toast(ok ? '令牌已复制到剪贴板' : '复制失败，请手动选中复制', ok ? 'ok' : 'err');
    return;
  }
  if (act === 'session-kick') {
    if (!guardAdmin()) return;
    const sid = t.dataset.id || '', uname = t.dataset.user || '';
    const ok = await confirmDialog({ title: '踢出登录会话？', message: `将立即让 <b>${esc(uname)}</b> 的该会话失效，需要重新登录。`, okText: '踢出会话', danger: true });
    if (!ok) return;
    try { await api(`/api/sessions/${encodeURIComponent(sid)}`, { method: 'DELETE' }); toast('会话已踢出', 'ok'); await reloadTeamPage(); }
    catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'token-revoke') {
    if (!guardOperate()) return;
    const tid = Number(t.dataset.id), name = t.dataset.name || ('#' + tid);
    const ok = await confirmDialog({ title: '吊销 API Token？', message: `令牌 <b>${esc(name)}</b> 将立即失效，使用它的脚本和集成会收到 401。`, okText: '确认吊销', danger: true });
    if (!ok) return;
    try { await api(`/api/tokens/${tid}`, { method: 'DELETE' }); toast('令牌已吊销', 'ok'); await reloadTeamPage(); } catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'team-add') {
    if (!guardAdmin()) return;
    openModal({
      title: '新增成员账号',
      html: `<form id="team-add-form" class="set-form">
        <div class="field"><label for="ta-username">用户名（2-32 位字母 / 数字 / 下划线 / 点 / 连字符）</label><input id="ta-username" autocomplete="off" required minlength="2" maxlength="32"></div>
        <div class="field"><label for="ta-password">初始密码（至少 8 位）</label><input id="ta-password" type="password" autocomplete="new-password" required minlength="8"></div>
        <div class="field"><label for="ta-role">角色</label><select id="ta-role"><option value="viewer">只读访客 — 仅查看</option><option value="operator" selected>运维员 — 可执行运维操作</option><option value="admin">管理员 — 全部权限</option></select></div>
      </form>`,
      foot: `<button class="btn" data-action="close-modal">取消</button><button class="btn primary" type="submit" form="team-add-form" id="ta-submit">创建成员</button>`,
    });
    const f = $('#team-add-form');
    if (f) f.addEventListener('submit', async ev => {
      ev.preventDefault(); const btn = $('#ta-submit'); if (btn) btn.disabled = true;
      try {
        await api('/api/users', { method: 'POST', body: { username: $('#ta-username').value.trim(), password: $('#ta-password').value, role: $('#ta-role').value } });
        closeModal(); toast('成员已创建', 'ok'); await reloadTeamPage();
      } catch (e) { toast(e.message, 'err'); if (btn) btn.disabled = false; }
    });
    return;
  }
  if (act === 'team-reset-pw') {
    if (!guardAdmin()) return;
    const uid = Number(t.dataset.id), name = t.dataset.name || ('#' + uid);
    openModal({
      title: `重置密码 · ${name}`,
      html: `<form id="team-pw-form" class="set-form"><div class="field"><label for="tp-password">新密码（至少 8 位）</label><input id="tp-password" type="password" autocomplete="new-password" required minlength="8"></div><div class="text-note">重置后该成员所有已登录会话会立即失效，现有 API Token 不受影响。</div></form>`,
      foot: `<button class="btn" data-action="close-modal">取消</button><button class="btn primary" type="submit" form="team-pw-form" id="tp-submit">重置密码</button>`,
    });
    const f = $('#team-pw-form');
    if (f) f.addEventListener('submit', async ev => {
      ev.preventDefault(); const btn = $('#tp-submit'); if (btn) btn.disabled = true;
      try { await api(`/api/users/${uid}`, { method: 'PUT', body: { password: $('#tp-password').value } }); closeModal(); toast('密码已重置', 'ok'); }
      catch (e) { toast(e.message, 'err'); if (btn) btn.disabled = false; }
    });
    return;
  }
  if (act === 'team-toggle') {
    if (!guardAdmin()) return;
    const uid = Number(t.dataset.id), name = t.dataset.name || ('#' + uid), active = t.dataset.active === '1';
    const ok = await confirmDialog({ title: active ? '停用成员？' : '启用成员？', message: active ? `停用 <b>${esc(name)}</b> 后其会话立即失效且无法登录，已有 API Token 也会失效。` : `重新启用 <b>${esc(name)}</b> 后该成员可恢复登录。`, okText: active ? '确认停用' : '确认启用', danger: active });
    if (!ok) return;
    try { await api(`/api/users/${uid}`, { method: 'PUT', body: { active: !active } }); toast(active ? '成员已停用' : '成员已启用', 'ok'); await reloadTeamPage(); } catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'team-delete') {
    if (!guardAdmin()) return;
    const uid = Number(t.dataset.id), name = t.dataset.name || ('#' + uid);
    const ok = await confirmDialog({ title: '删除成员账号？', message: `将永久删除 <b>${esc(name)}</b> 及其全部会话与 API Token，操作会记入审计日志。`, okText: '确认删除', danger: true });
    if (!ok) return;
    try { await api(`/api/users/${uid}`, { method: 'DELETE' }); toast('成员已删除', 'ok'); await reloadTeamPage(); } catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'vault-new') { if (!guardAdmin()) return; openVaultForm(null); return; }
  if (act === 'vault-edit') {
    if (!guardAdmin()) return;
    const it = ((S.vault && S.vault.items) || []).find(x => x.id === Number(t.dataset.id));
    if (it) openVaultForm(it);
    return;
  }
  if (act === 'vault-delete') {
    if (!guardAdmin()) return;
    const id = Number(t.dataset.id);
    const it = ((S.vault && S.vault.items) || []).find(x => x.id === id);
    if (!it) return;
    const ok = await confirmDialog({
      title: '删除凭据？',
      message: `将永久删除 <b>${esc(it.category)} / ${esc(it.title)}</b>，并记入审计日志。`,
      okText: '确认删除', danger: true,
    });
    if (!ok) return;
    try {
      await api(`/api/vault/${id}`, { method: 'DELETE' });
      delete S.vaultSecrets[id];
      toast('凭据已删除', 'ok');
      await reloadVault();
    } catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'vault-filter') {
    S.vaultFilter = t.dataset.cat || 'all';
    refreshVaultList();
    return;
  }
  if (act === 'vault-reveal') {
    if (!guardAdmin()) return;
    const id = Number(t.dataset.id);
    if (S.vaultSecrets[id]) { delete S.vaultSecrets[id]; refreshVaultList(); return; }
    t.disabled = true;
    try {
      const sec = await api(`/api/vault/${id}/reveal`, { method: 'POST', body: {} });
      S.vaultSecrets[id] = sec;
      refreshVaultList();
    } catch (e) { toast(e.message, 'err'); }
    t.disabled = false;
    return;
  }
  if (act === 'vault-copy') {
    if (!guardAdmin()) return;
    const id = Number(t.dataset.id);
    const field = t.dataset.field === 'username' ? 'username' : 'password';
    try {
      const sec = S.vaultSecrets[id] || await api(`/api/vault/${id}/reveal`, { method: 'POST', body: {} });
      const val = sec[field] || '';
      if (!val) { toast('这一项没有记录内容', 'err'); return; }
      const ok = await copyText(val);
      toast(ok ? (field === 'password' ? '密码已复制到剪贴板' : '账号已复制到剪贴板') : '复制失败，请手动选中复制', ok ? 'ok' : 'err');
    } catch (e) { toast(e.message, 'err'); }
    return;
  }
  if (act === 'tfa-init') {
    try {
      const res = await api('/api/settings/2fa/init', { method: 'POST', body: {} });
      S.twofaPending = res;
      $('#page').innerHTML = settingsPageHtml(); initSettingsPage();
    } catch (e) { toast(e.message, 'err'); }
    return;
  }
});

document.addEventListener('click', ev => {
  if (ev.target && ev.target.matches && ev.target.matches('[data-modal-mask]')) closeModal();
});
document.addEventListener('change', ev => {
  const t = ev.target;
  if (!t || !t.matches) return;
  if (t.matches('[data-action="srv-select"]')) {
    const id = t.dataset.id || '';
    if (!id) return;
    if (t.checked) S.srvSelected.add(id); else S.srvSelected.delete(id);
    updateBatchBar();
    return;
  }
  if (t.matches('[data-action="srv-select-all"]')) {
    const list = filteredServers();
    list.forEach(s => { if (t.checked) S.srvSelected.add(s.id); else S.srvSelected.delete(s.id); });
    updateBatchBar();
  }
});
document.addEventListener('keydown', ev => {
  if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && !ev.shiftKey && (ev.key === 'k' || ev.key === 'K')) {
    if (S.me) { ev.preventDefault(); if (S.paletteOpen) closePalette(); else openPalette(); }
    return;
  }
  if (S.paletteOpen) {
    if (ev.key === 'Escape') { ev.preventDefault(); closePalette(); return; }
    if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
      ev.preventDefault();
      const n = S.paletteItems.length; if (!n) return;
      S.paletteIndex = (S.paletteIndex + (ev.key === 'ArrowDown' ? 1 : -1) + n) % n;
      paintPaletteActive(true);
      return;
    }
    if (ev.key === 'Enter' && !ev.isComposing && document.activeElement && document.activeElement.id === 'palette-input') {
      ev.preventDefault(); runPaletteIndex(S.paletteIndex); return;
    }
  }
  if (ev.key === 'Escape' && document.querySelector('.modal-mask')) closeModal();
});


// ==========================================================================
// 启动
// ==========================================================================
async function boot() {
  try {
    const site = await fetch('/api/site', { cache: 'no-store' }).then(r => r.ok ? r.json() : null).catch(() => null);
    if (site && site.name) S.site = Object.assign({}, S.site, site);
  } catch (e) { /* ignore */ }
  applySiteMeta();
  try {
    const me = await api('/api/me');
    S.me = me;
    if (me.site && me.site.name) S.site = Object.assign({}, S.site, { name: me.site.name });
    applySiteMeta();
    await enterApp();
  } catch (e) {
    renderLogin(e.status === 401 ? '' : (e.message || ''));
  }
}
window.addEventListener('hashchange', () => { if (S.me) onRoute(); });

async function refreshCurrentDetail() {
  const r = S.route;
  if (!r || r.name !== 'server') return;
  let d;
  try { d = await api(`/api/servers/${encodeURIComponent(r.id)}`); } catch (e) { return; }
  if (S.route !== r) return;
  S.detail = d;
  await rerenderDetail();
}

async function rerenderDetail() {
  const r = S.route;
  const d = S.detail;
  if (!r || !d) return;
  let auditItems = null;
  if (r.tab === 'audit') {
    try { auditItems = (await api(`/api/audit?server_id=${encodeURIComponent(d.id)}&limit=60`)).items; } catch (e) { auditItems = []; }
    if (S.route !== r) return;
  }
  cleanupPageKeepDom();
  $('#page').innerHTML = serverDetailHtml(d, r.tab, auditItems);
  updateNav(r);
  if (r.tab === 'overview') initServer3D(d);
  if (r.tab === 'monitor') loadMonitorChart(d, S.metricHours);
  if (r.tab === 'containers') initContainersPage(d);
  if (r.tab === 'host') initHostPage(d);
  if (r.tab === 'files') initFilesPage(d);
  if (r.tab === 'diagnostics') initDiagnosticsPage(d);
  if (r.tab === 'logs') initJournalPage(d);
  if (r.tab === 'terminal') initTerminalPage(d);
}

function cleanupPageKeepDom() {
  if (S.terminal) {
    try { S.terminal.dispose(); } catch (e) {}
    S.terminal = null;
  }
  disposeMonitorChart();
  S.containerSeq += 1;
  S.diagSeq += 1;
}

if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(() => {});
  });
}

boot();