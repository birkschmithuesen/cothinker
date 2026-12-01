
(function () {
  var TABS = __TABS__;
  var VORGABE = '__VORGABE__';
  // Die Basis aller Endpunkte dieser Seite: sie liegt unter /g/<token>, die
  // Endpunkte eine Ebene tiefer. Jedes IIFE deklariert sie selbst -- sie
  // teilen keinen Gueltigkeitsbereich.
  var BASIS = '__BASIS__';
  // Die Basis des Nachlade-Endpunkts: /g/<token>/teil/.
  var BASIS_TEIL = '__BASIS_TEIL__';
  // Der Tab steht als BLOSSES Wort im Fragment (#chat, #stand, #textbuch) --
  // damit ein geteilter Rollenlink dieselbe Form hat wie auf der
  // Probenansicht: #textbuch&figur=Leyla.
  // CoThinker-Root-Cause-Fix ((scrubbed-name) (scrubbed-date)): ``buehne`` steht jetzt IMMER
  // in TABS (das Panel existiert immer im Dokument, nur ``hidden`` je nach
  // Phase) -- ``lies()`` muss den alten Rueckfall deshalb selbst nachbauen,
  // nicht mehr ueber ein fehlendes Array-Element: ein mitgebrachtes
  // ``#buehne`` (alter Link) ausserhalb Phase 4 (oder Phase 1 mit
  // Begriffsboard) faellt weiterhin auf VORGABE zurueck, genau wie zuvor.
  // Karte (scrubbed-card): der CoThinker steht in Phase 4 (Buehnenkarten) UND in
  // Phase 1, wenn das Profil das Begriffsboard faehrt (``#roadmap`` traegt
  // dann ``data-begriffsboard="1"``, gesetzt von ``_leiste_html``).
  // (scrubbed-name) (scrubbed-date): mit demselben Merkmal auch Phase 2 (Fragenuebersicht).
  function istCoThinkerPhase() {
    var rm = document.getElementById('roadmap');
    if (!rm) { return false; }
    var p = rm.dataset.aktivePhase;
    // (scrubbed-name) (scrubbed-date): auch Phase 5 -- dort steht die Sortierliste der
    // Interview-Zuordnung (Yes/No) im CoThinker-Tab.
    return p === '4' || p === '5' || __KARTEN_PHASE__((p === '1' || p === '2') && rm.dataset.begriffsboard === '1');
  }
  var lies = function () {
    var teile = location.hash.replace(/^#/, '').split('&');
    for (var i = 0; i < teile.length; i++) {
      if (TABS.indexOf(teile[i]) >= 0) {
        if (teile[i] === 'buehne' && !istCoThinkerPhase()) { continue; }
        return teile[i];
      }
    }
    return VORGABE;
  };
  var zeige = function (name) {
    TABS.forEach(function (tab) {
      var panel = document.getElementById('tab-' + tab);
      if (panel) { panel.hidden = tab !== name; }
      var knopf = document.querySelector('.tabs button[data-tab="' + tab + '"]');
      if (knopf) { knopf.setAttribute('aria-selected', tab === name ? 'true' : 'false'); }
    });
    document.body.dataset.tab = name;
    if (name === 'textbuch' && typeof ladeTextbuch === 'function') { ladeTextbuch(); }
    // Der unaufdringliche Marker ((scrubbed-name), Feedback b) gilt nur, solange der
    // Tab nicht vorn ist -- ein Oeffnen raeumt ihn weg, kein zweiter Weg.
    if (name === 'buehne') {
      var buehneKnopf = document.querySelector('.tabs button[data-tab="buehne"]');
      if (buehneKnopf) { delete buehneKnopf.dataset.neu; }
      // Beim Oeffnen sofort frisch holen, nicht bis zum naechsten Takt
      // (bis zu NACHLADEN_MS) einen veralteten Stand zeigen.
      if (typeof ladeBuehne === 'function') { ladeBuehne(); }
    }
    // Dasselbe Muster fuer das Stand-Panel ((scrubbed-name) (scrubbed-date), "Neu"-Marker):
    // ein im Hintergrund gefundener Stand setzt nur den Punkt am Tab-Knopf
    // (``ladeStand()``), das Oeffnen raeumt ihn weg und holt sofort frisch.
    if (name === 'stand') {
      var standKnopf = document.querySelector('.tabs button[data-tab="stand"]');
      if (standKnopf) { delete standKnopf.dataset.neu; }
      if (typeof ladeStand === 'function') { ladeStand(); }
    }
  };
  var setze = function (name) {
    var teile = location.hash.replace(/^#/, '').split('&').filter(function (t) {
      return t && TABS.indexOf(t) < 0;
    });
    // Ueber location.hash, damit die Zurueck-Taste des Handys den vorigen
    // Tab wiederherstellt -- und damit ein kopierter Link der ist, den man
    // gerade sieht. Umgeschaltet wird NUR ueber hidden: ein Seitenwechsel
    // riesse Aufnahme, halb getippte Nachricht und laufenden Strom mit.
    location.hash = '#' + [name].concat(teile).join('&');
  };
  // Fix-Runde 1, Review-Befund 1: ein 403 heisst fast immer "Nonce
  // abgelaufen" -- einmal auffrischen (ueber den leichten Stand-Ausschnitt,
  // kein kompletter Chat-Poll noetig), dann genau EIN zweiter Versuch.
  // Derselbe Grundsatz wie ``web_chat.postJson``, nur ohne dessen Scope.
  function friskeNonce() {
    // Ueber DOMParser gelesen, nicht per Textsuche nach dem Attribut: eine
    // Regex mit dem woertlichen Attributnamen stuende als Text im
    // ausgelieferten Skript und waere damit ein ZWEITES "id=nonce" auf der
    // Seite (Review der Fix-Runde, Gegenprobe zu
    // ``test_nur_eine_nonce_id_in_der_vereinten_seite``).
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
    feld.textContent = satz || __FEHLER_NETZ__;
    feld.hidden = false;
    if (fehlerTakt) { clearTimeout(fehlerTakt); }
    fehlerTakt = setTimeout(function () { feld.hidden = true; feld.textContent = ''; }, 8000);
  }
  // Ein neu "bewaffneter" Knopf (zweiter Klick wechselt die Phase)
  // entwaffnet jeden anderen -- zwei offene Rueckfragen waeren nicht mehr
  // eindeutig zuzuordnen (Fix-Runde 1, Review-Befund 3).
  function entwaffneAlle(ausser) {
    document.querySelectorAll('.phase-knopf[data-sicher="1"]').forEach(function (b) {
      if (b === ausser) { return; }
      b.removeAttribute('data-sicher');
      if (b.dataset.beschriftung) { b.textContent = b.dataset.beschriftung; }
      var abbrechen = document.querySelector(
        '.phase-abbrechen[data-phase="' + b.dataset.phase + '"]');
      if (abbrechen) { abbrechen.hidden = true; }
    });
  }
  // UX-Knoepfe Abschnitt 4 ((scrubbed-date)): die Rueckfrage steht nur noch,
  // wenn ``data-bereit="0"`` ist -- und nennt dann, was fehlt, statt
  // generisch "Wirklich zu X?" zu fragen. Ein zweiter Klick auf denselben
  // Knopf ist das Ja, der kleine ``.phase-abbrechen`` daneben das Nein.
  function bewaffne(phase) {
    phase.setAttribute('data-sicher', '1');
    phase.dataset.beschriftung = phase.textContent;
    phase.textContent = __FEHLT__.replace('{was}', phase.dataset.fehlt);
    var abbrechen = document.querySelector(
      '.phase-abbrechen[data-phase="' + phase.dataset.phase + '"]');
    if (abbrechen) { abbrechen.hidden = false; }
  }
  function springe(phase) {
    phase.disabled = true;
    sendePhase(phase).then(function (r) {
      phase.disabled = false;
      // Entwaffnen und die Beschriftung zuruecksetzen -- Erfolg, Fehler
      // und Netzausfall gleich (Fix-Runde 1, Review-Befund 3): ein
      // Knopf, der nach einem Fehlschlag auf der Rueckfrage stehen bleibt,
      // laedt zum blinden zweiten Klick ein. Im freien Fall (zurueck, oder
      // nach vorn mit erfuellter Voraussetzung) war der Knopf nie
      // bewaffnet -- dann ist hier nichts zurueckzusetzen.
      phase.removeAttribute('data-sicher');
      if (phase.dataset.beschriftung) { phase.textContent = phase.dataset.beschriftung; }
      var abbrechen = document.querySelector(
        '.phase-abbrechen[data-phase="' + phase.dataset.phase + '"]');
      if (abbrechen) { abbrechen.hidden = true; }
      if (r && r.ok) {
        // Teil B: nach einem erfolgreichen Sprung schliesst sich das Menue
        // selbst -- auf dem Handy nimmt es sonst Platz weg, den niemand
        // mehr braucht. VOR ``ladeRoadmap()``: die Funktion sichert
        // ``ziel.open`` (= ``warOffen``) und stellt es nach dem Austausch
        // wieder her -- faellt die Zeile hier weg, kaeme das Menue beim
        // naechsten Takt wieder offen zurueck.
        var roadmap = document.getElementById('roadmap');
        if (roadmap) roadmap.open = false;
        // Ein sofortiger Versuch -- er zeigt die neue Phase aber NICHT
        // zuverlaessig: der POST legt hier nur den Eingang ab, der Bot
        // verarbeitet ihn erst danach (eigener Prozess, eigener Takt).
        // Massgeblich bleibt der naechste periodische Takt unten
        // (hoechstens __NACHLADEN_MS__ ms), der dieselbe Funktion ruft.
        ladeRoadmap();
        // (scrubbed-name) (scrubbed-date): die Antwort auf einen Phasenklick (Rueckfrage,
        // Werkbank-Uebersicht vor Phase 5, Wiederherstellungs-Zeile) steht im
        // CHAT -- also den Chat-Tab nach vorn holen, sonst wird sie aus der
        // Werkbank heraus uebersehen.
        setze('chat');   // die Eintrittsnachricht kommt im Chat an
        return;
      }
      // Fehlschlag: KEIN Tab-Wechsel, und der Server-Satz steht im
      // Fehlerfeld (Review-Befund 1) -- derselbe Weg wie beim Senden
      // einer Chatnachricht (``web_chat.fehlerAus``), nur ohne dessen
      // Scope.
      if (r) {
        r.text().then(function (satz) { zeigeFehler((satz || '').trim()); },
                     function () { zeigeFehler(''); });
      } else {
        zeigeFehler('');
      }
    }).catch(function () {
      phase.disabled = false;
      phase.removeAttribute('data-sicher');
      if (phase.dataset.beschriftung) { phase.textContent = phase.dataset.beschriftung; }
      var abbrechen = document.querySelector(
        '.phase-abbrechen[data-phase="' + phase.dataset.phase + '"]');
      if (abbrechen) { abbrechen.hidden = true; }
      zeigeFehler('');
    });
  }
  document.addEventListener('click', function (ev) {
    // Teil B: ein Tap ausserhalb des Menues klappt es zu -- aber NIE ein
    // Klick auf die ``<summary>`` oder einen Knopf/eine Aufgabe DARIN, die
    // haben ihre eigene Logik weiter unten. Kein ``return`` danach: ein
    // Klick auf einen Tab-Knopf soll das Menue schliessen UND den Tab
    // wechseln.
    var roadmapOffen = document.getElementById('roadmap');
    if (roadmapOffen && roadmapOffen.open && !ev.target.closest('#roadmap')) {
      roadmapOffen.open = false;
    }
    var phase = ev.target.closest ? ev.target.closest('.phase-knopf') : null;
    if (phase) {
      if (phase.getAttribute('data-sicher') === '1') {
        // Zweiter Klick auf die Rueckfrage: Ja.
        springe(phase);
        return;
      }
      var aktiv = document.querySelector('.phase.aktiv .phase-knopf');
      var jetzige = aktiv ? parseInt(aktiv.dataset.phase, 10) : NaN;
      var ziel = parseInt(phase.dataset.phase, 10);
      var bereit = phase.dataset.bereit !== '0';
      entwaffneAlle(null);
      // Zurueck ist immer frei, nach vorn mit erfuellter Voraussetzung
      // ebenso -- ein Klick IST die Entscheidung der Gruppe (UX-Knoepfe
      // Abschnitt 4): kein Sofortsprung nur fuer eine fehlende
      // Voraussetzung nach vorn, dort fragt ``bewaffne`` konkret nach.
      if (bereit || (!isNaN(jetzige) && ziel <= jetzige)) {
        springe(phase);
      } else {
        bewaffne(phase);
      }
      return;
    }
    var abbrechen = ev.target.closest ? ev.target.closest('.phase-abbrechen') : null;
    if (abbrechen) {
      // Nein: die Rueckfrage wieder einklappen, ohne zu senden.
      entwaffneAlle(null);
      // Teil B: "Stay here" schliesst auch das Menue selbst.
      var roadmapNein = document.getElementById('roadmap');
      if (roadmapNein) { roadmapNein.open = false; }
      return;
    }
    var knopf = ev.target.closest ? ev.target.closest('.tabs button') : null;
    if (knopf) { setze(knopf.dataset.tab); return; }
    // Ein Klick auf eine Aufgabe der Roadmap springt zu ihrer Stelle --
    // Tab wechseln und, wo es ein Feld gibt, dorthin scrollen. Er setzt
    // KEINE Phase ((scrubbed-card): Datenstand ist nicht Absicht).
    var ziel = ev.target.closest ? ev.target.closest('[data-ziel-tab]') : null;
    if (!ziel) { return; }
    setze(ziel.dataset.zielTab);
    var feld = ziel.dataset.zielFeld;
    if (!feld) { return; }
    var stelle = document.querySelector('[data-feld="' + feld + '"]');
    if (stelle && stelle.scrollIntoView) { stelle.scrollIntoView({block: 'center'}); }
  });
  window.addEventListener('hashchange', function () { zeige(lies()); });
  // Nachgeladen wird das Stand-Panel IMMER -- auch verborgen (anderer Tab
  // vorn, Browser-Tab im Hintergrund), nur seltener ((scrubbed-name) (scrubbed-date),
  // Live-Test G3: "Four characters saved" kam im Chat an, die Werkbank
  // zeigte es nicht, weil niemand den Tab/das Fenster wieder sichtbar
  // gemacht hatte -- kein Datenverlust, nur verzoegerte Anzeige). Dieselben
  // zwei Sperren wie bisher gelten unveraendert weiter: Fokus in einem Feld
  // oder eine ungespeicherte Aenderung halten es an (Brief (scrubbed-date) abends).
  // Der <body> wird nie getauscht -- daran haengen Recorder, Eingabefeld und
  // Strom.
  var wirdBearbeitet = function () {
    var aktiv = document.activeElement;
    if (aktiv && aktiv.closest && aktiv.closest('.feld')) { return true; }
    return !!document.querySelector('.feld[data-schmutzig="1"]');
  };
  var laeuft = false;
  // Browser-serialisiert vs. Browser-serialisiert: ``panel.innerHTML`` legt
  // der Browser beim Setzen in seiner eigenen Form ab (Attributreihenfolge,
  // Anfuehrungszeichen, ...); der roh vom Server geholte Text ist das nie.
  // Ein Vergleich roh-gegen-DOM faende deshalb NIE Gleichheit, und der
  // Austausch liefe auf jedem Takt -- wie ``web._SCROLL_JS`` (web.py) wird
  // darum per ``DOMParser`` auf dieselbe Form normalisiert, bevor verglichen
  // wird, und der Vergleichswert (``panelLetzter``) kommt beim ersten Blick
  // aus derselben, schon browser-serialisierten Quelle: ``panel.innerHTML``.
  var panelLetzter = null;
  // Verborgen (Tab nicht vorn ODER Browser-Tab im Hintergrund) poll'en wir
  // nur jeden ``STAND_HINTERGRUND_FAKTOR``-ten Takt -- Ressourcenschonend
  // bleiben ((scrubbed-name)s Vorgabe), ohne ganz abzuschalten wie bisher.
  var STAND_HINTERGRUND_FAKTOR = 4;
  var standLetzterLauf = 0;
  var offene = function (panel) {
    var s = {};
    panel.querySelectorAll('details[open] > summary').forEach(function (el) {
      s[el.textContent.trim()] = true;
    });
    return s;
  };
  // Reine Entscheidungsfunktionen, ohne Abhaengigkeit zu DOM/Fetch -- wie
  // ``buehneBlaettern`` & Co. node-testbar herausloesbar
  // (tests/test_stand_hintergrund_js.py).
  function standTaktErlaubt(versteckt, letzterLauf, jetzt, taktMs, faktor) {
    if (!versteckt) { return true; }
    return (jetzt - letzterLauf) >= taktMs * faktor;
  }
  function standEntscheide(neu, alt, versteckt) {
    if (!neu || neu === alt) { return { aendern: false, markieren: false }; }
    if (versteckt) { return { aendern: false, markieren: true }; }
    return { aendern: true, markieren: false };
  }
  // Die Roadmap sitzt AUSSERHALB jedes Panels (immer sichtbar, unabhaengig
  // vom Tab) -- deshalb ein eigener Ausschnitt statt einer Abhaengigkeit
  // vom Stand-Panel-Gate (Fix-Runde 1, Review-Befund 2). Sie teilt sich den
  // Takt mit dem Stand-Panel (derselbe ``setInterval`` unten), nicht dessen
  // Sichtbarkeits- und Bearbeitet-Sperren -- die Roadmap hat keine
  // Eingabefelder.
  var roadmapLaeuft = false;
  // Wie ``panelLetzter``: beim ersten Blick aus der schon
  // browser-serialisierten Live-DOM gesetzt, NICHT erst aus der ersten
  // Antwort -- sonst waere die erste Antwort nie gleich (``null``) und
  // ``ladeRoadmap`` tauschte beim allerersten Takt immer, auch ohne
  // Aenderung (Fix-Runde 2, Review-Befund 1 Teil 2).
  var roadmapLetzter = null;
  // Benannt (statt anonym im ``setInterval``), damit ``zeige()`` sie beim
  // Oeffnen des Stand-Tabs sofort aufrufen kann -- wie ``ladeBuehne()`` es
  // fuer den ``buehne``-Zweig schon tut (s.u.), statt bis zu
  // ``__NACHLADEN_MS__`` auf den naechsten Takt zu warten.
  function ladeStand() {
    var panel = document.getElementById('tab-stand');
    if (!panel) { return; }
    if (panelLetzter === null) { panelLetzter = panel.innerHTML; }
    if (laeuft || wirdBearbeitet()) { return; }
    var versteckt = panel.hidden || document.hidden;
    var jetzt = Date.now();
    if (!standTaktErlaubt(versteckt, standLetzterLauf, jetzt, __NACHLADEN_MS__, STAND_HINTERGRUND_FAKTOR)) {
      return;
    }
    standLetzterLauf = jetzt;
    laeuft = true;
    // ``location.search`` reicht die gewaehlte Fassung weiter
    // (``?szene=<id>&fassung=<n>``, ``web.fassungswahl``) -- sonst spraenge
    // ein offen gelesener alter Text beim naechsten Takt auf den aktuellen
    // zurueck.
    fetch(BASIS_TEIL + 'stand' + location.search, { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (html) {
        if (!html) { return; }
        var doc = new DOMParser().parseFromString(html, 'text/html');
        var neu = doc.body ? doc.body.innerHTML : null;
        // Frisch ausgewertet, nicht die ``versteckt`` von oben: zwischen
        // Anfrage und Antwort kann der Tab sichtbar geworden sein (sofortiger
        // Abruf aus ``zeige()``).
        var entscheid = standEntscheide(neu, panelLetzter, panel.hidden || document.hidden);
        if (entscheid.markieren) {
          var standKnopf = document.querySelector('.tabs button[data-tab="stand"]');
          if (standKnopf) { standKnopf.dataset.neu = '1'; }
          return;
        }
        if (!entscheid.aendern) { return; }
        var zustand = offene(panel);
        // Mobile-App-Shell ((scrubbed-date)): ``panel`` ist seit dieser Karte
        // selbst der Scroll-Container (``.panel { overflow-y: auto }``),
        // nicht mehr das Dokument -- die Fassung wird also an seiner
        // eigenen ``scrollTop`` gesichert, nicht an ``window.scrollY``.
        var y = panel.scrollTop;
        panel.innerHTML = neu;
        panelLetzter = neu;
        panel.querySelectorAll('details > summary').forEach(function (el) {
          if (zustand[el.textContent.trim()]) { el.parentElement.setAttribute('open', ''); }
        });
        panel.scrollTop = y;
      })
      .catch(function () {})
      .finally(function () { laeuft = false; });
  }
  function ladeRoadmap() {
    var aktuell = document.getElementById('roadmap');
    if (!aktuell) { return; }
    if (roadmapLetzter === null) { roadmapLetzter = aktuell.outerHTML; }
    if (roadmapLaeuft || document.hidden) { return; }
    // Steht ein Knopf gerade mitten im Request (disabled), wuerde ein
    // Austausch jetzt seine laufende Antwort auf einen verwaisten Knoten
    // treffen lassen -- harmlos (die Antwort wirkt dann einfach nicht mehr
    // sichtbar), aber unnoetig: der naechste Takt reicht.
    if (aktuell.querySelector('.phase-knopf:disabled')) { return; }
    roadmapLaeuft = true;
    // Keine ``location.search`` hier -- die Roadmap kennt keine Fassungswahl,
    // anders als das Stand-Panel.
    fetch(BASIS_TEIL + 'roadmap', { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (!text) { return; }
        var doc = new DOMParser().parseFromString(text, 'text/html');
        var frisch = doc.body ? doc.body.firstElementChild : null;
        var neu = frisch ? frisch.outerHTML : null;
        if (!neu || neu === roadmapLetzter) { return; }
        var ziel = document.getElementById('roadmap');
        if (!ziel) { return; }
        // ``ziel`` IST das <details> -- anders als beim Stand-Panel gibt es
        // hier keine verschachtelten <details>, deren offener Zustand sich
        // per Summary-Text wiederfinden liesse (``offene()`` passt hier
        // nicht: sie sucht nur unter Nachkommen, nie am Element selbst).
        // Stattdessen direkt die eigene ``open``-Eigenschaft sichern und
        // zuruecksetzen (Fix-Runde 2, Review-Befund 1 Teil 1) -- sonst
        // klappt die aufgeklappte Liste bei jedem Takt lautlos wieder zu.
        var warOffen = ziel.open;
        // Ein gerade "bewaffneter" Knopf (zweiter Klick wechselt die Phase)
        // ueberlebt den Austausch -- sonst entwaffnet ein Nachladen
        // mitten in der Rueckfrage lautlos, und der naechste Klick trifft
        // ins Leere (Review-Befund 2/3 zusammen).
        var bewaffnet = ziel.querySelector('.phase-knopf[data-sicher="1"]');
        var bewaffneteNummer = bewaffnet ? bewaffnet.dataset.phase : null;
        ziel.outerHTML = neu;
        roadmapLetzter = neu;
        var neues = document.getElementById('roadmap');
        if (!neues) { return; }
        neues.open = warOffen;
        if (bewaffneteNummer) {
          var wiederKnopf = neues.querySelector(
            '.phase-knopf[data-phase="' + bewaffneteNummer + '"]');
          // Ueber ``bewaffne`` statt dieselben drei Zeilen zu wiederholen --
          // sie liest ``data-fehlt`` dabei frisch aus dem neu geladenen
          // Ausschnitt: hat sich die Luecke seit dem letzten Takt
          // geschlossen, aendert sich auch der Hinweistext.
          if (wiederKnopf) { bewaffne(wiederKnopf); }
        }
      })
      .catch(function () {})
      .finally(function () { roadmapLaeuft = false; });
  }
  // CoThinker-Root-Cause-Fix ((scrubbed-name) (scrubbed-date)): Tab-Knopf UND Panel folgen
  // der frisch geladenen Phase -- unabhaengig davon, wie die Gruppe in
  // Phase 4/5 (oder Phase 1/2 mit Begriffsboard) eingetreten ist (Chat,
  // Phasenleiste-Klick, "Ja speichern"). KEIN automatischer Tab-Wechsel beim
  // Erscheinen ((scrubbed-name): "no surprise jumps") -- nur beim VERLASSEN der
  // CoThinker-Phase, waehrend der Buehne-Tab gerade vorn ist, faellt die
  // Seite auf VORGABE zurueck, weil ihr Panel sonst leer verborgen vorn
  // staende.
  //
  // Eigene Funktion, auf ``window`` ((scrubbed-name) Live-Test (scrubbed-date), "Tab
  // verschwindet nach der Schaerfung"): ``_STEPPER_JS``s ``ladeStepper()``
  // ((scrubbed-name)-Stepper) tauscht ``#roadmap`` auf einem EIGENEN Weg -- bis dahin
  // sah nur dieser Takt hier (alle ``__NACHLADEN_MS__``, 10 s) nach, ob die
  // Phase noch zu Tab-Knopf und Panel passt. Jeder andere Tausch von
  // ``#roadmap`` rief diese Pruefung nicht mit auf, und bis zum naechsten
  // Takt konnte der Tab bis zu 10 s falsch stehen. ``_STEPPER_JS`` laeuft
  // als eigene IIFE NACH dieser hier (Reihenfolge in ``seite()``) und ruft
  // ``window.buehneSyncTab()`` deshalb sicher auf ein schon gesetztes Feld.
  function synchronisiereBuehneTab() {
    var buehnePanel = document.getElementById('tab-buehne');
    var buehneKnopf = document.querySelector('.tabs button[data-tab="buehne"]');
    if (buehnePanel && buehneKnopf) {
      var p4 = istCoThinkerPhase();
      buehneKnopf.hidden = !p4;
      if (!p4) {
        buehnePanel.hidden = true;
        delete buehneKnopf.dataset.neu;
        if (document.body.dataset.tab === 'buehne') { setze(VORGABE); }
      }
    }
  }
  window.buehneSyncTab = synchronisiereBuehneTab;
  setInterval(function () {
    // Im selben Takt wie das Stand-Panel (Review-Befund 2), aber ohne
    // dessen Gate: die Roadmap ist immer sichtbar, gleich welcher Tab vorn
    // ist.
    ladeRoadmap();
    synchronisiereBuehneTab();
    ladeStand();
  }, __NACHLADEN_MS__);
  // -- CoThinker-Panel: Live-Aktualisierung + unaufdringlicher Marker ------
  //
  // (scrubbed-name), Feedback b ((scrubbed-date)): der Bot "antwortet" im Brainstorm-Modus
  // NICHT im Chat -- eine neue Karte zeigt sich nur hier. Offen zeigt sich
  // eine neue Karte sofort (derselbe Takt wie Stand/Roadmap); geschlossen
  // reicht ein Punkt am Tab-Knopf (``data-neu``), kein Text, keine Zahl.
  //
  // Task 1 ((scrubbed-name) CoThinker-Tab clean, (scrubbed-date)): die Tafel bekam dazu
  // einen Browser-seitigen Verlauf (◀/▶), portiert aus
  // cothinker/stage/stage.py (SCRIPT, "verlauf"/"pos"/"male"/"zeige"/
  // "blaettern"/"verlaufUebernehmen"). EIN Grundsatz traegt die ganze
  // Portierung: der Zeiger in den Verlauf (``buehnePos``) lebt NUR hier im
  // Browser, nie auf dem Server, nie in einer DB-Spalte. Wer zurueckblaettert
  // und waehrenddessen eine neue Karte verpasst, wird nicht automatisch
  // dorthin verschoben -- nur die Navigationsleiste bekommt einen "neu:"-
  // Hinweis (``male()``s Regel). Anders als bei CoThinker gibt es hier aber
  // keine zweite "live"-Quelle neben dem Verlauf: "aktuell" (``pos===null``)
  // UND "die neueste Karte der Liste" sind bei uns dasselbe, es gibt also
  // kein eigenes ``letzte``-Objekt zu pflegen.
  //
  // Die fuenf reinen Funktionen unten (``buehneEscape``/``buehneVorschau``/
  // ``buehneBlaettern``/``buehneUebernehmen``/``buehneNavHtml``) haben KEINE
  // Abhaengigkeit zu DOM oder den ``buehne*``-Variablen -- absichtlich, damit
  // tests/test_buehne_nav_js.py sie woertlich herausloesen und unter Node
  // einzeln aufrufen kann (wie test_web_vereint_js_syntax.py es mit dem
  // ganzen <script>-Block tut, hier nur je Funktion).
  var buehneLetzter = null;
  // Fix (scrubbed-date) (Auswahlliste, (scrubbed-name)): ``gen`` zaehlt die fertigen
  // Tipp-POSTs, ``unterwegs`` die laufenden (gepflegt von ``_AUSWAHL_JS``).
  // Eine Panel-Antwort, deren Anfrage VOR dem letzten fertigen Tipp lief,
  // ist veraltet und wird verworfen -- sonst klappt die Zeile zurueck.
  // ``gesehen`` laesst ``holePanel`` ``buehneLetzter`` mitfuehren.
  var buehneTakt = window.buehneTakt = {
    gen: 0, unterwegs: 0,
    gesehen: function (html) { buehneLetzter = html; }
  };
  var buehneVerlauf = [];
  var buehnePos = null;
  var buehneBasis = '';
  var buehneZurueckText = '';
  var buehneNeuPraefix = '';

  function buehneEscape(s) {
    return String(s).replace(/[&<>"']/g, function (z) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[z];
    });
  }

  // Dieselbe sichere Markdown-Teilmenge wie ``web._buehne_inline``/
  // ``_buehne_markdown`` ((scrubbed-name) (scrubbed-date)) -- Fett vor Kursiv auf einer
  // bereits maskierten Zeile, sonst fraesse Kursiv die Fett-Sternpaare an.
  function buehneInline(zeile) {
    zeile = zeile.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    return zeile.replace(/\*([^*]+)\*/g, '<em>$1</em>');
  }

  // buehneMarkdown-Aequivalent zu ``web._buehne_markdown``: IMMER zuerst
  // maskieren (``buehneEscape``), erst danach die vier Regeln -- ein
  // woertliches ``<script>`` im Kartentext bleibt so Text, nie Markup.
  function buehneMarkdown(text) {
    var bloecke = [];
    var liste = [];
    function schliesseListe() {
      if (liste.length) {
        bloecke.push('<ul>' + liste.map(function (z) { return '<li>' + z + '</li>'; }).join('') + '</ul>');
        liste = [];
      }
    }
    var zeilen = buehneEscape(text || '').split('\n');
    for (var i = 0; i < zeilen.length; i++) {
      var zeile = zeilen[i].trim();
      if (!zeile) { schliesseListe(); continue; }
      var aufzaehlung = zeile.match(/^(?:-|•)\s+(.+)$/);
      if (aufzaehlung) { liste.push(buehneInline(aufzaehlung[1])); continue; }
      schliesseListe();
      var ueberschrift = zeile.match(/^\*\*([^*]+)\*\*$/);
      if (ueberschrift) {
        bloecke.push('<p class="buehne-ueberschrift"><strong>' + ueberschrift[1] + '</strong></p>');
        continue;
      }
      bloecke.push('<p>' + buehneInline(zeile) + '</p>');
    }
    schliesseListe();
    return bloecke.join('');
  }

  function buehneVorschau(text) {
    var t = (text || '').replace(/\s+/g, ' ').trim();
    return t.length > 40 ? t.slice(0, 40) + '…' : t;
  }

  // blaettern-Aequivalent: ``verlauf`` ist AELTESTE ZUERST (wie der
  // JSON-Baustein es liefert), "aktuell" ist sowohl ``pos===null`` als auch
  // (gleichbedeutend) der letzte Index -- ein Schritt, der dort landet,
  // wird deshalb zu ``null`` normalisiert statt den Index zu behalten.
  function buehneBlaettern(verlauf, pos, schritt) {
    if (!verlauf || verlauf.length < 2) { return (pos === undefined) ? null : pos; }
    var ziel = ((pos === null || pos === undefined) ? verlauf.length - 1 : pos) + schritt;
    if (ziel < 0) { ziel = 0; }
    if (ziel > verlauf.length - 1) { ziel = verlauf.length - 1; }
    return (ziel === verlauf.length - 1) ? null : ziel;
  }

  // verlaufUebernehmen-Aequivalent: der Leser folgt der CONTENT-id, nicht
  // dem Index -- faellt sie aus einer gedeckelten Liste heraus, wird die
  // AELTESTE verbliebene Position gehalten (CoThinkers Regel), nie ans Ende
  // gesprungen: ein Sprung waere der unerwartete Ortswechsel, den die ganze
  // Portierung vermeiden soll. ``basis`` ruehrt diese Funktion bewusst
  // nicht an -- das macht nur ``buehneZeige`` beim Umschalten selbst.
  function buehneUebernehmen(verlauf, pos, neuerVerlauf) {
    var hier = (pos !== null && pos !== undefined && verlauf && verlauf[pos])
      ? verlauf[pos].id : null;
    var neu = Array.isArray(neuerVerlauf) ? neuerVerlauf : [];
    var neuePos = pos;
    if (pos !== null && pos !== undefined) {
      var gefunden = -1;
      for (var i = 0; i < neu.length; i++) {
        if (neu[i].id === hier) { gefunden = i; break; }
      }
      neuePos = (gefunden >= 0) ? gefunden : (neu.length ? 0 : null);
    }
    return { verlauf: neu, pos: neuePos };
  }

  // male()-Aequivalent, nur der Text/die Markup-Zeichenkette -- das Einsetzen
  // ins DOM macht ``buehneNavRender()``. ``verlauf``/``pos`` wie oben,
  // ``basis`` ist die id, die beim Verlassen von "aktuell" galt (vgl.
  // CoThinkers ``zeige()``), ``zurueckText``/``neuPraefix`` kommen bereits
  // lokalisiert vom Server (siehe ``web._buehne_html``).
  function buehneNavHtml(verlauf, pos, basis, zurueckText, neuPraefix) {
    var n = verlauf ? verlauf.length : 0;
    if (n < 2) { return ''; }
    var i = (pos === null || pos === undefined) ? n - 1 : pos;
    var text = '<span class="zaehler">' + (i + 1) + '/' + n + '</span>';
    if (pos !== null && pos !== undefined) {
      text += ' <a href="#" data-v="live">' + buehneEscape(zurueckText) + '</a>';
      // Ein NEUER Stand waehrend des Zurueckblaetterns wird GEMELDET, nie
      // angesprungen -- das waere genau die "unexpected displacement", die
      // die Referenz ausdruecklich verbietet.
      if (basis && verlauf[n - 1] && verlauf[n - 1].id !== basis) {
        text += ' <span class="neu">' + buehneEscape(neuPraefix)
          + buehneEscape(buehneVorschau(verlauf[n - 1].text)) + '</span>';
      }
    }
    return (
      '<button type="button" data-v="zurueck"' + (i <= 0 ? ' disabled' : '') + '>◀</button>'
      + '<button type="button" data-v="vor"' + (i >= n - 1 ? ' disabled' : '') + '>▶</button>'
      + text
    );
  }

  function buehneNavRender() {
    var el = document.getElementById('buehne-nav');
    if (!el) { return; }
    el.innerHTML = buehneNavHtml(
      buehneVerlauf, buehnePos, buehneBasis, buehneZurueckText, buehneNeuPraefix
    );
  }

  // zeige()-Aequivalent: setzt die Tafel direkt aus dem Client-Verlauf --
  // ``innerHTML`` aus ``buehneMarkdown`` ((scrubbed-name) (scrubbed-date), vorher
  // ``textContent`` mit rohem Modelltext samt sichtbaren Sternchen), die
  // einzige Stelle, die Markup einfuegt, und die maskiert IMMER zuerst.
  // "aktuell" (``i===null``) liest dabei die NEUESTE Karte des Verlaufs --
  // bei uns dieselbe Quelle wie die naechste Serverantwort, es gibt kein
  // zweites ``letzte``-Objekt.
  function buehneZeige(i) {
    if (i !== null && buehnePos === null) {
      var letzte = buehneVerlauf.length ? buehneVerlauf[buehneVerlauf.length - 1] : null;
      buehneBasis = letzte ? letzte.id : '';
    }
    if (i === null) { buehneBasis = ''; }
    buehnePos = i;
    var tafel = document.getElementById('buehne-tafel');
    if (tafel) {
      var eintrag = (i === null)
        ? (buehneVerlauf.length ? buehneVerlauf[buehneVerlauf.length - 1] : null)
        : buehneVerlauf[i];
      if (eintrag) { tafel.innerHTML = buehneMarkdown(eintrag.text || ''); }
    }
    buehneNavRender();
  }

  function buehneAktiv() {
    // Phase 4 (oder Phase 1 mit Begriffsboard).
    return istCoThinkerPhase() && document.body.dataset.tab === 'buehne';
  }

  function buehneLiesDaten(doc) {
    var el = doc.getElementById('buehne-verlauf-daten');
    if (!el) { return null; }
    try { return JSON.parse(el.textContent); } catch (e) { return null; }
  }

  // Anfangszustand: aus dem bereits ausgelieferten Dokument lesen, nicht
  // erst auf den ersten Poll warten -- sonst zeigt die Nav-Leiste beim
  // ersten Rendern noch nichts, obwohl der Server schon Verlauf mitgab.
  (function () {
    var anfang = buehneLiesDaten(document);
    if (anfang) {
      buehneVerlauf = Array.isArray(anfang.karten) ? anfang.karten : [];
      buehneZurueckText = anfang.zurueck_text || '';
      buehneNeuPraefix = anfang.neu_praefix || '';
    }
    buehneNavRender();
  })();

  // Ein gemeinsamer Tipp-Schutz fuer Pfeiltasten -- noch ohne Vorbild in
  // dieser Datei (anders als web_chat.py's PTT-Code gibt es hier keine
  // ``tippt()``-Funktion zum Wiederverwenden), deshalb neu, aber nach
  // demselben Muster: Pfeiltasten sollen kein Eingabefeld unterbrechen.
  function tippt() {
    var el = document.activeElement;
    if (!el) { return false; }
    var tag = (el.tagName || '').toUpperCase();
    return tag === 'INPUT' || tag === 'TEXTAREA' || !!el.isContentEditable;
  }

  document.addEventListener('click', function (ev) {
    if (!buehneAktiv()) { return; }
    var t = ev.target && ev.target.closest ? ev.target.closest('#buehne-nav [data-v]') : null;
    if (!t) { return; }
    var was = t.getAttribute('data-v');
    if (was === 'zurueck') { buehneZeige(buehneBlaettern(buehneVerlauf, buehnePos, -1)); }
    else if (was === 'vor') { buehneZeige(buehneBlaettern(buehneVerlauf, buehnePos, 1)); }
    else if (was === 'live') { buehneZeige(null); }
    else { return; }
    ev.preventDefault();
  });

  document.addEventListener('keydown', function (ev) {
    if (!buehneAktiv()) { return; }
    if (ev.metaKey || ev.ctrlKey || ev.altKey || ev.shiftKey) { return; }
    if (tippt()) { return; }
    if (ev.key === 'ArrowLeft') { buehneZeige(buehneBlaettern(buehneVerlauf, buehnePos, -1)); }
    else if (ev.key === 'ArrowRight') { buehneZeige(buehneBlaettern(buehneVerlauf, buehnePos, 1)); }
    else { return; }
    ev.preventDefault();
  });

  // Wischen -- nur ueber der Tafel selbst, nur mit einem Finger, Schwelle
  // 40px (kein Swipe-Helfer im Repo vorhanden, bewusst minimal gehalten).
  (function () {
    var startX = null;
    var SCHWELLE = 40;
    document.addEventListener('touchstart', function (ev) {
      var t = ev.target && ev.target.closest ? ev.target.closest('#buehne-tafel') : null;
      startX = (buehneAktiv() && t && ev.touches && ev.touches.length === 1)
        ? ev.touches[0].clientX : null;
    }, { passive: true });
    document.addEventListener('touchend', function (ev) {
      if (startX === null) { return; }
      var x0 = startX;
      startX = null;
      if (!buehneAktiv()) { return; }
      var endX = (ev.changedTouches && ev.changedTouches.length)
        ? ev.changedTouches[0].clientX : null;
      if (endX === null) { return; }
      var delta = endX - x0;
      if (Math.abs(delta) < SCHWELLE) { return; }
      buehneZeige(buehneBlaettern(buehneVerlauf, buehnePos, delta < 0 ? 1 : -1));
    }, { passive: true });
  })();

  // -- Begriffsboard: Live-Ranking ohne Springen (Karte (scrubbed-card)) -------
  //
  // ladeBuehne() tauscht das ganze Panel (panel.innerHTML = neu). Damit die
  // Liste dabei nicht springt, misst bbMerke() die alten Zeilen UNMITTELBAR
  // davor und bbSpiele() spielt UNMITTELBAR danach FLIP: jede Zeile startet
  // optisch an ihrer alten Stelle und gleitet an die neue. Zuordnung ueber
  // data-begriff, fuer einen geschaerften Begriff ueber data-vorgaenger.
  // Seit der Design-Erweiterung gibt es kein aufklappbares "Warum" mehr --
  // bbMerke/bbSpiele muessen keinen Auf-/Zu-Zustand mehr tragen. Ohne
  // ol.begriffsboard (Phase 4, Buehnenkarten) tun beide nichts. Bewegung
  // nur per CSSOM (CSP) und nie bei prefers-reduced-motion: reduce.
  var BB_DAUER_MS = 320;

  function bbSchluessel(text) {
    return String(text || '').replace(/\s+/g, ' ').trim().toLowerCase();
  }

  // Je neuem Eintrag der Schluessel der alten Zeile, von der er kommt, oder
  // null (neu). Erst ueber den eigenen Begriff, dann ueber den juengsten
  // Vorgaenger -- nur, wenn diese alte Zeile nicht schon vergeben ist.
  function bbZuordnung(alt, neu) {
    var frei = {};
    alt.forEach(function (b) { frei[bbSchluessel(b)] = true; });
    var erst = neu.map(function (n) {
      var k = bbSchluessel(n.begriff);
      if (frei[k]) { frei[k] = false; return k; }
      return null;
    });
    return erst.map(function (k, i) {
      if (k !== null) { return k; }
      var v = bbSchluessel(neu[i].vorgaenger);
      if (v && frei[v]) { frei[v] = false; return v; }
      return null;
    });
  }

  // FLIP "Invert": alte Lage minus neue, je neuem Eintrag; null ohne alte Lage.
  function bbVersatz(altLagen, quellen, neuLagen) {
    return quellen.map(function (q, i) {
      if (q === null || !altLagen || typeof altLagen[q] !== 'number') { return null; }
      return altLagen[q] - neuLagen[i];
    });
  }

  function bbMerke(panel) {
    var ol = panel.querySelector('ol.begriffsboard');
    if (!ol) { return null; }
    var vorher = { alt: [], lagen: {} };
    Array.prototype.forEach.call(ol.children, function (li) {
      var b = li.getAttribute('data-begriff');
      var k = bbSchluessel(b);
      vorher.alt.push(b);
      vorher.lagen[k] = li.getBoundingClientRect().top;
    });
    return vorher;
  }

  function bbSpiele(panel, vorher) {
    if (!vorher) { return; }
    var ol = panel.querySelector('ol.begriffsboard');
    if (!ol) { return; }
    var lis = Array.prototype.slice.call(ol.children);
    var quellen = bbZuordnung(vorher.alt, lis.map(function (li) {
      return { begriff: li.getAttribute('data-begriff'),
               vorgaenger: li.getAttribute('data-vorgaenger') };
    }));
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      return;
    }
    var versatz = bbVersatz(vorher.lagen, quellen, lis.map(function (li) {
      return li.getBoundingClientRect().top;
    }));
    lis.forEach(function (li, i) {
      if (quellen[i] === null) { li.style.opacity = '0'; }
      else if (versatz[i]) { li.style.transform = 'translateY(' + versatz[i] + 'px)'; }
    });
    ol.getBoundingClientRect();   // Startlage festschreiben (Reflow)
    requestAnimationFrame(function () {
      lis.forEach(function (li) {
        li.style.transition = 'transform ' + BB_DAUER_MS + 'ms ease, opacity '
          + BB_DAUER_MS + 'ms ease';
        li.style.transform = '';
        li.style.opacity = '';
      });
      setTimeout(function () {
        lis.forEach(function (li) { li.style.transition = ''; });
      }, BB_DAUER_MS + 50);
    });
  }

  function ladeBuehne() {
    // Phase 4 (oder Phase 1 mit Begriffsboard).
    if (!istCoThinkerPhase()) { return; }
    var panel = document.getElementById('tab-buehne');
    if (!panel) { return; }
    if (buehneLetzter === null) { buehneLetzter = panel.innerHTML; }
    var taktGen = buehneTakt.gen;
    fetch(BASIS_TEIL + 'buehne', { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (text === null) { return; }
        if (buehneTakt.gen !== taktGen || buehneTakt.unterwegs > 0) { return; }
        var doc = new DOMParser().parseFromString(text, 'text/html');
        var neu = doc.body ? doc.body.innerHTML : null;
        if (!neu || neu === buehneLetzter) { return; }
        // Bug (scrubbed-name) Live-Test (scrubbed-date) ("CoThinker leer bis Reload"):
        // ``buehneLetzter`` stand frueher VOR dieser Weiche -- ein Stand, der
        // bei verborgenem Panel ankam, galt damit als "schon gezeigt", und
        // nach dem Oeffnen fand jeder weitere Takt ``neu === buehneLetzter``
        // und tauschte nie. ``buehneLetzter`` heisst "steht im Panel", wird
        // also NUR gesetzt, wenn wirklich eingesetzt wurde.
        if (!panel.hidden) {
          buehneLetzter = neu;
          // Der Verlaufszeiger lebt NUR im Browser (s.o.): ein frischer
          // Serverstand bringt nur mit, was neu dazukam, verschiebt ``pos``
          // aber nie selbst (``buehneUebernehmen``).
          var daten = buehneLiesDaten(doc);
          if (daten) {
            var uebernommen = buehneUebernehmen(buehneVerlauf, buehnePos, daten.karten);
            buehneVerlauf = uebernommen.verlauf;
            buehnePos = uebernommen.pos;
            buehneZurueckText = daten.zurueck_text || buehneZurueckText;
            buehneNeuPraefix = daten.neu_praefix || buehneNeuPraefix;
          }
          if (buehnePos === null) {
            // "Aktuell": komplett ersetzen -- sicher, weil
            // buehneNavRender() den (absichtlich leeren) Nav-Platzhalter
            // sofort danach selbst fuellt (siehe web._buehne_html). Das
            // Begriffsboard (Phase 1) gleitet dabei per FLIP an seine neue
            // Ordnung, statt zu springen (bbMerke/bbSpiele, oben).
            var bbVorher = bbMerke(panel);
            panel.innerHTML = neu;
            bbSpiele(panel, bbVorher);
          }
          // Zurueckgeblaettert (``buehnePos !== null``): Status und Tafel
          // bleiben UNANGETASTET stehen -- nur die Navigationsleiste bekommt
          // ggf. den "neu:"-Hinweis. Das ist die eine Verhaltensregel, auf
          // der die ganze Karte steht.
          buehneNavRender();
          return;
        }
        // Verborgen: nur der Punkt am Tab-Knopf, kein Inhalt vorab tauschen
        // (der naechste Oeffnen-Takt holt ohnehin frisch, siehe oben).
        var knopf = document.querySelector('.tabs button[data-tab="buehne"]');
        if (knopf) { knopf.dataset.neu = '1'; }
      })
      .catch(function () {});
  }
  setInterval(ladeBuehne, __NACHLADEN_MS__);
  // -- Textbuch-Tab nachladen (P57 Lauf 2, A1) ------------------------------
  //
  // Das Panel wurde nur beim Seitenaufbau gerendert: neue Szenenprosa
  // erschien erst nach vollem Neuladen. Geholt wird nur bei sichtbarem Tab
  // (und sofort beim Oeffnen, siehe zeige()). Rollenfilter/Schrift stehen
  // am Panel bzw. im Hash und werden nach dem Tausch ueber ``hashchange``
  // neu angewendet (die Knoepfe selbst sind frisch gerendert).
  // Verglichen wird NICHT mit dem ersten Abruf, sondern mit dem Stempel
  // (Hash des Rumpfes, vom Server in ``textbuch_koerper`` gesetzt): die
  // Seite wurde evtl. vor der Szene gebaut. Wer den ersten Abruf nur
  // "merkt", zeigt den veralteten Aufbau-Stand weiter (P57 Lauf 3, A1).
  function textbuchStempel(wurzel) {
    var el = wurzel ? wurzel.querySelector('[data-stempel]') : null;
    return el ? el.getAttribute('data-stempel') : null;
  }
  function ladeTextbuch() {
    var panel = document.getElementById('tab-textbuch');
    if (!panel || panel.hidden || document.hidden) { return; }
    fetch(BASIS_TEIL + 'textbuch', { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.text() : null; })
      .then(function (text) {
        if (!text) { return; }
        var doc = new DOMParser().parseFromString(text, 'text/html');
        var neu = doc.body ? doc.body.innerHTML : null;
        if (!neu || panel.hidden) { return; }
        var stempel = textbuchStempel(doc.body);
        if (!stempel || stempel === textbuchStempel(panel)) { return; }
        var y = panel.scrollTop;
        panel.innerHTML = neu;
        panel.scrollTop = y;
        window.dispatchEvent(new Event('hashchange'));
      })
      .catch(function () {});
  }
  setInterval(ladeTextbuch, __NACHLADEN_MS__);
  // -- CoThinker-Statuszeile: die tickende Dauer -------------------------
  //
  // Karte CoThinker-Statuszeile ((scrubbed-date)): der Server schreibt nie eine
  // Sekundenzahl ins HTML (siehe ``web._cothinker_status_html``), nur
  // ``data-seit``/``data-tickt`` als Attribute -- sonst saehe ``ladeBuehne``
  // oben bei jedem Poll einen neuen HTML-String und tauschte das Panel
  // unnoetig aus. EIN globaler Takt fuers ganze Dokument, nicht je
  // ``ladeBuehne()``-Lauf neu registriert (das liefe sonst nach jedem
  // Panel-Tausch als zusaetzlicher, nie wieder geloeschter Timer weiter).
  function formatiereDauer(sekunden) {
    sekunden = Math.max(0, Math.floor(sekunden));
    var min = Math.floor(sekunden / 60);
    var sek = sekunden % 60;
    return min + ':' + String(sek).padStart(2, '0');
  }
  function tickeCothinkerStatus() {
    document.querySelectorAll('.co-dauer[data-tickt="1"]').forEach(function (el) {
      var zeile = el.closest('#cothinker-status');
      if (!zeile) { return; }
      var seit = zeile.getAttribute('data-seit');
      if (!seit) { return; }
      var start = new Date(seit).getTime();
      if (isNaN(start)) { return; }
      var sek = (Date.now() - start) / 1000;
      el.textContent = ' · ' + formatiereDauer(sek);
    });
  }
  setInterval(tickeCothinkerStatus, 1000);
  zeige(lies());
})();
