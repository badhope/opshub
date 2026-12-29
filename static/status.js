/* OpsHub 公开服务状态页：只调用 /api/public/status，不包含任何鉴权信息。 */
(function () {
  'use strict';
  const $ = s => document.querySelector(s);
  const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const safeUrl = v => { try { const u = new URL(String(v || ''), location.origin); return /^https?:$/.test(u.protocol) ? u.href : ''; } catch (e) { return ''; } };
  function clock(ts) { if (!ts) return '—'; const d = new Date(ts * 1000); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; }
  function fmtTime(ts) { if (!ts) return '—'; const d = new Date(ts * 1000); const p = n => String(n).padStart(2, '0'); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`; }
  function pct(v) { return v == null ? '—' : Number(v).toFixed(1).replace(/\.0$/, ''); }

  function heartbeatHtml(list) {
    return (list || []).map(h => {
      const rate = h.ok_rate;
      let cls = 'empty', label = '暂无探测';
      if (h.total > 0) {
        if (rate >= 99.9) { cls = 'ok'; label = `正常 ${rate}%`; }
        else if (rate <= 0) { cls = 'bad'; label = `异常 0%`; }
        else { cls = 'partial'; label = `波动 ${rate}%`; }
      }
      const t = clock(h.ts);
      const title = `${t} · ${label}${h.total ? `（${h.ok}/${h.total} 次）` : ''}`;
      return `<i class="hb ${cls}" title="${esc(title)}" aria-label="${esc(title)}"></i>`;
    }).join('');
  }

  function render(data) {
    const site = (data.site && data.site.name) || 'OpsHub';
    document.title = `服务状态 · ${site}`;
    $('#sp-site').textContent = site;
    const sm = data.summary || {};
    const overall = $('#sp-overall');
    const statusMap = {
      ok: ['ok', '所有服务运行正常'],
      degraded: ['degraded', '部分服务出现波动'],
      down: ['down', '服务暂时不可用'],
      empty: ['', '暂未公开服务状态'],
    };
    const item = statusMap[sm.status] || ['', '正在读取服务状态…'];
    overall.className = 'sp-overall ' + item[0];
    overall.innerHTML = `<span class="dot"></span><span>${esc(item[1])}</span>`;
    $('#sp-sub').textContent = sm.status === 'empty'
      ? '管理员尚未公开任何服务，稍后再来看看。'
      : `${sm.ok || 0} / ${sm.total || 0} 个公开服务正常${sm.bad ? ` · ${sm.bad} 个异常` : ''}${sm.maintenance ? ` · ${sm.maintenance} 项维护中` : ''} · 每 40 秒探测一次`;
    const mts = data.maintenance || [];
    const mbox = $('#sp-maint');
    if (mbox) {
      mbox.hidden = !mts.length;
      mbox.innerHTML = mts.length ? `<div class="sp-maint-ico">!</div><div><b>${mts.length > 1 ? mts.length + ' 项维护正在进行' : '维护中 · ' + esc(mts[0].name)}</b><span>${mts.map(m => esc((m.name || '') + (m.description ? '：' + m.description : '') + (m.end ? ' · 预计 ' + m.end + ' 结束' : ''))).join(' ｜ ')}</span></div>` : '';
    }
    const svcs = data.services || [];
    const ups = svcs.map(s => s.uptime_24h).filter(v => v != null);
    const avg = ups.length ? (ups.reduce((a, b) => a + b, 0) / ups.length) : null;
    $('#sp-stats').innerHTML = sm.status === 'empty' ? '' :
      `<span class="sp-stat"><b>${sm.total || 0}</b> 公开服务</span>
       <span class="sp-stat"><b>${sm.ok || 0}</b> 当前正常</span>
       <span class="sp-stat"><b>${avg == null ? '—' : pct(avg) + '%'}</b> 平均 24h 可用率</span>`;
    $('#sp-updated').textContent = '更新于 ' + fmtTime(data.ts);
    const box = $('#sp-services');
    if (!svcs.length) {
      box.innerHTML = `<div class="sp-empty">暂未公开服务状态<br><span style="color:var(--faint);font-size:12px">管理员可以在 inventory.yml 中为服务设置 <code>public: true</code></span></div>`;
      return;
    }
    box.innerHTML = svcs.map(s => {
      const ok = s.ok === true, bad = s.ok === false, maint = !!s.under_maintenance;
      const pill = maint ? '<span class="sp-pill maint">维护中</span>' : ok ? '<span class="sp-pill ok">运行正常</span>' : bad ? '<span class="sp-pill bad">服务异常</span>' : '<span class="sp-pill">待检查</span>';
      const dot = maint ? 'warn' : ok ? 'ok' : bad ? 'bad' : '';
      const link = safeUrl(s.link);
      return `<article class="sp-card ${bad ? 'bad' : ''} ${maint ? 'maint' : ''}">
        <div class="sp-card-top">
          <div><div class="sp-name"><span class="dot ${dot}"></span>${esc(s.name)}</div><div class="sp-desc">${s.group ? `<span class="sp-group">${esc(s.group)}</span> · ` : ''}${esc(s.desc || '')}</div></div>
          ${pill}
        </div>
        <div class="sp-heartbeat" role="img" aria-label="${esc(s.name)} 最近 24 小时心跳">${heartbeatHtml(s.heartbeats)}</div>
        <div class="sp-hb-scale"><span>24H 前</span><span>12H 前</span><span>现在</span></div>
        <div class="sp-metrics">
          <div class="sp-metric"><div class="k">24H UPTIME</div><div class="v">${pct(s.uptime_24h)}${s.uptime_24h == null ? '' : '<small>%</small>'}</div></div>
          <div class="sp-metric"><div class="k">7D UPTIME</div><div class="v">${pct(s.uptime_7d)}${s.uptime_7d == null ? '' : '<small>%</small>'}</div></div>
          <div class="sp-metric"><div class="k">LATENCY</div><div class="v">${s.latency_ms != null ? s.latency_ms + '<small>ms</small>' : '—'}</div></div>
        </div>
        <div class="sp-card-foot"><span>${maint ? '维护窗口生效中 · 仍会记录真实探测状态' : ok ? '最近探测 ' + (s.latency_ms != null ? s.latency_ms + ' ms · ' : '') + (s.ts ? clock(s.ts) : '—') : (bad ? '当前异常 · ' + (s.status_code ? 'HTTP ' + s.status_code : '探测失败') : '等待首次探测')}</span>${link ? `<a href="${esc(link)}" target="_blank" rel="noopener">访问服务 <span aria-hidden="true">↗</span></a>` : ''}</div>
      </article>`;
    }).join('');
  }

  async function load() {
    try {
      const res = await fetch('/api/public/status', { cache: 'no-store' });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      render(await res.json());
    } catch (e) {
      const overall = $('#sp-overall');
      if (overall) { overall.className = 'sp-overall down'; overall.innerHTML = '<span class="dot"></span><span>暂时无法读取状态</span>'; }
      const sub = $('#sp-sub'); if (sub) sub.textContent = '请稍后刷新页面重试';
    }
  }
  load();
  setInterval(load, 30000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) load(); });
})();