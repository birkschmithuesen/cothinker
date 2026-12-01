
(function () {
  if (!document.querySelector('.phasenav')) { return; }
  var BASIS = '__BASIS__';
  var BASIS_TEIL = '__BASIS_TEIL__';

  function friskeNonce() {
    return fetch(BASIS_TEIL + 'stand' + location.search, { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (!text) { return null; }
        var quelle = new DOMParser().parseFromString(text, 'text/html')
          .getElementById('nonce');
        if (!quelle) { return null; }
        var feld = document.getElementById('nonce');
        if (feld) { feld.value = quelle.value; }
        return quelle.value;
      })
      .catch(function () { return null; });
  }
  function sendePhase(phase, zweiter) {
    return fetch(BASIS + 'chat/phase', {
      method: 'POST', cache: 'no-store',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        nonce: (document.getElementById('nonce') || {}).value || '',
        nummer: parseInt(phase.dataset.phase, 10),
        bestaetigt: 1
      })
    }).then(function (r) {
      if (r.status === 403 && !zweiter) {
        return friskeNonce().then(function () { return sendePhase(phase, true); });
      }
      return r;
    });
  }
  var fehlerTakt = null;
  function zeigeFehler(satz) {
    var feld = document.getElementById('fehler');
    if (!feld) { return; }
    feld.textContent = satz || __SHEET_FEHLER_NETZ__;
    feld.hidden = false;
    if (fehlerTakt) { clearTimeout(fehlerTakt); }
    fehlerTakt = setTimeout(function () { feld.hidden = true; feld.textContent = ''; }, 8000);
  }
  function ladeStepper() {
    fetch(BASIS_TEIL + 'roadmap', { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (!text) { return; }
        var doc = new DOMParser().parseFromString(text, 'text/html');
        var frisch = doc.body ? doc.body.firstElementChild : null;
        var ziel = document.getElementById('roadmap');
        if (frisch && ziel) { ziel.outerHTML = frisch.outerHTML; }
        // Bugfix ((scrubbed-name) Live-Test (scrubbed-date), "CoThinker-Tab verschwindet
        // nach der Schaerfung"): dieser Tausch aenderte ``#roadmap`` ohne
        // Tab-Knopf/Panel nachzuziehen -- bis zu 10 s falsch, siehe
        // ``_VEREINT_JS``s ``synchronisiereBuehneTab``.
        if (window.buehneSyncTab) { window.buehneSyncTab(); }
      })
      .catch(function () {});
  }

  var sheetOffenFuer = null;
  function zeigeHinweisEinmal() {
    var hinweis = document.getElementById('stepper-hinweis');
    if (!hinweis) { return; }
    try {
      if (localStorage.getItem('it_stepper_hinweis_gesehen')) { return; }
    } catch (e) { return; }
    hinweis.hidden = false;
  }
  zeigeHinweisEinmal();
  function verbergeHinweis() {
    var hinweis = document.getElementById('stepper-hinweis');
    if (hinweis) { hinweis.hidden = true; }
    try { localStorage.setItem('it_stepper_hinweis_gesehen', '1'); } catch (e) {}
  }
  // Oeffnen: Tap auf ein Segment ODER einen der Pfeile.
  function oeffneSheet(quelle) {
    var sheet = document.getElementById('phasensheet');
    if (!sheet || !quelle) { return; }
    sheetOffenFuer = quelle;
    document.getElementById('phasensheet-titel').textContent = quelle.dataset.bezeichnung || '';
    document.getElementById('phasensheet-satz').textContent = quelle.dataset.satz || '';
    var bereit = quelle.dataset.bereit !== '0';
    document.getElementById('phasensheet-status').textContent = bereit
      ? __SHEET_STATUS_BEREIT__
      : __SHEET_STATUS_OFFEN__.replace('{was}', quelle.dataset.fehlt || '');
    document.getElementById('phasensheet-los').textContent =
      __SHEET_GEHE_ZU__.replace('{bezeichnung}', quelle.dataset.bezeichnung || '');
    sheet.hidden = false;
    verbergeHinweis();
  }
  // Schliessen auf drei Wegen ((scrubbed-name), Nachtrag): "Hier bleiben", Tap auf
  // den abgedunkelten Hintergrund, und -- in oeffneSheet()s Aufrufer
  // unten -- nach einem erfolgreichen "Weiter zu".
  function schliesseSheet() {
    var sheet = document.getElementById('phasensheet');
    if (sheet) { sheet.hidden = true; }
    sheetOffenFuer = null;
  }
  document.addEventListener('click', function (ev) {
    var segment = ev.target.closest ? ev.target.closest('.stepper-segment') : null;
    if (segment && segment.dataset.phase) { oeffneSheet(segment); return; }
    var pfeilKnopf = ev.target.closest
      ? ev.target.closest('.phasenav-zurueck, .phasenav-vor') : null;
    if (pfeilKnopf && pfeilKnopf.tagName === 'BUTTON') { oeffneSheet(pfeilKnopf); return; }
    if (ev.target.closest && ev.target.closest('#phasensheet-bleib')) {
      schliesseSheet(); return;
    }
    if (ev.target.closest && ev.target.closest('.sheet-hintergrund')) {
      schliesseSheet(); return;
    }
    var los = ev.target.closest ? ev.target.closest('#phasensheet-los') : null;
    if (los && sheetOffenFuer) {
      var phase = sheetOffenFuer;
      los.disabled = true;
      sendePhase(phase).then(function (r) {
        los.disabled = false;
        if (r && r.ok) {
          schliesseSheet();
          ladeStepper();
          return;
        }
        if (r) {
          r.text().then(function (satz) { zeigeFehler((satz || '').trim()); },
                       function () { zeigeFehler(''); });
        } else {
          zeigeFehler('');
        }
      }).catch(function () { los.disabled = false; zeigeFehler(''); });
    }
  });
})();
