
  (function aufnahme() {
    var knopf = el('interview');
    var fuss = el('fuss');
    var warte = el('warteschlange');
    if (!knopf || !fuss) { return; }

    // Die zweite Zeile NEBEN dem Knopf: _CHAT_JS setzt dort textContent.
    var zeile = document.createElement('div');
    zeile.id = 'ux-rec-zeile';
    knopf.parentNode.insertBefore(zeile, knopf.nextSibling);
    knopf.setAttribute('aria-describedby', 'ux-rec-zeile');

    var gedrueckt = 0;
    var zustand = null;

    var setze = function (neu) {
      // Farbe allein traegt keinen Zustand: der Text sagt ihn auch. Die
      // Pause bleibt im Attribut "laeuft" (der Modus ist an), bekommt aber
      // ihren eigenen Satz -- vorher stand dort "Aufnahme laeuft."
      // neben einer stehenden Uhr (P2, Aufgabe 2).
      // Nachtfix (scrubbed-date): ohne eigene Sitzung (data-fremd) ist "pausiert"
      // nur fuer DIESES Telefon wahr -- ein anderes kann gerade aufnehmen.
      var satz = (neu === 'laeuft' && knopf.dataset.fremd === '1') ? TEXTE.rec_fremd
        : (neu === 'laeuft' && knopf.dataset.pausiert === '1')
        ? TEXTE.rec_pausiert : TEXTE['rec_' + neu];
      if (zeile.textContent !== (satz || '')) { zeile.textContent = satz || ''; }
      if (neu === zustand) { return; }
      zustand = neu;
      knopf.dataset.uxZustand = neu;
      knopf.setAttribute('aria-busy',
        (neu === 'startet' || neu === 'laedt') ? 'true' : 'false');
    };

    var uhr = el('uhr');
    var lies = function () {
      var an = fuss.dataset.interview === '1';
      var laden = !!(warte && (warte.textContent || '').trim());
      // data-interview="1" setzt _CHAT_JS schon beim Druck, BEVOR das
      // Mikrofon da ist (Browserlauf (scrubbed-date)). "laeuft" erst, wenn die
      // Uhr steht -- sie geht erst mit dem Recorder an -- oder wenn das
      // Telefon eine Pause zeigt (dann laeuft hier nichts, aber der Modus
      // ist an, wie bisher).
      // Nachtfix (scrubbed-date): data-startet (Tipp bis r.start()) gewinnt vor
      // einer noch sichtbaren Uhr -- unabhaengig vom Uhr-Weg in _CHAT_JS.
      if (an && knopf.dataset.startet === '1') { setze('startet'); return; }
      var nimmt = !uhr || !uhr.hidden || knopf.dataset.pausiert === '1';
      if (an && nimmt) { setze('laeuft'); return; }
      if (an) { setze('startet'); return; }
      if (laden) { setze('laedt'); return; }
      // Nach dem Druck bleibt "startet" stehen, bis der Poll den Modus
      // meldet -- bei einer Mikrofonfreigabe sind das leicht zwei
      // Sekunden, und genau da wurde in (scrubbed-name) nachgedrueckt.
      if (gedrueckt && Date.now() - gedrueckt < 20000) { setze('startet'); return; }
      setze('ruht');
    };

    knopf.addEventListener('click', function () {
      // Kein Abfangen dieses Klicks in irgendeiner Form: _CHAT_JS muss
      // ihn weiterhin unveraendert sehen (Befund 1).
      gedrueckt = (fuss.dataset.interview === '1') ? 0 : Date.now();
      lies();
    });

    new MutationObserver(function () {
      if (fuss.dataset.interview === '1') { gedrueckt = 0; }
      lies();
    }).observe(fuss, { attributes: true, attributeFilter: ['data-interview'] });
    new MutationObserver(lies).observe(
      knopf, { attributes: true, attributeFilter: ['data-pausiert', 'data-fremd', 'data-startet'] });
    if (uhr) {
      new MutationObserver(lies).observe(
        uhr, { attributes: true, attributeFilter: ['hidden'] });
    }

    if (warte) {
      new MutationObserver(lies).observe(
        warte, { childList: true, characterData: true, subtree: true });
    }
    lies();
  })();
