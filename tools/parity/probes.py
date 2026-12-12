# tools/parity/probes.py
"""Page probes. The phone probe runs on both builds: they set the same body dataset names
(the port sets them in surfaces/inscribe_workshop/static/table.js).
Text never leaves a probe in clear: the probe hashes it in the page (SubtleCrypto) and returns
`...Sha` values; the extractor compares hashes."""

SHA8_JS = """async (t) => { const d = new TextEncoder().encode(String(t || '').split(/\\s+/).filter(Boolean).join(' '));
  const h = await crypto.subtle.digest('SHA-256', d);
  return 'sha8:' + [...new Uint8Array(h)].slice(0, 4).map(b => b.toString(16).padStart(2, '0')).join(''); }"""

PHONE_JS = """async (last) => {
  const sha8 = """ + SHA8_JS + """;
  const b = document.body.dataset, el = (id) => document.getElementById(id);
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  const mr = el('mic-resume');
  let micButton = '', micStatus = '';
  try {
    const src = [...document.scripts].map(s => s.src).find(u => /\\/table\\.js(\\?|$)/.test(u));
    if (src && last) {
      const ts = await import(new URL('table-state.js', src).href);
      micButton = ts.micButton ? (ts.micButton(last, {seatMode: true}) || {}).mode || String(ts.micButton(last, {seatMode: true}) || '') : '';
      micStatus = ts.micStatusMode ? String(ts.micStatusMode(last) || '') : '';
    }
  } catch (e) { micButton = ''; micStatus = ''; }
  return {
    panel: b.panel || '', step: b.step || '', mic: b.mic || '', micOff: b.micOff || '',
    feedbackMode: b.feedbackMode || '', roomMode: b.roomMode || '', goodbye: b.goodbye || '',
    audio: b.audio || '', sceneState: b.sceneState || '',
    micResumeVisible: vis(mr), micResumeTextSha: vis(mr) ? await sha8(mr.textContent) : '',
    loginMic: vis(el('login-mic-allowed')) ? 'allowed' : vis(el('login-mic-blocked')) ? 'blocked'
      : vis(el('login-mic-allow')) ? 'pending' : 'hidden',
    seatTakenReason: '',
    controlLocked: null,
    turnState: last ? String(last.state || '') : '', micButton, micStatus,
  };
}"""

TDESK_JS = """() => { const q = (s) => document.querySelector(s);
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  const bar = q('#phase-bar'), stt = q('[data-stt]');
  return { seats: document.querySelectorAll('iframe').length, wide: innerWidth >= 900,
    phaseBar: vis(bar), phaseMode: bar ? (bar.dataset.mode || '') : '', over: !!q('.over'),
    pending: !!q('.due'), demo: vis(q('#demo-banner')), solo: vis(q('#next-question')),
    stt: stt ? (stt.disabled ? 'disabled' : (stt.dataset.stt || '')) : '' }; }"""

ODESK_JS = """() => { const g = window.__gpDesk || null;
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  return { hook: !!g,
  tiles: [...document.querySelectorAll('[data-gm="tile"]')].map(t => t.dataset.status || ''),
  micGate: '',
  forceStart: [...document.querySelectorAll('.op-btn.force-start')].some(vis),
  micOk: document.querySelectorAll('.op-mic-ok').length, micMissing: document.querySelectorAll('.op-mic-missing').length,
  offline: [...document.querySelectorAll('.op-offline-bar')].some(vis),
  goDue: !!document.querySelector('.op-cue-go.due'), alerts: [] }; }"""

WALL_JS = """() => { const b = document.body.dataset;
  return { roomMode: !!document.querySelector('#room-mode-overlay:not([hidden])'),
    empty: null, step: b.wallStep || '', emptyGroups: null, groups: null,
    posters: document.querySelectorAll('.wall-poster').length, goodbye: null }; }"""

FLOOR_JS = """() => { const f = window.floorDebug || null;
  const modes = f ? [1, 2, 3, 4, 5].map(n => f.seatMode('01', n) || '') : [];
  return { hook: !!f, qr: modes.filter(m => m === 'qr').length, marker: modes.filter(m => m === 'marker').length,
    gateOpen: f ? !!f.seatQrGateOpen() : null, blackout: f ? !!f.blackoutOn() : null,
    testgrid: f ? !!f.testgridOn() : null, feedbackCircle: f ? !!f.feedbackCircleOn() : null }; }"""

ROOM_JS = """() => ({ projection: new URLSearchParams(location.search).get('mode') === 'projection',
  frames: document.querySelectorAll('iframe').length })"""

RESULTS_JS = """() => ({ path: location.pathname,
  entries: new Set([...document.querySelectorAll('a[href*="tisch/"]')]
    .map(a => (new URL(a.href).pathname.match(/\\/results\\/tisch\\/(\\d\\d)/) || [])[1]).filter(Boolean)).size,
  poster: [...document.querySelectorAll('img')].some(i => new URL(i.src).pathname.includes('/results/plakat/')) })"""

FEEDBACK_JS = """() => { const W = document.body.dataset, $ = (id) => document.getElementById(id);
  const s = ($('status') || {}).textContent || '', vis = (e) => !!e && !e.hidden;
  let state = 'idle';
  if ($('speak') && $('speak').disabled) state = 'unsupported';
  else if (vis($('done'))) state = 'recording';
  else if (s && s === W.uploading) state = 'uploading';
  else if (s && s === W.savedOk) state = 'saved';
  else if (s && s === W.uploadFailed) state = 'failed';
  else if (s && s === W.micDenied) state = 'denied';
  return { state }; }"""

GROUP_JS = """() => { const b = document.body.dataset, q = (s) => document.querySelector(s);
  const vis = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  const cur = q('li.stepper-segment.aktiv[data-phase]');
  const fuss = q('#fuss');
  return { phase: cur ? cur.dataset.phase : '', tab: b.tab || '',
    cothinker: vis(q('[data-tab="buehne"]')), chat: !!q('[data-tab="chat"]'),
    interview: !!fuss && fuss.dataset.interview === '1',
    stepper: document.querySelectorAll('li.stepper-segment').length }; }"""

MONITOR_JS = """() => ({ cards: document.querySelectorAll('li.monitor-card[data-group]').length,
  interviewBadges: document.querySelectorAll('li.monitor-card .monitor-badge').length,
  attention: document.querySelectorAll('li.monitor-card .monitor-attention').length })"""

TICKER_JS = """() => { const items = [...document.querySelectorAll('article.ticker-new, details.ticker-old')];
  return { entries: items.length, newest: !!document.querySelector('article.ticker-new'),
    aged: document.querySelectorAll('.ticker-stale').length }; }"""
