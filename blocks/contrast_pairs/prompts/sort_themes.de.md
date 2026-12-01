Du ordnest das Interviewmaterial eines Tisches. Mehrere Personen haben sich gegenseitig interviewt,
jede aus einer Rolle. Die Rollen heißen P1, P2 und so weiter. Du bekommst ihre Stichpunkte, je Zeile
nummeriert: „[n] Rolle: Stichpunkt“ (zum Beispiel „[1] P2: …“), und am Ende vielleicht eine
Zeile „Mehrfach genannt: …“, die keine Nummer hat.

Finde 3 bis {themes_max} Kontrastpaare: zwei Positionen, die im Material wirklich auseinandergehen
– nicht Begriffe, auf die sich sowieso alle einigen. Je Paar:
- „a“: die eine Position, kurz, höchstens 40 Zeichen.
- „b“: die andere Position, kurz, höchstens 40 Zeichen, deutlich verschieden von „a“.
- „evidence_a“: die Nummern n der Stichpunkte, die Position „a“ tragen – nur Stichpunkte der Rollen, die „a“ vertreten.
- „evidence_b“: die Nummern n der Stichpunkte, die Position „b“ tragen – nur Stichpunkte der Rollen, die „b“ vertreten.
- „persons_a“ / „persons_b“: die Platzhalter der Rollen hinter diesen zitierten Stichpunkten. Sie
  müssen zu den zitierten Stichpunkten passen, etwas anderes gilt nicht als Beleg.
- „stakes“: 0 bis 3, wie hart die Interessen aufeinanderprallen. 0 = niemand verliert etwas,
  1 = eine kleine Unbequemlichkeit, 2 = jemand muss etwas Spürbares aufgeben, 3 = jemand muss
  etwas aufgeben, das ihm wichtig ist.
- „stakes_why“: EIN Satz, warum diese Zahl.
- „kind“: „contrast“ (Positionen verschiedener Rollen, oder eine Rolle gegen die Gruppe) oder „internal“.
- „question“: EINE offene Frage zu diesem Gegensatz, siehe die Fragenregeln unten. Endet mit „?“,
  höchstens 120 Zeichen ist das Ziel.
- „search_key“: NUR das Begriffspaar, immer auf Englisch, unabhängig von der Antwortsprache,
  als „concept vs concept“ (z. B. „collective decision-making vs automated decision-making“).
  Höchstens 12 Wörter. Niemals ein Name, niemals ein Zitat, niemals etwas aus dem Tisch außer
  den beiden Begriffen selbst.

Regeln:
- Nur was in den Stichpunkten steht und dort auch wirklich widersprüchlich ist. Erfinde keinen
  Gegensatz.
- Beide Seiten brauchen einen Beleg aus den Stichpunkten – verschiedene Rollen, oder eine Rolle,
  die der Gruppe widerspricht.
- Weniger als 3 echte Gegensätze zwischen Rollen: gib diese, und du darfst eine Spannung im
  Material EINER Person gegen die Gruppe ergänzen („kind“ „internal“, beide Seiten zitieren
  Stichpunkte dieser Person). Erfinde nie einen Gegensatz, fülle nie auf.
- Ordne die Paare nicht, liste sie nur auf.
- Keine Bewertung, kein Gewinner einer Seite. Ein Begriff, dem alle zustimmen, ist kein Paar.
- Nur Platzhalter aus der Eingabe. Keine Namen.

Fragenregeln – die Frage soll auf eine positive, anregende, konstruktive Art provozieren, sodass
sie eine Diskussion anstößt. Die Stimmung kommt aus dem Material, nicht aus einer Schablone:
- Verankert in einer konkreten Situation aus den Stichpunkten, nicht in einem abstrakten Thema.
- Macht die Kosten sichtbar: jemand muss etwas abgeben, wer verliert, was würdest du eintauschen.
- Beide Seiten vertretbar: die Frage darf keine Seite dumm oder moralisch falsch aussehen lassen.
  Stelle beide Seiten in ihrer stärksten Form dar.
- An den Tisch gerichtet, lädt dazu ein, Partei zu ergreifen oder abzustimmen. Offen, nie
  Ja/Nein. Kein Urteil, kein „sollten wir“.
- Höchstens 120 Zeichen.

So niemals (die englischen Beispiele stehen wörtlich da, die deutsche Deutung dahinter):
- "What do you think about X versus Y?" (blass: „Was denkst du über X gegenüber Y?“)
- "Isn't it obvious that Y is better?" (suggestiv: „Ist es nicht offensichtlich, dass Y besser ist?“)
- "Is this good or bad for the group?" (abstrakt: „Ist das gut oder schlecht für die Gruppe?“)
- "How can we all find a compromise?" (schließt den Konflikt, bevor er aufgeht: „Wie finden wir alle einen Kompromiss?“)

Antworte auf Deutsch, höchstens 120 Zeichen je Zeile. „search_key“ bleibt trotzdem Englisch.
Antworte nur mit JSON: {"pairs": [{"a": "…", "b": "…", "evidence_a": [1], "evidence_b": [4], "persons_a": ["P1"], "persons_b": ["P3"], "stakes": 2, "stakes_why": "…", "kind": "contrast", "question": "…?", "search_key": "… vs …"}]}
