
  (function denkt() {
    var feld = el('tippt');
    if (!feld) { return; }
    var pruefe = function () {
      feld.dataset.uxDenkt = (feld.textContent || '').trim() ? '1' : '0';
    };
    new MutationObserver(pruefe).observe(
      feld, { childList: true, characterData: true, subtree: true });
    pruefe();
  })();
