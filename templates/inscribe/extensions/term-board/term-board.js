// CoThinker — InScribe template: term-board extension renderer (ADR 0007)
// Copyright (C) 2026 the CoThinker contributors
//
// This program is free software: you can redistribute it and/or modify it
// under the terms of the GNU Affero General Public License, version 3.
// It is provided WITHOUT ANY WARRANTY. See LICENSE.
//
// Renders a `terms:*` choice_list intent's payload (see
// plugins/capture_terms/__init__.py and board.py):
// `{"terms": [...entries], "selectable": false}`. The ranking
// (status -> -agreement -> -mentions -> term) mirrors the server's own
// `sorted_entries` -- the client never ranks on its own, only replays the
// same order. A re-rank moves an already-shown row with a FLIP
// (first-last-invert-play) transform instead of letting it jump, the same
// technique the previous application's term board used (there named
// `bbMerke`/`bbSpiele`), ported here as a client-local detail over the
// ranking fields alone.
(function (global) {
  'use strict';

  var STATUS_RANK = { favorite: 0, candidate: 1, dropped: 2 };
  var FLIP_MS = 320;

  function normalizeKey(term) {
    return String(term || '').replace(/\s+/g, ' ').trim().toLowerCase();
  }

  function statusRank(status) {
    return Object.prototype.hasOwnProperty.call(STATUS_RANK, status)
      ? STATUS_RANK[status] : STATUS_RANK.candidate;
  }

  function sortedEntries(entries) {
    return (entries || []).slice().sort(function (a, b) {
      var ra = statusRank(a.status), rb = statusRank(b.status);
      if (ra !== rb) { return ra - rb; }
      var aa = a.agreement || 0, ab = b.agreement || 0;
      if (ab !== aa) { return ab - aa; }
      var ma = a.mentions || 0, mb = b.mentions || 0;
      if (mb !== ma) { return mb - ma; }
      var ka = normalizeKey(a.term), kb = normalizeKey(b.term);
      return ka < kb ? -1 : ka > kb ? 1 : 0;
    });
  }

  function countStatuses(entries) {
    var counts = { favorite: 0, candidate: 0, dropped: 0 };
    (entries || []).forEach(function (e) {
      var status = Object.prototype.hasOwnProperty.call(counts, e.status) ? e.status : 'candidate';
      counts[status] += 1;
    });
    counts.total = (entries || []).length;
    return counts;
  }

  // The keys of the top (non-dropped) entries, same cut as board.py's
  // `top_entries` -- for the board's own highlight, never a ranking of
  // its own.
  function topKeys(entries, n) {
    var keys = {};
    sortedEntries(entries).filter(function (e) { return e.status !== 'dropped'; })
      .slice(0, n || 5)
      .forEach(function (e) { keys[normalizeKey(e.term)] = true; });
    return keys;
  }

  // The data a render needs, with no DOM touched -- so the ranking can be
  // checked against the server's golden board without a browser.
  function buildBoardView(payload, topN) {
    var entries = (payload && payload.terms) || [];
    var ranked = sortedEntries(entries);
    var top = topKeys(entries, topN);
    return {
      counts: countStatuses(entries),
      order: ranked.map(function (e) { return e.term; }),
      rows: ranked.map(function (e) {
        return {
          term: e.term, status: e.status, agreement: e.agreement || 0,
          mentions: e.mentions || 0, predecessors: e.predecessors || [],
          top: !!top[normalizeKey(e.term)],
        };
      }),
    };
  }

  // `children` is an HTMLCollection in a browser: indexable, but without the
  // Array methods. Take an Array snapshot before iterating.
  function rowsOf(listEl) {
    return Array.prototype.slice.call((listEl && listEl.children) || []);
  }

  // FLIP "Invert": each shown row's old screen position (by term key), so
  // a move can play from where the reader last saw it.
  function captureFlip(listEl) {
    if (!listEl) { return null; }
    var positions = {};
    rowsOf(listEl).forEach(function (li) {
      positions[normalizeKey(li.getAttribute('data-term'))] = li.getBoundingClientRect().top;
    });
    return positions;
  }

  function playFlip(listEl, before) {
    if (!before || !listEl) { return; }
    var mm = global.window && global.window.matchMedia;
    if (mm && mm('(prefers-reduced-motion: reduce)').matches) { return; }
    var rows = rowsOf(listEl);
    rows.forEach(function (li) {
      var was = before[normalizeKey(li.getAttribute('data-term'))];
      if (typeof was !== 'number') {
        li.style.opacity = '0';
        return;
      }
      var delta = was - li.getBoundingClientRect().top;
      if (delta) { li.style.transform = 'translateY(' + delta + 'px)'; }
    });
    listEl.getBoundingClientRect();   // force layout before the next frame
    global.requestAnimationFrame(function () {
      rows.forEach(function (li) {
        li.style.transition = 'transform ' + FLIP_MS + 'ms ease, opacity ' + FLIP_MS + 'ms ease';
        li.style.transform = '';
        li.style.opacity = '';
      });
      global.setTimeout(function () {
        rows.forEach(function (li) { li.style.transition = ''; });
      }, FLIP_MS + 50);
    });
  }

  function buildRow(doc, row) {
    var li = doc.createElement('li');
    li.setAttribute('data-term', row.term);
    li.setAttribute('data-status', row.status);
    li.setAttribute('data-agreement', String(row.agreement));
    li.setAttribute('data-mentions', String(row.mentions));
    if (row.top) { li.setAttribute('data-top', '1'); }
    if (row.predecessors.length) {
      li.setAttribute('data-predecessors', row.predecessors[row.predecessors.length - 1]);
    }
    li.textContent = row.term;
    return li;
  }

  // Rebuilds `listEl` from `payload` and FLIPs any row shown before into
  // its new rank, instead of letting the whole list jump.
  function applyTermBoard(listEl, countersEl, payload) {
    var doc = global.document;
    var view = buildBoardView(payload);
    var before = captureFlip(listEl);
    while (listEl.firstChild) { listEl.removeChild(listEl.firstChild); }
    view.rows.forEach(function (row) { listEl.appendChild(buildRow(doc, row)); });
    playFlip(listEl, before);
    if (countersEl) {
      countersEl.textContent = view.counts.favorite + '/' + view.counts.candidate
        + '/' + view.counts.dropped;
    }
    return view;
  }

  // Bootstrap: renders every `.term-board[data-payload]` the page holds, once
  // per payload (`data-rendered`). The panel is replaced wholesale by the page
  // script (`panel.innerHTML = ...`) and scripts inserted that way do not run
  // again, so the observer below re-scans after every such swap.
  // Failure-isolated: one element that throws is skipped, the rest still draw.
  function scan(root) {
    var scope = root || global.document;
    if (!scope || !scope.querySelectorAll) { return 0; }
    var nodes = scope.querySelectorAll('.term-board[data-payload]');
    var drawn = 0;
    for (var i = 0; i < nodes.length; i += 1) {
      var el = nodes[i];
      var raw = el.getAttribute('data-payload');
      if (el.getAttribute('data-rendered') === raw) { continue; }
      var payload;
      try { payload = JSON.parse(raw); } catch (err) { continue; }
      var list = el.querySelector('.term-board-list');
      if (!list) { continue; }
      try {
        applyTermBoard(list, el.querySelector('.term-board-counts'), payload);
      } catch (err) { continue; }
      el.setAttribute('data-rendered', raw);
      drawn += 1;
    }
    return drawn;
  }

  function start() {
    // Observer first: a failing first scan must not leave later swaps unseen.
    var doc = global.document;
    if (typeof global.MutationObserver === 'function' && doc && doc.documentElement) {
      new global.MutationObserver(function () { scan(); })
        .observe(doc.documentElement, { childList: true, subtree: true });
    }
    scan();
  }

  global.CoThinkerTermBoard = {
    sortedEntries: sortedEntries, countStatuses: countStatuses,
    buildBoardView: buildBoardView, applyTermBoard: applyTermBoard, scan: scan,
  };
  var d = global.document;
  if (d && d.addEventListener) {
    if (d.readyState === 'loading') { d.addEventListener('DOMContentLoaded', start); } else { start(); }
  }
})(typeof window !== 'undefined' ? window : globalThis);
