
  (function momente() {
    var vorhang = document.createElement('div');
    vorhang.id = 'ux-vorhang';
    vorhang.setAttribute('aria-hidden', 'true');
    var ansage = document.createElement('div');
    ansage.id = 'ux-ansage';
    ansage.setAttribute('aria-hidden', 'true');
    ansage.hidden = true;
    var name = document.createElement('b');
    ansage.appendChild(name);
    var kasten = document.createElement('div');
    kasten.id = 'ux-belohnung';
    kasten.hidden = true;
    kasten.setAttribute('aria-live', 'polite');
    var kopf = document.createElement('b');
    var satz = document.createElement('p');
    kasten.appendChild(kopf);
    kasten.appendChild(satz);
    document.body.appendChild(vorhang);
    document.body.appendChild(ansage);
    document.body.appendChild(kasten);

    var belohnungTakt = null;
    // ``art`` traegt, WOFUER belohnt wird: nur der Aktwechsel darf
    // auftreten, die Bestaetigung nach einem Interview kommt ruhig
    // (P2, Aufgabe 2: Effekte nur beim Phasenwechsel).
    var belohne = function (titel, text, art) {
      if (!titel) { return; }
      kasten.dataset.art = art || '';
      kopf.textContent = titel;
      satz.textContent = text || '';
      kasten.hidden = false;
      kasten.dataset.an = '1';
      if (belohnungTakt) { clearTimeout(belohnungTakt); }
      belohnungTakt = setTimeout(function () {
        kasten.hidden = true;
        kasten.dataset.an = '0';
      }, 4200);
    };

    var moment = function (titel) {
      name.textContent = titel || '';
      if (RUHIG) {
        // Kein Effekt -- die Ansage allein, und die bleibt lesbar stehen.
        ansage.hidden = false;
        setTimeout(function () { ansage.hidden = true; }, 900);
        return;
      }
      vorhang.dataset.an = '1';
      setTimeout(function () { ansage.hidden = false; },
                 MOMENT === 'vorhang' ? Math.round(TAKT_MOMENT * 0.35) : 0);
      setTimeout(function () {
        vorhang.dataset.an = '0';
        ansage.hidden = true;
      }, TAKT_MOMENT + 40);
    };

    // Der ZWEITE Druck auf einen Akt-Knopf: Karte W hat beim ersten die
    // Rueckfrage hineingeschrieben (data-sicher="1").
    document.addEventListener('click', function (ev) {
      var knopf = ev.target.closest ? ev.target.closest('.phase-knopf') : null;
      if (!knopf || knopf.dataset.sicher !== '1') { return; }
      var vorher = document.querySelector('.phase.aktiv .phase-knopf');
      moment(knopf.dataset.bezeichnung || '');
      if (vorher && vorher !== knopf) {
        belohne(TEXTE.belohnung_akt, (TEXTE.belohnung_akt_satz || '')
          .replace('{akt}', (vorher.dataset.bezeichnung || '')), 'akt');
      }
    });

    // Ein Interview ist eingetroffen: data-interview 1 -> 0, und die
    // Warteschlange ist leer.
    var fuss = el('fuss');
    var warte = el('warteschlange');
    if (!fuss) { return; }
    var lief = fuss.dataset.interview === '1';
    var pruefe = function () {
      var an = fuss.dataset.interview === '1';
      var laden = !!(warte && (warte.textContent || '').trim());
      if (lief && !an && !laden) {
        belohne(TEXTE.belohnung_aufnahme, TEXTE.belohnung_aufnahme_satz,
                'aufnahme');
        lief = false;
      }
      if (an) { lief = true; }
    };
    new MutationObserver(pruefe).observe(
      fuss, { attributes: true, attributeFilter: ['data-interview'] });
    if (warte) {
      new MutationObserver(pruefe).observe(
        warte, { childList: true, characterData: true, subtree: true });
    }
  })();
