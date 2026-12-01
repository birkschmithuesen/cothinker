
(function () {
  var POLL_MS = __POLL_MS__;
  var POLL_MS_HINTERGRUND = __POLL_MS_HINTERGRUND__;
  var PTT_MIN_MS = __PTT_MIN_MS__;
  var PTT_MAX_MS = __PTT_MAX_MS__;
  var PTT_LOCK_PX = __PTT_LOCK_PX__;
  var PTT_CANCEL_PX = __PTT_CANCEL_PX__;
  var UPLOAD_WARTEN_MS = __UPLOAD_WARTEN_MS__;
  // Karte InScribe (Diskussionsaufnahme laedt still nicht mehr hoch,
  // (scrubbed-date)): UPLOAD_TIMEOUT_MS bricht einen einzelnen haengenden Fetch
  // ab (AbortController, holeMitZeitlimit), statt die ganze serielle
  // Warteschlange (arbeiteAb) damit fest zu stellen. WATCHDOG_MS ist die
  // Schwelle, ab der die Warnzeile erscheint (90 s, das woertliche
  // Abnahmekriterium der Karte).
  var UPLOAD_TIMEOUT_MS = __UPLOAD_TIMEOUT_MS__;
  var WATCHDOG_MS = __WATCHDOG_MS__;
  var TEXT = __TEXTE__;
  // (scrubbed-name) Brainstorm, (scrubbed-date): wie nah am unteren Rand noch als "dort"
  // zaehlt -- ein Pixel exakt waere auf jedem Geraet eine andere Zahl.
  var UNTEN_TOLERANZ_PX = 48;

  // -- Pegel-Kalibrierung (Task 2, (scrubbed-card) Mithoeren SICHER/           --
  // -- Kalibrierung, (scrubbed-date)): literale Konstanten aus der Karte, kein   --
  // -- Env-Override gewuenscht (anders als IT_WEB_VAD_KALIBRIERUNG, das die --
  // -- Karte als EINZIGEN Umgebungswert nennt). ------------------------------
  var KAL_STILLE_MS = 5000;
  var KAL_WARTE_MAX_MS = 30000;
  var KAL_SPRACH_MS = 4000;
  var KAL_SPRACH_FENSTER_MS = 15000;
  var KAL_SCHWELLE_FALLBACK = 0.006;
  var KAL_SCHWELLE_ABS_MIN = 0.004;
  var KAL_SCHWELLE_ABS_MAX = 0.08;
  var KAL_LS_BODEN = 'vad_boden_mess';
  var KAL_LS_REDE = 'vad_rede_mess';
  var KAL_LS_SCHWELLE = 'vad_schwelle';
  // (scrubbed-name), (scrubbed-date) 22:00: hat DIESES Geraet den Chat in dieser Phase schon
  // geoeffnet? Schluessel "phase_gesehen:<gruppe>:<phase>" (kalSchluessel),
  // zweite und letzte localStorage-Ausnahme neben der Kalibrierung.
  var PHASE_LS_GESEHEN = 'phase_gesehen';

  var verlauf = document.getElementById('verlauf');
  var fuss = document.getElementById('fuss');
  if (!verlauf || !fuss) { return; }
  var eingabe = document.getElementById('eingabe');
  var uhrFeld = document.getElementById('uhr');
  var pegelFeld = document.getElementById('pegel');
  var pegelBalken = pegelFeld ? pegelFeld.querySelector('span') : null;
  var pegelSchwelle = pegelFeld ? pegelFeld.querySelector('.pegel-schwelle') : null;
  var warteFeld = document.getElementById('warteschlange');
  var warnungFeld = document.getElementById('upload-warnung');
  var fehlerFeld = document.getElementById('fehler');
  // Task 4 ((scrubbed-card) Mithoeren SICHER): der einmalige "Mitschnitt
  // pruefen"-Hinweis -- eigenstaendig von kalErinnerungFeld unten.
  var mitlaufHinweisFeld = document.getElementById('mitlauf-hinweis');
  var tipptFeld = document.getElementById('tippt');
  var interviewKnopf = document.getElementById('interview');
  var interviewAktionenFeld = document.getElementById('interview-aktionen');
  var interviewPauseKnopf = document.getElementById('interview-pause');
  var interviewBeendenKnopf = document.getElementById('interview-beenden');
  var interviewFremdHinweisFeld = document.getElementById('interview-fremd-hinweis');
  var pttKnopf = document.getElementById('ptt');
  // Die Anzeige-Box ueber dem Mikrofon-Knopf ((scrubbed-card) Buehne/PTT,
  // (scrubbed-date)): Schloss-/Wegwisch-Hinweis, Timer, Pegel, Kurztipp-Hinweis,
  // Senden/Verwerfen im gesperrten Zustand.
  var pttAnzeige = document.getElementById('ptt-anzeige');
  var pttSchloss = document.getElementById('ptt-schloss');
  var pttWischHinweis = document.getElementById('ptt-wisch-hinweis');
  var pttZeit = document.getElementById('ptt-zeit');
  var pttPegelFeld = document.getElementById('ptt-pegel');
  var pttPegelBalken = pttPegelFeld ? pttPegelFeld.querySelector('span') : null;
  var pttHinweistext = document.getElementById('ptt-hinweistext');
  var pttSendeKnopf = document.getElementById('ptt-senden');
  var pttVerwerfenKnopf = document.getElementById('ptt-verwerfen');
  // Hintergrund-Mithoeren ((scrubbed-name) Phase 1+2 Umbau, (scrubbed-date), Task 6) --
  // seit (scrubbed-name) (scrubbed-date) 22:00 EIN Knopf fuer Phase 1 UND Phase 4 (kein
  // eigener Brainstorm-Knopf/-Toggle mehr, (scrubbed-card) abgeloest): die
  // Elemente stehen seit Task 5 IMMER im Markup, ``hidden`` folgt der
  // Phase per Poll.
  var diskussionKnopf = document.getElementById('diskussion');
  var diskussionAktionenFeld = document.getElementById('diskussion-aktionen');
  var diskussionBeendenKnopf = document.getElementById('diskussion-beenden');
  var angehaltenFeld = document.getElementById('angehalten');
  var angehaltenText = document.getElementById('angehalten-text');
  var nachreichenKnopf = document.getElementById('nachreichen');
  var verwerfenKnopf = document.getElementById('verwerfen');
  // Bild-Overlay-Karte ((scrubbed-date)): die Telefon-Organisationskarte
  // (``.karte``) gross und per Pinch-Zoom vergroesserbar.
  var bildOverlay = document.getElementById('bild-overlay');
  var bildOverlayImg = document.getElementById('bild-overlay-img');
  var bildOverlaySchliessen = document.getElementById('bild-overlay-schliessen');
  var SEGMENT_MS = parseInt(fuss.dataset.segmentMs, 10) || 45000;

  // -- Pegel-Kalibrierung: die Bedienelemente --------------------------------
  var kalFeld = document.getElementById('kalibrierung');
  var kalText = document.getElementById('kalibrierung-text');
  var kalBalkenFeld = document.getElementById('kalibrierung-balken');
  var kalBalkenBalken = kalBalkenFeld ? kalBalkenFeld.querySelector('span') : null;
  var kalBalkenMarke = kalBalkenFeld ? kalBalkenFeld.querySelector('.kalibrierung-marke') : null;
  var kalStartKnopf = document.getElementById('kalibrierung-start');
  var kalSprechenKnopf = document.getElementById('kalibrierung-sprechen');
  var kalNochmalHoerenKnopf = document.getElementById('kalibrierung-nochmal-hoeren');
  var kalVersuchKnopf = document.getElementById('kalibrierung-versuch');
  var kalWeiterTrotzdemKnopf = document.getElementById('kalibrierung-weiter-trotzdem');
  var kalJaKnopf = document.getElementById('kalibrierung-ja');
  var kalNeinKnopf = document.getElementById('kalibrierung-nein');
  var kalSkipKnopf = document.getElementById('kalibrierung-skip');
  var kalNeuKnopf = document.getElementById('kalibrierung-neu');
  var kalErinnerungFeld = document.getElementById('kalibrierung-erinnerung');

  // Die Basis aller Endpunkte. Auf der vereinten Seite (/g/<token>, Karte W)
  // steht sie explizit als data-basis am #fuss ("<token>/"), weil der
  // serverseitig gerenderte Dateilink (_blase_html) dieselbe Basis braucht
  // und dort kein location.pathname zur Verfuegung steht. Ohne data-basis
  // (die Chat-Einzelseite /g/<token>/chat) bleibt die bisherige, absolute
  // Herleitung aus dem Pfad bestehen -- robust auch bei einem
  // Schraegstrich am Ende der Adresse (Review-Befund 12).
  var BASIS = fuss.dataset.basis
    || (location.pathname.replace(/\/+$/, '').replace(/\/chat$/, '') + '/');
  function weg(pfad) { return BASIS + pfad; }

  var zustand = {
    letzte: parseInt(verlauf.dataset.letzte, 10) || 0,
    aenderung: parseInt(verlauf.dataset.aenderung, 10) || 0,
    // Phasenscroll-Karte ((scrubbed-date)): 0 heisst "keine Phase bekannt" --
    // echte Phasen sind 1..7 und nie 0.
    phase: parseInt(verlauf.dataset.phase, 10) || 0,
    servermodus: fuss.dataset.interview === '1',
    knopfErlaubt: !interviewKnopf.hidden,   // (scrubbed-name) Hotfix B6: Phase 3 oder Modus
    diskussionErlaubt: !diskussionKnopf.hidden,   // Task 6: Phase 1 (und seit
                                                   // (scrubbed-name) (scrubbed-date) 22:00 Phase 4)
    // (scrubbed-name) (scrubbed-date) 22:00: wohin ein #diskussion-Start gerade ginge --
    // 'diskussion' (Phase 1) oder 'brainstorm' (Phase 4), vom Server ueber
    // data-mithoeren-ziel vorgegeben. starteDiskussion() friert diesen Wert
    // als sitzung.ziel ein, nimmZustand() haelt ihn ueber jeden Poll aktuell.
    mithoerenZiel: (diskussionKnopf && diskussionKnopf.dataset.mithoerenZiel) || 'diskussion',
    aufnahme: null,     // die laufende Interview-Aufnahme dieses Telefons
    wechsel: null,      // {ziel, gesendet}: ein Moduswechsel, den der Poll noch nicht zeigt
    warteschlange: [],  // Befehle und Segmente, der Reihe nach
    laeuft: false,      // ist der erste Auftrag gerade unterwegs?
    netzFehler: 0,      // Fehlversuche in Folge (Backoff)
    nachholTakt: null,
    uhrTakt: null,
    fehlerTakt: null,
    ptt: null,          // der laufende PTT-Druck, je Druck ein eigenes Objekt
    angehalten: [],     // Aufnahmen, deren Modus ohne dieses Telefon endete (Re-Review H)
    // Nachtfix (scrubbed-date): fremdes Geraet -- welcher Knopf ('weiter' oder
    // 'enden') nach dem ersten Tipp auf den zweiten wartet, und seit wann.
    fremdScharf: null,
    fremdScharfSeit: 0,
    // Task 2 ((scrubbed-card) Mithoeren SICHER/Kalibrierung, (scrubbed-date)): der
    // Stand des zuletzt eingereichten Kalibrierungs-Testsatzes (vom Poll,
    // {message_id, status, transkript} oder null) und der gruppenweite
    // Hinweis-Modus ("herumreichen" oder null).
    kalibrierung: null,
    kalibrierungModus: fuss.dataset.kalibrierungModus || null,
    // Karte "keine Kalibrierung in Phase 3/4" ((scrubbed-date)): die
    // serverseitigen Gruppenwerte -- {boden, rede, schwelle} oder null,
    // JEDE Phase, JEDES Geraet, keine Tagesgrenze (anders als der
    // localStorage-Cache). Der Poll uebernimmt sie unten unveraendert aus
    // dem schon typisierten JSON (daten.kalibrierung_gruppe), nur der
    // erste Stand beim Laden kommt als dataset-String und braucht
    // kalGruppenwerteAus().
    kalibrierungGruppe: kalGruppenwerteAus(
      fuss.dataset.kalibrierungBoden, fuss.dataset.kalibrierungRede,
      fuss.dataset.kalibrierungSchwelle),
    // Karte InScribe (Diskussionsaufnahme laedt still nicht mehr hoch,
    // (scrubbed-date)): der Upload-Watchdog. letzterSegmentErfolgAm ist der
    // Zeitpunkt des letzten vom Server angenommenen Segments -- startInterview/
    // startDiskussion setzen ihn beim Start neu, damit Leerlauf VOR der
    // Aufnahme nicht mitzaehlt. watchdogAktiv haelt fest, ob die Warnung
    // schon gezeigt wird, damit melderPuffer() nur auf dem UEBERGANG
    // (haengt an/aus) meldet, nicht auf jedem 5s-Takt erneut.
    letzterSegmentErfolgAm: Date.now(),
    watchdogAktiv: false
  };

  function nonce() {
    var feld = document.getElementById('nonce');
    return feld ? feld.value : '';
  }

  function entferne(element) {
    if (element && element.parentNode) { element.parentNode.removeChild(element); }
  }

  function meldeFehler(satz) {
    if (!fehlerFeld) { return; }
    fehlerFeld.textContent = satz || TEXT.fehler_netz;
    fehlerFeld.hidden = false;
    if (zustand.fehlerTakt) { clearTimeout(zustand.fehlerTakt); }
    zustand.fehlerTakt = setTimeout(function () {
      fehlerFeld.hidden = true;
      fehlerFeld.textContent = '';
    }, 8000);
  }

  // Der Server schickt bei 4xx einen Satz als Klartext (_TEXT_FEHLER_*).
  function fehlerAus(r) {
    return r.text().then(function (satz) {
      meldeFehler((satz || '').trim() || TEXT.fehler_netz);
    }, function () { meldeFehler(TEXT.fehler_netz); });
  }

  // -- Verlauf -------------------------------------------------------------

  function escape(text) {
    var hilf = document.createElement('div');
    hilf.textContent = text == null ? '' : String(text);
    return hilf.innerHTML;
  }

  function minuten(s) {
    return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2);
  }

  function bildVon(n) {
    // UX-Knoepfe-Karte, Abschnitt 5: dieselbe URL wie auf der Server-Seite
    // (web_chat._bild_html) -- ``weg()`` rechnet BASIS schon mit ein.
    if (!n.bild) { return ''; }
    return '<img src="' + weg('static/handys/' + n.bild) + '" alt="' +
           escape(n.text || '') + '" loading="lazy" class="karte">';
  }

  // Bild-Overlay-Karte ((scrubbed-date)): die Telefon-Organisationskarte
  // (``.karte``, aus ``bildVon`` oben) vollbildig mit Pinch-Zoom. Ein
  // delegierter Klick-Listener auf ``verlauf`` (statt je Bild einzeln) --
  // Bilder kommen sowohl serverseitig vorgerendert als auch spaeter per
  // ``blase()``/``ersetze()`` dynamisch dazu.
  var ueberlagerungOffen = false;
  function oeffneBildOverlay(src, alt) {
    if (!bildOverlay || !bildOverlayImg) { return; }
    bildOverlayImg.src = src;
    bildOverlayImg.alt = alt || '';
    bildOverlay.hidden = false;
    ueberlagerungOffen = true;
    history.pushState({ bildUeberlagerung: true }, '');
  }
  function schliesseBildOverlay() {
    if (!ueberlagerungOffen || !bildOverlay) { return; }
    bildOverlay.hidden = true;
    bildOverlayImg.src = '';
    ueberlagerungOffen = false;
    if (history.state && history.state.bildUeberlagerung) { history.back(); }
  }
  if (bildOverlay) {
    verlauf.addEventListener('click', function (ev) {
      var img = ev.target.closest ? ev.target.closest('img.karte') : null;
      if (img) { oeffneBildOverlay(img.src, img.alt); }
    });
    // Tippen auf den dunklen Hintergrund schliesst -- auf das Bild selbst
    // NICHT, sonst stoert ein Tipp mitten in einer Pinch-Geste.
    bildOverlay.addEventListener('click', function (ev) {
      if (ev.target === bildOverlay) { schliesseBildOverlay(); }
    });
    if (bildOverlaySchliessen) {
      bildOverlaySchliessen.addEventListener('click', schliesseBildOverlay);
    }
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape') { schliesseBildOverlay(); }
    });
    // Zurueck-Geste/-Taste: schliesst das Overlay, OHNE erneut
    // ``history.back()`` aufzurufen -- der Browser ist schon zurueck.
    window.addEventListener('popstate', function () {
      if (!ueberlagerungOffen) { return; }
      bildOverlay.hidden = true;
      bildOverlayImg.src = '';
      ueberlagerungOffen = false;
    });
  }

  function inhaltVon(n) {
    return bildVon(n) + textVon(n);
  }

  function textVon(n) {
    // Der Server hat schon gefiltert (sichere_html) -- ein Filter im Browser
    // laege auf der Seite, die er schuetzen soll.
    if (n.typ === 'sprache') {
      // (scrubbed-name) Hotfix B7: das Transkript als Text (escape, nie n.html), sonst
      // der Platzhalter, solange abgetippt wird.
      var dauer = minuten(n.dauer || 0);
      if (n.text) {
        return escape(TEXT.sprache_text.replace('{dauer}', dauer)
                      .replace('{text}', function () { return n.text; }));
      }
      return escape((n.abgetippt === false ? TEXT.sprache_laeuft : TEXT.sprache)
                    .replace('{dauer}', dauer));
    }
    if (n.typ === 'datei') {
      var link = '<a href="' + weg(`chat/datei/${n.id}`) + '">' +
                 escape(TEXT.datei.replace('{name}', n.dateiname || 'datei')) +
                 '</a>';
      return n.html ? n.html + '<br>' + link : link;
    }
    return n.html || '';
  }

  function klasseVon(n) {
    if (n.typ === 'sprache' || n.typ === 'datei' || n.typ === 'system' ||
        n.typ === 'transkript') {
      return n.typ;
    }
    return 'text';
  }

  // UX-Knoepfe-Karte, Abschnitt 1: ein gedaempftes Label VOR der Chip-Leiste
  // -- "Abkuerzung:" -- damit niemand den Eindruck hat, ein Knopf sei
  // Pflicht statt Vorschlag.
  function baueLabel(n) {
    var label = document.createElement('div');
    label.className = 'leiste-label';
    label.dataset.message = n.id;
    label.textContent = TEXT.abkuerzung;
    return label;
  }

  // (scrubbed-name) live (scrubbed-date): der Undo-Knopf gehoert zur Blase, deren Speichern
  // er zuruecknimmt -- dezent unten in der Blase statt als Chip daneben.
  function istUndo(paar) { return paar && paar[0] === TEXT.undo; }

  function undoInBlase(huelle, n) {
    if (!huelle || !n.knoepfe) { return; }
    n.knoepfe.filter(istUndo).forEach(function (paar) {
      var k = document.createElement('button');
      k.type = 'button';
      k.className = 'undo-mini';
      k.textContent = paar[0];
      k.dataset.message = n.id;
      k.dataset.daten = paar[1];
      huelle.appendChild(k);
    });
  }

  function baueLeiste(n) {
    var rest = (n.knoepfe || []).filter(function (paar) { return !istUndo(paar); });
    if (!rest.length) { return null; }
    var leiste = document.createElement('div');
    leiste.className = 'leiste';
    leiste.dataset.message = n.id;
    rest.forEach(function (paar) {
      var knopf = document.createElement('button');
      knopf.type = 'button';
      knopf.textContent = paar[0];
      knopf.dataset.message = n.id;
      knopf.dataset.daten = paar[1];
      leiste.appendChild(knopf);
    });
    return leiste;
  }

  // UX-Knoepfe-Karte, Abschnitt 1: schreibt oder spricht die Gruppe frei,
  // statt eine Abkuerzung zu druecken, bleibt die zuletzt gezeigte
  // Chip-Leiste stehen (eine Abkuerzung ist nicht falsch geworden), wird
  // aber gedaempft -- rein optisch, der Server entscheidet weiterhin allein,
  // wann ein Knopf wirklich verfaellt.
  function veralteLetzteLeiste() {
    var leisten = verlauf.querySelectorAll('.leiste');
    if (leisten.length) { leisten[leisten.length - 1].classList.add('ueberholt'); }
  }

  function blaseZu(id) {
    return verlauf.querySelector('.blase[data-id="' + id + '"]');
  }

  function leisteZu(id) {
    return verlauf.querySelector('.leiste[data-message="' + id + '"]');
  }

  function labelZu(id) {
    return verlauf.querySelector('.leiste-label[data-message="' + id + '"]');
  }

  function blase(n) {
    if (blaseZu(n.id)) { ersetze(n); return; }   // nie doppelt
    entferne(verlauf.querySelector('p.leer'));
    var huelle = document.createElement('div');
    huelle.className = 'blase ' + n.von + ' ' + klasseVon(n);
    huelle.dataset.id = n.id;
    huelle.innerHTML = inhaltVon(n);
    undoInBlase(huelle, n);
    verlauf.appendChild(huelle);
    var leiste = baueLeiste(n);
    if (leiste) {
      verlauf.appendChild(baueLabel(n));
      verlauf.appendChild(leiste);
    }
  }

  // Review-Befund 10: aendere_text, entferne_knoepfe und loesche_nachrichten
  // treffen Zeilen, die schon dastehen -- die Arbeitszeile wechselt, eine
  // ueberholte Leiste verschwindet, eine geloeschte Nachricht auch.
  function ersetze(n) {
    var huelle = blaseZu(n.id);
    var altesLabel = labelZu(n.id);
    var alte = leisteZu(n.id);
    if (n.geloescht) { entferne(huelle); entferne(altesLabel); entferne(alte); return; }
    if (!huelle) { return; }
    huelle.innerHTML = inhaltVon(n);
    undoInBlase(huelle, n);
    var neue = baueLeiste(n);
    if (alte && neue) { alte.parentNode.replaceChild(neue, alte); }
    else if (alte) { entferne(altesLabel); entferne(alte); }
    else if (neue) {
      huelle.parentNode.insertBefore(neue, huelle.nextSibling);
      huelle.parentNode.insertBefore(baueLabel(n), neue);
    }
  }

  function nachUnten() {
    // Mobile-App-Shell ((scrubbed-date), web_vereint._css_schale): auf der
    // vereinten Seite scrollt ``verlauf`` seit dieser Karte in sich selbst,
    // das Dokument gar nicht mehr -- die zweite Zeile ist dort ein No-Op.
    // Auf der (heute unerreichbaren, aber weiter unit-getesteten)
    // Chat-Einzelseite traegt umgekehrt nur ``window.scrollTo`` etwas bei,
    // weil ``verlauf`` dort kein eigenes Overflow hat. Beide Zeilen decken
    // je einen der beiden Faelle ab, ohne dass dieses Skript wissen muss,
    // auf welcher der beiden Seiten es laeuft.
    verlauf.scrollTop = verlauf.scrollHeight;
    window.scrollTo(0, document.body.scrollHeight);
  }

  // (scrubbed-name) Brainstorm, (scrubbed-date): ob der Bildschirm schon am unteren Rand
  // stand -- VOR jeder DOM-Aenderung gelesen, sonst veraendert eine neue
  // Blase schon scrollHeight, bevor wir nachsehen konnten.
  function amUnterenRand() {
    // Dieselbe Doppelung wie bei ``nachUnten()``: auf der vereinten Seite
    // scrollt ``verlauf`` in sich selbst (das Dokument bleibt auf
    // Fensterhoehe stehen), auf der Chat-Einzelseite umgekehrt nur das
    // Dokument. Die jeweils NICHT zustaendige Haelfte steht ohnehin schon
    // an ihrem eigenen Ende -- das UND verlangt also in Wahrheit nur vom
    // tatsaechlich scrollenden Container, dass er unten steht.
    var verlaufUnten = (verlauf.scrollTop + verlauf.clientHeight)
      >= (verlauf.scrollHeight - UNTEN_TOLERANZ_PX);
    var fensterUnten = (window.innerHeight + window.scrollY)
      >= (document.body.scrollHeight - UNTEN_TOLERANZ_PX);
    return verlaufUnten && fensterUnten;
  }

  // Wurde die zurzeit letzte Blase im Verlauf gerade durch ``ersetze()``
  // veraendert? Das laufende Transkript eines Brainstorm-Segments legt keine
  // neue Nachricht an (nur eine Aenderung an der schon vorhandenen) -- ohne
  // diese Pruefung bliebe der Bildschirm stehen, waehrend die Blase unten
  // weiterwaechst.
  function letzteBlaseWurdeGeaendert(geaendert) {
    var blasen = verlauf.querySelectorAll('.blase');
    if (!blasen.length) { return false; }
    var letzteId = blasen[blasen.length - 1].dataset.id;
    return geaendert.some(function (n) { return String(n.id) === letzteId; });
  }

  // Phasenscroll-Karte ((scrubbed-date)): die juengste Eintrittsnachricht einer
  // Phase im aktuell geladenen Verlauf -- ihr Praefix ist sprachunabhaengig
  // gleich (``phasentexte._KOPF_EINTRITT``), eine neue DB-Spalte ist dafuer
  // nicht noetig. Rueckwaerts gesucht, weil nur die LETZTE Phasenzeile
  // zaehlt -- eine aeltere stuende sonst im Weg.
  function phasenkopfzeile() {
    var blasen = verlauf.querySelectorAll('.blase.bot');
    for (var i = blasen.length - 1; i >= 0; i--) {
      if (blasen[i].textContent.indexOf('▶️ Phase ') === 0) { return blasen[i]; }
    }
    return null;
  }

  // Nach einem Phasenwechsel soll der Anfang der neuen Phase im Bild
  // stehen, nicht das Ende des ganzen (ungetrennten) Verlaufs.
  // ``scrollIntoView`` passt dabei automatisch jeden scrollbaren Vorfahren
  // an -- die Chat-Einzelseite (Dokument-Scroll) UND die vereinte Seite
  // (``verlauf`` scrollt in sich selbst) brauchen dafuer keinen eigenen Weg,
  // anders als ``nachUnten()``. Ohne Phasenzeile im Verlauf (z. B. ganz am
  // Anfang von Phase 1) bleibt der bisherige Rueckfall. Ohne Argument
  // entspricht der Aufruf laut Spezifikation genau dem Anfang des Elements
  // oben im sichtbaren Bereich und keiner seitlichen Verschiebung -- ebenso
  // wirksam wie mit ausgeschriebenen Werten.
  function scrolleZuPhasenanfang() {
    var kopf = phasenkopfzeile();
    if (!kopf) { nachUnten(); return; }
    // Die Telefon-Organisationskarte (``stationen._sende_karte``) kommt
    // IMMER als eigene Blase direkt VOR der Kopfzeile -- dasselbe
    // "Phase 3 beginnt"-Ereignis in zwei Nachrichten. Steht sie dort, ist
    // sie der eigentliche Anfang und soll mit anfangen, nicht erst darunter
    // auftauchen, nachdem die Kopfzeile schon oben steht.
    var vorher = kopf.previousElementSibling;
    var ziel = (vorher && vorher.classList.contains('blase') &&
                vorher.classList.contains('bot') &&
                vorher.querySelector('img.karte')) ? vorher : kopf;
    ziel.scrollIntoView();
    // (scrubbed-name), (scrubbed-date) 22:00: der Sprung (erstes Oeffnen ODER Live-Wechsel)
    // merkt die Phase -- das naechste Oeffnen dieses Geraets geht ans Ende.
    ersteOeffnungInPhase(kalSpeicher(), kalGruppeAus(location.pathname), zustand.phase);
  }

  // (scrubbed-name), (scrubbed-date) 22:00: beim Oeffnen der Seite nur dann zum
  // Phasenanfang, wenn dieses Geraet den Chat in dieser Phase zum ERSTEN Mal
  // oeffnet -- jedes spaetere Oeffnen steht unten bei der neuesten
  // Nachricht. Ohne Phasenzeile (Phase 1 vor dem ersten Wechsel) wie bisher
  // ans Ende, dann wird auch nichts gemerkt.
  function scrolleBeimOeffnen() {
    if (phasenkopfzeile() && ersteOeffnungInPhase(kalSpeicher(), kalGruppeAus(location.pathname), zustand.phase)) {
      scrolleZuPhasenanfang();
    } else {
      nachUnten();
    }
  }


  // Phasenscroll-Karte, Nachtrag ((scrubbed-date)): eine eigene Aktion (Text,
  // Audioaufnahme, Knopfdruck) soll IMMER wieder ans Ende springen, auch
  // waehrend der Anker oben noch am Phasenanfang steht -- sonst sieht die
  // Gruppe die eigene Zeile und die Bot-Antwort danach nicht mehr.
  // Einmal gesetzt, bleibt die Fahne stehen, bis ein Poll tatsaechlich neue
  // Nachrichten bringt (die eigene braucht manchmal einen Takt laenger).
  var erzwingeNachUnten = false;

  // (scrubbed-card) (scrubbed-card) ((scrubbed-name) (scrubbed-date), Option c): der Server
  // (``web_daten.web_chatverlauf``) liefert ab jetzt nur noch den Verlauf
  // der AKTUELLEN Phase -- Blasen einer verlassenen Phase stehen aber schon
  // im DOM (sie waren sichtbar, solange die Phase noch aktuell war) und
  // muessen weg. Bewusst KEIN Reload der ganzen Seite: das risse Recorder,
  // Timer und Upload-Warteschlange einer laufenden Aufnahme mit (siehe
  // ``web_chat.chat_html``, ``nachladen=False``). Stattdessen wird nur
  // ``#verlauf`` geleert und die Historie der neuen Phase gezielt per Fetch
  // nachgeladen -- ``nach=0`` wie beim Seitenaufbau, damit auch FRUEHERE
  // Besuche DERSELBEN Phase wieder auftauchen. Die Scrollentscheidung
  // danach ist dieselbe wie beim Oeffnen der Seite (``scrolleBeimOeffnen``,
  // mit ihrer ``ersteOeffnungInPhase``-Pruefung) -- kein zweiter, eigener
  // Entscheid hier.
  function ladePhaseNeu() {
    verlauf.innerHTML = '';
    zustand.letzte = 0;
    verlauf.dataset.letzte = 0;
    return fetch(weg(`chat/zustand?nach=0&seit=${zustand.aenderung}`), { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d) { return; }
        (d.nachrichten || []).forEach(blase);
        zustand.letzte = d.letzte;
        verlauf.dataset.letzte = d.letzte;
        scrolleBeimOeffnen();
      })
      .catch(function () { /* Netz weg: der naechste Takt versucht es wieder */ });
  }

  function nimmZustand(daten) {
    var warUnten = amUnterenRand();
    // Review-Befund 2: die Seite laedt nie neu, ein Nonce gilt hoechstens
    // zwei Stunden -- der Poll bringt den laufenden mit.
    if (daten.nonce) {
      var feld = document.getElementById('nonce');
      if (feld) { feld.value = daten.nonce; }
    }
    // Phasenscroll-Karte ((scrubbed-date)): ein Wechsel zaehlt nur, wenn vorher
    // schon eine Phase bekannt war (sonst waere der allererste Poll immer
    // ein "Wechsel") und die neue sich von ihr unterscheidet.
    var phaseAlt = zustand.phase;
    var phaseNeu = (typeof daten.phase === 'number') ? daten.phase : null;
    var phasenwechsel = phaseAlt > 0 && phaseNeu !== null && phaseNeu !== phaseAlt;
    if (phaseNeu !== null) { zustand.phase = phaseNeu; }
    // (scrubbed-card) (scrubbed-card): bei einem Phasenwechsel baut ``ladePhaseNeu``
    // den Verlauf komplett neu auf -- kein inkrementelles Anhaengen von
    // ``daten.nachrichten``/``daten.geaendert`` in diesem Poll, die beziehen
    // sich noch auf den alten Anzeigestand.
    if (phasenwechsel) { ladePhaseNeu(); return; }
    var neu = daten.nachrichten || [];
    neu.forEach(blase);
    if (neu.length) {
      zustand.letzte = daten.letzte;
      verlauf.dataset.letzte = daten.letzte;
    }
    var geaendert = daten.geaendert || [];
    geaendert.forEach(ersetze);
    if (typeof daten.aenderung === 'number') {
      zustand.aenderung = daten.aenderung;
      verlauf.dataset.aenderung = daten.aenderung;
    }
    if (neu.length) {
      if (warUnten || erzwingeNachUnten) { nachUnten(); erzwingeNachUnten = false; }
    } else if (warUnten && geaendert.length && letzteBlaseWurdeGeaendert(geaendert)) {
      nachUnten();
    }
    if (tipptFeld) { tipptFeld.textContent = daten.tippt ? TEXT.tippt : ''; }
    // UX-Knoepfe-Karte, Abschnitt 1: der Platzhalter folgt der Phase, das
    // Eingabefeld selbst bleibt dabei immer offen und unveraendert bedienbar.
    if (daten.platzhalter && eingabe) { eingabe.placeholder = daten.platzhalter; }
    zustand.servermodus = !!daten.interviewmodus;
    if (typeof daten.interview_knopf === 'boolean') { zustand.knopfErlaubt = daten.interview_knopf; }
    if (typeof daten.diskussion_knopf === 'boolean') { zustand.diskussionErlaubt = daten.diskussion_knopf; }
    // (scrubbed-name) (scrubbed-date) 22:00: der Server meldet bei jedem Poll, wohin ein
    // Start gerade ginge (Phase 1 oder Phase 4) -- eine schon laufende
    // Sitzung haelt trotzdem ihr eigenes sitzung.ziel (siehe starteDiskussion).
    if (typeof daten.mithoeren_ziel === 'string') { zustand.mithoerenZiel = daten.mithoeren_ziel; }
    // Task 2 ((scrubbed-card) Mithoeren SICHER/Kalibrierung, (scrubbed-date)): der
    // Kalibrierungsablauf liest beides selbst (kalWarteAufTranskript), hier
    // nur uebernehmen.
    zustand.kalibrierung = daten.kalibrierung || null;
    if (daten.kalibrierung_modus !== undefined) {
      zustand.kalibrierungModus = daten.kalibrierung_modus || null;
    }
    // Gruppenwerte (Karte "keine Kalibrierung in Phase 3/4"): schon ein
    // typisiertes Objekt oder null aus dem JSON, keine zweite Parse-Stufe
    // wie beim dataset-String oben.
    if (daten.kalibrierung_gruppe !== undefined) {
      zustand.kalibrierungGruppe = daten.kalibrierung_gruppe || null;
    }
    // Re-Review I: die Sperrklinke rastet auch ein, wenn noch kein Segment
    // vorn in der Schlange steht.
    if (zustand.aufnahme && zustand.aufnahme.angemeldet && zustand.servermodus) {
      zustand.aufnahme.bestaetigt = true;
    }
    if (!zustand.servermodus) { pruefeModusende(); }
    zeigeAngehalten();   // Nachreichen geht nur ohne laufendes Interview
    var w = zustand.wechsel;
    if (w && w.gesendet && zustand.servermodus === w.ziel) { zustand.wechsel = null; }
    zeigeModus();
    zeigeAntworten(daten.antworten || {}, daten.antworten_bezug || {});
    arbeiteAb();   // ein wartendes Segment darf jetzt vielleicht raus
  }

  // (scrubbed-name) (scrubbed-date): die Quittung („✗ Discarded“) gehoert unter die Frage,
  // an deren Leiste gedrueckt wurde -- nicht ans Ende des Verlaufs, wo beim
  // Einzeldurchgang schon die naechste Frage steht. ``bezug`` (Druck-id ->
  // message_id) kommt vom Server; fehlt er (aelterer Server, Nachricht weg),
  // bleibt es beim alten Anhaengen unten.
  function zeigeAntworten(antworten, bezug) {
    bezug = bezug || {};
    Object.keys(antworten).forEach(function (id) {
      if (document.querySelector('.quittung[data-druck="' + id + '"]')) { return; }
      var zeile = document.createElement('div');
      zeile.className = 'quittung';
      zeile.dataset.druck = id;
      zeile.textContent = antworten[id];
      var ziel = bezug[id] != null ? leisteZu(bezug[id]) || blaseZu(bezug[id]) : null;
      if (ziel && ziel.parentNode === verlauf) {
        verlauf.insertBefore(zeile, ziel.nextSibling);
      } else if (bezug[id] == null) {
        verlauf.appendChild(zeile);
      }
      // (scrubbed-name) (scrubbed-date): hat die Quittung einen Bezug, der NICHT (mehr) im
      // geladenen Verlauf steht (alte Frage aus Phase 2), wird sie gar nicht
      // gezeigt -- sonst landete "✗ Discarded"/"Phase 2" unter der neuesten
      // Antwort.
    });
  }

  // Immer nur ein Poll unterwegs: zwei Antworten in vertauschter Reihenfolge
  // setzten sonst einen aelteren Stand ueber einen neueren.
  var holt = null;
  var nochmalHolen = false;
  function hole() {
    if (holt) { nochmalHolen = true; return holt; }
    holt = fetch(weg(`chat/zustand?nach=${zustand.letzte}` +
                     `&seit=${zustand.aenderung}`), { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d) { nimmZustand(d); } })
      .catch(function () { /* Netz weg: der naechste Takt versucht es wieder */ })
      .then(function () {
        holt = null;
        if (nochmalHolen) { nochmalHolen = false; return hole(); }
      });
    return holt;
  }

  var pollTakt = null;
  function planePoll() {
    if (pollTakt) { clearInterval(pollTakt); }
    var takt = document.hidden ? POLL_MS_HINTERGRUND : POLL_MS;
    pollTakt = setInterval(hole, takt);
  }
  document.addEventListener('visibilitychange', function () {
    planePoll();
    if (!document.hidden) { hole(); }
  });
  planePoll();

  // -- POST mit Nonce ------------------------------------------------------
  //
  // Ein 403 heisst fast immer "Nonce abgelaufen": einmal den Zustand holen
  // (er bringt den aktuellen Nonce mit), dann genau ein zweiter Versuch.

  // Karte InScribe (Diskussionsaufnahme laedt still nicht mehr hoch,
  // (scrubbed-date)): der Verdacht aus dem Fallkontext war ein Fetch ohne
  // Zeitlimit, der die serielle Warteschlange (arbeiteAb, zustand.laeuft)
  // auf unbestimmte Zeit blockiert. ``AbortController`` bricht nach
  // UPLOAD_TIMEOUT_MS ab -- der Abbruch wirft wie jeder Netzfehler und laeuft
  // damit in denselben Wiederholungsweg (UPLOAD_WARTEN_MS).
  function holeMitZeitlimit(url, optionen) {
    if (typeof AbortController === 'undefined') { return fetch(url, optionen); }
    var controller = new AbortController();
    var zeitlimit = setTimeout(function () { controller.abort(); }, UPLOAD_TIMEOUT_MS);
    optionen = Object.assign({}, optionen, { signal: controller.signal });
    return fetch(url, optionen).then(function (r) {
      clearTimeout(zeitlimit);
      return r;
    }, function (fehler) {
      clearTimeout(zeitlimit);
      throw fehler;
    });
  }

  function postJson(pfad, nutzlast, zweiter) {
    nutzlast.nonce = nonce();
    return holeMitZeitlimit(weg(pfad), {
      method: 'POST', cache: 'no-store',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(nutzlast)
    }).then(function (r) {
      if (r.status === 403 && !zweiter) {
        return hole().then(function () { return postJson(pfad, nutzlast, true); });
      }
      return r;
    });
  }

  // Aus auftrag.dauer/grund/redeMs/weichMs/sitzung/kalibrierung gebaut,
  // EINMAL, beim Einreihen (reiheEin) -- nicht bei jedem Sendeversuch neu,
  // damit auftrag.pfad unveraendert mit dem Blob zusammen im Handy
  // (IndexedDB) liegt und nach einem Reload ohne die (dann verlorene)
  // sitzung erneut gesendet werden kann.
  function audioWeg(auftrag) {
    var weg_ = `chat/audio?dauer=${auftrag.dauer}`;
    if (auftrag.grund) { weg_ += `&grund=${auftrag.grund}`; }
    if (auftrag.redeMs != null) { weg_ += `&rede=${Math.round(auftrag.redeMs)}`; }
    if (auftrag.weichMs != null) { weg_ += `&weichms=${Math.round(auftrag.weichMs)}`; }
    // (scrubbed-name) (scrubbed-date) 22:00: EINE Sitzungsart ('diskussion'), zwei moegliche
    // Ziele -- sitzung.ziel (bei Start aus zustand.mithoerenZiel gefroren)
    // sagt, ob das Audio als Diskussion (Phase 1) oder als Brainstorm
    // (Phase 4) ankommt. Kein eigener 'brainstorm'-Sitzungstyp mehr.
    if (auftrag.sitzung && auftrag.sitzung.art === 'diskussion') {
      weg_ += auftrag.sitzung.ziel === 'brainstorm' ? '&brainstorm=1' : '&diskussion=1';
    }
    if (auftrag.kalibrierung) { weg_ += '&kalibrierung=1'; }
    return weg_;
  }

  function postAudio(auftrag, zweiter) {
    if (!auftrag.pfad) { auftrag.pfad = audioWeg(auftrag); }
    return holeMitZeitlimit(weg(auftrag.pfad), {
      method: 'POST', cache: 'no-store',
      headers: { 'Content-Type': auftrag.blob.type || 'audio/webm',
                 'X-Nonce': nonce() },
      body: auftrag.blob
    }).then(function (r) {
      if (r.status === 403 && !zweiter) {
        return hole().then(function () { return postAudio(auftrag, true); });
      }
      return r;
    });
  }

  // -- Senden --------------------------------------------------------------

  function sendeText() {
    var text = (eingabe.value || '').trim();
    if (!text) { return; }
    eingabe.value = '';
    passeFussAn();
    veralteLetzteLeiste();
    erzwingeNachUnten = true;
    function zurueck() {
      if (!eingabe.value) { eingabe.value = text; passeFussAn(); }
      erzwingeNachUnten = false;
    }
    postJson(`chat/senden`, { text: text }).then(function (r) {
      if (r.ok) { hole(); return; }
      zurueck();
      return fehlerAus(r);
    }).catch(function () { zurueck(); meldeFehler(TEXT.fehler_netz); });
  }

  document.getElementById('senden').addEventListener('click', sendeText);
  // ANNAHME (keine Ruecksprache mit (scrubbed-name) in diesem Lauf moeglich): Enter
  // sendet weiterhin wie beim bisherigen <input>, Shift+Enter fuegt einen
  // Zeilenumbruch ein -- der verbreitete Chat-Standard (Telegram, Slack),
  // der das Senden-Verhalten fuer die Mehrheit der Nutzung (Handy, kein
  // sichtbarer Shift-Taste) unveraendert laesst.
  eingabe.addEventListener('keydown', function (ev) {
    if (ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); sendeText(); }
  });

  // -- Knoepfe -------------------------------------------------------------

  function schalteLeiste(leiste, aus) {
    if (!leiste) { return; }
    Array.prototype.forEach.call(leiste.querySelectorAll('button'),
      function (b) { b.disabled = aus; });
  }

  document.addEventListener('click', function (ev) {
    var knopf = ev.target.closest ? ev.target.closest('.leiste button, .undo-mini') : null;
    if (!knopf) { return; }
    // Alle Knoepfe der Leiste aus: der zweite Druck wirkt serverseitig
    // idempotent nicht mehr, aber ein Knopf, der weiter klickbar
    // dasteht, laedt dazu ein.
    var leiste = knopf.closest('.leiste') || knopf.parentNode;
    // (scrubbed-name) Entry-Umbau ((scrubbed-date)): der Knopf "Sortieren" unter der
    // automatischen Zuordnung beim Eintritt in Phase 5 springt NACH dem
    // angenommenen Knopfdruck direkt in den CoThinker-Tab -- erkannt am
    // Knopftext (derselbe Weg wie die ``#chat``-Spruenge in
    // ``web_vereint.py``s ``_AUSWAHL_JS``, nur auf ``#buehne`` gemuenzt).
    var springeZurBuehne = knopf.textContent === TEXT.ziel_buehne_knopf
      && document.querySelector('.tabs button[data-tab="buehne"]');
    schalteLeiste(leiste, true);
    erzwingeNachUnten = true;
    postJson(`chat/knopf`, {
      message_id: parseInt(knopf.dataset.message, 10),
      data: knopf.dataset.daten
    }).then(function (r) {
      if (r.ok) {
        if (springeZurBuehne) { location.hash = '#buehne'; }
        hole();
        return;
      }
      schalteLeiste(leiste, false);
      erzwingeNachUnten = false;
      hole();
      return fehlerAus(r);
    }).catch(function () {
      schalteLeiste(leiste, false);
      erzwingeNachUnten = false;
      meldeFehler(TEXT.fehler_netz);
    });
  });

  // -- Handy-Puffer (IndexedDB) ---------------------------------------------
  //
  // Karte InScribe (Diskussionsaufnahme laedt still nicht mehr hoch,
  // (scrubbed-date)): jedes Audiosegment wird HIER, beim Einreihen -- also VOR
  // dem ersten Sendeversuch --, im Handy abgelegt und erst geloescht, wenn
  // der Server mit 2xx geantwortet hat (arbeiteAb). Ohne ``indexedDB``
  // (sehr alter Browser) bleibt die Funktion stumm: kein Puffer, aber auch
  // kein Fehler -- derselbe Rueckfallgedanke wie ``holeStrom``.
  var puffer = { db: null, oeffnet: null, naechsteSeq: 0 };

  function puffereOeffnen() {
    if (typeof indexedDB === 'undefined') { return Promise.resolve(null); }
    if (puffer.db) { return Promise.resolve(puffer.db); }
    if (puffer.oeffnet) { return puffer.oeffnet; }
    puffer.oeffnet = new Promise(function (ja) {
      var anfrage = indexedDB.open('it_audio_puffer', 1);
      anfrage.onupgradeneeded = function () {
        anfrage.result.createObjectStore('segmente', { keyPath: 'schluessel' });
      };
      anfrage.onsuccess = function () { puffer.db = anfrage.result; ja(puffer.db); };
      anfrage.onerror = function () { ja(null); };   // ohne Puffer weiterarbeiten
    });
    return puffer.oeffnet;
  }

  // ``auftrag`` braucht nur ``pfad``, ``blob`` und die Schluesselfelder --
  // NICHT ``sitzung`` (die ueberlebt einen Reload nicht und wird deshalb
  // beim Wiederherstellen gar nicht erst gebraucht, siehe bereit()).
  function puffereSpeichern(auftrag) {
    puffereOeffnen().then(function (db) {
      if (!db) { return; }
      db.transaction('segmente', 'readwrite').objectStore('segmente').put({
        schluessel: auftrag._puffSchluessel, basis: BASIS, seq: auftrag._puffSeq,
        pfad: auftrag.pfad, blob: auftrag.blob,
      });
    });
  }

  function puffereLoeschen(schluessel) {
    if (!schluessel) { return; }
    puffereOeffnen().then(function (db) {
      if (!db) { return; }
      db.transaction('segmente', 'readwrite').objectStore('segmente')["delete"](schluessel);
    });
  }

  // Alle noch nicht abgeholten Segmente DIESER Gruppe, nach ``seq``
  // sortiert -- so kommt ein Reload mitten in einer Aufnahme in derselben
  // Reihenfolge wieder heraus, in der sie entstanden sind.
  function puffereAlleLaden() {
    return puffereOeffnen().then(function (db) {
      if (!db) { return []; }
      return new Promise(function (ja) {
        var anfrage = db.transaction('segmente', 'readonly')
          .objectStore('segmente').getAll();
        anfrage.onsuccess = function () {
          var eintraege = (anfrage.result || []).filter(function (e) {
            return e.basis === BASIS;
          });
          eintraege.sort(function (a, b) { return a.seq - b.seq; });
          ja(eintraege);
        };
        anfrage.onerror = function () { ja([]); };
      });
    });
  }

  // Beim Laden der Seite: was von einer fruehren Sitzung dieses Geraets
  // noch im Handy liegt (haengender Upload, Reload mitten in einer
  // Aufnahme), kommt VOR allem Neuen in die Warteschlange -- reiheEin()
  // erkennt den schon gesetzten _puffSchluessel und speichert nicht
  // nochmal. ``bereit()`` braucht hier keine Sitzung: ein Segment ohne
  // ``auftrag.sitzung`` ist immer sendebereit.
  function wiederherstellenGepuffert() {
    puffereAlleLaden().then(function (eintraege) {
      if (!eintraege.length) { return; }
      puffer.naechsteSeq = eintraege[eintraege.length - 1].seq + 1;
      eintraege.forEach(function (e) {
        reiheEin({
          art: 'audio', pfad: e.pfad, blob: e.blob,
          _puffSchluessel: e.schluessel, _puffSeq: e.seq,
        });
      });
    });
  }

  // -- Warteschlange -------------------------------------------------------
  //
  // Streng der Reihe nach, ein Auftrag zur Zeit: /interview, die Segmente,
  // /fertig und PTT-Aufnahmen. Ein Auftrag bleibt vorn stehen, bis der
  // Server ihn angenommen (2xx) oder endgueltig abgelehnt (4xx) hat.

  function reiheEin(auftrag) {
    if (auftrag.art === 'audio' && !auftrag._puffSchluessel) {
      auftrag._puffSeq = puffer.naechsteSeq++;
      auftrag._puffSchluessel = BASIS + '#' + auftrag._puffSeq;
      if (!auftrag.pfad) { auftrag.pfad = audioWeg(auftrag); }
      puffereSpeichern(auftrag);
    }
    zustand.warteschlange.push(auftrag);
    zeigeWarteschlange();
    arbeiteAb();
  }

  // Der Wettlauf (Entscheidung I): ein Segment darf erst raus, wenn
  // /interview dieser Aufnahme angenommen ist UND der Poll den Modus meldet.
  // Sonst macht aufnahme.klasse_fuer daraus eine kurz-Aufnahme statt eines
  // Interview-Teils.
  //
  // Eine Sperrklinke je Aufnahme (Re-Review A): nur bis der Poll den Modus
  // EINMAL gemeldet hat, wird gewartet. Endet der Modus danach ohne dieses
  // Telefon (der Erkenner hoert "fertig" im Teil-Transkript, ein zweites
  // Telefon beendet), gehen die restlichen Segmente trotzdem raus -- sonst
  // stuende eines ewig vorn in der Schlange und alles dahinter mit ihm.
  //
  // Re-Review H: ein Segment geht NIE ohne Modus raus. Ohne Modus waere es
  // fuer den Bot eine 'kurz'-Aufnahme (aufnahme.klasse_fuer) und damit
  // ein Gespraechsbeitrag. Dass ein Segment deshalb nicht ewig vorn steht,
  // regelt pruefeModusende(): endet der Modus nach der Bestaetigung, wird
  // die Aufnahme angehalten und aus der Schlange genommen.
  function bereit(auftrag) {
    var sitzung = auftrag.sitzung;
    if (auftrag.art === 'audio' && sitzung) {
      // Hintergrund-Mithoeren (Task 6, seit (scrubbed-name) (scrubbed-date) 22:00 Phase 1
      // UND Phase 4) kennt keinen Modus-Befehl (kein /interview, kein
      // /fertig) -- ein Segment ist immer eine gewoehnliche 'kurz'-Aufnahme
      // und geht deshalb sofort raus, wie ein PTT-Druck.
      if (sitzung.art === 'diskussion') { return true; }
      if (!sitzung.angemeldet || sitzung.angehalten) { return false; }
      if (zustand.servermodus) { sitzung.bestaetigt = true; }
      return zustand.servermodus;
    }
    return true;
  }

  // /fertig einer Aufnahme, deren Modus der Bot schon beendet hat, ist
  // ueberholt: nicht senden, den Stopp-Wechsel aber sauber aufloesen, damit
  // der Knopf wieder bedienbar ist.
  //
  // Bewusst NUR mit Sperrklinke: "angemeldet" allein hiesse, /interview ist
  // angenommen, aber vielleicht vom Bot noch nicht verarbeitet -- ein dann
  // verworfenes /fertig liesse den Modus spaeter dauerhaft an.
  function ueberholt(auftrag) {
    return auftrag.art === 'befehl' && auftrag.an === false &&
           auftrag.sitzung && auftrag.sitzung.bestaetigt && !zustand.servermodus;
  }

  function zeigeWarteschlange() {
    if (!warteFeld) { return; }
    var offen = zustand.warteschlange.length;
    var stuecke = zustand.warteschlange.filter(function (a) {
      return a.art === 'audio';
    }).length;
    var satz = '';
    if (offen && zustand.netzFehler) {
      satz = TEXT.warte_netz.replace('{n}', offen);
    } else if (stuecke && !bereit(zustand.warteschlange[0])) {
      satz = TEXT.warte_modus.replace('{n}', stuecke);
    } else if (stuecke) {
      satz = stuecke === 1 ? TEXT.warte_eins
                           : TEXT.warte_mehr.replace('{n}', stuecke);
    }
    warteFeld.textContent = satz;
  }

  function planeNachholen(ms) {
    if (zustand.nachholTakt) { return; }
    zustand.nachholTakt = setTimeout(function () {
      zustand.nachholTakt = null;
      arbeiteAb();
    }, ms);
  }

  // Review-Befund 3: Netzfehler und 5xx werden ohne Hoechstzahl wiederholt,
  // mit gedeckeltem Abstand. Ist das Netz wieder da, sofort.
  window.addEventListener('online', function () {
    if (zustand.nachholTakt) {
      clearTimeout(zustand.nachholTakt);
      zustand.nachholTakt = null;
    }
    arbeiteAb();
    hole();
  });

  // Re-Review zu a615327: war ein Segment beim Modusende schon unterwegs,
  // liess halteAn es vorn stehen. Ist es danach nicht angekommen (Netz, 5xx,
  // 403), stuende es mit laeuft = false fuer immer vorn -- bereit() sagt
  // wegen 'angehalten' nein, und alles dahinter (PTT, ein neues /interview,
  // ein Nachreichen) haenge mit. Es wird deshalb jetzt geparkt, und zwar
  // VORN: es ist aelter als alles, was halteAn schon geparkt hat.
  function parkeKopf(auftrag) {
    var sitzung = auftrag.sitzung;
    if (auftrag.art !== 'audio' || !sitzung || !sitzung.angehalten) { return false; }
    zustand.warteschlange.shift();
    if (!sitzung.restVerworfen) {   // "Rest verwerfen" gilt auch fuer dieses
      sitzung.geparkt.unshift(auftrag);
      if (zustand.angehalten.indexOf(sitzung) < 0) { zustand.angehalten.push(sitzung); }
    }
    zeigeWarteschlange();
    zeigeAngehalten();
    zeigeModus();
    return true;
  }

  function arbeiteAb() {
    if (zustand.laeuft || zustand.nachholTakt || !zustand.warteschlange.length) {
      return;
    }
    var auftrag = zustand.warteschlange[0];
    if (parkeKopf(auftrag)) { arbeiteAb(); return; }
    if (!bereit(auftrag)) { zeigeWarteschlange(); return; }   // der Poll ruft wieder
    if (ueberholt(auftrag)) {
      zustand.warteschlange.shift();
      if (auftrag.wechsel && zustand.wechsel === auftrag.wechsel) { zustand.wechsel = null; }
      zeigeWarteschlange();
      zeigeModus();
      arbeiteAb();
      return;
    }
    zustand.laeuft = true;
    zeigeWarteschlange();
    var anfrage = auftrag.art === 'befehl'
      ? postJson(`chat/interview`, { an: auftrag.an })
      : postAudio(auftrag);
    anfrage.then(function (r) {
      if (r.ok) {
        zustand.netzFehler = 0;
        // Karte InScribe: erst nach der 2xx-Antwort darf das Segment aus
        // dem Handy-Puffer -- und der Watchdog zaehlt neu ab.
        if (auftrag.art === 'audio') {
          zustand.letzterSegmentErfolgAm = Date.now();
          puffereLoeschen(auftrag._puffSchluessel);
        }
        // Task 2 ((scrubbed-card) Mithoeren SICHER/Kalibrierung, (scrubbed-date)):
        // der Kalibrierungsablauf braucht die message_id dieses konkreten
        // Uploads zurueck, um spaeter gezielt auf SEIN Transkript zu warten
        // (zustand.kalibrierung, aus dem Poll) -- dieselbe id, die die
        // Antwort schon liefert, kein zweites Kennungsschema.
        if (auftrag.art === 'audio' && auftrag.kalibrierung && auftrag.sitzung) {
          r.json().then(function (daten) {
            auftrag.sitzung._kalMessageId = daten && daten.message_id;
          }).catch(function () { /* ohne id bricht die Wartefunktion selbst ab */ });
        }
        erledigt(auftrag, true);
        return;
      }
      // 403 auch nach dem Nonce-Poll: wie ein Netzfehler behandeln (Re-Review
      // C) -- der naechste Versuch holt erneut den Zustand und damit den Nonce.
      if (r.status >= 500 || r.status === 403 || r.status === 408 ||
          r.status === 429) {
        throw new Error('nochmal');
      }
      // Endgueltig abgelehnt: verwerfen -- aber sichtbar.
      zustand.netzFehler = 0;
      return fehlerAus(r).then(function () { erledigt(auftrag, false); });
    }).catch(function () {
      zustand.laeuft = false;
      zustand.netzFehler += 1;
      zeigeWarteschlange();
      planeNachholen(UPLOAD_WARTEN_MS[Math.min(zustand.netzFehler - 1,
                                               UPLOAD_WARTEN_MS.length - 1)]);
    });
  }

  function erledigt(auftrag, angenommen) {
    zustand.warteschlange.shift();
    zustand.laeuft = false;
    if (auftrag.art === 'befehl') {
      var w = auftrag.wechsel;
      if (w) {
        if (angenommen) { w.gesendet = true; }
        else if (zustand.wechsel === w) { zustand.wechsel = null; }
      }
      if (auftrag.an && auftrag.sitzung) {
        if (angenommen) { auftrag.sitzung.angemeldet = true; }
        else { brichAb(auftrag.sitzung); }
      }
    }
    // Phasenscroll-Karte, Nachtrag ((scrubbed-date)): eine Audioaufnahme ist
    // eine eigene Aktion wie Text/Knopf -- derselbe Zwang ans Ende.
    if (auftrag.art === 'audio') { erzwingeNachUnten = true; }
    zeigeWarteschlange();
    zeigeAngehalten();   // ein unterwegs gewesenes Segment ist jetzt erledigt
    zeigeModus();
    hole();
    arbeiteAb();
  }

  // -- Upload-Watchdog -------------------------------------------------------
  //
  // Karte InScribe (Diskussionsaufnahme laedt still nicht mehr hoch,
  // (scrubbed-date)): laeuft eine Aufnahme (Interview oder Mithoeren) seit
  // WATCHDOG_MS ohne ein vom Server angenommenes Segment, zeigt die Seite
  // eine deutliche Warnung -- das Audio selbst ist nicht weg (Handy-Puffer
  // oben), nur der Upload haengt.

  function aufnahmeLaeuft() { return !!(zustand.aufnahme || zustand.diskussion); }

  // Fire-and-forget: ein Fehler hier darf die Aufnahme nicht stoppen, die
  // naechste Meldung (naechster Takt oder naechster Erfolg) holt es nach.
  function melderPuffer(haengt) {
    var anzahl = zustand.warteschlange.filter(function (a) {
      return a.art === 'audio' && !!a._puffSchluessel;
    }).length;
    postJson(`chat/puffer`, { anzahl: anzahl, haengt: !!haengt }).catch(function () {});
  }

  function pruefeWatchdog() {
    if (!warnungFeld) { return; }
    var seit = Date.now() - zustand.letzterSegmentErfolgAm;
    var haengt = aufnahmeLaeuft() && seit > WATCHDOG_MS;
    if (haengt && !zustand.watchdogAktiv) {
      zustand.watchdogAktiv = true;
      melderPuffer(true);
    } else if (!haengt && zustand.watchdogAktiv) {
      zustand.watchdogAktiv = false;
      melderPuffer(false);
    }
    warnungFeld.hidden = !haengt;
    if (haengt) { warnungFeld.textContent = TEXT.upload_warnung; }
  }
  setInterval(pruefeWatchdog, 5000);

  // Nimmt die noch nicht gesendeten Auftraege einer Aufnahme heraus. Der
  // gerade laufende bleibt stehen -- sein Ergebnis raeumt erledigt() ab.
  function entferneAuftraege(sitzung) {
    zustand.warteschlange = zustand.warteschlange.filter(function (a, i) {
      return a.sitzung !== sitzung || (i === 0 && zustand.laeuft);
    });
    zeigeWarteschlange();
  }

  // -- Mikrofon ------------------------------------------------------------

  function holeStrom() {
    return new Promise(function (ja, nein) {
      var geraete = navigator.mediaDevices;
      if (!geraete || !geraete.getUserMedia || !window.MediaRecorder) {
        nein(new Error('kein Mikrofon'));
        return;
      }
      geraete.getUserMedia({ audio: true }).then(ja, nein);
    });
  }

  // Review-Befund 8: Spuren stoppen (sonst bleibt die Mikrofonanzeige des
  // Telefons an), Pegel-Takt und AudioContext schliessen.
  function gibFrei(halter) {
    if (halter.pegelTakt) { clearInterval(halter.pegelTakt); halter.pegelTakt = null; }
    if (halter.kontext) {
      try { halter.kontext.close(); } catch (e) { /* schon zu */ }
      halter.kontext = null;
    }
    if (halter.strom) {
      halter.strom.getTracks().forEach(function (t) { t.stop(); });
      halter.strom = null;
    }
  }

  // -- Interview-Aufnahme --------------------------------------------------

  function neuesSegment(sitzung) {
    // Ein eigener Recorder je Segment -- KEINE Zeitscheibe: deren Stuecke
    // sind einzeln nicht dekodierbar, nur das erste traegt den
    // Container-Kopf. Whisper bekaeme ab dem zweiten Segment Bytes ohne Kopf.
    var r = new MediaRecorder(sitzung.strom);
    var teile = [];
    var von = Date.now();
    var nr = sitzung.naechsteNr;
    sitzung.naechsteNr += 1;
    sitzung.offen += 1;
    r.ondataavailable = function (ev) {
      if (ev.data && ev.data.size) { teile.push(ev.data); }
    };
    // Erst das stop-Ereignis sagt, dass alle Daten da sind
    // (ondataavailable kommt nach stop() asynchron).
    r.onstop = function () {
      sitzung.offen -= 1;
      var auftrag = null;
      // r._grund/r._redeMs werden von schneideSegment() (Schnitt) oder von
      // pausiereInterview()/beendeInterview() (Flush) VOR stop() gesetzt;
      // ohne VAD (Rueckfall auf den festen Takt) bleiben beide undefined.
      var redeMs = r._redeMs;
      var weichMs = r._weichMs;
      var grund = r._grund || null;
      // Frueher wurde hier ueber redeMs verworfen ((scrubbed-name), Szenario A: eine zu
      // hoch eingestellte Schwelle liess leise, aber echte Rede als "nicht
      // genug" durchfallen und das ganze Segment -- samt Woertern -- ging
      // nie hoch). Jedes Segment mit Bytes geht jetzt IMMER raus; redeMs
      // faehrt nur noch als Metadatum mit ((scrubbed-card) Mithoeren SICHER).
      // r._kalVerworfen (Task 2, (scrubbed-card) Mithoeren SICHER/
      // Kalibrierung, (scrubbed-date)): der 30s-Stille-Rueckfall der
      // Kalibrierung -- dieser Clip wird NIE verschickt, es gibt nichts zu
      // testen. r._kalibrierung markiert stattdessen den Testsatz-Clip
      // selbst, der ganz normal durch dieselbe Warteschlange geht wie jedes
      // andere Segment, nur mit dem zusaetzlichen Upload-Flag.
      if (teile.length && !sitzung.verworfen && !r._kalVerworfen) {   // leere Stuecke nie
        auftrag = {
          art: 'audio', sitzung: sitzung,
          blob: new Blob(teile, { type: teile[0].type || r.mimeType || 'audio/webm' }),
          dauer: Math.max(1, Math.round((Date.now() - von) / 1000)),
          grund: grund, redeMs: redeMs, weichMs: weichMs,
          kalibrierung: !!r._kalibrierung
        };
      }
      // Task 4 ((scrubbed-card) Mithoeren SICHER, (scrubbed-date)): einmal je
      // Sitzung, direkt nachdem das erste Segment fertig ist -- kein
      // localStorage, reines Sitzungsfeld (sitzung.hinweisGezeigt), eine
      // neue Sitzung (neuer Interview-/Brainstorm-Start) zeigt ihn wieder.
      // Eigenstaendig von kalErinnerungFeld/zustand.kalibrierungModus oben
      // (Task 2s "Handy herumreichen"-Erinnerung): anderer Ausloeser,
      // anderer Merkposten, nicht zusammenlegen.
      // P34 Runde 2, Befund A10: kommt das erste onstop erst nach dem Ende
      // der Sitzung (Ein-Segment-Interview/-Brainstorm, anzeigeAus() lief
      // schon), bliebe der Hinweis dauerhaft stehen -- dann nicht mehr
      // einblenden. Die Diskussion der Phase 1 bleibt unveraendert.
      if (!sitzung.hinweisGezeigt) {
        sitzung.hinweisGezeigt = true;
        if (mitlaufHinweisFeld && (!sitzung.beendet || sitzung.art === 'diskussion')) {
          mitlaufHinweisFeld.textContent = TEXT.mitlauf_hinweis;
          mitlaufHinweisFeld.hidden = false;
        }
      }
      // Re-Review B: zwei onstop koennen sich ueberholen (Stopp mitten im
      // Segmentwechsel). Eingereiht wird nach der laufenden Nummer.
      sitzung.fertige[nr] = auftrag;
      while (sitzung.fertige.hasOwnProperty(sitzung.einzureihen)) {
        var naechster = sitzung.fertige[sitzung.einzureihen];
        delete sitzung.fertige[sitzung.einzureihen];
        sitzung.einzureihen += 1;
        if (naechster && !sitzung.verworfen) {
          if (sitzung.angehalten) { sitzung.geparkt.push(naechster); }
          else { reiheEin(naechster); }
        }
      }
      pruefeEnde(sitzung);
    };
    r.start();
    return r;
  }

  // Review-Befund 1: /fertig erst, wenn der letzte Recorder sein
  // stop-Ereignis hatte -- dann ist das letzte Segment eingereiht, und weil
  // die Schlange der Reihe nach arbeitet, geht /fertig erst nach ihm raus.
  function pruefeEnde(sitzung) {
    if (!sitzung.beendet || sitzung.offen > 0 || sitzung.fertigEingereiht ||
        sitzung.verworfen) { return; }
    sitzung.fertigEingereiht = true;
    gibFrei(sitzung);
    if (sitzung.angehalten) { zeigeAngehalten(); return; }   // kein /fertig
    reiheEin({ art: 'befehl', an: false, sitzung: sitzung,
               wechsel: sitzung.wechselAus });
  }

  // -- Modusende ohne dieses Telefon (Re-Review H) ------------------------
  //
  // Konservativer Rueckfallweg, die Entscheidung liegt bei (scrubbed-name): endet der
  // Interviewmodus serverseitig, waehrend eine bestaetigte Aufnahme dieses
  // Telefons noch laeuft oder Segmente offen hat, stoppt das Telefon selbst,
  // haelt den Rest an und fragt: nachreichen oder verwerfen.

  function pruefeModusende() {
    var betroffen = [];
    if (zustand.aufnahme && zustand.aufnahme.bestaetigt) {
      betroffen.push(zustand.aufnahme);
    }
    zustand.warteschlange.forEach(function (a, i) {
      if (a.art !== 'audio' || !a.sitzung || !a.sitzung.bestaetigt) { return; }
      if (i === 0 && zustand.laeuft) { return; }   // schon unterwegs
      if (betroffen.indexOf(a.sitzung) < 0) { betroffen.push(a.sitzung); }
    });
    betroffen.forEach(halteAn);
  }

  function halteAn(sitzung) {
    if (sitzung.angehalten || sitzung.verworfen) { return; }
    sitzung.angehalten = true;
    if (zustand.angehalten.indexOf(sitzung) < 0) { zustand.angehalten.push(sitzung); }
    if (zustand.aufnahme === sitzung) {
      zustand.aufnahme = null;
      anzeigeAus();
      sitzung.beendet = true;
      if (sitzung.segmentTakt) { clearInterval(sitzung.segmentTakt); sitzung.segmentTakt = null; }
      var letzter = sitzung.recorder;
      sitzung.recorder = null;
      // Sein onstop parkt das letzte Segment und gibt das Mikrofon frei.
      if (letzter && letzter.state !== 'inactive') { letzter.stop(); }
      else { pruefeEnde(sitzung); }
    }
    // Was noch nicht unterwegs ist, kommt aus der Schlange: Segmente werden
    // geparkt, das /fertig dieser Aufnahme entfaellt.
    zustand.warteschlange = zustand.warteschlange.filter(function (a, i) {
      if (a.sitzung !== sitzung || (i === 0 && zustand.laeuft)) { return true; }
      if (a.art === 'audio') { sitzung.geparkt.push(a); }
      return false;
    });
    if (sitzung.wechselAus && zustand.wechsel === sitzung.wechselAus) {
      zustand.wechsel = null;
    }
    zeigeWarteschlange();
    zeigeAngehalten();
    zeigeModus();
  }

  function geparkteZahl() {
    return zustand.angehalten.reduce(function (n, s) { return n + s.geparkt.length; }, 0);
  }

  // Steht ein Segment dieser Aufnahme gerade im Upload?
  function unterwegs(sitzung) {
    var kopf = zustand.warteschlange[0];
    return !!(zustand.laeuft && kopf && kopf.sitzung === sitzung);
  }

  function zeigeAngehalten() {
    if (!angehaltenFeld) { return; }
    if (!zustand.angehalten.length) { angehaltenFeld.hidden = true; return; }
    var n = geparkteZahl();
    var offen = zustand.angehalten.some(function (s) { return s.offen > 0 || unterwegs(s); });
    if (!n && !offen) {
      // Nichts liegt mehr hier: nur sagen, was passiert ist.
      zustand.angehalten = [];
      angehaltenFeld.hidden = true;
      meldeFehler(TEXT.modus_weg_leer);
      return;
    }
    var satz = n ? TEXT.modus_weg.replace('{n}', n) : TEXT.modus_weg_leer;
    // Laeuft inzwischen ein anderes Interview (zweites Telefon), schloesse
    // das /fertig des Nachreichens dessen Interview. Erst wenn es aus ist.
    if (n && zustand.servermodus) { satz += ' ' + TEXT.nachreichen_spaeter; }
    angehaltenText.textContent = satz;
    nachreichenKnopf.hidden = !n || zustand.servermodus;
    verwerfenKnopf.hidden = !n;
    angehaltenFeld.hidden = false;
  }

  // Ueber denselben Weg wie der Umschalter: /interview, die Segmente,
  // /fertig -- der Reihe nach durch die Schlange, mit eigener Sperrklinke.
  function reicheNach() {
    if (zustand.wechsel || zustand.aufnahme) { return; }   // erst das Laufende
    if (zustand.servermodus) { zeigeAngehalten(); return; }   // fremdes Interview
    if (zustand.angehalten.some(function (s) { return s.offen > 0 || unterwegs(s); })) {
      return;   // ein Segment ist noch im Recorder oder im Upload
    }
    var rest = [];
    zustand.angehalten.forEach(function (s) {
      rest = rest.concat(s.geparkt);
      s.geparkt = [];
    });
    zustand.angehalten = [];
    zeigeAngehalten();
    if (!rest.length) { return; }
    var w = { ziel: false, gesendet: false };
    var nach = {
      strom: null, recorder: null, kontext: null, pegelTakt: null,
      segmentTakt: null, offen: 0, gestartet: true, beendet: true,
      angemeldet: false, bestaetigt: false, verworfen: false,
      angehalten: false, geparkt: [], fertigEingereiht: true,
      naechsteNr: 0, einzureihen: 0, fertige: {}, wechselAus: w
    };
    zustand.wechsel = w;   // bis der Bot /fertig verarbeitet hat, kein neuer Start
    reiheEin({ art: 'befehl', an: true, sitzung: nach });
    rest.forEach(function (a) { a.sitzung = nach; reiheEin(a); });
    reiheEin({ art: 'befehl', an: false, sitzung: nach, wechsel: w });
    zeigeModus();
  }

  function verwirfRest() {
    // restVerworfen: ein Segment, das gerade unterwegs ist und danach
    // scheitert, wird von parkeKopf nicht wieder hervorgeholt.
    zustand.angehalten.forEach(function (s) { s.geparkt = []; s.restVerworfen = true; });
    zustand.angehalten = [];
    zeigeAngehalten();
    zeigeModus();
  }

  // Pausen-Schnitt (VAD, (scrubbed-date)): derselbe AnalyserNode wie der Pegel
  // liefert zusaetzlich getFloatTimeDomainData() fuer eine RMS-Schaetzung.
  // Schneidet sitzung.recorder NIE direkt -- das macht schneideSegment(),
  // das den Nachfolge-Recorder gleich mitanlegt, damit zwischen zwei
  // Segmenten keine Luecke entsteht.
  // Nachtfix (scrubbed-date) ((scrubbed-name): "gehen an den Schnitten Audiodaten
  // verloren?"): JA, gemessen 0-60 ms je Schnitt
  // (tests/e2e/test_web_chat_schnittluecke_e2e.py). Ursache ist nicht die
  // Reihenfolge stop/start im JS, sondern der Opus-Encoder: stop() wirft
  // den angefangenen 60-ms-Rahmen von A weg, jedes Segment endet auf einer
  // Rahmengrenze. Abhilfe: ERST der Nachfolger B, A laeuft UEBERLAPP_MS
  // weiter und stoppt dann -- bis zu UEBERLAPP_MS doppeltes Audio an der
  // Grenze (fuer Whisper harmlos) statt einer Luecke. nr von A ist schon
  // vergeben (Einreihung bleibt in Reihenfolge), sitzung.offen zaehlt erst
  // B hoch, dann im onstop A herunter -- /fertig wartet also auch auf A.
  // Endet die Spur vorher (Pause/Beenden -> gibFrei), stoppt A von selbst
  // und liefert sein Segment; der Zeitgeber findet ihn dann 'inactive'.
  var UEBERLAPP_MS = 200;
  function stoppeNachUeberlappung(alt) {
    setTimeout(function () {
      if (alt.state !== 'inactive') { alt.stop(); }   // liefert sein Segment im onstop
    }, UEBERLAPP_MS);
  }

  function schneideSegment(sitzung, grund, weichMs) {
    var alt = sitzung.recorder;
    if (!alt) { return; }
    alt._grund = grund;
    alt._redeMs = sitzung.vadSpeechMs;
    alt._weichMs = weichMs;
    sitzung.recorder = neuesSegment(sitzung);
    stoppeNachUeberlappung(alt);
    sitzung.vadSegmentStart = Date.now();
    sitzung.vadSpeechMs = 0;
    sitzung.vadLetzteRede = sitzung.vadSegmentStart;
  }

  // Weicher Schnitt an natuerlichen Pausen ((scrubbed-name) VAD, (scrubbed-date)): gemessen
  // (scrubbed-date) ((scrubbed-path), 61 Segmente Phase-1-Diskussion) liefen 64%
  // der Segmente bis zur Hartkappe (MAX_MS) durch -- eine lebhafte
  // Gruppendiskussion erreicht PAUSE_MS (2.5s) fast nie, Saetze reissen
  // mitten im Wort. Ab WEICH_AB_MS Alter reicht deshalb schon ein kuerzerer
  // Ruecklauf unter die Schwelle (WEICH_PAUSE_MS), BEVOR MAX_MS greift.
  // Reine Entscheidungsfunktion (wie kalSchwelle/kalZuLeise), damit sie
  // woertlich in einem Node-Testlauf lebt (tests/test_web_chat_js.py).
  function entscheideSchnitt(sitzung, jetzt, MAX_MS, PAUSE_MS, MIN_SPEECH_MS,
                              WEICH_AB_MS, WEICH_PAUSE_MS) {
    if ((jetzt - sitzung.vadSegmentStart) >= MAX_MS) {
      return 'cap';                          // IMMER, letztes Mittel
    }
    var ruhigSeit = jetzt - sitzung.vadLetzteRede;
    if (ruhigSeit >= PAUSE_MS && sitzung.vadSpeechMs >= MIN_SPEECH_MS) {
      return 'pause';
    }
    var altGenug = (jetzt - sitzung.vadSegmentStart) >= WEICH_AB_MS;
    if (altGenug && ruhigSeit >= WEICH_PAUSE_MS &&
        sitzung.vadSpeechMs >= MIN_SPEECH_MS) {
      return 'weich';
    }
    return null;
  }

  // -- Pegel-Kalibrierung (Task 2, (scrubbed-card) Mithoeren SICHER/           --
  // -- Kalibrierung, (scrubbed-date)): die reinen Rechenfunktionen zuerst, damit --
  // -- sie woertlich (nicht nachgebaut) aus einem Node-Testlauf heraus      --
  // -- aufgerufen werden koennen (tests/test_web_chat_js.py). -------------

  function kalMedian(werte) {
    if (!werte.length) { return 0; }
    var sortiert = werte.slice().sort(function (a, b) { return a - b; });
    var mitte = Math.floor(sortiert.length / 2);
    return sortiert.length % 2
      ? sortiert[mitte]
      : (sortiert[mitte - 1] + sortiert[mitte]) / 2;
  }

  function kalPerzentil(werte, p) {
    if (!werte.length) { return 0; }
    var sortiert = werte.slice().sort(function (a, b) { return a - b; });
    return sortiert[Math.min(sortiert.length - 1, Math.floor(sortiert.length * p))];
  }

  // Item (d): zu leise, wenn die gemessene Rede nicht mindestens dreimal so
  // laut ist wie der Rauschboden, ODER wenn insgesamt zu wenig Stimmzeit
  // zusammenkam (unter 2000ms) -- beide Bedingungen gemeinsam, kein Ersatz
  // fuereinander.
  function kalZuLeise(redeMess, bodenMess, stimmMs) {
    return (redeMess < 3 * bodenMess) || (stimmMs < 2000);
  }

  // Geometrisches Mittel aus Boden- und Rede-Messung, geklemmt auf
  // [0.004, 0.08] -- derselbe Rahmen, in dem auch RMS_SCHWELLE/der feste
  // Rueckfall (0.006) liegen.
  function kalSchwelle(bodenMess, redeMess) {
    return Math.min(Math.max(Math.sqrt(bodenMess * redeMess), KAL_SCHWELLE_ABS_MIN),
                     KAL_SCHWELLE_ABS_MAX);
  }

  // Wie viel der Gesamtvarianz die beste Otsu-Trennung erklaeren muss, um
  // als "klar bimodal" zu gelten (Zwischen-Klassen-/Gesamt-Varianz, Otsus
  // eigenes Trennschaerfe-Mass, 0..1) -- zweiter Nachtrag, (scrubbed-name) (scrubbed-date)
  // ~23:55, woertlicher Schwellenwert aus dem Addendum. Konstantes
  // Rauschen oder ein Monolog ohne Pausen (EIN Pegel, egal wie laut) bleibt
  // deutlich darunter, eine echte Grundrauschen/Sprache-Trennung ((scrubbed-name)-
  // Messung) deutlich darueber.
  var KAL_OTSU_GUETE_MIN = 0.6;

  // Otsu-Schwelle auf log10(RMS) (Addendum (scrubbed-name), (scrubbed-date) 22:22 und
  // ~23:55, (scrubbed-name)-Messung (scrubbed-path)):
  // die Pegelverteilung einer Gruppendiskussion ist bimodal (Grundrauschen
  // vs. Sprache), das Taltal zwischen beiden Verteilungen ist eine
  // robustere Sprachschwelle als die alte Ad-hoc-Ableitung aus dem
  // rollenden Boden. Log-Skala, weil der Pegel selbst log-verteilt ist
  // (RMS, keine linearen Dezibel). Bildverarbeitungs-Standardverfahren:
  // ueber ein Histogramm die Schwelle suchen, die die Zwischen-Klassen-
  // Varianz maximiert. Liefert ``null`` ohne genug Proben oder ohne genug
  // Trennschaerfe (KAL_OTSU_GUETE_MIN) -- der Aufrufer bleibt dann bei der
  // alten Rolling-Formel.
  function kalOtsuSchwelle(werte) {
    var positiv = werte.filter(function (r) { return r > 0; });
    if (positiv.length < 10) { return null; }
    var sortiert = positiv.slice().sort(function (a, b) { return a - b; });

    var logs = sortiert.map(function (r) { return Math.log(r) / Math.LN10; });
    var minLog = logs[0], maxLog = logs[logs.length - 1];
    if (maxLog <= minLog) { return null; }
    var BINS = 64;
    var histogramm = new Array(BINS);
    for (var h = 0; h < BINS; h++) { histogramm[h] = 0; }
    var breite = (maxLog - minLog) / BINS;
    for (var j = 0; j < logs.length; j++) {
      var bin = Math.min(BINS - 1, Math.floor((logs[j] - minLog) / breite));
      histogramm[bin]++;
    }
    var gesamt = logs.length;
    var summeGesamt = 0;
    for (var b = 0; b < BINS; b++) { summeGesamt += (minLog + (b + 0.5) * breite) * histogramm[b]; }
    var mittelGesamt = summeGesamt / gesamt;
    var varianzGesamt = 0;
    for (var v = 0; v < logs.length; v++) { varianzGesamt += Math.pow(logs[v] - mittelGesamt, 2); }
    varianzGesamt /= gesamt;
    if (varianzGesamt <= 0) { return null; }

    // Zwischen-Klassen-Varianz je moeglicher Schnittstelle (-1 = ungueltig,
    // eine Seite leer).
    var zwischenVarianzen = [];
    var anzahlUnten = 0, summeUnten = 0, beste = -1;
    for (var t = 0; t < BINS - 1; t++) {
      anzahlUnten += histogramm[t];
      summeUnten += (minLog + (t + 0.5) * breite) * histogramm[t];
      var anzahlOben = gesamt - anzahlUnten;
      if (anzahlUnten === 0 || anzahlOben === 0) { zwischenVarianzen.push(-1); continue; }
      var mittelUnten = summeUnten / anzahlUnten;
      var mittelOben = (summeGesamt - summeUnten) / anzahlOben;
      var wert = (anzahlUnten * anzahlOben / (gesamt * gesamt)) *
        Math.pow(mittelUnten - mittelOben, 2);
      zwischenVarianzen.push(wert);
      if (wert > beste) { beste = wert; }
    }
    if (beste < 0) { return null; }
    if ((beste / varianzGesamt) < KAL_OTSU_GUETE_MIN) { return null; }
    // Ein voellig leeres Taltal (komplett getrennte Cluster) macht die
    // Zwischen-Klassen-Varianz ueber mehrere Schnittstellen hinweg GLEICH
    // gut -- die MITTE dieses Laufs nehmen, nicht die erste Schnittstelle,
    // sonst landet die Schwelle am Rand der unteren Klasse statt im Taltal.
    var kandidaten = [];
    for (var k = 0; k < zwischenVarianzen.length; k++) {
      if (zwischenVarianzen[k] >= beste - 1e-9) { kandidaten.push(k); }
    }
    var bestesBin = kandidaten[Math.floor(kandidaten.length / 2)];
    var schwelleLog = minLog + (bestesBin + 1) * breite;
    return Math.min(Math.max(Math.pow(10, schwelleLog), KAL_SCHWELLE_ABS_MIN), KAL_SCHWELLE_ABS_MAX);
  }

  // Karte "keine Kalibrierung in Phase 3/4" ((scrubbed-date)): die serverseitigen
  // Gruppenwerte kommen beim ersten Laden als drei dataset-Strings
  // (``data-kalibrierung-*``, web_chat._kal_gruppe_attribut) -- leer ohne
  // Messung oder (AUTO-Pfad) ohne Testsatz. ``boden``/``schwelle`` sind die
  // beiden Werte, die die Schwellenformel tatsaechlich braucht; ohne beide
  // gibt es keine gueltigen Gruppenwerte. Spaetere Polls liefern dasselbe
  // Dreier-Objekt schon typisiert aus dem JSON (kein zweiter Aufruf hier).
  function kalGruppenwerteAus(bodenStr, redeStr, schwelleStr) {
    var boden = parseFloat(bodenStr);
    var schwelle = parseFloat(schwelleStr);
    if (!isFinite(boden) || !isFinite(schwelle)) { return null; }
    var rede = parseFloat(redeStr);
    return { boden: boden, rede: isFinite(rede) ? rede : null, schwelle: schwelle };
  }

  // 2d: der kalibrierte Festwert (sitzung.vadSchwelleFix) ist, wenn gesetzt,
  // die DECKE -- der rollende Boden darf die Schwelle nur noch nach UNTEN
  // ziehen (bis zum absoluten Minimum), nie darueber. Ohne Kalibrierung
  // (sitzung.vadSchwelleFix nicht gesetzt: Kill-Switch aus oder noch nicht
  // kalibriert) bleibt es BYTE-GLEICH die alte, feste Formel.
  function kalBerechneBodenUndSchwelle(sortiert, sitzung, RMS_SCHWELLE,
                                        BODEN_FAKTOR, BODEN_DECKEL_FAKTOR) {
    var kalibriert = sitzung.vadSchwelleFix != null;
    var bodenDeckel = kalibriert
      ? sitzung.vadBodenMess * 2
      : RMS_SCHWELLE * BODEN_DECKEL_FAKTOR;
    var boden = Math.min(sortiert[Math.floor(sortiert.length * 0.1)] || 0, bodenDeckel);
    var schwelle = kalibriert
      ? Math.min(sitzung.vadSchwelleFix, Math.max(KAL_SCHWELLE_ABS_MIN, boden * BODEN_FAKTOR))
      : Math.max(RMS_SCHWELLE, boden * BODEN_FAKTOR);
    return { boden: boden, schwelle: schwelle };
  }

  function pegelAn(sitzung) {
    var Kontext = window.AudioContext || window.webkitAudioContext;
    if (!pegelBalken || !Kontext) { return; }
    try {
      var kontext = new Kontext();
      sitzung.kontext = kontext;
      if (kontext.state === 'suspended' && kontext.resume) { kontext.resume(); }
      var messer = kontext.createAnalyser();
      messer.fftSize = 256;
      kontext.createMediaStreamSource(sitzung.strom).connect(messer);
      var zeitWerte = new Float32Array(messer.fftSize);
      var PAUSE_MS = parseInt(fuss.dataset.vadPauseMs, 10) || 2500;
      var MAX_MS = parseInt(fuss.dataset.vadMaxMs, 10) || 90000;
      var MIN_SPEECH_MS = parseInt(fuss.dataset.vadMinSpeechMs, 10) || 500;
      var RMS_SCHWELLE = parseFloat(fuss.dataset.vadRms) || 0.01;
      var BODEN_FAKTOR = parseFloat(fuss.dataset.vadFloorFaktor) || 2.5;
      // Weicher Schnitt ((scrubbed-date)): eigene Env-/Data-Attribut-Zahlen wie
      // die fuenf Werte oben, Vorgaben 30s/700ms (ANNAHME -- keine Messung
      // der eigenen Raeume, siehe (scrubbed-card)).
      var WEICH_AB_MS = parseInt(fuss.dataset.vadWeichAbMs, 10) || 30000;
      var WEICH_PAUSE_MS = parseInt(fuss.dataset.vadWeichPauseMs, 10) || 700;
      // Erkennungstakt der RMS-Messung ((scrubbed-name) (scrubbed-date): Latenz zwischen
      // echtem Rede-/Pausenbeginn und Erkennung soll kleiner werden) --
      // von 120ms auf 60ms halbiert, BODEN_FENSTER unten bleibt dieselbe
      // Zeitspanne (~5s), nur mit doppelt so vielen Messpunkten.
      var VAD_TAKT_MS = 60;
      var BODEN_FENSTER = Math.ceil(5000 / VAD_TAKT_MS);
      // Deckel auf den Rauschboden, nicht aus CoThinker, sondern gegen eine
      // gemessene Falle gesetzt (siehe Kommentar im Takt unten): ohne ihn
      // zieht eine durchgehend laute Aufnahme den Boden auf ihre eigene
      // Lautstaerke und die Pause-Erkennung faellt dauerhaft aus.
      var BODEN_DECKEL_FAKTOR = 10;
      // Anzeige-Skala des Pegelbalkens (rein kosmetisch, keine
      // IT_WEB_VAD_*-Variable): 0.3 RMS = 100% Balkenbreite, deutlich ueber
      // KAL_SCHWELLE_ABS_MAX (0.08), damit auch eine kalibrierte, hohe
      // Schwelle noch sichtbar Platz nach oben laesst.
      var PEGEL_MAX_RMS = 0.3;
      sitzung.vadMinSpeechMs = MIN_SPEECH_MS;
      sitzung.vadAktiv = true;
      sitzung.vadBoden = [];
      sitzung.pegelTakt = setInterval(function () {
        messer.getFloatTimeDomainData(zeitWerte);
        var quadratsumme = 0;
        for (var j = 0; j < zeitWerte.length; j++) {
          quadratsumme += zeitWerte[j] * zeitWerte[j];
        }
        var rms = Math.sqrt(quadratsumme / zeitWerte.length);
        sitzung.vadBoden.push(rms);
        if (sitzung.vadBoden.length > BODEN_FENSTER) { sitzung.vadBoden.shift(); }
        // Hintergrund-adaptive Schwelle (zweiter Nachtrag, (scrubbed-name) (scrubbed-date)
        // ~23:55): waehrend sie an ist (Kill-Switch aus, siehe
        // kalEntscheideOderStarte), sammelt sie ROHE Ticks MIT Zeitstempel
        // ungekappt -- anders als sitzung.vadBoden, das auf die letzten ~5s
        // gekappt ist (die laufende Pause-Erkennung braucht nur die
        // juengste Vergangenheit, die Otsu-Schwelle ein 60s-Fenster).
        if (sitzung._kalAdaptivAn) {
          sitzung._kalAdaptivProben.push({ t: Date.now(), r: rms });
          kalAdaptivAktualisiere(sitzung, Date.now());
        }
        // Niedriges Perzentil der letzten ~5 s als Rauschboden -- GESETZT,
        // NICHT GEMESSEN (anders als PAUSE_MS/MAX_MS/MIN_SPEECH_MS/
        // RMS_SCHWELLE, die aus CoThinker stammen). BODEN_DECKEL_FAKTOR
        // begrenzt, wie weit der Boden die Schwelle anheben darf: ohne
        // Deckel zieht eine durchgehend laute Aufnahme den Boden auf ihre
        // eigene Lautstaerke, und die Schwelle wird unerreichbar (gemessener
        // Fehler beim ersten Browserlauf: ein konstanter Testton zog sie
        // exakt auf seinen eigenen Pegel, danach wurde nie wieder "Rede"
        // erkannt). Mit Deckel bleibt ein echtes, aber maessiges
        // Raumrauschen weiter erkennbar (die Schwelle darf bis zum Zehnfachen
        // von RMS_SCHWELLE steigen), eine durchgehend laute Stimme kann sie
        // aber nicht mehr darueber hinausschieben.
        var sortiert = sitzung.vadBoden.slice().sort(function (a, b) { return a - b; });
        // 2d (Task 2): mit Kalibrierung ist sitzung.vadSchwelleFix die
        // Decke, der Boden-Deckel wird aus vadBodenMess gerechnet -- ohne
        // Kalibrierung bleibt es byte-gleich die alte, feste Formel.
        var berechnet = kalBerechneBodenUndSchwelle(
          sortiert, sitzung, RMS_SCHWELLE, BODEN_FAKTOR, BODEN_DECKEL_FAKTOR
        );
        var boden = berechnet.boden;
        var schwelle = berechnet.schwelle;
        // Der sichtbare Balken faehrt seit dieser Karte auf derselben
        // RMS-Skala wie der Schnitt selbst (vorher: Frequenzmittel * 2.2,
        // eine andere Zahl als die Schwelle) -- Anzeige und Entscheidung
        // sind damit dieselbe Messung, nur einmal gezeichnet.
        pegelBalken.style.width =
          Math.min(100, (rms / PEGEL_MAX_RMS) * 100) + '%';
        if (pegelSchwelle) {
          pegelSchwelle.style.left =
            Math.min(100, (schwelle / PEGEL_MAX_RMS) * 100) + '%';
        }
        pegelFeld.classList.toggle('ueber-schwelle', rms > schwelle);
        var jetzt = Date.now();
        if (rms > schwelle) {
          sitzung.vadSpeechMs += VAD_TAKT_MS;
          sitzung.vadLetzteRede = jetzt;
        }
        if (!sitzung.recorder) { return; }
        var grund = entscheideSchnitt(
          sitzung, jetzt, MAX_MS, PAUSE_MS, MIN_SPEECH_MS,
          WEICH_AB_MS, WEICH_PAUSE_MS
        );
        if (grund === 'weich') {
          // weichMs = Alter des Segments beim Schnitt -- reines
          // Diagnose-Metadatum (wie redeMs), damit morgige Daten die
          // Vorgaben 30s/700ms justieren koennen.
          schneideSegment(sitzung, 'weich', jetzt - sitzung.vadSegmentStart);
        } else if (grund) {
          // 'cap': schneidet IMMER, auch ohne Pause und auch mit zu wenig
          // Rede (der seltene Fall landet in onstop() ohne Upload -- siehe
          // dortigen Kommentar). 'pause': die alte 2.5s-Regel.
          schneideSegment(sitzung, grund);
        }
        // kein grund: die Stille wird Teil desselben, weiterlaufenden
        // Segments ("in das naechste Segment getragen", ohne Audio-Bytes
        // ueber zwei MediaRecorder-Instanzen hinweg zusammenfuegen zu
        // muessen, was keine einzelne dekodierbare Datei mehr ergaebe).
      }, VAD_TAKT_MS);
    } catch (e) { /* ohne Pegel geht es auch -- dann der feste Takt (Rueckfall unten) */ }
  }

  // Die erfasste Aufnahmedauer einer Sitzung: angesammelte Zeit vor der
  // letzten Pause (sitzung.erfassteMs) plus, solange nicht pausiert, die
  // laufende Spanne seit sitzung.legStart. Pause friert sie ein, Weiter
  // setzt legStart neu -- kein zweiter Zaehler, der von erfassteMs abweichen
  // koennte.
  function formatiereUhr(sitzung) {
    if (!sitzung) { return minuten(0); }
    var ms = sitzung.erfassteMs +
      ((!sitzung.pausiert && sitzung.legStart) ? Date.now() - sitzung.legStart : 0);
    return minuten(Math.floor(ms / 1000));
  }

  // Dieselbe Funktion fuer Start UND Weiter (Wiederaufnahme): beide zeigen
  // #uhr wieder an und starten den Ticktakt neu, nur die Sitzung bringt die
  // schon erfasste Zeit mit.
  function uhrAn(sitzung) {
    uhrFeld.hidden = false;
    pegelFeld.hidden = false;
    // Task 2: der panel-level Messen-Knopf (#kalibrierung-neu) ist immer
    // verfuegbar, solange #pegel/#uhr es auch sind -- derselbe Schalter,
    // keine zweite Sichtbarkeitsregel.
    if (kalNeuKnopf) { kalNeuKnopf.hidden = false; }
    uhrFeld.textContent = TEXT.uhr.replace('{zeit}', formatiereUhr(sitzung));
    if (zustand.uhrTakt) { clearInterval(zustand.uhrTakt); }
    zustand.uhrTakt = setInterval(function () {
      uhrFeld.textContent = TEXT.uhr.replace('{zeit}', formatiereUhr(sitzung));
    }, 500);
  }

  function anzeigeAus() {
    if (zustand.uhrTakt) { clearInterval(zustand.uhrTakt); zustand.uhrTakt = null; }
    uhrFeld.hidden = true;
    pegelFeld.hidden = true;
    if (kalNeuKnopf) { kalNeuKnopf.hidden = true; }
    if (kalFeld) { kalFeld.hidden = true; }
    if (pegelBalken) { pegelBalken.style.width = '0'; }
    if (pegelFeld) { pegelFeld.classList.remove('ueber-schwelle'); }
    // Task 4: nicht in einen spaeteren Bildschirmzustand hinueberlaufen.
    if (mitlaufHinweisFeld) { mitlaufHinweisFeld.hidden = true; }
  }

  function modusAn() {
    if (zustand.wechsel) { return zustand.wechsel.ziel; }
    return !!zustand.aufnahme || zustand.servermodus;
  }

  // Drei Zustaende, eine Funktion (Design-Vorgabe: keine zweite, parallele
  // Merkvariable neben zustand.aufnahme): Leerlauf (an=false), Laeuft
  // (an=true, nicht pausiert) und Pause (an=true, pausiert) -- "pausiert"
  // gilt auch, wenn dieses Telefon ueberhaupt keine lokale Sitzung hat, der
  // Server den Modus aber schon meldet (Neuladen waehrend ein anderes
  // Telefon aufnimmt oder pausiert hat, Punkt 5): es gibt nichts, das HIER
  // liefe, also ist es fuer dieses Telefon eine Pause, keine Aufnahme.
  function zeigeModus() {
    var an = modusAn();
    var sitzung = zustand.aufnahme;
    var pausiert = an && (!sitzung || sitzung.pausiert);
    // Nachtfix (scrubbed-date) (fremdes Geraet): keine eigene Sitzung, aber der
    // Server meldet den Modus -- ein anderes Telefon kann gerade aufnehmen.
    // data-pausiert bleibt dabei 1 (graue Darstellung, bestehende
    // Selektoren); Weiter/Beenden brauchen hier einen zweiten Tipp
    // (fremdBestaetigt).
    var fremd = an && !sitzung && !zustand.wechsel && zustand.servermodus;
    // Nachtfix (scrubbed-date): zwischen Tipp und r.start() "startet", nicht
    // "laeuft" (die Pause hat Vorrang). Die Uhr steht dabei, legStart ist null.
    var startet = an && !!sitzung && !sitzung.pausiert && !!sitzung.mikroUnterwegs;
    if (!fremd) { zustand.fremdScharf = null; }
    fuss.dataset.interview = an ? '1' : '0';
    interviewKnopf.dataset.laeuft = an ? '1' : '0';
    interviewKnopf.dataset.pausiert = pausiert ? '1' : '0';
    interviewKnopf.dataset.fremd = fremd ? '1' : '0';
    interviewKnopf.dataset.startet = startet ? '1' : '0';
    if (!an) {
      interviewKnopf.textContent = TEXT.interview_an;
    } else if (fremd) {
      interviewKnopf.textContent = TEXT.interview_fremd;
    } else if (pausiert) {
      interviewKnopf.textContent = TEXT.interview_pausiert.replace('{zeit}', formatiereUhr(sitzung));
    } else if (startet) {
      interviewKnopf.textContent = TEXT.interview_startet.replace('{zeit}', formatiereUhr(sitzung));
    } else {
      interviewKnopf.textContent = TEXT.interview_laeuft.replace('{zeit}', formatiereUhr(sitzung));
    }
    // Ein Stopp ist unterwegs: bis der Bot ihn bestaetigt, kein neuer Start.
    // Laeuft die Diskussion/Brainstorm-Sitzung, ist der Interview-Knopf
    // ebenfalls deaktiviert -- zwei gleichzeitige Aufnahmen auf demselben
    // Mikrofon sind keine Bedienung (dieselbe Regel wie PTT, Phase 4,
    // (scrubbed-date)). Re-Review (Task 6, Fund 1): ``nebenAn`` ist die EINE
    // Stelle, die diese Verknuepfung bildet -- zeigeDiskussionModus() setzt
    // dieses Feld seitdem nicht mehr selbst.
    var nebenAn = !!zustand.diskussion;
    interviewKnopf.disabled = !!(zustand.wechsel && !zustand.wechsel.ziel) || nebenAn;
    // (scrubbed-name) Hotfix B6: ausserhalb von Phase 3 kein Angebot -- nie aber
    // verborgen bei laufender Aufnahme, Wechsel oder voller Schlange.
    interviewKnopf.hidden = !(zustand.knopfErlaubt || an || !!zustand.wechsel ||
                              zustand.warteschlange.length > 0);
    // Der grosse Knopf ist waehrend Laeuft/Pause nur noch eine Anzeige --
    // Pause/Weiter und Beenden stehen in der eigenen Leiste darunter.
    if (interviewAktionenFeld) { interviewAktionenFeld.hidden = !an; }
    if (interviewPauseKnopf) {
      interviewPauseKnopf.textContent = fremd
        ? (zustand.fremdScharf === 'weiter' ? TEXT.interview_hier_sicher : TEXT.interview_hier)
        : (pausiert ? TEXT.interview_weiter : TEXT.interview_pause);
    }
    if (interviewAktionenFeld && interviewBeendenKnopf) {
      interviewBeendenKnopf.textContent = (fremd && zustand.fremdScharf === 'enden')
        ? TEXT.interview_enden_sicher : TEXT.interview_enden;
    }
    // Karte (scrubbed-card) Teil 2 (angepasst, (scrubbed-name)): klarer Banner-Text neben
    // dem Zwei-Tipp-Knopf -- sichtbar, solange dieses Geraet den Modus nur
    // fremd/vom Server gemeldet sieht (frisches Laden einer verwaisten
    // Aufnahme eingeschlossen, siehe SSR oben). Derselbe Text wie
    // TEXT.diskussion_gesperrt, kein neuer String.
    if (interviewFremdHinweisFeld) {
      interviewFremdHinweisFeld.hidden = !fremd;
      if (fremd) { interviewFremdHinweisFeld.textContent = TEXT.diskussion_gesperrt; }
    }
    // Waehrend eine Interview-Aufnahme laeuft ODER pausiert ist, ODER sobald
    // die Diskussion-Sitzung angeboten wird (nicht erst wenn sie LAEUFT) ist
    // PTT ausgeblendet ((scrubbed-name) (scrubbed-date): zwei sichtbare Mikrofon-Knoepfe
    // gleichzeitig sind keine Bedienung -- entweder/oder, Befehle gehen dann
    // nur noch ueber das Textfeld). Die Klassen-Formel fuer den
    // Interview-Nebenknopf wird erst zwei Zeilen weiter unten gesetzt --
    // deshalb hier dieselbe Prosa noch einmal, nicht die Variable selbst
    // (Reihenfolge der Aufrufe). (scrubbed-card) (scrubbed-card) ((scrubbed-date), (scrubbed-name)s
    // Live-Test): diese entweder/oder-Regel gilt nur noch fuer Phase 1
    // (``mithoerenZiel === 'diskussion'``) -- in Phase 4 (``'brainstorm'``)
    // bleibt PTT neben dem laufenden CoThinker-Mithoeren ein eigener,
    // kurzer Befehlskanal.
    var nebenAngeboten = !!zustand.diskussionErlaubt;
    var nebenVersteckt = (nebenAn || nebenAngeboten) && zustand.mithoerenZiel !== 'brainstorm';
    if (pttKnopf) { pttKnopf.hidden = an || !!zustand.wechsel || nebenVersteckt; }
    zeigeDiskussionModus();
    // "Nebenknopf"-Stil am Interview-Knopf: sichtbar, sobald die Diskussion/
    // Brainstorm-Sitzung angeboten wird oder laeuft -- aus derselben Formel
    // wie oben, hier einmal zusammengefuehrt statt unbedingt ueberschrieben
    // (derselbe Fund wie oben).
    var nebenSichtbar = !!zustand.diskussionErlaubt || !!zustand.diskussion ||
                        !!zustand.wechsel;
    interviewKnopf.classList.toggle('nebenknopf', nebenSichtbar);
  }

  // Duenner Wrapper, Null-Argument -- bleibt so aufrufbar fuer die vier
  // externen Aufrufstellen (Interview/Brainstorm/Diskussion/Wechsel-Start).
  // Die eigentliche Arbeit steht bei ``pttVerwirf()`` weiter unten, neben
  // dem Rest der PTT-Zustandsmaschine ((scrubbed-card) Buehne/PTT, (scrubbed-date))
  // -- Funktionsdeklarationen sind in diesem Geltungsbereich gehoistet, die
  // Reihenfolge der beiden Definitionen spielt also keine Rolle.
  function verwirfPtt() {
    var druck = zustand.ptt;
    if (!druck) { return; }
    pttVerwirf(druck);
  }

  // -- Pegel-Kalibrierung: der Ablauf ((scrubbed-name)s Korrektur, (scrubbed-date)) --------
  //
  // "Eine Rauschschwelle, die nie gegen den echten Raum gemessen wurde, ist
  // geraten, nicht gesetzt." Die Zahlen aus _vad_werte() (RMS_SCHWELLE/
  // BODEN_FAKTOR) waren genau das -- Betreiber-Schaetzungen. Dieser Ablauf
  // ersetzt sie durch eine Messung GEGEN DIESEN RAUM, button-gated in jedem
  // Schritt: (scrubbed-name)s ausdrueckliche Korrektur war, dass ein selbststartender
  // Countdown nicht garantiert, dass der Raum wirklich still ist, und eine
  // selbststartende Sprachmessung riskiert, vor dem ersten Wort zu messen
  // oder eine langsame Person zu verpassen. NICHTS hier startet von selbst
  // -- die EINE Ausnahme ist die automatische Rueckfrage nach 30s Stille
  // (sie ist selbst ein Knopf, nur einer, den das System der Gruppe
  // vorlegt statt dass die Gruppe ihn verlangt).

  function kalibrierungAktiv() {
    return fuss.dataset.vadKalibrierung !== '0';
  }

  // Raumcheck je Gruppe UND Tag ((scrubbed-name), Live-Test (scrubbed-date)): vorher lagen
  // die drei Werte unter festen Schluesseln und galten fuer die ganze
  // Domain -- eine Messung in Gruppe 1 uebersprang den Raumcheck in Gruppe 2
  // und in der Testgruppe. Jetzt "<KAL_LS_...>:<gruppe>:<JJJJ-MM-TT>", die
  // Gruppe aus dem Pfad (/g/<token>), das Datum in lokaler Zeit. Alte,
  // ungekeyte Schluessel liest niemand mehr. "Measure again" bleibt
  // (kalibrierungNeu ignoriert jeden Cache).
  function kalGruppeAus(pfad) {
    var teile = String(pfad || '').split('/');
    var i = teile.indexOf('g');
    return (i >= 0 && teile[i + 1]) ? teile[i + 1] : String(pfad || '');
  }

  function kalDatum(d) {
    function zwei(n) { return (n < 10 ? '0' : '') + n; }
    return d.getFullYear() + '-' + zwei(d.getMonth() + 1) + '-' + zwei(d.getDate());
  }

  function kalSchluessel(basis, gruppe, datum) {
    return basis + ':' + gruppe + ':' + datum;
  }

  function kalSpeicher() {
    try { return window.localStorage; } catch (e) { return null; }
  }

  // (scrubbed-name), (scrubbed-date) 22:00: true beim ersten Oeffnen dieser Phase auf diesem
  // Geraet -- und merkt sie zugleich als gesehen. Fehlt der Speicher oder
  // wirft er (privater Modus, alter Browser), bleibt es beim bisherigen
  // Verhalten: true, also Sprung zum Phasenanfang.
  function ersteOeffnungInPhase(speicher, gruppe, phase) {
    try {
      if (speicher.getItem(kalSchluessel(PHASE_LS_GESEHEN, gruppe, phase))) { return false; }
      speicher.setItem(kalSchluessel(PHASE_LS_GESEHEN, gruppe, phase), '1');
    } catch (e) { /* localStorage kann fehlen -- Rueckfall: Phasenanfang */ }
    return true;
  }

  function kalibrierungCacheLesen(speicher, gruppe, datum) {
    try {
      var boden = parseFloat(speicher.getItem(kalSchluessel(KAL_LS_BODEN, gruppe, datum)));
      var rede = parseFloat(speicher.getItem(kalSchluessel(KAL_LS_REDE, gruppe, datum)));
      var schwelle = parseFloat(speicher.getItem(kalSchluessel(KAL_LS_SCHWELLE, gruppe, datum)));
      if (isFinite(boden) && isFinite(rede) && isFinite(schwelle)) {
        return { boden: boden, rede: rede, schwelle: schwelle };
      }
    } catch (e) { /* localStorage kann fehlen (privater Modus, alter Browser) */ }
    return null;
  }

  function kalibrierungCacheSchreiben(speicher, gruppe, datum, boden, rede, schwelle) {
    try {
      speicher.setItem(kalSchluessel(KAL_LS_BODEN, gruppe, datum), String(boden));
      speicher.setItem(kalSchluessel(KAL_LS_REDE, gruppe, datum), String(rede));
      speicher.setItem(kalSchluessel(KAL_LS_SCHWELLE, gruppe, datum), String(schwelle));
    } catch (e) { /* Skip bleibt ohnehin die Rueckfallebene */ }
  }

  // Eigener, kleiner AnalyserNode -- UNABHAENGIG von pegelAn()s eigenem (der
  // waehrend der Kalibrierung noch gar nicht laeuft, siehe
  // kalEntscheideOderStarte). Zwei getrennte Zaehler auf demselben Strom
  // sind erlaubt und einfacher als sie zu teilen.
  function kalBaueMesser(sitzung) {
    var Kontext = window.AudioContext || window.webkitAudioContext;
    if (!Kontext || !sitzung.strom) { return null; }
    try {
      var kontext = new Kontext();
      if (kontext.state === 'suspended' && kontext.resume) { kontext.resume(); }
      var messer = kontext.createAnalyser();
      messer.fftSize = 256;
      kontext.createMediaStreamSource(sitzung.strom).connect(messer);
      var zeitWerte = new Float32Array(messer.fftSize);
      return {
        rms: function () {
          messer.getFloatTimeDomainData(zeitWerte);
          var summe = 0;
          for (var i = 0; i < zeitWerte.length; i++) { summe += zeitWerte[i] * zeitWerte[i]; }
          return Math.sqrt(summe / zeitWerte.length);
        },
        schliesse: function () { try { kontext.close(); } catch (e) { /* schon zu */ } }
      };
    } catch (e) { return null; }
  }

  function kalAlleKnoepfeAus() {
    [kalStartKnopf, kalSprechenKnopf, kalNochmalHoerenKnopf, kalVersuchKnopf,
     kalWeiterTrotzdemKnopf, kalJaKnopf, kalNeinKnopf].forEach(function (b) {
      if (b) { b.hidden = true; }
    });
  }

  function kalZeigeSchritt(text, knoepfe) {
    kalAlleKnoepfeAus();
    if (kalBalkenFeld) { kalBalkenFeld.hidden = true; }
    if (kalText) { kalText.textContent = text; }
    (knoepfe || []).forEach(function (b) { if (b) { b.hidden = false; } });
  }

  // Wie kalZeigeSchritt, laesst aber den "deine Stimme vs. der Raum"-Balken
  // stehen, den kalZeigeBalken() davor sichtbar gemacht hat -- ein vom
  // Pegel-Mess-Balken (#pegel) bewusst getrenntes, kleines Element (siehe
  // 2a Schritt 5), nur innerhalb des Kalibrierungs-Panels.
  function kalZeigeSchrittMitBalken(text, knoepfe) {
    kalAlleKnoepfeAus();
    if (kalText) { kalText.textContent = text; }
    (knoepfe || []).forEach(function (b) { if (b) { b.hidden = false; } });
  }

  function kalZeigeBalken(redeMess, bodenMess) {
    if (!kalBalkenFeld) { return; }
    kalBalkenFeld.hidden = false;
    var deckel = Math.max(redeMess, bodenMess * 3) * 1.2 || 1;
    if (kalBalkenBalken) {
      kalBalkenBalken.style.width = Math.min(100, (redeMess / deckel) * 100) + '%';
    }
    if (kalBalkenMarke) {
      kalBalkenMarke.style.left = Math.min(100, ((bodenMess * 3) / deckel) * 100) + '%';
    }
    // P1-M4: dieselbe Zielmarke, die kalZuLeise() entscheidet (3x
    // Raumpegel) -- jetzt auch als Farbwechsel sichtbar, kein neuer Text.
    kalBalkenFeld.classList.toggle('ueber-schwelle', redeMess >= bodenMess * 3);
  }

  function kalZeigePanel(an) {
    if (kalFeld) { kalFeld.hidden = !an; }
  }

  // Drei Schnitt-Varianten, alle nach demselben Muster wie schneideSegment()
  // (seit dem Nachtfix (scrubbed-date): start-next, dann stop-current nach
  // UEBERLAPP_MS -- Ueberlappung statt Luecke; beim Verwerfen sofort) --
  // aber orthogonal zu ``grund``
  // (der serverseitig gegen einen festen Wertebereich geprueft wird und
  // etwas anderes bedeutet): eine normale Grenze ohne Markierung, der
  // Testsatz-Clip selbst (r._kalibrierung) und der verworfene 30s-Rueckfall
  // (r._kalVerworfen, nie verschickt -- siehe onstop in neuesSegment()).
  function kalSchneideOhneMarkierung(sitzung) {
    var alt = sitzung.recorder;
    if (sitzung.kalVorStart) {
      // Diskussion vor dem Start ((scrubbed-name) (scrubbed-date)): kein Stueck davor geht
      // als Diskussion raus, hier beginnt nur der Clip der Sprechprobe.
      if (alt) { kalSchneideUndVerwerfen(sitzung); }
      sitzung.recorder = neuesSegment(sitzung);
      return;
    }
    if (!alt) { return; }
    sitzung.recorder = neuesSegment(sitzung);
    stoppeNachUeberlappung(alt);
  }

  function kalSchneideAlsKalibrierung(sitzung) {
    var alt = sitzung.recorder;
    if (!alt) { return; }
    alt._kalibrierung = true;
    // Zuruecksetzen GENAU HIER, nicht erst in kalStarteTestTranskript(): der
    // Upload dieses Clips laeuft im Hintergrund weiter, auch waehrend die
    // "zu leise"-Rueckfrage (Schritt 5) noch auf dem Bildschirm steht --
    // Der Knopf kalWeiterTrotzdemKnopf ruft kalStarteTestTranskript() fuer GENAU DIESEN
    // Clip auf und braucht die message_id, die hier schon unterwegs sein
    // kann. Ein Reset dort wuerde eine laengst eingetroffene Antwort
    // wieder loeschen und auf eine Antwort warten, die nie mehr kommt.
    sitzung._kalMessageId = null;
    if (sitzung._kal) { sitzung._kal.ueberschrieben = false; }
    // Vor dem Diskussionsstart laeuft nach der Probe KEIN Recorder weiter.
    sitzung.recorder = sitzung.kalVorStart ? null : neuesSegment(sitzung);
    stoppeNachUeberlappung(alt);
  }

  function kalSchneideUndVerwerfen(sitzung) {
    var alt = sitzung.recorder;
    if (!alt) { return; }
    alt._kalVerworfen = true;
    sitzung.recorder = sitzung.kalVorStart ? null : neuesSegment(sitzung);
    if (alt.state !== 'inactive') { alt.stop(); }
  }

  function kalAufraeumen(sitzung) {
    var k = sitzung._kal;
    if (!k) { return; }
    if (k.stilleTakt) { clearInterval(k.stilleTakt); }
    if (k.warteTakt) { clearInterval(k.warteTakt); }
    if (k.sammelTakt) { clearInterval(k.sammelTakt); }
    if (k.messer) { k.messer.schliesse(); }
    sitzung._kal = null;
  }

  // -- Schritt 1: Ankuendigung ---------------------------------------------

  function kalibrierungStarte(sitzung) {
    var messer = kalBaueMesser(sitzung);
    if (!messer || !kalFeld) {
      // Keine Messung moeglich (kein AudioContext/kein Panel im Markup) --
      // derselbe Rueckfall wie der Kill-Switch, byte-gleich zur festen
      // Formel: sitzung.vadSchwelleFix bleibt unerreichbar fuer
      // pegelAn(), stattdessen nichts setzen und direkt starten.
      kalStarteEchteSchnitte(sitzung);
      return;
    }
    sitzung._kal = { messer: messer };
    sitzung._kalZuLeiseZaehler = sitzung._kalZuLeiseZaehler || 0;
    kalZeigePanel(true);
    if (sitzung.kalVorStart) {
      // Diskussion ((scrubbed-name) (scrubbed-date)): "Start listening" war schon der eine
      // Tipp -- kein zweiter "Start measuring", die Stille laeuft sofort.
      kalStarteStille(sitzung);
      return;
    }
    kalZeigeSchritt(TEXT.kal_ankuendigung, [kalStartKnopf]);
  }

  // -- Schritt 2: die 5s-Stillemessung (nur nach Knopfdruck) ---------------

  function kalStarteStille(sitzung) {
    var k = sitzung._kal;
    if (!k || !k.messer) { return; }
    var samples = [];
    var start = Date.now();
    var restS = Math.ceil(KAL_STILLE_MS / 1000);
    kalZeigeSchritt(TEXT.kal_stille.replace('{s}', String(restS)), []);
    k.stilleTakt = setInterval(function () {
      samples.push(k.messer.rms());
      var vergangen = Date.now() - start;
      var rest = Math.max(0, Math.ceil((KAL_STILLE_MS - vergangen) / 1000));
      if (rest !== restS) {
        restS = rest;
        if (kalText) { kalText.textContent = TEXT.kal_stille.replace('{s}', String(restS)); }
      }
      if (vergangen >= KAL_STILLE_MS) {
        clearInterval(k.stilleTakt);
        k.stilleTakt = null;
        k.bodenMess = kalMedian(samples);
        kalZeigeSchritt(TEXT.kal_sprechen_ankuendigung, [kalSprechenKnopf]);
      }
    }, 120);
  }

  // -- Schritt 3/4: die Sprachmessung (nur nach Knopfdruck) ----------------

  function kalStarteSprechen(sitzung) {
    var k = sitzung._kal;
    if (!k) { return; }
    kalSchneideOhneMarkierung(sitzung);   // beendet das Vor-Sprechen-Segment normal
    kalZeigeSchritt(TEXT.kal_hoeren, []);
    kalWarteAufStimme(sitzung);
  }

  function kalWarteAufStimme(sitzung) {
    var k = sitzung._kal;
    if (!k || !k.messer) { return; }
    var start = Date.now();
    k.warteTakt = setInterval(function () {
      var rms = k.messer.rms();
      if (rms > 3 * k.bodenMess) {
        clearInterval(k.warteTakt);
        k.warteTakt = null;
        kalSammleStimme(sitzung, rms);
        return;
      }
      if (Date.now() - start >= KAL_WARTE_MAX_MS) {
        clearInterval(k.warteTakt);
        k.warteTakt = null;
        // Nichts gehoert: der Clip seit "Start speaking" wird verworfen,
        // es gibt nichts zu testen (2a Schritt 4).
        kalSchneideUndVerwerfen(sitzung);
        kalZeigeSchritt(TEXT.kal_nichts_gehoert, [kalNochmalHoerenKnopf]);
      }
    }, 120);
  }

  // Der In-Flow-Rueckfrage-Knopf (#kalibrierung-nochmal-hoeren, NICHT
  // #kalibrierung-neu -- unterschiedliche ids, unterschiedlicher Umfang):
  // schneidet einen frischen Clip an genau diesem Klick und startet NUR die
  // 30s-Wartezeit neu. boden_mess aus Schritt 2 bleibt stehen.
  function kalNochmalHoeren(sitzung) {
    var k = sitzung._kal;
    if (!k) { return; }
    kalSchneideOhneMarkierung(sitzung);
    kalZeigeSchritt(TEXT.kal_hoeren, []);
    kalWarteAufStimme(sitzung);
  }

  function kalSammleStimme(sitzung, ersteRms) {
    var k = sitzung._kal;
    var samples = [ersteRms];
    var stimmMs = 120;   // die Probe, die die Stimme erkannt hat, zaehlt mit
    var fensterStart = Date.now();
    k.sammelTakt = setInterval(function () {
      var rms = k.messer.rms();
      samples.push(rms);   // Pausen zaehlen mit in die Perzentil-Grundlage
      if (rms > 3 * k.bodenMess) { stimmMs += 120; }
      if (stimmMs >= KAL_SPRACH_MS ||
          (Date.now() - fensterStart) >= KAL_SPRACH_FENSTER_MS) {
        clearInterval(k.sammelTakt);
        k.sammelTakt = null;
        k.redeMess = kalPerzentil(samples, 0.8);
        k.stimmMsGemessen = stimmMs;
        kalSchneideAlsKalibrierung(sitzung);   // DER Testsatz-Clip
        kalPruefeZuLeise(sitzung);
      }
    }, 120);
  }

  // -- Schritt 5: "zu leise"? (deterministisch, kein Modellaufruf) --------

  function kalPruefeZuLeise(sitzung) {
    var k = sitzung._kal;
    if (kalZuLeise(k.redeMess, k.bodenMess, k.stimmMsGemessen)) {
      kalMeldeZuLeise(sitzung);
      return;
    }
    kalStarteTestTranskript(sitzung);
  }

  // Gemeinsamer Zaehler fuer Schritt 5 UND den Nachpruef-Zweig von Schritt 7
  // (leere/zu kurze Bestaetigungsantwort zaehlt wie "zu leise") -- derselbe
  // Zaehler, dieselbe Staffelung (1./2.+), wie die Karte verlangt.
  function kalMeldeZuLeise(sitzung) {
    sitzung._kalZuLeiseZaehler = (sitzung._kalZuLeiseZaehler || 0) + 1;
    var k = sitzung._kal;
    kalZeigeBalken(k ? (k.redeMess || 0) : 0, k ? (k.bodenMess || 0) : 0);
    if (sitzung._kalZuLeiseZaehler <= 1) {
      kalZeigeSchrittMitBalken(
        TEXT.kal_zu_leise + ' ' + TEXT.kal_zu_leise_1, [kalVersuchKnopf],
      );
      return;
    }
    kalZeigeSchrittMitBalken(
      TEXT.kal_zu_leise + ' ' + TEXT.kal_zu_leise_2,
      [kalVersuchKnopf, kalWeiterTrotzdemKnopf],
    );
    // Gruppenweiter Hinweis fuer spaetere Sitzungen (2a Schritt 5, 2f) --
    // best effort: schlaegt der Upload fehl, bleibt es bei der lokalen
    // Staffelung dieser Sitzung, nichts davon haengt an der Antwort.
    postJson(`chat/kalibrierung`, {}).catch(function () { /* best effort */ });
  }

  function kalVersuchErneut(sitzung) {
    // "restarts only step 4" -- zurueck auf die Schritt-3-Ankuendigung samt
    // ihrem Knopf, NICHT automatisch wieder ins Zuhoeren (nichts startet
    // von selbst).
    kalZeigeSchritt(TEXT.kal_sprechen_ankuendigung, [kalSprechenKnopf]);
  }

  function kalWeiterTrotzdem(sitzung) {
    // Merkt sich, dass die Gruppe die Pegel-Warnung ausdruecklich
    // uebergangen hat -- kalAntwortJa() ueberspringt deshalb GENAU den
    // Pegel-Vergleich (nicht den Text-Check) bei der Schritt-7-Pruefung,
    // sonst wuerde dieselbe, unveraenderte Messung dort sofort wieder
    // "zu leise" sagen und der Weiter-trotzdem-Knopf waere wirkungslos -- entgegen
    // 2a Schritt 5: "nothing here ever permanently blocks the group".
    if (sitzung._kal) { sitzung._kal.ueberschrieben = true; }
    kalStarteTestTranskript(sitzung);
  }

  // -- Schritt 6: der Testsatz --------------------------------------------
  //
  // Der Clip ist schon unterwegs (kalSchneideAlsKalibrierung() hat ihn
  // geschnitten, sein onstop reiht ihn ganz normal in dieselbe
  // Warteschlange ein wie jedes andere Segment) -- hier wird nur auf seine
  // message_id (arbeiteAb()) und danach auf sein Transkript (der Poll,
  // zustand.kalibrierung) gewartet.

  function kalStarteTestTranskript(sitzung) {
    kalZeigeSchritt(TEXT.kal_transkribiert_warten, []);
    // KEIN Reset von sitzung._kalMessageId hier -- kalSchneideAlsKalibrierung()
    // hat ihn schon auf null gesetzt, als der Clip geschnitten wurde, und
    // der Upload kann seitdem (auch waehrend der "zu leise"-Rueckfrage)
    // schon durchgelaufen sein.
    kalWarteAufUpload(sitzung, 0);
  }

  function kalWarteAufUpload(sitzung, versuche) {
    if (!sitzung._kal) { return; }   // Ablauf inzwischen verlassen (Skip/Neu)
    if (sitzung._kalMessageId != null) {
      kalWarteAufTranskript(sitzung);
      return;
    }
    if (versuche > 100) {   // ~20s Geduld -- danach defensiv wie "nichts gehoert"
      kalZeigeSchritt(TEXT.kal_nichts_gehoert, [kalNochmalHoerenKnopf]);
      return;
    }
    setTimeout(function () { kalWarteAufUpload(sitzung, versuche + 1); }, 200);
  }

  function kalWarteAufTranskript(sitzung) {
    if (!sitzung._kal) { return; }
    var info = zustand.kalibrierung;
    if (info && info.message_id === sitzung._kalMessageId) {
      if (info.status === 'fertig') {
        kalZeigeBestaetigung(sitzung, info.transkript || '');
        return;
      }
      if (info.status === 'fehler') {
        kalMeldeZuLeise(sitzung);   // wie eine leere Antwort behandeln
        return;
      }
    }
    setTimeout(function () { kalWarteAufTranskript(sitzung); }, 400);
  }

  // -- Schritt 7: Bestaetigung ----------------------------------------------

  function kalZeigeBestaetigung(sitzung, transkript) {
    var k = sitzung._kal;
    if (!k) { return; }
    k.letzterTranskript = transkript;
    kalZeigeSchritt(
      TEXT.kal_bestaetigung.replace('{transkript}', transkript),
      [kalJaKnopf, kalNeinKnopf],
    );
  }

  function kalAntwortNein(sitzung) {
    kalMeldeZuLeise(sitzung);
  }

  function kalAntwortJa(sitzung) {
    var k = sitzung._kal;
    if (!k) { return; }
    var transkript = (k.letzterTranskript || '').trim();
    var woerter = transkript ? transkript.split(/\s+/).filter(Boolean) : [];
    // k.ueberschrieben (gesetzt von kalWeiterTrotzdem): die Gruppe hat die
    // Pegel-Warnung schon einmal bewusst uebergangen -- derselbe Pegel
    // wuerde hier sonst dieselbe "zu leise" zurueckgeben und den Knopf
    // wirkungslos machen. Der Text-Check (leer/zu kurz) bleibt IMMER aktiv:
    // das ist eine neue Information (das Transkript selbst), keine
    // Wiederholung der Pegel-Messung.
    var zuLeiseFinal = (!k.ueberschrieben && kalZuLeise(k.redeMess, k.bodenMess, k.stimmMsGemessen)) ||
      !transkript || woerter.length < 3;
    if (zuLeiseFinal) {
      kalMeldeZuLeise(sitzung);
      return;
    }
    var schwelle = kalSchwelle(k.bodenMess, k.redeMess);
    // Zweite, LOOSERE Pruefung (2 statt 3): eine defensive Untergrenze auf
    // den ENDWERT, keine Wiederholung -- die Gruppe hat das Transkript
    // schon bestaetigt.
    if (k.redeMess < 2 * k.bodenMess) {
      meldeFehler(TEXT.kal_floor_hinweis);
      schwelle = KAL_SCHWELLE_FALLBACK;
    } else {
      // D2 (Plan Task 3): kal_erfolg_diskussion spricht von "euren
      // Begriffen" -- das passt nur zur Phase-1-Diskussion, nicht zum
      // Brainstorm der Phase 4. Seit beide Phasen dieselbe Sitzungsart
      // nutzen, entscheidet sitzung.ziel ueber den Text, nicht mehr das
      // gemeinsame Sitzungsfeld: 'brainstorm' faellt auf den neutralen
      // kal_erfolg zurueck (der Text, den das Brainstorm vor der
      // Vereinheitlichung ohnehin schon bekam).
      meldeFehler(sitzung && sitzung.ziel === 'diskussion'
        ? TEXT.kal_erfolg_diskussion : TEXT.kal_erfolg);
    }
    kalibrierungCacheSchreiben(kalSpeicher(), kalGruppeAus(location.pathname),
      kalDatum(new Date()), k.bodenMess, k.redeMess, schwelle);
    // Karte "keine Kalibrierung in Phase 3/4": derselbe Stand geht
    // GRUPPENWEIT an den Server, damit die naechste Aufnahme -- jedes
    // Geraet, jede Phase -- das Panel gar nicht erst zeigt.
    kalMeldeGruppenwerte(k.bodenMess, k.redeMess, schwelle);
    kalibrierungBeenden(sitzung, schwelle, k.bodenMess);
  }

  // -- Schritt 8: Skip -------------------------------------------------------

  function kalibrierungSkip(sitzung) {
    kalAufraeumen(sitzung);
    kalZeigePanel(false);
    // Keine localStorage-Schreibung (E6-Ausnahme bleibt eng): Skip ist ein
    // einmaliger Rueckfall fuer DIESE Sitzung, kein Messergebnis, das das
    // naechste Mal wert waere, es zu cachen.
    kalibrierungBeenden(sitzung, KAL_SCHWELLE_FALLBACK, KAL_SCHWELLE_FALLBACK / 3);
  }

  // -- Gemeinsamer Abschluss: Schwelle anwenden, echte Schnitte starten ----

  function stoppePegelAn(sitzung) {
    if (sitzung.pegelTakt) { clearInterval(sitzung.pegelTakt); sitzung.pegelTakt = null; }
    if (sitzung.kontext) {
      try { sitzung.kontext.close(); } catch (e) { /* schon zu */ }
      sitzung.kontext = null;
    }
    sitzung.vadAktiv = false;
  }

  // Was vorher (ohne Kalibrierung) direkt in beginneAufnahme() stand:
  // pegelAn() an, oder ohne AnalyserNode der feste Segment-Takt. Eigene
  // Funktion, weil jetzt ZWEI Aufrufer sie brauchen -- der Normalfall
  // (beginneAufnahme) und das Ende eines Kalibrierungslaufs.
  function kalStarteEchteSchnitte(sitzung) {
    if (sitzung.kalVorStart) {
      // (scrubbed-name) (scrubbed-date) 13:10: erst der Raumcheck, dann die Diskussion --
      // ihre Aufnahme und ihre Uhr beginnen erst HIER, bei 0.
      sitzung.kalVorStart = false;
      if (sitzung.beendet) { return; }
      var rest = sitzung.recorder;   // z. B. Skip mitten in der Sprechprobe
      if (rest) {
        rest._kalVerworfen = true;
        if (rest.state !== 'inactive') { rest.stop(); }
      }
      sitzung.legStart = Date.now();
      sitzung.recorder = neuesSegment(sitzung);
      sitzung.vadSegmentStart = Date.now();
      sitzung.vadSpeechMs = 0;
      sitzung.vadLetzteRede = sitzung.vadSegmentStart;
    }
    stoppePegelAn(sitzung);   // falls #kalibrierung-neu einen frueheren Lauf stoppt
    pegelAn(sitzung);
    // (scrubbed-name) Live-Test (scrubbed-date): die Uhr gehoert NICHT hier rein, aber bisher
    // stand sie schon fest in beginneAufnahme() (vor der Kalibrierungs-
    // Weiche) -- sie lief also schon waehrend der Stille-/Sprechmessung,
    // obwohl die echte Aufnahme noch gar nicht lief. uhrAn() jetzt erst HIER,
    // wenn die Kalibrierung entschieden ist (cache/kill-switch/fertig) und
    // die echten Schnitte tatsaechlich beginnen.
    uhrAn(sitzung);
    if (!sitzung.vadAktiv) {
      if (sitzung.segmentTakt) { clearInterval(sitzung.segmentTakt); }
      sitzung.segmentTakt = setInterval(function () {
        if (!sitzung.recorder) { return; }
        var alt = sitzung.recorder;
        sitzung.recorder = neuesSegment(sitzung);   // erst der Nachfolger (Nachtfix)
        stoppeNachUeberlappung(alt);
      }, SEGMENT_MS);
    }
  }

  function kalibrierungBeenden(sitzung, schwelleFix, bodenMess) {
    kalAufraeumen(sitzung);
    kalZeigePanel(false);
    sitzung.vadBodenMess = bodenMess;
    sitzung.vadSchwelleFix = schwelleFix;
    sitzung.kalibriert = true;
    kalStarteEchteSchnitte(sitzung);
  }

  // Der einmalige Hinweis "Handy herumgeben" (2f): gruppenweiter Zustand
  // (zustand.kalibrierungModus), aber nur EINMAL je JS-Sitzungsobjekt
  // gezeigt -- ein Pause/Weiter auf DERSELBEN Sitzung ruft
  // kalEntscheideOderStarte() zwar erneut auf, trifft aber schon
  // sitzung._kalibrierungEntschieden an. Mangels einer existierenden
  // Task-4-Infrastruktur (die Karte verweist darauf, sie ist aber noch
  // nicht gebaut) ist dieser Wurf hier die naheliegende Wahl: ein Flag auf
  // der Sitzung, dieselbe Groessenordnung wie sitzung.kalibriert.
  function kalZeigeHerumreichenErinnerungWennNeu(sitzung) {
    if (sitzung._kalibrierungEntschieden) { return; }
    sitzung._kalibrierungEntschieden = true;
    if (zustand.kalibrierungModus === 'herumreichen' && kalErinnerungFeld) {
      kalErinnerungFeld.textContent = TEXT.kal_herumreichen_erinnerung;
      kalErinnerungFeld.hidden = false;
      setTimeout(function () { kalErinnerungFeld.hidden = true; }, 10000);
    }
  }

  // Die EINE Weiche (zweiter Nachtrag, (scrubbed-name) (scrubbed-date) ~23:55): mit dem
  // Kill-Switch AN ((scrubbed-name)) unveraendert der alte Weg -- Cache von heute,
  // sonst das button-gated Panel. Mit dem Kill-Switch AUS ((scrubbed-name): KEINE
  // Kalibrierungs-UI mehr) startet die Aufnahme immer sofort, serverseitige
  // Gruppenwerte (falls vorhanden) sind nur der STARTWERT -- die eigentliche
  // Anpassung uebernimmt danach die Hintergrund-adaptive Schwelle in
  // pegelAn()/kalAdaptivAktualisiere(), ohne weitere Nutzeraktion.
  function kalEntscheideOderStarte(sitzung) {
    kalZeigeHerumreichenErinnerungWennNeu(sitzung);
    if (sitzung.kalibriert) {
      kalStarteEchteSchnitte(sitzung);
      return;
    }
    if (!kalibrierungAktiv()) {
      if (zustand.kalibrierungGruppe) {
        sitzung.vadBodenMess = zustand.kalibrierungGruppe.boden;
        sitzung.vadSchwelleFix = zustand.kalibrierungGruppe.schwelle;
      }
      sitzung.kalibriert = true;
      sitzung._kalAdaptivAn = true;
      sitzung._kalAdaptivStart = Date.now();
      sitzung._kalAdaptivProben = [];
      kalStarteEchteSchnitte(sitzung);
      return;
    }
    var cache = kalibrierungCacheLesen(kalSpeicher(), kalGruppeAus(location.pathname), kalDatum(new Date()));
    if (cache) {
      sitzung.vadBodenMess = cache.boden;
      sitzung.vadSchwelleFix = cache.schwelle;
      sitzung.kalibriert = true;
      kalStarteEchteSchnitte(sitzung);
      return;
    }
    kalibrierungStarte(sitzung);
  }

  // Meldet ein Messergebnis gruppenweit an den Server (dieselbe
  // best-effort-Haltung wie kalMeldeZuLeise): weder die manuelle
  // Bestaetigung (kalAntwortJa, (scrubbed-name)) noch die Hintergrund-adaptive
  // Schwelle ((scrubbed-name)) warten auf die Antwort, und ein Fehlschlag blockiert
  // die laufende Aufnahme nicht.
  function kalMeldeGruppenwerte(boden, rede, schwelle) {
    postJson(`chat/kalibrierung`, { boden: boden, rede: rede, schwelle: schwelle })
      .catch(function () { /* best effort, wie kalMeldeZuLeise */ });
  }

  //: Hintergrund-adaptive Schwelle (zweiter Nachtrag, (scrubbed-name) (scrubbed-date)
  //: ~23:55, ersetzt die einmalige AUTO-Otsu-Messung des ersten Addendums):
  //: Start erst nach 20s echtem Zuhoeren (genug Ticks fuer ein Taltal),
  //: danach hoechstens alle 3s ein neues Otsu-Taltal versuchen, ueber ein
  //: gleitendes 60s-Fenster -- ein laengeres Fenster als die 20s der alten
  //: einmaligen Messung, weil es laufend neu gebildet wird und dabei auch
  //: aeltere, nicht mehr repraesentative Ticks verwerfen soll.
  var KAL_ADAPTIV_START_MS = 20000;
  var KAL_ADAPTIV_TAKT_MS = 3000;
  var KAL_ADAPTIV_FENSTER_MS = 60000;
  //: Wie sanft ein neu akzeptierter Otsu-Wert die Schwelle bewegt (EMA im
  //: Log-Raum) und wie weit EIN Schritt davon hoechstens ausschlagen darf
  //: (Faktor auf den linearen Wert, unabhaengig davon, wie weit der neue
  //: Otsu-Wert selbst daneben liegt) -- beide Zahlen woertlich aus dem
  //: Addendum.
  var KAL_ADAPTIV_EMA_ALPHA = 0.3;
  var KAL_ADAPTIV_MAX_FAKTOR = 1.25;
  //: Server-Meldungen der adaptiven Schwelle seltener als ihr eigener
  //: Rechentakt (Addendum: "kein Server-Roundtrip pro Schritt notwendig") --
  //: ein Zehntel der Frequenz reicht, der naechste Gruppenstart braucht nur
  //: den LETZTEN Stand, nicht jeden Zwischenschritt.
  var KAL_ADAPTIV_MELDE_TAKT_MS = 30000;

  // Reine Funktion (node-testbar): der naechste Schwellenwert aus dem alten
  // Festwert (``null`` = noch nie gesetzt, erster Otsu-Wert gilt direkt,
  // nur geklemmt) und einem frisch berechneten Otsu-Wert -- EMA im Log-Raum,
  // deren SCHRITT selbst auf ``maxFaktor`` gedeckelt ist (nicht nur das
  // Endergebnis), danach auf den bestehenden Rahmen geklemmt.
  function kalAdaptivNeuerWert(alterWert, otsuWert, alpha, maxFaktor, minWert, maxWert) {
    if (alterWert == null) {
      return Math.min(Math.max(otsuWert, minWert), maxWert);
    }
    var logAlt = Math.log(alterWert) / Math.LN10;
    var logNeu = Math.log(otsuWert) / Math.LN10;
    var maxSchrittLog = Math.log(maxFaktor) / Math.LN10;
    var schrittLog = Math.min(Math.max(alpha * (logNeu - logAlt), -maxSchrittLog), maxSchrittLog);
    return Math.min(Math.max(Math.pow(10, logAlt + schrittLog), minWert), maxWert);
  }

  // Ein Versuch, die Hintergrund-Schwelle fortzuschreiben -- aus JEDEM Tick
  // von pegelAn() gerufen (sitzung._kalAdaptivAn muss dort schon gesetzt
  // sein), tut aber nur alle KAL_ADAPTIV_TAKT_MS wirklich etwas (die beiden
  // Zeitstempel auf ``sitzung`` sind der einzige Merkzustand). ``jetzt``
  // kommt vom Aufrufer (kein eigenes ``Date.now()`` hier) -- node-testbar
  // mit einer simulierten Uhr, ohne echte Timer abzuwarten.
  function kalAdaptivAktualisiere(sitzung, jetzt) {
    if (jetzt - sitzung._kalAdaptivStart < KAL_ADAPTIV_START_MS) { return; }
    if (sitzung._kalAdaptivLetzterLauf != null &&
        jetzt - sitzung._kalAdaptivLetzterLauf < KAL_ADAPTIV_TAKT_MS) {
      return;
    }
    sitzung._kalAdaptivLetzterLauf = jetzt;
    var grenze = jetzt - KAL_ADAPTIV_FENSTER_MS;
    var proben = sitzung._kalAdaptivProben;
    while (proben.length && proben[0].t < grenze) { proben.shift(); }
    var otsu = kalOtsuSchwelle(proben.map(function (p) { return p.r; }));
    if (otsu == null) { return; }   // nicht bimodal genug -- Schwelle bleibt stehen
    var unten = proben.filter(function (p) { return p.r > 0 && p.r < otsu; });
    sitzung.vadBodenMess = unten.length
      ? kalMedian(unten.map(function (p) { return p.r; }))
      : kalMedian(proben.map(function (p) { return p.r; }));
    sitzung.vadSchwelleFix = kalAdaptivNeuerWert(
      sitzung.vadSchwelleFix, otsu, KAL_ADAPTIV_EMA_ALPHA, KAL_ADAPTIV_MAX_FAKTOR,
      KAL_SCHWELLE_ABS_MIN, KAL_SCHWELLE_ABS_MAX);
    if (sitzung._kalAdaptivGemeldetAm == null ||
        jetzt - sitzung._kalAdaptivGemeldetAm >= KAL_ADAPTIV_MELDE_TAKT_MS) {
      sitzung._kalAdaptivGemeldetAm = jetzt;
      kalMeldeGruppenwerte(sitzung.vadBodenMess, null, sitzung.vadSchwelleFix);
    }
  }

  // Panel-level Messen-Knopf (#kalibrierung-neu, bewusst andere id als
  // der In-Flow-Knopf #kalibrierung-nochmal-hoeren -- unterschiedlicher
  // Umfang): faehrt die GANZE Sitzung neu, ignoriert jeden Cache, und
  // wendet das Ergebnis auf die LAUFENDE Aufnahme an, ohne sie zu stoppen.
  function kalibrierungNeu(sitzung) {
    if (!sitzung) { return; }
    stoppePegelAn(sitzung);
    if (sitzung.segmentTakt) { clearInterval(sitzung.segmentTakt); sitzung.segmentTakt = null; }
    sitzung.kalibriert = false;
    kalibrierungStarte(sitzung);
  }

  if (kalStartKnopf) {
    kalStartKnopf.addEventListener('click', function () {
      kalStarteStille(zustand.aufnahme || zustand.diskussion);
    });
  }
  if (kalSprechenKnopf) {
    kalSprechenKnopf.addEventListener('click', function () {
      kalStarteSprechen(zustand.aufnahme || zustand.diskussion);
    });
  }
  if (kalNochmalHoerenKnopf) {
    kalNochmalHoerenKnopf.addEventListener('click', function () {
      kalNochmalHoeren(zustand.aufnahme || zustand.diskussion);
    });
  }
  if (kalVersuchKnopf) {
    kalVersuchKnopf.addEventListener('click', function () {
      kalVersuchErneut(zustand.aufnahme || zustand.diskussion);
    });
  }
  if (kalWeiterTrotzdemKnopf) {
    kalWeiterTrotzdemKnopf.addEventListener('click', function () {
      kalWeiterTrotzdem(zustand.aufnahme || zustand.diskussion);
    });
  }
  if (kalJaKnopf) {
    kalJaKnopf.addEventListener('click', function () {
      kalAntwortJa(zustand.aufnahme || zustand.diskussion);
    });
  }
  if (kalNeinKnopf) {
    kalNeinKnopf.addEventListener('click', function () {
      kalAntwortNein(zustand.aufnahme || zustand.diskussion);
    });
  }
  if (kalSkipKnopf) {
    kalSkipKnopf.addEventListener('click', function () {
      kalibrierungSkip(zustand.aufnahme || zustand.diskussion);
    });
  }
  if (kalNeuKnopf) {
    kalNeuKnopf.addEventListener('click', function () {
      kalibrierungNeu(zustand.aufnahme || zustand.diskussion);
    });
  }

  // Beginnt die tatsaechliche Aufzeichnung auf einer Sitzung, deren
  // Mikrofon gerade bereit wurde: Startzeitpunkt, Recorder, Segment-Takt,
  // Uhr und Pegel. Gemeinsame Stelle fuer starteInterview() und
  // fortsetzeInterview() -- und seit dem zweiten Re-Review (Befund: der
  // Pause-Schutz lag nur in starteInterview()'s .then(), nicht hier, also
  // NICHT "automatisch fuer beide Aufrufer" wie der alte Kommentar
  // behauptete) auch die EINZIGE Stelle, die prueft, ob inzwischen
  // pausiert wurde. Beide Aufrufer setzen sitzung.pausiert selbst auf
  // false, bevor ihr jeweils eigenes holeStrom() beginnt (starteInterview()
  // im Sitzungs-Objekt bei der Erstellung, fortsetzeInterview() explizit
  // kurz vor dem Aufruf) -- sitzung.pausiert === true heisst hier also fuer
  // BEIDE Aufrufer gleichermassen dasselbe: waehrend des Wartens auf das
  // Mikrofon kam eine Pause dazwischen, also gar nicht erst anfangen,
  // Mikrofon sofort wieder frei.
  //
  // Task 2 ((scrubbed-card) Mithoeren SICHER/Kalibrierung): die Aufnahme
  // startet weiter SOFORT (sonst gehen die ersten Worte verloren; die
  // Diskussion ist seit (scrubbed-date) die Ausnahme -- seit (scrubbed-name) (scrubbed-date)
  // 22:00 auch fuer Phase 4, siehe sitzung.art unten) -- gegated ist allein
  // kalEntscheideOderStarte() (pegelAn() + der Segment-Takt-Rueckfall), nie
  // neuesSegment() selbst.
  function beginneAufnahme(sitzung) {
    if (sitzung.pausiert) {
      gibFrei(sitzung);
      return;
    }
    // Ausnahme Diskussion (Phase 1, (scrubbed-name) (scrubbed-date) 13:10): erst der
    // Raumcheck, dann die Diskussion. Kein Recorder, keine Uhr, bis
    // kalStarteEchteSchnitte() nach Kalibrierung/Skip/Cache startet.
    if (sitzung.art === 'diskussion' && !sitzung.kalibriert) {
      sitzung.kalVorStart = true;
      sitzung.gestartet = true;
      kalEntscheideOderStarte(sitzung);
      return;
    }
    sitzung.legStart = Date.now();
    sitzung.recorder = neuesSegment(sitzung);
    sitzung.vadSegmentStart = Date.now();
    sitzung.vadSpeechMs = 0;
    sitzung.vadLetzteRede = sitzung.vadSegmentStart;
    sitzung.gestartet = true;
    kalEntscheideOderStarte(sitzung);
  }

  // -- Hintergrund-Mithoeren ((scrubbed-name) Phase 1+2 Umbau, (scrubbed-date), Task 6;
  //    seit (scrubbed-name) (scrubbed-date) 22:00 auch Phase 4, kein eigener
  //    Brainstorm-Block mehr, (scrubbed-card) abgeloest) --------------------------
  //
  // Eigener Zustandsslot (zustand.diskussion), eigene DOM-Elemente
  // (#diskussion, #diskussion-beenden), dieselbe Segment-Mechanik OHNE
  // Modus-Befehl: ein Segment ist serverseitig immer eine gewoehnliche
  // 'kurz'-Aufnahme. sitzung.art = 'diskussion' schaltet bereit() auf
  // "immer senden" (siehe dort); fertigEingereiht bleibt dauerhaft true,
  // damit pruefeEnde() NIE ein 'befehl' einreiht. sitzung.ziel
  // ('diskussion'|'brainstorm', aus zustand.mithoerenZiel bei Start
  // eingefroren) sagt nur, wohin das Audio geht (postAudio) und welchen
  // Kalibrierungs-Erfolgstext kalAntwortJa zeigt -- die Bedienung selbst
  // ist fuer beide Phasen identisch.

  function zeigeDiskussionModus() {
    if (!diskussionKnopf) { return; }
    var sitzung = zustand.diskussion;
    var an = !!sitzung;
    diskussionKnopf.dataset.laeuft = an ? '1' : '0';
    if (!an) {
      // (scrubbed-card) (scrubbed-card) ((scrubbed-date)): eigener Knopftext NUR fuer Phase 4
      // -- Phase 1 behaelt TEXT.diskussion_an unveraendert.
      diskussionKnopf.textContent = zustand.mithoerenZiel === 'brainstorm'
        ? TEXT.diskussion_an_cothinker : TEXT.diskussion_an;
    } else {
      diskussionKnopf.textContent = TEXT.diskussion_laeuft.replace('{zeit}', formatiereUhr(sitzung));
    }
    // Zwei gleichzeitige Aufnahmen auf demselben Mikrofon sind keine
    // Bedienung (dieselbe Regel wie bei PTT vs. Interview). Abnahme P3-4 A3
    // ((scrubbed-date)): KEIN natives disabled mehr -- der Browser feuert dafuer
    // nie ein click-Event, ein verwaistes/fremdes Interview sperrte diesen
    // Knopf dadurch bisher voellig stumm (zwoelf Tipps im Abnahmelauf, keine
    // Reaktion). aria-disabled haelt die Optik (CSS weiter unten), der
    // Klick-Handler meldet stattdessen einen Hinweis.
    var gesperrt = modusAn() || !!zustand.wechsel;
    if (gesperrt) { diskussionKnopf.setAttribute('aria-disabled', 'true'); }
    else { diskussionKnopf.removeAttribute('aria-disabled'); }
    // Ausserhalb Phase 1/4 kein Angebot -- nie aber verborgen bei laufender
    // Sitzung oder Wechsel.
    var sichtbar = zustand.diskussionErlaubt || an || !!zustand.wechsel;
    diskussionKnopf.hidden = !sichtbar;
    if (diskussionAktionenFeld) { diskussionAktionenFeld.hidden = !an; }
    // interviewKnopf.disabled/classList und pttKnopf.hidden werden seit
    // Task 6, Fix 1 NICHT mehr hier gesetzt -- das tut zeigeModus() einmal.
  }

  function starteDiskussion() {
    if (zustand.diskussion || modusAn() || zustand.wechsel) { return; }
    if (zustand.ptt) { verwirfPtt(); }
    var sitzung = {
      art: 'diskussion', ziel: zustand.mithoerenZiel,
      strom: null, recorder: null, kontext: null, pegelTakt: null,
      segmentTakt: null, offen: 0, gestartet: false, beendet: false,
      verworfen: false, angehalten: false, geparkt: [],
      fertigEingereiht: true, naechsteNr: 0, einzureihen: 0, fertige: {},
      pausiert: false, erfassteMs: 0, legStart: null, mikroUnterwegs: true
    };
    zustand.diskussion = sitzung;
    zustand.letzterSegmentErfolgAm = Date.now();   // Leerlauf VOR der Aufnahme zaehlt nicht
    zeigeDiskussionModus();
    holeStrom().then(function (strom) {
      sitzung.mikroUnterwegs = false;
      sitzung.strom = strom;
      if (sitzung.beendet) { gibFrei(sitzung); return; }
      sitzung.gestartet = true;
      beginneAufnahme(sitzung);
      zeigeDiskussionModus();
    }).catch(function () {
      sitzung.mikroUnterwegs = false;
      sitzung.verworfen = true;
      sitzung.beendet = true;
      if (sitzung.segmentTakt) { clearInterval(sitzung.segmentTakt); }
      if (sitzung.recorder && sitzung.recorder.state !== 'inactive') {
        try { sitzung.recorder.stop(); } catch (e) { /* schon aus */ }
      }
      sitzung.recorder = null;
      gibFrei(sitzung);
      entferneAuftraege(sitzung);
      if (zustand.diskussion === sitzung) { zustand.diskussion = null; }
      anzeigeAus();
      zeigeDiskussionModus();
      meldeFehler(TEXT.fehler_mikro);
    });
  }

  function beendeDiskussion() {
    var sitzung = zustand.diskussion;
    if (!sitzung) { return; }
    zustand.diskussion = null;
    anzeigeAus();
    if (!sitzung.gestartet) {
      sitzung.beendet = true;
      zeigeDiskussionModus();
      return;
    }
    sitzung.beendet = true;
    if (sitzung.segmentTakt) { clearInterval(sitzung.segmentTakt); sitzung.segmentTakt = null; }
    var letzter = sitzung.recorder;
    sitzung.recorder = null;
    if (sitzung.kalVorStart) {
      // Fertig mitten im Raumcheck: die Diskussion hat nie begonnen, also
      // geht auch nichts als Diskussion raus.
      kalAufraeumen(sitzung);
      kalZeigePanel(false);
      if (letzter) {
        letzter._kalVerworfen = true;
        if (letzter.state !== 'inactive') { letzter.stop(); }
      }
      // Simulation (scrubbed-date) 13:43: das Ende muss trotzdem beim Server
      // ankommen -- ein leeres Ende-Segment, serverseitig
      // _abschluss_trotz_verworfenem_ende (aufnahme.py, a852d59).
      letzter = sitzung.strom ? neuesSegment(sitzung) : null;
    }
    // 'ende' IMMER, nicht nur mit VAD: sonst laeuft serverseitig nie der
    // Abschluss der Diskussion (kein Board, keine Bot-Nachricht).
    if (letzter) {
      letzter._grund = 'ende';
      if (sitzung.vadAktiv) { letzter._redeMs = sitzung.vadSpeechMs; }
    }
    if (letzter && letzter.state !== 'inactive') { letzter.stop(); }
    // Anders als beendeInterview(): pruefeEnde() tut bei Diskussion NIE
    // etwas (fertigEingereiht bleibt immer true), also wird das Mikrofon
    // HIER sofort freigegeben, nicht erst im onstop.
    gibFrei(sitzung);
    zeigeDiskussionModus();
  }

  function starteInterview() {
    // Review-Befund 4: nie zwei Recorder, nie ein Start mitten im Wechsel.
    // zustand.diskussion deckt seit (scrubbed-name) (scrubbed-date) 22:00 auch die
    // Phase-4-Sitzung ab (kein eigener Sitzungsslot fuer Brainstorm mehr).
    if (zustand.aufnahme || zustand.wechsel || zustand.diskussion) { return; }
    // Re-Review F: ein gehaltener PTT-Druck (zweiter Finger) wird verworfen,
    // sonst liefen zwei Recorder.
    if (zustand.ptt) { verwirfPtt(); }
    var sitzung = {
      strom: null, recorder: null, kontext: null, pegelTakt: null,
      segmentTakt: null, offen: 0, gestartet: false, beendet: false,
      angemeldet: false, bestaetigt: false, verworfen: false,
      angehalten: false, geparkt: [],
      fertigEingereiht: false, naechsteNr: 0, einzureihen: 0, fertige: {},
      wechselAus: null,
      // Drei-Zustands-Regler (Pause/Weiter): erfassteMs ist die Dauer vor
      // der letzten Pause, legStart der Beginn der laufenden Spanne,
      // fortsetzend die Sperrklinke waehrend "Weiter" auf das Mikrofon
      // wartet (verhindert einen zweiten Recorder bei einem hastigen
      // Doppeldruck, siehe fortsetzeInterview).
      // mikroUnterwegs: zwischen dem Aufruf von holeStrom() und seinem
      // Ausgang (Erfolg oder Fehler) -- der Signal, an dem
      // pausiereInterview()/fortsetzeInterview() ein noch unterwegs
      // befindliches Mikrofon dieser Sitzung erkennen (Re-Review,
      // Befund 1), statt gegen das lange-schon-falsche "gestartet".
      pausiert: false, erfassteMs: 0, legStart: null, fortsetzend: false,
      mikroUnterwegs: false, hinweisGezeigt: false
    };
    var wechsel = { ziel: true, gesendet: false };
    zustand.aufnahme = sitzung;
    zustand.letzterSegmentErfolgAm = Date.now();   // Leerlauf VOR der Aufnahme zaehlt nicht
    zustand.wechsel = wechsel;
    // Nachtfix (scrubbed-date): vor der Anzeige gesetzt, damit der Knopf
    // "Mikrofon kommt" sagt statt schon "laeuft".
    sitzung.mikroUnterwegs = true;
    zeigeModus();
    holeStrom().then(function (strom) {
      sitzung.mikroUnterwegs = false;
      sitzung.strom = strom;
      if (sitzung.beendet) { gibFrei(sitzung); return; }   // vorher gestoppt
      // Das Mikrofon ist da, also weiss der Bot jetzt, dass der Modus an
      // ist -- unabhaengig davon, ob gleich aufgenommen wird: /interview
      // wird genau einmal und immer hier angemeldet.
      sitzung.gestartet = true;
      reiheEin({ art: 'befehl', an: true, sitzung: sitzung, wechsel: wechsel });
      // Die Aufnahme laeuft SOFORT -- sonst verliert man die ersten Worte.
      // Die Segmente warten in der Schlange hinter /interview (bereit()).
      // Kam waehrend des Wartens eine Pause dazwischen (Re-Review, Befund 1;
      // zweites Re-Review, Befund: der Schutz dafuer lebt zentral in
      // beginneAufnahme(), nicht hier dupliziert), faengt sie gar nicht erst
      // an und gibt das Mikrofon selbst wieder frei.
      beginneAufnahme(sitzung);
      zeigeModus();
    }).catch(function () {
      // Review-Befund 8: ein halb gestarteter Recorder wird gestoppt und das
      // Mikrofon freigegeben.
      sitzung.mikroUnterwegs = false;
      sitzung.verworfen = true;
      sitzung.beendet = true;
      if (sitzung.segmentTakt) { clearInterval(sitzung.segmentTakt); }
      if (sitzung.recorder && sitzung.recorder.state !== 'inactive') {
        try { sitzung.recorder.stop(); } catch (e) { /* schon aus */ }
      }
      sitzung.recorder = null;
      gibFrei(sitzung);
      entferneAuftraege(sitzung);
      if (zustand.aufnahme === sitzung) { zustand.aufnahme = null; }
      if (zustand.wechsel === wechsel) { zustand.wechsel = null; }
      anzeigeAus();
      zeigeModus();
      meldeFehler(TEXT.fehler_mikro);
    });
  }

  // Der Bot hat /interview endgueltig abgelehnt: die Aufnahme haette keinen
  // Ort. Aufhoeren, Mikrofon frei, nichts davon hochladen.
  function brichAb(sitzung) {
    sitzung.verworfen = true;
    sitzung.beendet = true;
    if (sitzung.segmentTakt) { clearInterval(sitzung.segmentTakt); }
    if (sitzung.recorder && sitzung.recorder.state !== 'inactive') {
      try { sitzung.recorder.stop(); } catch (e) { /* schon aus */ }
    }
    sitzung.recorder = null;
    gibFrei(sitzung);
    entferneAuftraege(sitzung);
    if (zustand.aufnahme === sitzung) { zustand.aufnahme = null; anzeigeAus(); }
    // Ein Stopp dieser Aufnahme, der jetzt nie mehr gesendet wird, darf den
    // Knopf nicht dauerhaft ausgrauen.
    if (sitzung.wechselAus && zustand.wechsel === sitzung.wechselAus) {
      zustand.wechsel = null;
    }
  }

  function beendeInterview() {
    if (zustand.wechsel && !zustand.wechsel.ziel) { return; }   // schon unterwegs
    var sitzung = zustand.aufnahme;
    zustand.aufnahme = null;
    anzeigeAus();
    if (sitzung && !sitzung.gestartet) {
      // Das Mikrofon war noch nicht da: nichts aufgenommen, nichts angemeldet.
      sitzung.beendet = true;
      zustand.wechsel = null;
      zeigeModus();
      return;
    }
    var wechsel = { ziel: false, gesendet: false };
    zustand.wechsel = wechsel;
    if (!sitzung) {
      // Der Modus ist an, aber dieses Telefon nimmt nicht auf (neu geladen):
      // nur den Modus schliessen.
      reiheEin({ art: 'befehl', an: false, wechsel: wechsel });
      zeigeModus();
      return;
    }
    sitzung.beendet = true;
    sitzung.wechselAus = wechsel;
    if (sitzung.segmentTakt) { clearInterval(sitzung.segmentTakt); sitzung.segmentTakt = null; }
    var letzter = sitzung.recorder;
    sitzung.recorder = null;
    if (letzter && sitzung.vadAktiv) { letzter._grund = 'ende'; letzter._redeMs = sitzung.vadSpeechMs; }
    if (letzter && letzter.state !== 'inactive') {
      letzter.stop();          // sein onstop reiht das letzte Segment ein
    } else {
      pruefeEnde(sitzung);
    }
    zeigeModus();
  }

  // -- Pause / Weiter (Drei-Zustands-Regler, (scrubbed-date), (scrubbed-name)) ------------
  //
  // "Pause" schickt NIE ein /fertig -- der Interviewmodus bleibt
  // serverseitig an, nur der Recorder dieses Telefons stoppt. Das letzte
  // Stueck geht trotzdem den normalen Weg (onstop -> fertige{}/einzureihen
  // -> reiheEin), unveraendert. "Weiter" haengt an GENAU dieselbe Sitzung
  // an (dieselbe naechsteNr-Folge) -- es gibt deshalb nie ein zweites
  // /interview fuer dasselbe Interview. zustand.aufnahme bleibt dabei die
  // ganze Zeit nicht-null; pausiert ist eine Eigenschaft der Sitzung
  // (sitzung.pausiert), keine zweite, parallele Merkvariable.

  function pausiereInterview(sitzungArg) {
    var sitzung = sitzungArg || zustand.aufnahme;
    if (!sitzung || sitzung.pausiert || sitzung.verworfen || sitzung.beendet) { return; }
    // Nur ein echt UNTERWEGS befindlicher Stopp blockiert -- die lingernde
    // Bestaetigung des eigenen Starts (wechsel.ziel === true, noch nicht
    // vom Poll bestaetigt) darf eine Pause nicht verhindern: der Recorder
    // laeuft schon, dieselbe Regel wie in beendeInterview().
    if (zustand.wechsel && !zustand.wechsel.ziel) { return; }
    if (sitzung.mikroUnterwegs) {
      // Re-Review, Befund 1: das Mikrofon dieser Sitzung ist noch unterwegs
      // (starteInterview() wartet auf holeStrom(), eine vom Menschen
      // beantwortete Berechtigungsfrage -- das Fenster kann Sekunden
      // dauern) -- sitzung.legStart ist noch null, das Falten gegen
      // Date.now() wuerde eine Muellzahl in die Uhr schreiben. Nur merken,
      // dass Pause gewuenscht ist: starteInterview() sieht das
      // Flag, sobald das Mikrofon kommt, und faengt dann gar nicht erst an
      // aufzunehmen (statt den Tipp stillschweigend zu verschlucken).
      sitzung.pausiert = true;
      // Nachtfix (scrubbed-date): fortsetzeInterview() hat die Pause-Uhr bis
      // r.start() ausgeblendet -- in der Pause gehoert sie wieder hin.
      if (uhrFeld && sitzung.erfassteMs > 0) { uhrFeld.hidden = false; }
      zeigeModus();
      return;
    }
    sitzung.erfassteMs += Date.now() - sitzung.legStart;
    sitzung.legStart = null;
    sitzung.pausiert = true;
    if (sitzung.segmentTakt) { clearInterval(sitzung.segmentTakt); sitzung.segmentTakt = null; }
    var alt = sitzung.recorder;
    sitzung.recorder = null;
    // Wie starteInterview()/brichAb() bei einem Fehler: stop(), dann sofort
    // das Mikrofon los -- sein onstop hat die Daten bis hierhin schon im
    // ondataavailable gesammelt und reiht das Stueck ganz normal ein.
    // grund 'ende': ein manueller Flush haelt sich NICHT an MIN_SPEECH_MS --
    // "bei Pause/Beenden gesendet, wenn ueberhaupt Rede drin ist".
    if (alt && sitzung.vadAktiv) { alt._grund = 'ende'; alt._redeMs = sitzung.vadSpeechMs; }
    if (alt && alt.state !== 'inactive') { alt.stop(); }
    gibFrei(sitzung);
    if (zustand.uhrTakt) { clearInterval(zustand.uhrTakt); zustand.uhrTakt = null; }
    if (uhrFeld) { uhrFeld.textContent = TEXT.uhr.replace('{zeit}', formatiereUhr(sitzung)); }
    zeigeModus();
  }

  function fortsetzeInterview(sitzungArg) {
    var sitzung = sitzungArg;
    if (sitzung) {
      // Dieselbe grosszuegigere Regel wie in pausiereInterview(): nur ein
      // unterwegs befindlicher Stopp blockiert, nicht die lingernde
      // Start-Bestaetigung.
      if ((zustand.wechsel && !zustand.wechsel.ziel) || !sitzung.pausiert ||
          sitzung.verworfen || sitzung.beendet || sitzung.fortsetzend) { return; }
      if (sitzung.mikroUnterwegs) {
        // Re-Review, Befund 1 (Kehrseite): starteInterview() wartet selbst
        // noch auf sein eigenes Mikrofon -- einfach die Pause zuruecknehmen.
        // Dessen .then() sieht sitzung.pausiert === false und faengt von
        // sich aus an aufzunehmen; kein zweiter holeStrom()-Aufruf, also
        // nie zwei Recorder auf derselben Sitzung.
        sitzung.pausiert = false;
        zeigeModus();
        return;
      }
    } else {
      // Neu geladen, waehrend der Server den Modus schon meldet (Punkt 5):
      // keine lokale Sitzung, also auch kein zweites /interview -- der Bot
      // weiss es schon. naechsteNr startet bei 0, haengt aber an DASSELBE
      // serverseitige Interview an.
      if (zustand.aufnahme || zustand.wechsel || !zustand.servermodus) { return; }
      sitzung = {
        strom: null, recorder: null, kontext: null, pegelTakt: null,
        segmentTakt: null, offen: 0, gestartet: false, beendet: false,
        angemeldet: true, bestaetigt: true, verworfen: false,
        angehalten: false, geparkt: [],
        fertigEingereiht: false, naechsteNr: 0, einzureihen: 0, fertige: {},
        wechselAus: null, pausiert: true, erfassteMs: 0, legStart: null,
        fortsetzend: false, mikroUnterwegs: false, hinweisGezeigt: false
      };
      zustand.aufnahme = sitzung;   // synchron, wie starteInterview()
      zustand.letzterSegmentErfolgAm = Date.now();   // Pause zaehlt nicht als Haengen
    }
    // Re-Review F, auch beim Wiederaufnehmen: ein gehaltener PTT-Druck wird
    // verworfen, sonst liefen zwei Recorder.
    if (zustand.ptt) { verwirfPtt(); }
    // Ab hier laeuft das EIGENE holeStrom() dieser Funktion (nicht mehr das
    // von starteInterview(), das ist der Zweig oben): sitzung.pausiert wird
    // deshalb schon JETZT auf false gesetzt, nicht erst in beginneAufnahme()
    // -- spiegelbildlich zu starteInterview(), dessen frisches Sitzungs-
    // Objekt ebenfalls mit pausiert: false in sein eigenes holeStrom() geht.
    // Kommt waehrend dieses Wartens eine Pause (pausiereInterview() sieht
    // dann !sitzung.pausiert, erkennt mikroUnterwegs und merkt sie erneut,
    // statt no-op zu sein), sieht beginneAufnahme() unten sitzung.pausiert
    // wieder true und faengt gar nicht erst an -- derselbe Schutz wie bei
    // starteInterview(), zentral an einer Stelle statt dupliziert.
    var uhrWarDa = !!uhrFeld && !uhrFeld.hidden;
    sitzung.pausiert = false;
    sitzung.fortsetzend = true;   // Sperrklinke: kein zweiter Recorder bei Doppeldruck
    // Nachtfix (scrubbed-date): bis r.start() "startet" -- mikroUnterwegs VOR der
    // Anzeige, und die stehende Pause-Uhr weg (die UX-Zeile liest sie als
    // "laeuft"); kalStarteEchteSchnitte() -> uhrAn() zeigt sie nach
    // r.start() wieder.
    sitzung.mikroUnterwegs = true;
    if (uhrFeld) { uhrFeld.hidden = true; }
    zeigeModus();
    holeStrom().then(function (strom) {
      sitzung.mikroUnterwegs = false;
      sitzung.fortsetzend = false;
      if (sitzung.beendet || sitzung.verworfen) {
        strom.getTracks().forEach(function (t) { t.stop(); });
        return;
      }
      sitzung.strom = strom;
      // Zentrale Stelle: beginneAufnahme() prueft selbst, ob inzwischen
      // pausiert wurde.
      beginneAufnahme(sitzung);
      zeigeModus();
    }).catch(function () {
      sitzung.mikroUnterwegs = false;
      sitzung.fortsetzend = false;
      // Nachtfix (scrubbed-date): kein Mikrofon, also zurueck in die Pause
      // -- vorher stand dauerhaft "laeuft" ohne
      // Recorder da. Die Pause-Uhr kommt zurueck, wenn es eine gab.
      sitzung.pausiert = true;
      if (uhrFeld && uhrWarDa) { uhrFeld.hidden = false; }
      zeigeModus();
      meldeFehler(TEXT.fehler_mikro);
    });
  }

  if (nachreichenKnopf) { nachreichenKnopf.addEventListener('click', reicheNach); }
  if (verwerfenKnopf) { verwerfenKnopf.addEventListener('click', verwirfRest); }

  // Nachtfix (scrubbed-date) (fremdes Geraet): ohne eigene Sitzung bei laufendem
  // Modus loesen "Hier aufnehmen" (zweiter Recorder im selben Raum) und
  // "Beenden" (beendet das Interview des aufnehmenden Telefons) erst beim
  // ZWEITEN Tipp derselben Art innerhalb von FREMD_SCHARF_MS aus. Kein
  // Browser-Dialog (iOS). Liefert true, wenn der Tipp gilt.
  var FREMD_SCHARF_MS = 5000;
  function fremdBestaetigt(art) {   // art: 'weiter' | 'enden'
    if (zustand.fremdScharf === art && Date.now() - zustand.fremdScharfSeit < FREMD_SCHARF_MS) {
      zustand.fremdScharf = null;
      return true;
    }
    zustand.fremdScharf = art;
    zustand.fremdScharfSeit = Date.now();
    setTimeout(function () {
      if (zustand.fremdScharf === art) { zustand.fremdScharf = null; zeigeModus(); }
    }, FREMD_SCHARF_MS);
    zeigeModus();
    return false;
  }

  if (interviewPauseKnopf) {
    interviewPauseKnopf.addEventListener('click', function () {
      var sitzung = zustand.aufnahme;
      if (sitzung) {
        if (sitzung.pausiert) { fortsetzeInterview(sitzung); } else { pausiereInterview(sitzung); }
      } else if (zustand.servermodus && fremdBestaetigt('weiter')) { fortsetzeInterview(null); }
    });
  }
  if (interviewBeendenKnopf) {
    interviewBeendenKnopf.addEventListener('click', function () {
      if (!zustand.aufnahme && zustand.servermodus && !zustand.wechsel &&
          !fremdBestaetigt('enden')) { return; }
      beendeInterview();
    });
  }

  // Der grosse Knopf ist nur noch im Leerlauf ein Schalter -- waehrend
  // Laeuft/Pause ist er eine Anzeige, Beenden passiert ausschliesslich ueber
  // #interview-beenden.
  interviewKnopf.addEventListener('click', function () {
    if (interviewKnopf.disabled || modusAn()) { return; }
    starteInterview();
  });

  if (diskussionBeendenKnopf) {
    diskussionBeendenKnopf.addEventListener('click', beendeDiskussion);
  }
  if (diskussionKnopf) {
    diskussionKnopf.addEventListener('click', function () {
      if (zustand.diskussion) { return; }
      // Abnahme P3-4 A3: aria-disabled statt disabled (siehe
      // zeigeDiskussionModus) -- der Klick kommt hier also auch gesperrt an
      // und bekommt jetzt einen Hinweis statt gar keine Reaktion.
      if (diskussionKnopf.getAttribute('aria-disabled') === 'true') {
        meldeFehler(TEXT.diskussion_gesperrt);
        return;
      }
      starteDiskussion();
    });
  }

  // -- Push-to-Talk --------------------------------------------------------
  //
  // Halten = aufnehmen, Loslassen = senden ((scrubbed-card) Buehne/PTT,
  // (scrubbed-date) -- Telegram-Vorbild, loest den Klick-Umschalter vom
  // (scrubbed-date) wieder ab): Finger auf den Knopf und halten startet, Finger
  // weg beendet und sendet. Nach oben schieben (>= PTT_LOCK_PX) sperrt die
  // Aufnahme -- sie laeuft dann OHNE gehaltenen Finger weiter, bis "Senden"
  // oder "Verwerfen" gedrueckt wird oder PTT_MAX_MS erreicht ist (dann wie
  // ein normales Senden). Nach links wischen (>= PTT_CANCEL_PX) bricht
  // sofort ab, 0 POST. Ein Druck unter PTT_MIN_MS sendet NICHTS, zeigt aber
  // kurz einen Hinweis statt einfach nichts zu tun.

  // Ein eigener, kleiner AnalyserNode fuer den PTT-Pegelbalken -- bewusst
  // NICHT ``pegelAn()``/``#pegel``: die ist an die VAD-Kalibrierung und an
  // ``sitzung.pausiert``/``legStart``/``erfassteMs`` gekoppelt, die PTT
  // nicht hat. Nach dem Vorbild von ``kalBaueMesser()``, aber unabhaengig
  // davon (eigener Kontext auf demselben Strom ist erlaubt).
  function pttBaueMesser(strom) {
    var Kontext = window.AudioContext || window.webkitAudioContext;
    if (!Kontext || !strom) { return null; }
    try {
      var kontext = new Kontext();
      if (kontext.state === 'suspended' && kontext.resume) { kontext.resume(); }
      var knoten = kontext.createAnalyser();
      knoten.fftSize = 256;
      kontext.createMediaStreamSource(strom).connect(knoten);
      var zeitWerte = new Float32Array(knoten.fftSize);
      return {
        kontext: kontext,   // gibFrei(druck) schliesst ueber druck.kontext
        rms: function () {
          knoten.getFloatTimeDomainData(zeitWerte);
          var summe = 0;
          for (var i = 0; i < zeitWerte.length; i++) { summe += zeitWerte[i] * zeitWerte[i]; }
          return Math.sqrt(summe / zeitWerte.length);
        }
      };
    } catch (e) { return null; }
  }

  // Rueckstellung: Anzeige-Box ganz weg, #ptt wieder da -- derselbe Stand
  // wie vor dem allerersten Druck. ANNAHME: Opacity/Farben der Box sind
  // freie Gestaltung (siehe CSS), nur die IDs/Zustaende sind Vorgabe.
  function pttVerstecke() {
    if (pttAnzeige) {
      pttAnzeige.hidden = true;
      pttAnzeige.dataset.gesperrt = '0';
      pttAnzeige.dataset.wirdVerworfen = '0';
    }
    if (pttSchloss) { pttSchloss.hidden = false; }
    if (pttWischHinweis) { pttWischHinweis.hidden = false; }
    if (pttZeit) { pttZeit.hidden = false; pttZeit.textContent = ''; }
    if (pttPegelFeld) {
      pttPegelFeld.hidden = false;
      if (pttPegelBalken) { pttPegelBalken.style.width = '0%'; }
    }
    if (pttHinweistext) { pttHinweistext.hidden = true; }
    if (pttSendeKnopf) { pttSendeKnopf.hidden = true; }
    if (pttVerwerfenKnopf) { pttVerwerfenKnopf.hidden = true; }
    if (pttKnopf) { pttKnopf.hidden = false; pttKnopf.dataset.haelt = '0'; }
  }

  function pttZeigeAnzeige() {
    if (pttAnzeige) {
      pttAnzeige.hidden = false;
      pttAnzeige.dataset.gesperrt = '0';
      pttAnzeige.dataset.wirdVerworfen = '0';
    }
    if (pttSchloss) { pttSchloss.hidden = false; }
    if (pttWischHinweis) { pttWischHinweis.hidden = false; }
    if (pttZeit) { pttZeit.hidden = false; pttZeit.textContent = '0:00'; }
    if (pttPegelFeld) {
      pttPegelFeld.hidden = false;
      if (pttPegelBalken) { pttPegelBalken.style.width = '0%'; }
    }
    if (pttHinweistext) { pttHinweistext.hidden = true; }
    if (pttSendeKnopf) { pttSendeKnopf.hidden = true; }
    if (pttVerwerfenKnopf) { pttVerwerfenKnopf.hidden = true; }
  }

  // Kurzer Tipp (< PTT_MIN_MS, Kartenkriterium 4): statt die Box sofort
  // wegzunehmen, zeigt sie fuer PTT_HINWEIS_MS NUR den Halten-Hinweis.
  var PTT_HINWEIS_MS = 1400;   // innerhalb der von der Karte genannten 1200-1500 ms
  function pttZeigeKurztippHinweis() {
    if (pttSchloss) { pttSchloss.hidden = true; }
    if (pttWischHinweis) { pttWischHinweis.hidden = true; }
    if (pttZeit) { pttZeit.hidden = true; }
    if (pttPegelFeld) { pttPegelFeld.hidden = true; }
    if (pttHinweistext) { pttHinweistext.hidden = false; pttHinweistext.textContent = TEXT.ptt_hinweis; }
  }

  function pttSperren(druck) {
    druck.gesperrt = true;
    if (pttSchloss) { pttSchloss.hidden = true; }
    if (pttWischHinweis) { pttWischHinweis.hidden = true; }
    if (pttAnzeige) { pttAnzeige.dataset.gesperrt = '1'; pttAnzeige.dataset.wirdVerworfen = '0'; }
    if (pttKnopf) { pttKnopf.hidden = true; }
    if (pttSendeKnopf) { pttSendeKnopf.hidden = false; }
    if (pttVerwerfenKnopf) { pttVerwerfenKnopf.hidden = false; }
    if (navigator.vibrate) { try { navigator.vibrate(10); } catch (e) { /* egal */ } }
  }

  // Gemeinsamer Senden-Weg: normales Loslassen (>= PTT_MIN_MS), Klick auf
  // #ptt-senden im gesperrten Zustand, UND der PTT_MAX_MS-Timeout, egal ob
  // gesperrt. Der Recorder stoppt, sein onstop (siehe pttPointerDown) sendet.
  // druck.dauerMs wird HIER berechnet (nicht nur beim normalen Loslassen) --
  // sonst liefe der bestehende onstop-Waechter ``druck.dauerMs < PTT_MIN_MS``
  // beim gesperrten Senden-Knopf gegen den Anfangswert 0 und verwuerfe jede
  // gesperrte Aufnahme als "zu kurz", egal wie lange sie wirklich lief.
  function pttSende(druck) {
    if (zustand.ptt === druck) { zustand.ptt = null; }
    if (druck.timeout) { clearTimeout(druck.timeout); druck.timeout = null; }
    if (druck.takt) { clearInterval(druck.takt); druck.takt = null; }
    if (druck.hinweisTimeout) { clearTimeout(druck.hinweisTimeout); druck.hinweisTimeout = null; }
    druck.dauerMs = Date.now() - druck.von;
    pttVerstecke();
    if (druck.recorder && druck.recorder.state !== 'inactive') {
      druck.recorder.stop();
      return;
    }
    // Das Mikrofon ist noch nicht da (holeStrom() laeuft noch). Beim
    // normalen Loslassen (nicht gesperrt) hat der Aufrufer druck.gehalten
    // schon auf false gesetzt -- dann gibt die then()-Fortsetzung in
    // pttPointerDown auf, wie bisher (Regressionstest: Mikro kommt erst
    // nach dem Loslassen). Im gesperrten Zustand bleibt druck.gehalten
    // dagegen wahr: die Gruppe hat schon "Senden" gedrueckt, eine deshalb
    // verlorene Aufnahme waere falsch -- also sofort stoppen, SOBALD der
    // Recorder entsteht (siehe pttPointerDown, direkt nach r.start()).
    if (druck.gehalten) { druck.ausstehend = true; }
  }

  // Gemeinsamer Verwerfen-Weg: Wegwisch-Abbruch, Klick auf #ptt-verwerfen,
  // pointercancel/lostpointercapture (wenn nicht gesperrt), UND die vier
  // externen verwirfPtt()-Aufrufstellen (Interview/Brainstorm/Diskussion/
  // Wechsel-Start). druck.abgebrochen = true VOR recorder.stop(): der
  // bestehende onstop-Waechter verhindert damit das Senden.
  function pttVerwirf(druck) {
    if (zustand.ptt === druck) { zustand.ptt = null; }
    druck.gehalten = false;
    druck.abgebrochen = true;
    if (druck.timeout) { clearTimeout(druck.timeout); druck.timeout = null; }
    if (druck.takt) { clearInterval(druck.takt); druck.takt = null; }
    if (druck.hinweisTimeout) { clearTimeout(druck.hinweisTimeout); druck.hinweisTimeout = null; }
    pttVerstecke();
    if (druck.recorder && druck.recorder.state !== 'inactive') {
      druck.recorder.stop();   // sein onstop gibt das Mikrofon frei
    }
    // Kein Recorder (Mikrofon noch nicht da): die then()-Fortsetzung in
    // pttPointerDown prueft druck.gehalten und gibt dann selbst frei.
  }

  function pttPointerDown(ev) {
    if (!pttKnopf) { return; }
    // Abschluss-Review (Finding 2): grundsaetzlich auch gegen
    // zustand.diskussion gesperrt -- PTT ist sonst ein drittes Mikrofon auf
    // demselben Geraet. Ausnahme (scrubbed-card) (scrubbed-card) ((scrubbed-date)): laeuft die
    // Sitzung als Brainstorm/CoThinker-Mithoeren (Phase 4), bleibt PTT ein
    // eigener Befehlskanal -- nur Phase 1 (sitzung.ziel 'diskussion') sperrt
    // weiterhin.
    var diskussionBlockiert = zustand.diskussion && zustand.diskussion.ziel !== 'brainstorm';
    if (modusAn() || zustand.wechsel || diskussionBlockiert ||
        zustand.ptt) { return; }
    ev.preventDefault();
    try { pttKnopf.setPointerCapture(ev.pointerId); } catch (e) { /* ohne Capture geht es auch */ }
    // Review-Befund 6 (galt schon vorher): jeder Druck traegt seinen eigenen
    // Zustand -- ein spaeterer Druck ueberschreibt nichts, was ein
    // frueherer noch liest.
    var druck = {
      von: Date.now(), dauerMs: 0, gehalten: true, abgebrochen: false,
      recorder: null, strom: null, teile: [], timeout: null, takt: null,
      gesperrt: false, startX: ev.clientX, startY: ev.clientY,
      pointerId: ev.pointerId, pegelTakt: null, kontext: null,
      hinweisTimeout: null, ausstehend: false
    };
    zustand.ptt = druck;
    pttKnopf.dataset.haelt = '1';
    pttZeigeAnzeige();
    // Laufende Zeit sichtbar machen, solange der Druck laeuft.
    druck.takt = setInterval(function () {
      if (pttZeit) {
        pttZeit.textContent = '🔴 ' + minuten(Math.floor((Date.now() - druck.von) / 1000));
      }
    }, 500);
    if (navigator.vibrate) { try { navigator.vibrate(10); } catch (e) { /* egal */ } }
    holeStrom().then(function (strom) {
      druck.strom = strom;
      // Review-Befund 5: beendet, bevor das Mikrofon da war -- dann gar
      // nicht erst aufnehmen, und das Mikrofon sofort wieder zu.
      if (!druck.gehalten) { gibFrei(druck); return; }
      var messer = pttBaueMesser(strom);
      if (messer) {
        druck.kontext = messer.kontext;
        druck.pegelTakt = setInterval(function () {
          if (pttPegelBalken) {
            pttPegelBalken.style.width = Math.min(100, (messer.rms() / 0.3) * 100) + '%';
          }
        }, 120);
      }
      var r = new MediaRecorder(strom);
      druck.recorder = r;
      r.ondataavailable = function (e) {
        if (e.data && e.data.size) { druck.teile.push(e.data); }
      };
      r.onstop = function () {
        gibFrei(druck);   // schliesst druck.kontext, stoppt druck.pegelTakt/strom
        if (druck.abgebrochen || druck.dauerMs < PTT_MIN_MS ||
            !druck.teile.length) { return; }
        veralteLetzteLeiste();
        reiheEin({
          art: 'audio', sitzung: null,
          blob: new Blob(druck.teile,
                         { type: druck.teile[0].type || r.mimeType || 'audio/webm' }),
          dauer: Math.max(1, Math.round(druck.dauerMs / 1000))
        });
      };
      r.start();
      // "Senden" kam schon, bevor das Mikrofon da war (nur im gesperrten
      // Zustand moeglich, siehe pttSende): sofort stoppen, statt eine
      // Aufnahme zu verlieren, die die Gruppe schon freigegeben hat.
      if (druck.ausstehend) { r.stop(); }
    }).catch(function () {
      druck.abgebrochen = true;
      gibFrei(druck);
      if (zustand.ptt === druck) {
        zustand.ptt = null;
        if (druck.timeout) { clearTimeout(druck.timeout); }
        if (druck.takt) { clearInterval(druck.takt); }
        pttVerstecke();
      }
      meldeFehler(TEXT.fehler_mikro);
    });
    druck.timeout = setTimeout(function () {
      // Automatik nach PTT_MAX_MS -- derselbe Senden-Weg, EGAL ob gesperrt.
      if (zustand.ptt === druck) { pttSende(druck); }
    }, PTT_MAX_MS);
  }

  function pttPointerMove(ev) {
    var druck = zustand.ptt;
    if (!druck || ev.pointerId !== druck.pointerId || druck.gesperrt) { return; }
    var dx = ev.clientX - druck.startX;
    var dy = ev.clientY - druck.startY;
    if (dy <= -PTT_LOCK_PX) {
      pttSperren(druck);
      return;
    }
    if (dx <= -PTT_CANCEL_PX) {
      pttVerwirf(druck);
      return;
    }
    // Rueckmeldung "wird gleich abgebrochen" (ANNAHME, freie Gestaltung):
    // ab der Haelfte der Wegwischstrecke dimmt die Box per CSS-Attribut.
    if (pttAnzeige) {
      pttAnzeige.dataset.wirdVerworfen = (-dx >= PTT_CANCEL_PX * 0.5) ? '1' : '0';
    }
  }

  // Pointerup auf #ptt: gesperrt -> NICHTS tun (die Aufnahme laeuft ohne
  // gehaltenen Finger weiter, das ist der ganze Witz der Sperre), nur die
  // Pointer-Capture freigeben. Sonst normales Loslassen: unter PTT_MIN_MS
  // der Kurztipp-Hinweis (0 POST), sonst der Senden-Weg.
  function pttPointerUp(ev) {
    var druck = zustand.ptt;
    if (!druck || ev.pointerId !== druck.pointerId) { return; }
    try { pttKnopf.releasePointerCapture(ev.pointerId); } catch (e) { /* egal */ }
    if (druck.gesperrt) { return; }
    // Die Laufzeit, nicht die Zeit bis das Mikrofon da war.
    var dauerMs = Date.now() - druck.von;
    if (dauerMs < PTT_MIN_MS) {
      // Kurzer Tipp: der bestehende onstop-Waechter (druck.dauerMs <
      // PTT_MIN_MS) verhindert das Senden schon -- hier NICHT zusaetzlich
      // abgebrochen setzen, nur Timer abraeumen und kurz den Halten-Hinweis
      // zeigen, statt die Box sofort wegzunehmen. Das ist NICHT der
      // gemeinsame Senden-Weg (pttSende): der Kurztipp-Hinweis gehoert zu
      // keinem der drei Faelle, die pttSende abdeckt.
      if (druck.timeout) { clearTimeout(druck.timeout); druck.timeout = null; }
      if (druck.takt) { clearInterval(druck.takt); druck.takt = null; }
      druck.gehalten = false;
      druck.dauerMs = dauerMs;
      zustand.ptt = null;
      pttZeigeKurztippHinweis();
      druck.hinweisTimeout = setTimeout(function () { pttVerstecke(); }, PTT_HINWEIS_MS);
      if (druck.recorder && druck.recorder.state !== 'inactive') {
        druck.recorder.stop();
      }
      return;
    }
    // Normales Loslassen (>= PTT_MIN_MS): derselbe Senden-Weg wie der Klick
    // auf #ptt-senden und der PTT_MAX_MS-Timeout. gehalten=false ZUERST,
    // nicht in pttSende selbst -- kommt das Mikrofon hier erst NACH dem
    // Loslassen, wird aufgegeben statt gewartet (anders als im gesperrten
    // Zustand, wo die Gruppe den Finger laengst gehoben hat UND trotzdem
    // weiter aufgenommen wird).
    druck.gehalten = false;
    pttSende(druck);
  }

  // pointercancel/lostpointercapture: wie Verwerfen behandeln -- das
  // "Fundstueck" aus einer frueheren Fassung (vor dem Klick-Umschalter),
  // aufs neue Zustandsmodell uebertragen. NICHT, wenn schon gesperrt: sonst
  // wuerde das eigene releasePointerCapture() aus dem gesperrten Zweig von
  // pttPointerUp die gerade erst gesperrte, freilaufende Aufnahme sofort
  // wieder abbrechen -- exakt der Fehler, den die Sperre verhindern soll.
  function pttAbgebrochenesPointerEreignis(ev) {
    var druck = zustand.ptt;
    if (!druck || ev.pointerId !== druck.pointerId || druck.gesperrt) { return; }
    pttVerwirf(druck);
  }

  if (pttKnopf) {
    pttKnopf.addEventListener('pointerdown', pttPointerDown);
    pttKnopf.addEventListener('pointermove', pttPointerMove);
    pttKnopf.addEventListener('pointerup', pttPointerUp);
    pttKnopf.addEventListener('pointercancel', pttAbgebrochenesPointerEreignis);
    pttKnopf.addEventListener('lostpointercapture', pttAbgebrochenesPointerEreignis);
    pttKnopf.addEventListener('contextmenu', function (ev) { ev.preventDefault(); });
  }
  if (pttSendeKnopf) {
    pttSendeKnopf.addEventListener('click', function () {
      // #ptt-senden ist nur sichtbar, solange ein Druck gesperrt ist --
      // zustand.ptt ist in dem Fall genau dieser Druck.
      if (zustand.ptt) { pttSende(zustand.ptt); }
    });
  }
  if (pttVerwerfenKnopf) {
    pttVerwerfenKnopf.addEventListener('click', function () {
      if (zustand.ptt) { pttVerwirf(zustand.ptt); }
    });
  }

  // Nicht weg, solange etwas aufgenommen wird oder die Schlange nicht leer
  // ist: ein geschlossener Tab verliert, was noch nicht angekommen ist.
  window.addEventListener('beforeunload', function (ev) {
    if (!zustand.aufnahme && !zustand.ptt && !zustand.laeuft &&
        !zustand.warteschlange.length && !geparkteZahl()) { return; }
    ev.preventDefault();
    ev.returnValue = TEXT.verlassen;
    return TEXT.verlassen;
  });

  // (scrubbed-card) Punkt 1 (neueste Nachricht nie verdeckt): waechst der Fuss
  // (Brainstorm-Knopf erscheint, Modus ersetzt die Eingabezeile, Pegel/Uhr
  // blenden sich ein) oder schrumpft der Verlauf aus einem anderen Grund,
  // bleibt scrollTop stehen und die letzte Blase rutscht aus dem Bild.
  // Gemessen (e2e, (scrubbed-date), 390x844, Phase 4, vereinte Seite): ohne
  // diesen Beobachter lag die letzte Blase schon beim Laden 60px unter dem
  // sichtbaren Ende -- der erste nachUnten() lief, bevor die vereinte Seite
  // ihre endgueltige Hoehe hatte. "War unten?" wird deshalb gegen die ALTE
  // Verlaufshoehe gerechnet: im Beobachter ist die neue schon gesetzt, und
  // ein Scroll-Ereignis dazwischen saehe den Verlauf schon "nicht unten".
  // Das Fenster (Chat-Einzelseite, fester Fuss) merkt sich sein "unten"
  // ueber das Scroll-Ereignis -- dieselbe UND-Verknuepfung wie
  // amUnterenRand().
  if (window.ResizeObserver && fuss) {
    var fensterWarUnten = true;
    window.addEventListener('scroll', function () {
      fensterWarUnten = (window.innerHeight + window.scrollY)
        >= (document.body.scrollHeight - UNTEN_TOLERANZ_PX);
    }, { passive: true });
    var alteVerlaufHoehe = verlauf.clientHeight;
    var hoehenBeobachter = new window.ResizeObserver(function () {
      var verlaufWarUnten = (verlauf.scrollTop + alteVerlaufHoehe)
        >= (verlauf.scrollHeight - UNTEN_TOLERANZ_PX);
      alteVerlaufHoehe = verlauf.clientHeight;
      if (verlaufWarUnten && fensterWarUnten) { nachUnten(); }
    });
    hoehenBeobachter.observe(fuss);
    hoehenBeobachter.observe(verlauf);
  }

  // -- Eingabefeld: Autogrow nach oben --------------------------------------
  //
  // Karte (scrubbed-card): die Obergrenze (``max-height``/``overflow-y``) steht
  // im CSS (``.zeile textarea``) -- hier wird nur die tatsaechliche
  // Inhaltshoehe gesetzt, der Browser deckelt und scrollt intern selbst,
  // sobald ``scrollHeight`` sie ueberschreitet.
  //
  // ``--fuss-hoehe`` haelt das Bodenpolster der Chat-Einzelseite (``body``
  // in ``_CSS_CHAT``) synchron mit der GEMESSENEN Hoehe von ``fuss`` --
  // ein fester Wert waere entweder zu knapp (die juengste Nachricht
  // verschwindet hinter dem gewachsenen Feld) oder zu grosszuegig geraten.
  // Auf der vereinten Seite ist ``.fuss`` seit ``web_vereint._css_schale``
  // ohnehin ein gewoehnliches Flex-Kind und ignoriert die Variable. Waechst
  // ``fuss`` dadurch, greift derselbe ``hoehenBeobachter`` oben wie bei
  // jeder anderen Fusshoehenaenderung.
  function passeFussAn() {
    eingabe.style.height = 'auto';
    eingabe.style.height = eingabe.scrollHeight + 'px';
    document.documentElement.style.setProperty(
      '--fuss-hoehe', (fuss.offsetHeight + 8) + 'px');
  }
  eingabe.addEventListener('input', passeFussAn);
  passeFussAn();

  zeigeModus();   // den Zustand der Seite sofort anwenden, nicht erst nach dem Poll
  scrolleBeimOeffnen();   // Phasenanfang nur beim ersten Oeffnen dieser Phase auf diesem Geraet, sonst ans Ende
  // Pflichtpunkt 2, Fix 1 von 2: der erste Seitenaufruf stoesst die
  // Begruessung an. Der Server legt /start nur an, solange der Chat noch
  // leer ist -- ein spaeterer Aufruf (Reload, zweites Geraet) bewirkt nichts.
  postJson(`chat/start`, {}).catch(function () { /* best effort */ });
  // Karte InScribe: was von einer fruehren Sitzung noch im Handy liegt
  // (haengender Upload, Reload mitten in einer Aufnahme), geht zuerst --
  // vor allem, was diese frische Seite selbst neu erzeugt.
  wiederherstellenGepuffert();
  hole();
})();
