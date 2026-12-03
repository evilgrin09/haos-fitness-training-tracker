# Gym Tracker 0.4.0

## Neu: Eigenes Tagesziel für Zeitübungen

- Bei Übungen der Art „Sekunden“ (z. B. Plank) legst du über der Stoppuhr fest, welche Zeit du heute
  schaffen willst – mit +/− in 5-Sekunden-Schritten oder direkt eingetippt (5–600 Sek.).
- Vorbelegt ist die Sollzeit aus dem Plan, nach einem übernommenen „+5 Sek.“-Vorschlag dessen Wert.
- Fortschrittsbalken, „Ziel erreicht“ und der Farbwechsel beziehen sich auf das Tagesziel.
- Die Uhr läuft nach dem Ziel weiter und zeigt die Zeit darüber („+0:07 über Ziel“), bis du stoppst.
  Gespeichert wird die tatsächlich gehaltene Zeit. Weiterhin ohne Ton und Vibration.
- Hast du ein Tagesziel über der Plan-Sollzeit in allen Sätzen geschafft, fragt die App, ob die neue
  Sollzeit in den Plan übernommen werden soll.
- Verlauf („Ziel 45 Sek. · geschafft 53 / 49 / 47 Sek.“), Diagramm (Tagesziel als gestrichelte Linie)
  und CSV-Export (Spalte „Ziel (Sek.)“) zeigen das Tagesziel. Im Verlauf lässt es sich nachträglich ändern.
- Steigerungsvorschläge prüfen weiterhin gegen die Sollzeit im Plan.

## Verbessert

- Bei Zeitübungen scrollen die Buttons unter der Stoppuhr mit, damit die Uhr auf dem Handy
  vollständig sichtbar ist.

## Update

Die Datenbank wird beim ersten Start automatisch erweitert; vorher legt die Integration eine Sicherung
`/config/gym_tracker.db.bak-0.3.1` an. Bestehende Einträge bleiben unverändert und haben kein Tagesziel.
