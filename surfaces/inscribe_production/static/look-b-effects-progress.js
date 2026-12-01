
  (function fortschritt() {
    var erste = el('roadmap');
    if (!erste) { return; }
    var eltern = erste.parentNode;
    var dekoriere = function () {
      var roadmap = el('roadmap');
      if (!roadmap || roadmap.querySelector('#ux-balken')) { return; }
      schmuecke(roadmap);
    };
    if (eltern) {
      new MutationObserver(dekoriere).observe(eltern, { childList: true });
    }
    dekoriere();

    // Funktionsdeklaration, nicht ``var = function``: ``dekoriere()``
    // direkt oben ruft ``schmuecke()`` SYNCHRON, bevor eine
    // ``var``-Zuweisung weiter unten im selben Durchlauf ausgefuehrt
    // waere -- eine Deklaration wird dagegen vollstaendig gehoben (wie
    // ``schmuecke`` selbst), sonst wirft der erste Dekorationsdurchlauf
    // "naechstesText is not a function" und "Next up" fehlt auf jeder
    // frisch geladenen Seite, bis die Roadmap zum ersten Mal getauscht wird.
    function naechstesText(roadmap) {
      var aktiv = roadmap.querySelector('.phase.aktiv');
      if (!aktiv) { return ''; }
      var offen = aktiv.querySelector('.aufgabe:not(.erledigt)');
      if (offen) {
        return (offen.textContent || '').trim().replace(/^\S+\s+/, '');
      }
      var folgende = aktiv.nextElementSibling;
      while (folgende && !folgende.classList.contains('phase')) {
        folgende = folgende.nextElementSibling;
      }
      var name = function (phase) {
        var k = phase.querySelector('.phase-knopf, .phase-name');
        return k ? (k.dataset.bezeichnung || k.textContent || '').trim() : '';
      };
      var bez = folgende ? name(folgende) : '';
      return bez ? (TEXTE.naechste_phase || '{bezeichnung}')
        .replace('{bezeichnung}', bez) : '';
    }

    function schmuecke(roadmap) {
    var summary = roadmap.querySelector('summary');
    var phasen = roadmap.querySelectorAll('.phase');
    if (!summary || !phasen.length) { return; }

    var balken = document.createElement('span');
    balken.id = 'ux-balken';
    if (MOMENT === 'vorhang') {           // Entwurf B: ein Licht je Akt
      for (var i = 0; i < phasen.length; i++) {
        var licht = document.createElement('i');
        var knoten = phasen[i];
        licht.dataset.stand = knoten.classList.contains('aktiv') ? 'aktiv'
          : (knoten.querySelector('.aufgabe:not(.erledigt)') ? 'offen' : 'fertig');
        balken.appendChild(licht);
      }
    } else {                              // Entwurf A: ein Balken
      balken.appendChild(document.createElement('i'));
      var alle = roadmap.querySelectorAll('.aufgabe').length;
      var fertig = roadmap.querySelectorAll('.aufgabe.erledigt').length;
      balken.style.setProperty('--fortschritt',
        (alle ? Math.round(fertig * 100 / alle) : 0) + '%');
    }
    summary.appendChild(balken);

    if (TEXTE.naechstes) {
      var sache = naechstesText(roadmap);
      var zeile = document.createElement('p');
      zeile.id = 'ux-naechstes';
      zeile.hidden = !sache;
      if (sache) {
        var teile = TEXTE.naechstes.split('{was}');
        zeile.appendChild(document.createTextNode(teile[0] || ''));
        var b = document.createElement('b');
        b.textContent = sache;
        zeile.appendChild(b);
        zeile.appendChild(document.createTextNode(teile.slice(1).join('')));
        zeile.title = zeile.textContent;
      }
      summary.appendChild(zeile);
    }
    }
  })();
