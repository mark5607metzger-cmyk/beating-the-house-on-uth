# Kontext für Claude in VS Code

## Projekt

Exakte Analyse des Casinospiels Ultimate Texas Hold'em (UTH). Forschungsfrage: Ab wie vielen offenen Mitspielerhänden hat der Spieler bei perfekter Strategie einen positiven Erwartungswert? Details, Regeln, Methode und Stand stehen in `PROJEKTPLAN.md`. Diese Datei zuerst lesen.

## Stand

- Phase 1 (Evaluator) und Phase 2 (exakte Lösung ohne Zusatzinformation) sind fertig und validiert: Hausvorteil 2,1850 %, identisch mit dem Literaturwert.
- Phase 3 (offene Mitspielerkarten) ist fertig, der lange Lauf ist ausgewertet (2.500 bis 29.100 Verteilungen je n, 95-%-Intervall ±0,05 % für jedes n). Reale Tische (n ≤ 6) bleiben negativ, EV(6) = −0,88 %. Bei n = 8 bleibt ein Hausvorteil von 0,10 %, positiv wird das Spiel ab n = 9 (+0,37 %). Ergebnisse stehen in `PROJEKTPLAN.md`, Abschnitt 3.
- Phase 4 (spielbare Regeln) ist für n = 2 bis 6 fertig: Strategiekarte und Merkregel preflop (Zählgrenze: Kickerwert + tote höhere Karten − w × tote eigene Karten gegen eine Schwelle je hoher Karte), dazu Regeln für Flop und River. Flop für jedes n gleich: 2x mit zwei Paaren oder besser (nicht mit Drilling nur auf dem Board), verdecktem Paar außer 22, vier zum Flush mit verdeckter Zehn oder höher. River: 1x mit weniger als K lebenden Dealer-Outs, K = 21/19/18/17/16 für n = 2 bis 6 (ohne offene Karten 21).
- Ergebnis von Hand bei n = 6: Hausvorteil 1,45 % (SE 0,04, Kontrollstichprobe 2.500 Verteilungen; Simulation aus Phase 5: 1,438 %, SE 0,003) statt 2,37 % von Hand ohne offene Karten (exakt 2,374 %; Regeln des Wizard of Odds exakt 2,454 %). Mit der Karte und danach exakter Basis 1,33 %, volle Information 0,89 %. Tabellen und Parameter je n stehen in `PROJEKTPLAN.md`, Abschnitt 4, Phase 4.
- Phase 5 (Praxis) ist fertig: Simulator für ganze Runden (rund 8 Milliarden Hände), geprüft gegen die exakten Werte. Standardabweichung 4,94 Antes je Hand, Korrelation der Sitze 0,18. Bei 5 € Ante und 30 Runden je Stunde sind die offenen Karten am Sechsertisch von Hand 1,40 € je Stunde und Sitz wert, bei 136 € Streuung je Stunde. Es lohnt sich nicht. Tabellen in `PROJEKTPLAN.md`, Abschnitt 4, Phase 5.
- Verfeinerung ist fertig (`PROJEKTPLAN.md`, Abschnitt 4a): feine Flop-Regel (22 nur mit Drilling, unteres Paar auf einfarbigem Flop ohne eigene Karte der Farbe Check, Flush-Draw nach ungesehenen höheren Karten der Farbe, höchstens 3, mit Straßen-Draw 4), Preflop neu angepasst für das Weiterspiel nach Regeln, River unverändert. Von Hand ohne offene Karten exakt 2,338 %, mit offenen Karten bei n = 6 1,400 % (SE 0,003), 1,41 € je Stunde und Sitz wert. Englischer Abschlussbericht in `docs/report.md`.
- Alle Phasen sind fertig. Optional offen: Kicker und Straßen-Draws am Flop (Restverlust 0,049 %), n = 4 in Phase 3 vergrößern.

## Aufbau

- `src/eval.h`, `src/eval.c`: Hand-Evaluator für 5 bis 7 Karten. Karte = 4 * Rang + Farbe, Rang 0..12 für 2..A. Rückgabe 32 Bit, größer ist besser, Kategorie in den Bits ab 26.
- `src/uth_core.h`, `src/uth_core.c`: gemeinsamer Kern für Phase 2 und 3. `uth_payoff` ist die Auszahlungslogik, `uth_board_values` der Kernalgorithmus für ein Board auf dem vollen Deck (alle Hände einmal bewerten, sortieren, Inklusion-Exklusion), `uth_flop_values` summiert ihn über Turn und River. Wiederverwenden, nicht neu erfinden.
- `src/uth_baseline.c`: exakter Solver ohne Zusatzinformation, mit pthreads.
- `src/uth_collusion.c`: Solver mit offenen Mitspielerkarten. Monte Carlo nur über die 2n Spielerkarten, der Rest wird je Verteilung exakt enumeriert. Die Entscheidungen der Basisstrategie (River, Flop, Preflop) kommen aus Tabellen, die beim Start mit dem Kern gebaut werden (etwa 10 Sekunden, 431 MB RAM). Modi: `test` (n = 1 gegen Phase 2), `check` (eine Verteilung gegen naive Enumeration, optional mit Regeldatei), `run` (mit Regeldatei als letztem Argument zusätzlich die Spalten `ev_check_wiz`, `ev_check_bw`, `ev_check_regel`), `hist` (Histogramme je Merkmalszelle für die Suche nach Flop- und River-Regeln, nicht fortsetzbar), `regeltest` (Regeln ohne Information für n = 1 exakt), `sim` (Phase 5: ganze Runden ausspielen, reines Monte Carlo, für Streuung, Zusammenhang der Sitze und Ergebnisverteilung; Arbeitspakete hängen nur von Startwert, n und Paketnummer ab, das Ergebnis also nicht von der Threadzahl; bis zu zwei Regel- und Preflop-Dateien, die zweiten für die Strategien `fein_*`, mit `fit` zusätzlich Anpassungssummen je Preflop- und River-Zelle), `flopdump` (alle Flop-Situationen eines Spielers mit exakten Werten, für die Verfeinerung). Regeldateien mit der Zeile `FLOPFEIN k0 k1` schalten die feine Flop-Regel ein (`flop_fein`).
- `tests/test_eval.c`: Tests des Evaluators.
- `results/`: Ergebnisdateien (CSV). `collusion_nNN.csv` hat eine Zeile je Spielerhand, `collusion_summary.csv` die Zusammenfassung je n.
- `analysis/auswertung.py`: Auswertung und Grafiken (SVG), nur Standardbibliothek, weil numpy und matplotlib hier nicht installiert sind.
- `analysis/phase4_preflop.py`: Preflop-Regeln aus `results/phase4_nNN.csv` (Regelsuche, Startwert 1) ableiten und auf `results/phase4_test_nNN.csv` (Kontrolle, Startwert 2) bewerten.
- `analysis/phase4_verdichten.py`: die Regeln je Startklasse auf kurze Formen verdichten (Grenztabelle je Reihe, Zählgrenze, Verschiebungsregel) und auf der Kontrolle bewerten. Importiert `phase4_preflop.py`.
- `analysis/phase4_flop_river.py`: Flop- und River-Regeln aus `results/hist_flop_nNN.csv` und `results/hist_river_nNN.csv` ableiten (Modus `river` nach Durchgang 1, `alles` nach Durchgang 2), schreibt die Regeldateien `results/regeln_spiel_nNN.txt`.
- `analysis/phase4_komplett.py`: komplette spielbare Strategie (Karte oder Merkregel preflop, Regeln danach) auf der Kontrolle bewerten, schreibt `results/phase4_komplett_summary.csv`. Liest die exakten Werte aus `results/regeltest_n01.txt` und `results/regeltest_wizard_n01.txt`.
- `analysis/phase5_praxis.py`: Praxisbewertung aus `results/phase5_sim_nNN.csv` und `results/phase5_hist_nNN.csv` (Euro je Stunde, Streuung, Sitzungen, hypothetische positive Tische), Grafiken `analysis/phase5_kosten.svg` und `analysis/phase5_sitzung.svg`. Modus `tabellen` schreibt die Preflop-Tabellen `results/regeln_preflop_nNN.txt` für den Simulator. Annahmen (Ante 5 €, 60 − 5 n Runden je Stunde) stehen oben in der Datei.
- `analysis/verfeinerung.py`: Verfeinerung nach Phase 5. Modus `flop` (feine Flop-Regel exakt aus `results/fein/n01_flop.csv`, schreibt `results/regeln_fein_nNN.txt`), Modus `preflop` (Karte und Merkregel aus `results/fein/anpassung_fit_nNN.csv` neu anpassen, schreibt `results/verfeinerung_grenzen_nNN.csv`, `results/verfeinerung_merkregel.csv`, `results/regeln_preflop_fein_nNN.txt`).
- `analysis/strategiekarte.py`: endgültige Strategiekarten der verfeinerten Strategie, deutsch (`analysis/strategiekarte_fein_nNN.svg`) und englisch (`docs/img/strategy_card_N_players.svg`) aus einer Zeichenfunktion, mit Flop- und River-Regeln in Worten.
- `docs/readme_figures.py`, `docs/export_png.py`: Grafiken für das README (englisch) und ihre PNG-Fassungen (nur macOS). `docs/report.md`: englischer Abschlussbericht.
- `analysis/phase4_grafiken.py`: Strategiekarten `analysis/strategiekarte_nNN.svg` und `analysis/hausvorteil_regeln.svg`. Liest nur die kleinen Ergebnisdateien, nicht die Rohdaten.

## Befehle

- `sh build.sh test`: baut alles und startet die Evaluator-Tests, etwa 2 Sekunden.
- `sh build.sh run`: Basis-Solver, etwa 30 Sekunden, schreibt `results/baseline_preflop.csv`. Threads per `THREADS=8`.
- `sh build.sh test3`: Phase-3-Tests, etwa 1 Minute (n = 1 für 13 Startklassen exakt gegen Phase 2, dazu n = 6 und n = 10 gegen naive Enumeration). `sh build.sh test3full`: alle 169 Klassen, einige Minuten.
- `sh build.sh collusion N ANZAHL`: ANZAHL weitere Verteilungen mit N Spielern rechnen. `sh build.sh collusion N =ZIEL`: auffüllen, bis ZIEL Verteilungen vorhanden sind. Bereits gerechnete Verteilungen werden übersprungen, Läufe lassen sich also abbrechen und fortsetzen.
- `sh build.sh auswertung`: Tabelle, `results/collusion_summary.csv` und Grafiken neu erzeugen.
- `sh build.sh phase4`: alles für Phase 4 und n = 2 bis 6 (etwa 9 Stunden): Suchdaten (fortsetzbar), dann `phase4spiel`, dann die Kontrollstichprobe mit den Regeldateien, dann `regeln`.
- `sh build.sh phase4spiel`: Flop- und River-Regeln suchen (zwei Histogrammdurchgänge, etwa 3 Stunden, nicht fortsetzbar), schreibt `results/regeln_spiel_nNN.txt`.
- `REGELDATEI=results/regeln_spiel_n06.txt sh build.sh regeltest`: Regeln ohne Information für einen Spieler exakt bewerten (etwa 3 Minuten auf 12 Kernen), ohne `REGELDATEI` die Regeln des Wizard of Odds.
- `sh build.sh regeln`: Regelauswertung, Verdichtung, komplette Strategie und Grafiken (etwa eine Minute).
- `sh build.sh verfeinerung`: feine Flop-Regel (flopdump, etwa 6 Minuten), exakter Regeltest, Anpassungsläufe im Simulator (Startwert 11, etwa 10 Minuten) und neue Preflop-Grenzen. Danach `sh build.sh phase5` für die Bewertung.
- `sh build.sh phase5`: Runden für n = 1 bis 12 ausspielen (etwa 15 Minuten auf 12 Kernen), danach die Praxisauswertung. `sh build.sh praxis`: nur die Auswertung (etwa eine Minute), `ANTE_EUR=10` ändert die Ante.

## Regeln für die Arbeit

- Sprache mit dem Nutzer: Deutsch. Kommentare im Code: Deutsch, ohne Umlaute.
- Exakt rechnen, wo es geht. Summen ganzzahlig in halben Antes halten (Flush zahlt 3:2), erst am Ende in Gleitkomma umrechnen.
- Jede neue Komponente gegen bekannte Werte testen, bevor lange Läufe starten. Pflichttest für Phase 3: n = 1 reproduziert −0,021850 und liefert Informationsgewinn null. Pflichttest für den Simulator: `phase5_praxis.py` meldet „GEGENPROBEN BESTANDEN".
- Keine Farbsymmetrie in Phase 3 annehmen: tote Karten brechen sie.
- Portabel bleiben (macOS clang und Linux gcc): pthreads statt OpenMP, kein `-march=native` in `build.sh`.
- Ergebnisse immer mit Stichprobengröße und Standardfehler ausgeben.
- Regeln in Phase 4 nur auf den Suchdaten (Startwert 1) anpassen und nur auf der Kontrollstichprobe (Startwert 2) bewerten.
- Die Rohdaten je Hand (`results/collusion_n*.csv`, `results/phase4*_n*.csv`) und die Histogramme (`results/hist_*_n*.csv`) sind nicht versioniert (über 100 MB, exakt reproduzierbar).
- Die Kontrollstichprobe hängt an den Regeldateien: Nach einem neuen `phase4spiel` müssen `results/phase4_test_n*.csv` neu gerechnet werden. `phase4_komplett.py` prüft das über den exakten Wert aus dem Regeltest.
- `build.sh` baut vor jedem Ziel die Programme neu. Nicht aufrufen, solange ein Lauf mit `bin/uth_collusion` aktiv ist.
- Stichprobeneinheit in Phase 3 ist die Verteilung, nicht die einzelne Hand: Die n Hände einer Verteilung teilen sich die toten Karten und sind korreliert.
- Nach Änderungen am Kern: `sh build.sh run` muss `results/baseline_preflop.csv` byte-identisch reproduzieren, danach `sh build.sh test3`.
