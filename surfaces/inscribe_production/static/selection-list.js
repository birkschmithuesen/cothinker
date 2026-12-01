
(function () {
  var BASIS = '__BASIS__';
  var BASIS_TEIL = '__BASIS_TEIL__';
  var ZAEHLER = { fragen: __AUSWAHL_ZAEHLER_FRAGEN__, schaerfung: __AUSWAHL_ZAEHLER_SCHAERFUNG__ };
  var FEHLER_NETZ = __AUSWAHL_FEHLER_NETZ__;
  var FEHLER_UNGUELTIG = __AUSWAHL_FEHLER_UNGUELTIG__;
  var KARTE_JA = __KARTE_JA__;
  var TAKT = window.buehneTakt || { gen: 0, unterwegs: 0, gesehen: function () {} };
  var unterwegs = {};
  var anzahlUnterwegs = 0;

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
  function sende(weg, nutzlast, zweiter) {
    var koerper = { nonce: (document.getElementById('nonce') || {}).value || '' };
    Object.keys(nutzlast).forEach(function (k) { koerper[k] = nutzlast[k]; });
    return fetch(BASIS + weg, {
      method: 'POST', cache: 'no-store',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(koerper)
    }).then(function (r) {
      if (r.status === 403 && !zweiter) {
        return friskeNonce().then(function () { return sende(weg, nutzlast, true); });
      }
      return r;
    });
  }
  var fehlerTakt = null;
  function zeigeFehler(text) {
    var feld = document.getElementById('fehler');
    if (!feld) { return; }
    feld.textContent = text || FEHLER_NETZ;
    feld.hidden = false;
    if (fehlerTakt) { clearTimeout(fehlerTakt); }
    fehlerTakt = setTimeout(function () { feld.hidden = true; feld.textContent = ''; }, 8000);
  }
  function zaehle(panel) {
    var feld = panel.querySelector('.auswahl-zaehler');
    if (!feld) { return; }
    var n = { ja: 0, nein: 0, schaerfen: 0, offen: 0 };
    panel.querySelectorAll('ul.auswahl li[data-nummer]').forEach(function (li) {
      var z = li.getAttribute('data-zustand');
      n[n.hasOwnProperty(z) ? z : 'offen'] += 1;
    });
    var vorlage = ZAEHLER[panel.getAttribute('data-liste')] || ZAEHLER.fragen;
    feld.textContent = vorlage.replace(/\{(ja|nein|schaerfen|offen)\}/g,
      function (_g, k) { return String(n[k]); });
  }
  function setze(li, wert) {
    li.setAttribute('data-zustand', wert || 'offen');
    li.querySelectorAll('.auswahl-knopf').forEach(function (k) {
      k.setAttribute('aria-pressed', k.getAttribute('data-wert') === wert ? 'true' : 'false');
    });
  }
  function wendeUnterwegsAn() {
    var panel = document.getElementById('buehne-panel');
    if (!panel || panel.getAttribute('data-ansicht') !== 'auswahl') { return; }
    Object.keys(unterwegs).forEach(function (nummer) {
      var li = panel.querySelector('li[data-nummer="' + nummer + '"]');
      if (li && li.getAttribute('data-zustand') !== (unterwegs[nummer] || 'offen')) {
        setze(li, unterwegs[nummer]);
      }
    });
    zaehle(panel);
  }
  function holePanel() {
    var tab = document.getElementById('tab-buehne');
    if (!tab) { return; }
    var gen = TAKT.gen;
    fetch(BASIS_TEIL + 'buehne', { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (text === null || anzahlUnterwegs > 0 || TAKT.gen !== gen) { return; }
        var doc = new DOMParser().parseFromString(text, 'text/html');
        if (!doc.body) { return; }
        TAKT.gesehen(doc.body.innerHTML);
        if (doc.body.innerHTML !== tab.innerHTML) {
          tab.innerHTML = doc.body.innerHTML;
        }
      })
      .catch(function () {});
  }
  // Scene-card navigation: which card is shown survives the panel reload.
  // null = the active card (the server's default).
  var kartenWahl = null;
  function zeigeKarte(nummer) {
    var panel = document.querySelector('#buehne-panel[data-ansicht="karten"]');
    if (!panel) { return; }
    var eintraege = Array.prototype.slice.call(panel.querySelectorAll('li.karte-eintrag'));
    if (!eintraege.length) { return; }
    var ziel = nummer === null ? panel.getAttribute('data-aktiv') : String(nummer);
    var index = -1;
    eintraege.forEach(function (li, i) {
      var an = li.getAttribute('data-nummer') === ziel;
      li.classList.toggle('gezeigt', an);
      if (an) { index = i; }
    });
    var zaehler = panel.querySelector('.karten-zaehler');
    if (zaehler && index >= 0) {
      zaehler.textContent = (zaehler.getAttribute('data-vorlage') || '').replace('{aktiv}', ziel);
    }
    var pfeile = panel.querySelectorAll('.karten-pfeil');
    pfeile.forEach(function (b) {
      var r = parseInt(b.getAttribute('data-richtung'), 10);
      b.disabled = index < 0 ? false : (r < 0 ? index === 0 : index === eintraege.length - 1);
    });
  }
  function blaettere(richtung) {
    var panel = document.querySelector('#buehne-panel[data-ansicht="karten"]');
    if (!panel) { return; }
    var eintraege = Array.prototype.slice.call(panel.querySelectorAll('li.karte-eintrag'));
    var pos = eintraege.findIndex(function (li) { return li.classList.contains('gezeigt'); });
    var neu = pos < 0 ? (richtung > 0 ? 0 : eintraege.length - 1) : pos + richtung;
    if (neu < 0 || neu >= eintraege.length) { return; }
    kartenWahl = parseInt(eintraege[neu].getAttribute('data-nummer'), 10);
    zeigeKarte(kartenWahl);
  }
  var tab = document.getElementById('tab-buehne');
  if (tab && window.MutationObserver) {
    new MutationObserver(function () {
      if (anzahlUnterwegs > 0) { wendeUnterwegsAn(); }
      zeigeKarte(kartenWahl);
    }).observe(tab, { childList: true });
  }
  zeigeKarte(kartenWahl);
  document.addEventListener('click', function (ev) {
    var ziel = ev.target && ev.target.closest ? ev.target : null;
    if (!ziel) { return; }
    var knopf = ziel.closest('#buehne-panel[data-ansicht="auswahl"] .auswahl-knopf');
    if (knopf) {
      ev.preventDefault();
      var panel = knopf.closest('#buehne-panel');
      var li = knopf.closest('li[data-nummer]');
      if (!li) { return; }
      var nummer = parseInt(li.getAttribute('data-nummer'), 10);
      var wert = knopf.getAttribute('aria-pressed') === 'true'
        ? '' : knopf.getAttribute('data-wert');
      setze(li, wert);
      zaehle(panel);
      unterwegs[nummer] = wert;
      anzahlUnterwegs += 1;
      TAKT.unterwegs = anzahlUnterwegs;
      sende('chat/auswahl', { liste: panel.getAttribute('data-liste'), nummer: nummer, wert: wert })
        .then(function (r) {
          if (!r.ok) { zeigeFehler(r.status === 400 ? FEHLER_UNGUELTIG : ''); }
          else if (wert === 'schaerfen' && document.querySelector('.tabs button[data-tab="chat"]')) {
            location.hash = '#chat';
          }
        })
        .catch(function () { zeigeFehler(); })
        .then(function () {
          anzahlUnterwegs -= 1;
          TAKT.unterwegs = anzahlUnterwegs;
          TAKT.gen += 1;
          if (unterwegs[nummer] === wert) { delete unterwegs[nummer]; }
          if (anzahlUnterwegs === 0) { holePanel(); }
        });
      return;
    }
    // Scene cards in the CoThinker: "Yes, save" saves and reloads the panel
    // (next card); "No, change" jumps to the chat for the feedback question.
    var kartenZeile = ziel.closest('#buehne-panel[data-ansicht="karten"] .karte-zeile');
    if (kartenZeile) {
      ev.preventDefault();
      kartenWahl = parseInt(kartenZeile.closest('li.karte-eintrag').getAttribute('data-nummer'), 10);
      zeigeKarte(kartenWahl);
      if (tab) { tab.scrollTop = 0; }
      return;
    }
    var kartenPfeil = ziel.closest('#buehne-panel[data-ansicht="karten"] .karten-pfeil');
    if (kartenPfeil) {
      ev.preventDefault();
      blaettere(parseInt(kartenPfeil.getAttribute('data-richtung'), 10));
      return;
    }
    if (ziel.closest('#buehne-panel[data-ansicht="karten"] .karte-zurueck')) {
      ev.preventDefault();
      kartenWahl = null;
      zeigeKarte(null);
      if (tab) { tab.scrollTop = 0; }
      return;
    }
    var kartenKnopf = ziel.closest('#buehne-panel[data-ansicht="karten"] .karte-knopf');
    if (kartenKnopf) {
      ev.preventDefault();
      kartenWahl = null;
      if (kartenKnopf.disabled) { return; }
      var aktion = kartenKnopf.getAttribute('data-aktion');
      var kartenNummer = parseInt(kartenKnopf.getAttribute('data-nummer'), 10);
      kartenKnopf.closest('.karte-aktionen').querySelectorAll('button')
        .forEach(function (b) { b.disabled = true; });
      sende('chat/karte', { aktion: aktion, nummer: kartenNummer })
        .then(function (r) {
          if (!r.ok) { zeigeFehler(); return; }
          // "No, change" and "Clear the questions" both continue in the
          // chat (feedback note, or the questions one by one); "Skip
          // questions" and "Yes, save" stay on the card panel.
          if ((aktion === 'aendern' || aktion === 'klaeren')
              && document.querySelector('.tabs button[data-tab="chat"]')) {
            location.hash = '#chat';
          }
        })
        .catch(function () { zeigeFehler(); })
        .then(function () { setTimeout(holePanel, 1500); });
      return;
    }
    // A changed card confirmed in the chat ("Yes, save card"): the click
    // itself goes through the chat button path; here only the jump back.
    var chatKnopf = ziel.closest('.leiste button');
    if (chatKnopf && KARTE_JA && chatKnopf.textContent === KARTE_JA
        && document.querySelector('.tabs button[data-tab="buehne"]')) {
      setTimeout(function () { location.hash = '#buehne'; holePanel(); }, 700);
      return;
    }
    var fertig = ziel.closest('#buehne-panel[data-ansicht="auswahl"] .auswahl-fertig');
    if (fertig) {
      ev.preventDefault();
      if (fertig.disabled) { return; }
      fertig.disabled = true;
      var liste = fertig.closest('#buehne-panel').getAttribute('data-liste');
      sende('chat/auswahl_fertig', { liste: liste })
        .then(function (r) {
          fertig.disabled = false;
          if (!r.ok) { zeigeFehler(); return; }
          if (document.querySelector('.tabs button[data-tab="chat"]')) {
            location.hash = '#chat';
          }
        })
        .catch(function () { fertig.disabled = false; zeigeFehler(); });
    }
  });
})();
