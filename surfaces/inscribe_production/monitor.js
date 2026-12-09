// CoThinker — InScribe production monitor: soft reload (issues #347, #359).
// The ported reload script of the original build: every data-reload-ms it
// re-fetches the page and swaps <body> only when the fetched body changed,
// then reopens every <details> that was open, matched by its data-key or else
// its summary text (a ticker summary carries an age), and restores the scroll
// position. It skips hidden tabs, overlapping fetches and open edit fields.
(function () {
  var ms = parseInt(document.body.getAttribute('data-reload-ms'), 10);
  if (!ms) { return; }
  // The script runs while the parser is still inside <body>, so the baseline
  // is taken once the document is complete.
  var last = document.body.innerHTML;
  document.addEventListener('DOMContentLoaded', function () { last = document.body.innerHTML; });
  var running = false;
  function keyOf(d) {
    var s = d.querySelector(':scope > summary');
    return d.getAttribute('data-key') || (s ? s.textContent.trim() : '');
  }
  function open() {
    var o = {};
    document.querySelectorAll('details[open]').forEach(function (d) { o[keyOf(d)] = true; });
    return o;
  }
  function restore(state) {
    document.querySelectorAll('details').forEach(function (d) {
      if (state[keyOf(d)]) { d.setAttribute('open', ''); }
    });
  }
  function editing() {
    var a = document.activeElement;
    return !!(a && a.closest && a.closest('.field')) ||
      !!document.querySelector('.field[data-dirty="1"]');
  }
  setInterval(function () {
    if (running || document.hidden || editing()) { return; }
    running = true;
    fetch(location.href, { cache: 'no-store', headers: { 'X-Reload': '1' } })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (!text) { return; }
        var doc = new DOMParser().parseFromString(text, 'text/html');
        if (!doc.body) { return; }
        var fresh = doc.body.innerHTML;
        if (fresh === last) { return; }
        var state = open();
        var y = window.scrollY;
        document.body.innerHTML = fresh;
        restore(state);
        window.scrollTo(0, y);
        last = fresh;
      })
      .catch(function () {})
      .finally(function () { running = false; });
  }, ms);
})();
