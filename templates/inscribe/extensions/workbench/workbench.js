// CoThinker — InScribe template: workbench extension renderer (ADR 0007)
// Copyright (C) 2026 the CoThinker contributors
//
// This program is free software: you can redistribute it and/or modify it
// under the terms of the GNU Affero General Public License, version 3.
// It is provided WITHOUT ANY WARRANTY. See LICENSE.
//
// Renders a `piece:*` artefact intent's payload: `piece_summary` (see
// plugins/piece_model/views.py), `stale` (the scene orders the piece model
// has marked stale) and `pending_count`. A scene not shown before is
// appended; a scene already shown is updated in place and never moved,
// however `payload` orders its scenes -- the group may be mid-read when
// the next update arrives, and nothing may shift under them.
(function (global) {
  'use strict';

  function sceneKey(order) {
    return String(order);
  }

  function sceneLabel(scene) {
    var parts = [];
    if (scene.phase) { parts.push(scene.phase); }
    parts.push(scene.title || '');
    return parts.join(' – ');
  }

  function findScene(listEl, key) {
    var children = (listEl && listEl.children) || [];
    for (var i = 0; i < children.length; i += 1) {
      if (children[i].getAttribute('data-scene-order') === key) { return children[i]; }
    }
    return null;
  }

  function applyWorkbench(listEl, payload) {
    var summary = (payload && payload.piece_summary) || {};
    var scenes = summary.scenes || [];
    var staleOrders = {};
    ((payload && payload.stale && payload.stale.scenes) || []).forEach(function (order) {
      staleOrders[sceneKey(order)] = true;
    });

    scenes.forEach(function (scene) {
      var key = sceneKey(scene.order);
      var li = findScene(listEl, key);
      if (!li) {
        li = global.document.createElement('li');
        li.setAttribute('data-scene-order', key);
        listEl.appendChild(li);
      }
      li.textContent = sceneLabel(scene);
      li.classList.toggle('stale', !!staleOrders[key]);
      li.classList.toggle('gap', !!scene.has_gap);
    });
  }

  // The pending count the payload carries, never negative.
  function pendingCount(payload) {
    var n = payload && payload.pending_count;
    return typeof n === 'number' && n > 0 ? n : 0;
  }

  // Bootstrap: renders every `.workbench[data-payload]` the page holds. An
  // element is drawn once per payload (`data-rendered` remembers which), so a
  // second scan is a no-op. The panel is replaced wholesale by the page script
  // (`panel.innerHTML = ...`), and scripts inserted that way do not run again;
  // the observer below re-scans after every such swap.
  function scan(root) {
    var doc = global.document;
    var scope = root || doc;
    if (!scope || !scope.querySelectorAll) { return 0; }
    var nodes = scope.querySelectorAll('.workbench[data-payload]');
    var drawn = 0;
    for (var i = 0; i < nodes.length; i += 1) {
      var el = nodes[i];
      var raw = el.getAttribute('data-payload');
      if (el.getAttribute('data-rendered') === raw) { continue; }
      var payload;
      try { payload = JSON.parse(raw); } catch (err) { continue; }
      var list = el.querySelector('.workbench-scenes');
      if (!list) { continue; }
      applyWorkbench(list, payload);
      var pending = el.querySelector('.workbench-pending');
      if (pending) {
        var n = pendingCount(payload);
        pending.textContent = n > 0 ? String(n) : '';
      }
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

  global.CoThinkerWorkbench = { applyWorkbench: applyWorkbench, pendingCount: pendingCount,
                                scan: scan };
  var d = global.document;
  if (d && d.addEventListener) {
    if (d.readyState === 'loading') { d.addEventListener('DOMContentLoaded', start); } else { start(); }
  }
})(typeof window !== 'undefined' ? window : globalThis);
