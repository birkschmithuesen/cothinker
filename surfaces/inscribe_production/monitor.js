// CoThinker — InScribe production monitor: soft reload (issue #347).
// Re-fetches the page every data-reload-ms, swaps <body>, reopens every
// <details> that was open, matched by its data-key or else its summary text
// (a ticker summary carries an age that changes every minute, issue #359).
(function () {
  var ms = parseInt(document.body.getAttribute('data-reload-ms'), 10);
  if (!ms) { return; }
  function keyOf(d) {
    var s = d.querySelector(':scope > summary');
    return d.getAttribute('data-key') || (s ? s.textContent.trim() : '');
  }
  setInterval(function () {
    var open = {};
    document.querySelectorAll('details[open]').forEach(function (d) { open[keyOf(d)] = true; });
    fetch(location.href, { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (!text) { return; }
        var doc = new DOMParser().parseFromString(text, 'text/html');
        if (!doc.body) { return; }
        document.body.innerHTML = doc.body.innerHTML;
        document.querySelectorAll('details').forEach(function (d) {
          if (open[keyOf(d)]) { d.setAttribute('open', ''); }
        });
      })
      .catch(function () {});
  }, ms);
})();
