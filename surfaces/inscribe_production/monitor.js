// CoThinker — InScribe production monitor: soft reload (issue #347).
// Re-fetches the page every data-reload-ms, swaps <body>, reopens every
// <details> that was open, matched by its summary text.
(function () {
  var ms = parseInt(document.body.getAttribute('data-reload-ms'), 10);
  if (!ms) { return; }
  setInterval(function () {
    var open = {};
    document.querySelectorAll('details[open] > summary').forEach(function (s) {
      open[s.textContent.trim()] = true;
    });
    fetch(location.href, { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (!text) { return; }
        var doc = new DOMParser().parseFromString(text, 'text/html');
        if (!doc.body) { return; }
        document.body.innerHTML = doc.body.innerHTML;
        document.querySelectorAll('details > summary').forEach(function (s) {
          if (open[s.textContent.trim()]) { s.parentElement.setAttribute('open', ''); }
        });
      })
      .catch(function () {});
  }, ms);
})();
