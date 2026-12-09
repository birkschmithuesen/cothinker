// CoThinker — surfaces/guest_view. Copyright (C) 2026 Birk Schmithuesen — AGPL-3.0-only.
// Results overview carousel: scroll-snap track with arrows, dots and the left/right keys.
// Without JavaScript the page stays a plain list of links.
(function () {
  "use strict";
  var track = document.getElementById("rg-track");
  if (!track) {
    return;
  }
  var slides = Array.prototype.slice.call(track.querySelectorAll(".rg-slide"));
  if (slides.length === 0) {
    return;
  }
  document.documentElement.classList.add("rg-js");
  var dots = Array.prototype.slice.call(document.querySelectorAll(".rg-dot"));
  var prev = document.querySelector(".rg-prev");
  var next = document.querySelector(".rg-next");
  var current = -1;
  var settled = false;   // the first mark() must not touch the URL (that scrolls the page)
  // the ids are the no-JS anchors; with the carousel the hash only selects a slide, so drop them
  // before the browser scrolls the whole page down to "#t-NN"
  var ids = slides.map(function (s) {
    var id = s.id;
    s.removeAttribute("id");
    return id;
  });

  function center(el) {
    return el.offsetLeft + el.offsetWidth / 2;
  }

  function nearest() {
    var mid = track.scrollLeft + track.clientWidth / 2;
    var best = 0;
    var bestDist = Infinity;
    slides.forEach(function (s, i) {
      var d = Math.abs(center(s) - mid);
      if (d < bestDist) {
        bestDist = d;
        best = i;
      }
    });
    return best;
  }

  function mark(i) {
    if (i === current) {
      return;
    }
    current = i;
    slides.forEach(function (s, k) {
      s.classList.toggle("rg-current", k === i);
      var link = s.querySelector(".rg-link");
      if (link) {
        link.tabIndex = k === i ? 0 : -1;
      }
    });
    dots.forEach(function (d, k) {
      d.setAttribute("aria-current", k === i ? "true" : "false");
    });
    if (prev) {
      prev.disabled = i === 0;
    }
    if (next) {
      next.disabled = i === slides.length - 1;
    }
    var id = ids[i];
    if (settled && id && window.history && history.replaceState) {
      history.replaceState(null, "", "#" + id);
    }
  }

  function go(i, smooth) {
    i = Math.max(0, Math.min(slides.length - 1, i));
    var left = center(slides[i]) - track.clientWidth / 2;
    track.scrollTo({left: left, behavior: smooth === false ? "auto" : "smooth"});
    mark(i);
  }

  var ticking = false;
  track.addEventListener("scroll", function () {
    if (ticking) {
      return;
    }
    ticking = true;
    window.requestAnimationFrame(function () {
      ticking = false;
      mark(nearest());
    });
  }, {passive: true});

  if (prev) {
    prev.addEventListener("click", function () { go(current - 1); });
  }
  if (next) {
    next.addEventListener("click", function () { go(current + 1); });
  }
  dots.forEach(function (d, k) {
    d.addEventListener("click", function (ev) {
      ev.preventDefault();
      go(k);
    });
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.altKey || ev.ctrlKey || ev.metaKey) {
      return;
    }
    if (ev.key === "ArrowLeft") {
      ev.preventDefault();
      go(current - 1);
    } else if (ev.key === "ArrowRight") {
      ev.preventDefault();
      go(current + 1);
    }
  });
  // a side poster that is tapped scrolls to the middle first; the centred one opens its prologue
  slides.forEach(function (s, k) {
    var link = s.querySelector(".rg-link");
    if (link) {
      link.addEventListener("click", function (ev) {
        if (k !== current) {
          ev.preventDefault();
          go(k);
        }
      });
    }
  });

  // start on the poster named in the hash (the prologue page's "All posters" link), else the first
  var start = 0;
  var hash = window.location.hash.slice(1);
  ids.forEach(function (id, k) {
    if (id === hash) {
      start = k;
    }
  });
  window.requestAnimationFrame(function () {
    go(start, false);
    settled = true;
    if (hash) {
      window.scrollTo(0, 0);
    }
  });
  window.addEventListener("resize", function () { go(current, false); });
}());
