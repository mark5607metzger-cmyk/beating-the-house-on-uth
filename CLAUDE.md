# Kontext für Claude in VS Code

## Projekt

Exakte Analyse des Casinospiels Ultimate Texas Hold'em (UTH). Forschungsfrage: Ab wie vielen offenen Mitspielerhänden hat der Spieler bei perfekter Strategie einen positiven Erwartungswert? Details, Regeln, Methode und Stand stehen in `PROJEKTPLAN.md`. Diese Datei zuerst lesen.

## Stand

- Phase 1 (Evaluator) und Phase 2 (exakte Lösung ohne Zusatzinformation) sind fertig und validiert: Hausvorteil 2,1850 %, identisch mit dem Literaturwert.
- Phase 3 (offene Mitspielerkarten) ist fertig, der lange Lauf ist ausgewertet (800 bis 29.100 Verteilungen je n, 95-%-Intervall etwa ±0,05 %, bei n = 3 ±0,07 %). Reale Tische (n ≤ 6) bleiben negativ, EV(6) = −0,88 %. Bei n = 8 bleibt ein Hausvorteil von 0,10 %, positiv wird das Spiel ab n = 9 (+0,37 %). Ergebnisse stehen in `PROJEKTPLAN.md`, Abschnitt 3.
- Phase 4 (spielbare Regeln) ist begonnen: Preflop-Regeln für n = 6. Die Outs-Schwelle je Startklasse („4x nur bei höchstens k toten Karten der eigenen Ränge") bringt +0,86 % der Ante und fängt 66 % des Informationsgewinns ein. Details in `PROJEKTPLAN.md`, Abschnitt 4, Phase 4.
- Nächste Aufgaben: Phase-4-Daten für n = 2 bis 5 (`sh build.sh phase4`), Preflop-Regeln verdichten, danach Flop- und River-Regeln.

## Aufbau

- `src/eval.h`, `src/eval.c`: Hand-Evaluator für 5 bis 7 Karten. Karte = 4 * Rang + Farbe, Rang 0..12 für 2..A. Rückgabe 32 Bit, größer ist besser, Kategorie in den Bits ab 26.
- `src/uth_core.h`, `src/uth_core.c`: gemeinsamer Kern für Phase 2 und 3. `uth_payoff` ist die Auszahlungslogik, `uth_board_values` der Kernalgorithmus für ein Board auf dem vollen Deck (alle Hände einmal bewerten, sortieren, Inklusion-Exklusion), `uth_flop_values` summiert ihn über Turn und River. Wiederverwenden, nicht neu erfinden.
- `src/uth_baseline.c`: exakter Solver ohne Zusatzinformation, mit pthreads.
- `src/uth_collusion.c`: Solver mit offenen Mitspielerkarten. Monte Carlo nur über die 2n Spielerkarten, der Rest wird je Verteilung exakt enumeriert. Die Entscheidungen der Basisstrategie (River, Flop, Preflop) kommen aus Tabellen, die beim Start mit dem Kern gebaut werden (etwa 10 Sekunden, 431 MB RAM). Modi: `test` (n = 1 gegen Phase 2), `check` (eine Verteilung gegen naive Enumeration), `run`.
- `tests/test_eval.c`: Tests des Evaluators.
- `results/`: Ergebnisdateien (CSV). `collusion_nNN.csv` hat eine Zeile je Spielerhand, `collusion_summary.csv` die Zusammenfassung je n.
- `analysis/auswertung.py`: Auswertung und Grafiken (SVG), nur Standardbibliothek, weil numpy und matplotlib hier nicht installiert sind.
- `analysis/phase4_preflop.py`: Preflop-Regeln aus `results/phase4_nNN.csv` (Regelsuche, Startwert 1) ableiten und auf `results/phase4_test_nNN.csv` (Kontrolle, Startwert 2) bewerten.

## Befehle

- `sh build.sh test`: baut alles und startet die Evaluator-Tests, etwa 2 Sekunden.
- `sh build.sh run`: Basis-Solver, etwa 30 Sekunden, schreibt `results/baseline_preflop.csv`. Threads per `THREADS=8`.
- `sh build.sh test3`: Phase-3-Tests, etwa 1 Minute (n = 1 für 13 Startklassen exakt gegen Phase 2, dazu n = 6 und n = 10 gegen naive Enumeration). `sh build.sh test3full`: alle 169 Klassen, einige Minuten.
- `sh build.sh collusion N ANZAHL`: ANZAHL weitere Verteilungen mit N Spielern rechnen. `sh build.sh collusion N =ZIEL`: auffüllen, bis ZIEL Verteilungen vorhanden sind. Bereits gerechnete Verteilungen werden übersprungen, Läufe lassen sich also abbrechen und fortsetzen.
- `sh build.sh auswertung`: Tabelle, `results/collusion_summary.csv` und Grafiken neu erzeugen.
- `sh build.sh phase4`: Phase-4-Daten für n = 2 bis 6 rechnen (fortsetzbar, etwa 2,5 Stunden), danach Regelauswertung. `sh build.sh regeln`: nur die Regelauswertung.

## Regeln für die Arbeit

- Sprache mit dem Nutzer: Deutsch. Kommentare im Code: Deutsch, ohne Umlaute.
- Exakt rechnen, wo es geht. Summen ganzzahlig in halben Antes halten (Flush zahlt 3:2), erst am Ende in Gleitkomma umrechnen.
- Jede neue Komponente gegen bekannte Werte testen, bevor lange Läufe starten. Pflichttest für Phase 3: n = 1 reproduziert −0,021850 und liefert Informationsgewinn null.
- Keine Farbsymmetrie in Phase 3 annehmen: tote Karten brechen sie.
- Portabel bleiben (macOS clang und Linux gcc): pthreads statt OpenMP, kein `-march=native` in `build.sh`.
- Ergebnisse immer mit Stichprobengröße und Standardfehler ausgeben.
- Regeln in Phase 4 nur auf den Suchdaten (Startwert 1) anpassen und nur auf der Kontrollstichprobe (Startwert 2) bewerten.
- Die Rohdaten je Hand (`results/collusion_n*.csv`, `results/phase4*_n*.csv`) sind nicht versioniert (über 100 MB, exakt reproduzierbar).
- Stichprobeneinheit in Phase 3 ist die Verteilung, nicht die einzelne Hand: Die n Hände einer Verteilung teilen sich die toten Karten und sind korreliert.
- Nach Änderungen am Kern: `sh build.sh run` muss `results/baseline_preflop.csv` byte-identisch reproduzieren, danach `sh build.sh test3`.
