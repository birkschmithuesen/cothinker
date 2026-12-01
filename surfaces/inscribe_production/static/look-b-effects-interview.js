
  (function interviewModus() {
    var fuss = el('fuss');
    var uhr = el('uhr');
    if (!fuss || !uhr) { return; }
    var wurzel = document.documentElement;
    var will = false;
    var sperre = null;      // null, 'unterwegs' oder das WakeLockSentinel
    var anfrage = 0;

    var leitfaden = document.createElement('details');
    leitfaden.id = 'ux-leitfaden';
    leitfaden.hidden = true;
    var titel = document.createElement('summary');
    titel.textContent = TEXTE.leitfaden || '';
    var inhalt = document.createElement('div');
    inhalt.className = 'ux-leitfaden-text';
    leitfaden.appendChild(titel);
    leitfaden.appendChild(inhalt);
    fuss.insertBefore(leitfaden, fuss.firstChild);

    var fuelle = function () {
      var quelle = document.querySelector('pre.leitfaden');
      var text = quelle ? (quelle.textContent || '').trim() : '';
      inhalt.textContent = text;
      leitfaden.open = false;
      leitfaden.hidden = !text;
    };

    var lass = function (s) {
      if (!s || !s.release) { return; }
      try {
        var r = s.release();
        if (r && r.catch) { r.catch(function () {}); }
      } catch (e) { /* schon frei */ }
    };
    var gibFrei = function () {
      anfrage++;
      var s = sperre;
      sperre = null;
      if (s && s !== 'unterwegs') { lass(s); }
    };
    var halte = function () {
      if (!will || sperre || document.hidden) { return; }
      if (!('wakeLock' in navigator) || !navigator.wakeLock ||
          !navigator.wakeLock.request) { return; }
      var nr = ++anfrage;
      sperre = 'unterwegs';
      try {
        Promise.resolve(navigator.wakeLock.request('screen')).then(function (s) {
          if (nr !== anfrage) { lass(s); return; }
          sperre = s || null;
          if (s && s.addEventListener) {
            s.addEventListener('release', function () {
              if (sperre === s) { sperre = null; }
            });
          }
        }, function () { if (nr === anfrage) { sperre = null; } });
      } catch (e) { sperre = null; }
    };

    var pruefe = function () {
      var an = fuss.dataset.interview === '1' && !uhr.hidden;
      if (an === will) { return; }
      will = an;
      if (an) {
        fuelle();
        wurzel.setAttribute('data-ux-interview', '1');
        halte();
      } else {
        wurzel.removeAttribute('data-ux-interview');
        leitfaden.hidden = true;
        gibFrei();
      }
    };

    new MutationObserver(pruefe).observe(
      fuss, { attributes: true, attributeFilter: ['data-interview'] });
    new MutationObserver(pruefe).observe(
      uhr, { attributes: true, attributeFilter: ['hidden'] });
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) { gibFrei(); } else { halte(); }
    });
    window.addEventListener('pagehide', gibFrei);
    pruefe();
  })();
