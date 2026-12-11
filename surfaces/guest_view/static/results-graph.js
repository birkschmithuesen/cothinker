// CoThinker — surfaces/guest_view. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
// Thought map page: pan, zoom (pinch, wheel, double-tap resets) and tap-to-focus on the inline SVG.
(function () {
  "use strict";
  var svg = document.getElementById("tg-svg");
  if (!svg) return;
  var home = svg.getAttribute("data-view").split(" ").map(Number);
  var view = home.slice();
  var pointers = {};
  var pinch = null;
  var dragged = false;
  var lastTap = 0;

  function apply() { svg.setAttribute("viewBox", view.join(" ")); }

  function toSvg(cx, cy) {
    var r = svg.getBoundingClientRect();
    var s = Math.max(view[2] / r.width, view[3] / r.height);   // meet: the larger ratio
    var ox = (r.width * s - view[2]) / 2, oy = (r.height * s - view[3]) / 2;
    return { x: view[0] - ox + (cx - r.left) * s, y: view[1] - oy + (cy - r.top) * s, s: s };
  }

  function zoomAt(cx, cy, f) {
    var w = view[2] * f;
    if (w < home[2] * 0.15 || w > home[2] * 3) return;
    var p = toSvg(cx, cy);
    view = [p.x - (p.x - view[0]) * f, p.y - (p.y - view[1]) * f, view[2] * f, view[3] * f];
    apply();
  }

  svg.classList.add("tg-live");
  svg.addEventListener("wheel", function (e) {
    e.preventDefault();
    zoomAt(e.clientX, e.clientY, e.deltaY > 0 ? 1.12 : 1 / 1.12);
  }, { passive: false });

  svg.addEventListener("pointerdown", function (e) {
    svg.setPointerCapture(e.pointerId);
    pointers[e.pointerId] = { x: e.clientX, y: e.clientY };
    dragged = false;
    var ids = Object.keys(pointers);
    if (ids.length === 2) {
      var a = pointers[ids[0]], b = pointers[ids[1]];
      pinch = Math.hypot(a.x - b.x, a.y - b.y);
    }
  });
  svg.addEventListener("pointermove", function (e) {
    var prev = pointers[e.pointerId];
    if (!prev) return;
    var ids = Object.keys(pointers);
    if (ids.length === 1) {
      var s = toSvg(0, 0).s;
      var dx = e.clientX - prev.x, dy = e.clientY - prev.y;
      if (Math.abs(dx) + Math.abs(dy) > 2) dragged = true;
      view[0] -= dx * s; view[1] -= dy * s;
      apply();
    }
    pointers[e.pointerId] = { x: e.clientX, y: e.clientY };
    if (ids.length === 2 && pinch) {
      var a = pointers[ids[0]], b = pointers[ids[1]];
      var d = Math.hypot(a.x - b.x, a.y - b.y);
      if (d > 0) zoomAt((a.x + b.x) / 2, (a.y + b.y) / 2, pinch / d);
      pinch = d;
      dragged = true;
    }
  });
  function up(e) {
    delete pointers[e.pointerId];
    if (Object.keys(pointers).length < 2) pinch = null;
  }
  svg.addEventListener("pointerup", function (e) {
    up(e);
    if (dragged) return;
    var now = Date.now();
    if (now - lastTap < 320) { view = home.slice(); apply(); focus(null); lastTap = 0; return; }
    lastTap = now;
    var node = e.target.closest ? e.target.closest(".tg-node") : null;
    focus(node);
  });
  svg.addEventListener("pointercancel", up);

  function focus(node) {
    var id = node ? node.getAttribute("data-id") : null;
    var current = svg.querySelector(".tg-node.tg-on");
    if (!id || (current && current === node)) {
      svg.classList.remove("tg-focus");
      Array.prototype.forEach.call(svg.querySelectorAll(".tg-on"), function (el) { el.classList.remove("tg-on"); });
      return;
    }
    Array.prototype.forEach.call(svg.querySelectorAll(".tg-on"), function (el) { el.classList.remove("tg-on"); });
    svg.classList.add("tg-focus");
    node.classList.add("tg-on");
    Array.prototype.forEach.call(svg.querySelectorAll(".tg-edge"), function (ln) {
      var a = ln.getAttribute("data-a"), b = ln.getAttribute("data-b");
      if (a === id || b === id) {
        ln.classList.add("tg-on");
        var other = svg.querySelector('.tg-node[data-id="' + (a === id ? b : a) + '"]');
        if (other) other.classList.add("tg-on");
      }
    });
  }
  svg.addEventListener("keydown", function (e) {
    if (e.key === "Enter" || e.key === " ") {
      var node = e.target.closest ? e.target.closest(".tg-node") : null;
      if (node) { e.preventDefault(); focus(node); }
    }
  });
})();
