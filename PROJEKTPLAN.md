# Beating the House on Ultimate Texas Hold'em – Projektplan

Stand: 5. Dezember 2026

## 1. Forschungsfrage

**Ab wie vielen Spielern am Tisch, deren Karten man sieht, hat Ultimate Texas Hold'em (UTH) bei perfekter Strategie einen positiven Erwartungswert für den Spieler?**

Teilfragen:

1. Wie hoch ist der Erwartungswert EV(n) bei n offenen Spielerhänden (n = 1 heißt: nur die eigene)?
2. Wie ändert sich die optimale Strategie, also welche Abweichungen von der Basisstrategie lohnen sich?
3. Wie viel davon ist am Tisch von einem Menschen umsetzbar?
4. Lohnt es sich praktisch (Euro pro Stunde, Varianz, Bankroll)?

## 2. Regeln, wie sie im Code umgesetzt sind

- Ante und Blind sind gleich hoch (je 1 Einheit). Der Spieler bekommt zwei Karten.
- Genau eine Play-Wette pro Hand: 4x preflop (3x ist erlaubt, aber nie besser), 2x am Flop oder 1x am River. Wer am River nicht setzt, foldet und verliert Ante und Blind.
- Der Dealer qualifiziert sich mit einem Paar oder besser. Ohne Qualifikation ist die Ante ein Push; Play und Blind werden normal abgerechnet.
- Die Blind zahlt nur bei einem Sieg mit Straße oder besser, sonst ist sie bei einem Sieg ein Push:

| Hand | Blind zahlt |
|---|---|
| Royal Flush | 500:1 |
| Straight Flush | 50:1 |
| Vierling | 10:1 |
| Full House | 3:1 |
| Flush | 3:2 |
| Straße | 1:1 |

- Bei Gleichstand sind alle Wetten ein Push.
- Die Trips-Nebenwette wird nicht untersucht: Sie wird vor dem Austeilen gesetzt, Zusatzinformation hilft dort nicht.

## 3. Stand: Was fertig ist

| Phase | Inhalt | Status |
|---|---|---|
| 1 | Hand-Evaluator in C, getestet gegen alle 5- und 7-Karten-Hände | fertig |
| 2 | Exakte Lösung ohne Zusatzinformation | fertig |
| 3 | Lösung mit offenen Mitspielerkarten, EV(n) | fertig |
| 4 | Abweichungen als spielbare Regeln | begonnen: Preflop-Regeln für n = 6 |
| 5 | Praxisbewertung: Euro pro Stunde, Varianz, Ruinrisiko | offen |

### Ergebnis Phase 2 (exakt, kein Monte Carlo)

| Größe | Wert | Literatur |
|---|---|---|
| Erwartungswert je Hand | −0,021850 Antes | −0,02185 |
| Hausvorteil auf die Ante | 2,1850 % | 2,185 % |
| Durchschnittlicher Gesamteinsatz | 4,1522 Antes | 4,15 |
| Element of Risk | 0,5262 % | 0,53 % |

Häufigkeiten bei optimalem Spiel: 4x preflop 37,71 %, 2x am Flop 21,28 %, 1x am River 21,82 %, Fold 19,19 %.

Die berechnete Preflop-Strategie stimmt mit der bekannten Basisstrategie überein: 4x mit jedem Ass, K2s+, K5o+, Q6s+, Q8o+, J8s+, JTo und Paaren ab 33. Die Tabelle mit den Erwartungswerten aller 169 Starthände liegt in `results/baseline_preflop.csv`.

Damit ist die Engine validiert: Auszahlungslogik, Dealer-Qualifikation und Evaluator liefern die Literaturwerte auf vier Nachkommastellen.

### Ergebnis Phase 3 (Stand 5. Dezember 2026, nach dem Nachtlauf)

n ist die Zahl der Spieler am Tisch, deren Karten offen liegen, die eigene Hand eingeschlossen. Jeder Spieler kennt also 2(n − 1) Karten zusätzlich zur eigenen Hand. Alle Werte in Prozent der Ante; Stichprobeneinheit ist die Verteilung der 2n Spielerkarten, der Rest ist je Verteilung exakt enumeriert.

| n | Zusätzliche Karten | Verteilungen | Gewinn durch Information | EV(n) | 95-%-Intervall |
|---|---|---|---|---|---|
| 1 | 0 | exakt | 0 | −2,185 % | exakt |
| 2 | 2 | 800 | +0,17 % (SE 0,027) | −2,01 % | −2,06 bis −1,96 % |
| 3 | 4 | 1.900 | +0,46 % (SE 0,034) | −1,72 % | −1,79 bis −1,65 % |
| 4 | 6 | 2.900 | +0,61 % (SE 0,027) | −1,58 % | −1,63 bis −1,52 % |
| 5 | 8 | 5.200 | +0,98 % (SE 0,027) | −1,21 % | −1,26 bis −1,15 % |
| 6 | 10 | 7.600 | +1,30 % (SE 0,025) | −0,88 % | −0,93 bis −0,83 % |
| 7 | 12 | 10.300 | +1,67 % (SE 0,024) | −0,52 % | −0,57 bis −0,47 % |
| 8 | 14 | 11.000 | +2,09 % (SE 0,026) | −0,10 % | −0,15 bis −0,05 % |
| 9 | 16 | 15.000 | +2,56 % (SE 0,024) | +0,37 % | +0,33 bis +0,42 % |
| 10 | 18 | 17.100 | +3,16 % (SE 0,026) | +0,97 % | +0,92 bis +1,02 % |
| 11 | 20 | 22.400 | +3,81 % (SE 0,025) | +1,62 % | +1,57 bis +1,67 % |
| 12 | 22 | 29.100 | +4,52 % (SE 0,025) | +2,33 % | +2,29 bis +2,38 % |

Antwort auf die Forschungsfrage:

- **Das Spiel wird ab n = 9 positiv**, also wenn man neben der eigenen Hand 16 weitere Spielerkarten sieht. Bei n = 8 bleibt ein kleiner Hausvorteil von 0,10 %, das Intervall liegt ganz unter null.
- **Reale Tische (n ≤ 6) bleiben negativ.** Bei sechs Spielern mit perfektem Spiel und vollständig offenen Karten sinkt der Hausvorteil von 2,185 % auf 0,88 %, also um rund 60 %.
- **Der Gewinn entsteht fast nur preflop.** Über alle n stammen 81 bis 86 % des Gewinns aus der Preflop-Entscheidung (4x oder Check), 10 bis 14 % vom River und 4 bis 5 % vom Flop. Bei n = 6 weicht die Preflop-Entscheidung in 9 % der Hände von der Basisstrategie ab, bei n = 12 in 16 %.

Tabelle je n: `results/collusion_summary.csv`. Rohdaten je Spielerhand: `results/collusion_nNN.csv`. Grafiken: `analysis/ev_kurve.svg` und `analysis/gewinn_nach_strasse.svg`.

Das Ziel von ±0,05 % ist für n = 2 und n = 4 bis 12 erreicht (halbe Intervallbreite 0,047 bis 0,054 %). Bei n = 3 sind es ±0,067 %, weil die Streuung dort im langen Lauf größer ausfiel als im Pilotlauf; `sh build.sh collusion 3 =3400` schließt die Lücke in etwa 15 Minuten.

## 4. Methode

### Warum exakt statt Monte Carlo

Die Standardabweichung einer UTH-Hand liegt bei rund 5 Antes, die gesuchten Effekte bei Zehntelprozenten. Reines Auswürfeln bräuchte Hunderte Millionen Hände, und für jede müsste die optimale Entscheidung erst berechnet werden.

### Kernalgorithmus (in `src/uth_baseline.c`)

Für ein festes Board aus fünf Karten werden alle Zwei-Karten-Hände der Restkarten einmal bewertet und nach Stärke sortiert. Daraus folgt für jede Spielerhand per Inklusion-Exklusion, gegen wie viele Dealerhände sie gewinnt, teilt oder verliert, ohne jede Paarung einzeln zu vergleichen. Rückwärts durch den Baum:

1. **River:** EV(1x) gegen Fold (−2).
2. **Flop:** Summe über Turn und River von EV(2x) gegen Summe der River-Werte.
3. **Preflop:** Summe über alle Boards von EV(4x) gegen Summe der Flop-Werte.

Alle Summen sind ganzzahlig (in halben Antes), das Ergebnis ist also exakt. Farbsymmetrie reduziert 22.100 Flops auf 1.755. Laufzeit: etwa 30 Sekunden auf zwei Kernen.

### Phase 3: Mitspielerkarten

**Informationsmodell:** n Spieler sitzen am Tisch, alle sehen alle 2n Spielerkarten. Jeder kennt damit 2(n−1) tote Karten zusätzlich zur eigenen Hand. Der Dealer zieht aus 52 − 2n Karten.

**Vorgehen:** Die 2n Spielerkarten werden zufällig gezogen (Monte Carlo nur über diese Ebene). Für jede Verteilung wird der Rest exakt enumeriert, mit demselben Algorithmus wie oben auf dem verkleinerten Deck:

| n | Bekannte Karten | Boards je Verteilung | Dealerhände je Board |
|---|---|---|---|
| 1 | 2 | 2.118.760 | 990 |
| 2 | 4 | 1.712.304 | 903 |
| 4 | 8 | 1.086.008 | 741 |
| 6 | 12 | 658.008 | 595 |
| 8 | 16 | 376.992 | 465 |
| 10 | 20 | 201.376 | 351 |

Ein Durchlauf bewertet alle n Spieler gleichzeitig, weil sie dieselben Dealerhände sehen. Gemessene Kosten je Verteilung und Kern: 9 Sekunden bei n = 2, 2,7 Sekunden bei n = 6, 0,2 Sekunden bei n = 12.

**Umsetzung (`src/uth_collusion.c`):**

- Jedes Board wird einmal besucht. Bewertet werden nur die Dealerhände aus lebenden Karten; weil keine davon eine Spielerkarte enthält, genügt je Spieler einfaches Zählen (kleiner, gleich, größer).
- Jedes Board gehört zu 10 Flops (jede Dreier-Teilmenge). Die River-Werte werden in Akkumulatoren je Spieler und Flop gestreut; daraus folgen Flop- und Preflop-Entscheidung.
- Die Entscheidungen der Basisstrategie hängen nicht von den toten Karten ab. Sie werden beim Start einmal auf dem vollen Deck gebaut (River für alle 2.598.960 Boards, Flop für alle 22.100 Flops, Preflop für die 169 Klassen; etwa 10 Sekunden, 431 MB). Abgerechnet wird immer gegen die wahren Dealerhände.
- Der Kern aus Phase 2 liegt dafür in `src/uth_core.c` und wird von beiden Solvern benutzt.

**Tests:**

- n = 1 über alle 169 Startklassen: 4x- und Check-Wert stimmen ganzzahlig mit Phase 2 überein, der Gewinn ist exakt null, der Erwartungswert ist −0,021850.
- n = 2, 3, 6, 10 und 16: je eine Verteilung gegen eine naive Enumeration (jede Paarung einzeln nach den Regeln abgerechnet), alle Werte ganzzahlig identisch.
- Kontrolle „Basisstrategie auf der Stichprobe": Ihr Mittelwert muss −0,021850 sein. Nach dem Nachtlauf liegt er bei allen elf n höchstens 1,4 Standardfehler daneben. Die Abweichung von 2,8 Standardfehlern bei n = 2 im Hauptlauf (300 Verteilungen) war Zufall.

**Varianzreduktion (wichtig):** Gemessen wird nicht EV direkt, sondern der Gewinn durch Information:

    Gewinn(Verteilung) = EV bei optimalem Spiel mit Information − EV der Basisstrategie auf derselben Verteilung

Dieser Gewinn ist nie negativ und meistens klein, hat also eine viel kleinere Varianz als der Erwartungswert selbst (Streuung je Verteilung 0,007 bis 0,044 Antes statt 0,3 bis 0,5). Der Mittelwert der Basisstrategie über alle Verteilungen ist exakt bekannt (−0,021850). Damit gilt:

    EV(n) = −0,021850 + Mittelwert des Gewinns

Dafür muss der Solver in jedem Entscheidungspunkt auch die Entscheidung der Basisstrategie kennen. Am River und Flop lässt sie sich mit dem Algorithmus aus Phase 2 nachrechnen, preflop steht sie in der Tabelle.

**Auswertung:** Kurve EV(n) für n = 1 bis 6 (reale Tische) und darüber hinaus bis etwa n = 12 (hypothetisch), mit Konfidenzintervallen. So ergibt sich der Break-even-Punkt auch dann, wenn er jenseits realer Tische liegt.

### Phase 4: Abweichungen

Jeder Entscheidungspunkt, in dem die informierte Entscheidung von der Basisstrategie abweicht, wird protokolliert: Hand, Board, tote Karten, EV-Differenz. Daraus:

- Wert der Information getrennt nach Preflop, Flop und River.
- Einfache Regeln, etwa "K5o nur 4x, wenn kein König tot ist" oder "am River callen, wenn mindestens k Dealer-Outs tot sind".
- Für jede Regelmenge: Anteil des theoretischen Gewinns, den sie einfängt.

**Teil 1, Preflop (begonnen, Stand 5. Dezember 2026).** Preflop entstehen rund 82 % des Gewinns, deshalb zuerst.

- *Daten:* Der Solver schreibt je Hand zusätzlich die exakten Werte für 4x und für Check (`ev_4x`, `ev_check_base`, `ev_check_river`, `ev_check_inf`). Damit ist jede Preflop-Regel exakt bewertbar, auch dort, wo sie falsch abweicht. Dateien: `results/phase4_nNN.csv` (Regelsuche, Startwert 1, dieselben Verteilungen wie Phase 3) und `results/phase4_test_nNN.csv` (Kontrollstichprobe, Startwert 2). Die Schwellen werden nur auf der ersten angepasst und nur auf der zweiten bewertet.
- *Bewertung:* Eine Preflop-Regel entscheidet 4x oder Check, danach wird nach Basisstrategie gespielt. Maßstäbe sind die perfekte Preflop-Entscheidung (danach Basis) und die volle Information auf allen Straßen.
- *Auswertung:* `analysis/phase4_preflop.py` (`sh build.sh regeln`), Ergebnis in `results/phase4_preflop_summary.csv`, Regelliste je Startklasse in `results/phase4_regeln_nNN.csv`.

Ergebnis für den vollen Tisch (n = 6, 7.600 Verteilungen zur Regelsuche, 2.500 zur Kontrolle), Gewinn gegenüber der Basisstrategie in Prozent der Ante auf der Kontrollstichprobe:

| Regel | Gewinn (SE) | Anteil am Preflop-Maximum | Anteil an voller Information | EV damit |
|---|---|---|---|---|
| Basisstrategie | 0 | 0 % | 0 % | −2,19 % |
| Outs-Schwelle je Startklasse | +0,86 % (0,04) | 81 % | 66 % | −1,32 % |
| Zählregel je Startklasse | +0,92 % (0,04) | 86 % | 71 % | −1,27 % |
| Perfekte Preflop-Entscheidung, danach Basis | +1,07 % (0,04) | 100 % | 82 % | −1,12 % |
| Volle Information auf allen Straßen | +1,30 % (0,04) | | 100 % | −0,88 % |

- **Was zählt:** Eine tote Karte der eigenen Ränge senkt den Wert von 4x gegenüber Check um etwa 0,18 Antes. Eine tote höhere Karte hebt ihn um etwa 0,05. Tote niedrigere Karten sind praktisch egal (−0,003).
- **Outs-Schwelle:** „4x genau dann, wenn höchstens k Karten der eigenen Ränge tot sind", mit einem k je Startklasse. Beispiele: K5o, K6o, Q8o, Q9o, JTo (Basis 4x) nur bei höchstens einer toten eigenen Karte; K4o und J9o (Basis Check) werden bei höchstens einer toten eigenen Karte zu 4x; Q7o, J8o, K3o und 22 nur, wenn keine tot ist; 33 nur, wenn keine Drei tot ist.
- **Zählregel:** Punkte = −4 je toter Karte der eigenen Ränge, +1 je toter höherer Karte; 4x ab einer Schwelle je Startklasse. Sie bringt gegenüber der Outs-Schwelle nur wenig (+0,06 Prozentpunkte).
- **Umfang:** 81 der 169 Startklassen bekommen eine Regel. Die 10 wichtigsten liefern 52 % des Ertrags, die 20 wichtigsten 73 %, die 30 wichtigsten 87 %.
- **Überanpassung:** gering. Der Gewinn der Outs-Schwelle fällt von 0,89 % auf den Suchdaten auf 0,86 % auf der Kontrollstichprobe.
- **Vergleich mit Stephen How** (Wert von 4x gegenüber Check ohne tote eigene Karte, sechs Spieler): Q8o +23,0 % (er: +26 %), K4o +16,4 % (er: +18 %), 22 +3,8 % (er: +4,7 %). Die Größenordnung stimmt; unsere Werte liegen 1 bis 3 Prozentpunkte darunter. Die Ursache ist offen, weil sein Artikel die Methode nicht beschreibt.

**Noch offen in Phase 4:**

- Preflop-Regeln für n = 2 bis 5 (`sh build.sh phase4`, etwa 2 Stunden Rechenzeit).
- Verdichtung auf eine merkbare Form: wenige Regeln statt 81 Schwellen, mit dem Preis in Prozentpunkten.
- Flop- und River-Regeln (zusammen rund 18 % des Gewinns). Dafür muss der Solver Abweichungen je Board protokollieren; das ist noch nicht gebaut.

### Phase 5: Praxis

- Erwartungswert in Euro pro Stunde bei realistischer Handzahl und Einsatzhöhe.
- Standardabweichung, nötige Bankroll, Ruinwahrscheinlichkeit.
- Einschränkung: Karten zeigen oder absprechen ist nach den Hausregeln der meisten Casinos verboten.

## 5. Erwartung und offene Punkte

- **Hypothese bestätigt:** Bei n ≤ 6 bleibt das Spiel negativ (siehe Ergebnis Phase 3). Positiv wird es erst ab n = 9, also jenseits realer Tische.
- **Hinweis zur Streuung:** Der Gewinn je Verteilung ist schief verteilt (meist klein, selten groß). Standardfehler aus wenigen hundert Verteilungen sind deshalb eher zu klein; bei n = 3 hat sich der Schätzwert zwischen 500 und 1.900 Verteilungen um 2,5 der damaligen Standardfehler verschoben.
- **Vorarbeit:** Stephen How, "Practical Collusion for Ultimate Texas Hold'em" (discountgambling.net, 15. Januar 2010). Der Artikel nennt keinen berechneten Gesamtwert, nur Werte für einzelne Entscheidungen und in einem Kommentar die grobe Schätzung, perfekte Information für zwei bis sechs Spieler halbiere den Hausvorteil. Unser Wert für n = 6 (Reduktion um rund 60 %) passt in der Größenordnung dazu. Ein Vergleich der Einzelwerte (etwa K4o preflop) steht noch aus.
- **Stichprobengröße:** Für ein 95-%-Intervall von ±0,05 % der Ante sind je nach n zwischen 900 (n = 2) und 29.000 (n = 12) Verteilungen nötig, zusammen etwa 3 Stunden Rechenzeit auf 12 Kernen. Die Zielgrößen stehen in `build.sh` (`sh build.sh nacht`); der Lauf ist am 4. und 5. Dezember 2026 gelaufen.
- **Offen:** Die Zerlegung des Gewinns nach Preflop, Flop und River läuft über Hybridstrategien und ist deshalb von der Reihenfolge abhängig; sie ist als Größenordnung zu lesen.

## 6. Nächste Schritte (in VS Code)

1. Optional: n = 3 auf das Genauigkeitsziel bringen (`THREADS=12 sh build.sh collusion 3 =3400`, danach `sh build.sh auswertung`).
2. Phase 4 fortsetzen: Daten für n = 2 bis 5 rechnen (`THREADS=12 sh build.sh phase4`), dann die Preflop-Regeln auf eine merkbare Form verdichten, danach Flop und River.
3. Einzelwerte mit Stephen How auch für 2 bis 5 Spieler vergleichen (für 6 Spieler erledigt, siehe Phase 4).
4. Phase 5: Praxisbewertung für n ≤ 6.
