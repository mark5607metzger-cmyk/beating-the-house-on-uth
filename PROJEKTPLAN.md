# Beating the House on Ultimate Texas Hold'em – Projektplan

Stand: 6. Dezember 2026 (Verfeinerung und Abschlussbericht am selben Tag)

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
| 4 | Abweichungen als spielbare Regeln | fertig für n = 2 bis 6: Preflop-Karte, Merkregel, Flop- und River-Regeln |
| 5 | Praxisbewertung: Euro pro Stunde, Varianz, Ruinrisiko | fertig |
| – | Verfeinerung: feinere Flop-Regel, Preflop-Grenzen für das Weiterspiel nach Regeln, Abschlussbericht | fertig |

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

### Ergebnis Phase 3 (Stand 6. Dezember 2026, nach dem Nachtlauf und der Aufstockung für n = 2 und 3)

n ist die Zahl der Spieler am Tisch, deren Karten offen liegen, die eigene Hand eingeschlossen. Jeder Spieler kennt also 2(n − 1) Karten zusätzlich zur eigenen Hand. Alle Werte in Prozent der Ante; Stichprobeneinheit ist die Verteilung der 2n Spielerkarten, der Rest ist je Verteilung exakt enumeriert.

| n | Zusätzliche Karten | Verteilungen | Gewinn durch Information | EV(n) | 95-%-Intervall |
|---|---|---|---|---|---|
| 1 | 0 | exakt | 0 | −2,185 % | exakt |
| 2 | 2 | 2.500 | +0,21 % (SE 0,024) | −1,97 % | −2,02 bis −1,93 % |
| 3 | 4 | 3.500 | +0,44 % (SE 0,023) | −1,74 % | −1,79 bis −1,70 % |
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

Das Ziel von ±0,05 % ist für alle n erreicht (halbe Intervallbreite 0,045 bis 0,054 %). Für n = 2 und n = 3 wurden die Stichproben am 6. Dezember 2026 auf 2.500 und 3.500 Verteilungen aufgestockt; die neuen Verteilungen sind dieselben wie in den Phase-4-Suchdaten (seed 1), die überlappenden Zeilen beider Dateien stimmen exakt überein.

**Gegenprobe mit einer zweiten, unabhängigen Stichprobe.** Die Kontrollstichprobe aus Phase 4 (seed 2) misst denselben Gewinn durch volle Information auf anderen Verteilungen. Gewinn in Prozent der Ante, Standardfehler in Klammern:

| n | Phase 3 (seed 1) | Kontrolle (seed 2) | Differenz | Beide zusammen | EV(n) aus beiden |
|---|---|---|---|---|---|
| 2 | +0,211 (0,024) | +0,195 (0,026) | −0,5 SE | +0,204 (0,018), 4.000 Verteilungen | −1,98 % |
| 3 | +0,442 (0,023) | +0,400 (0,030) | −1,1 SE | +0,427 (0,018), 5.500 | −1,76 % |
| 4 | +0,608 (0,027) | +0,712 (0,040) | +2,2 SE | +0,641 (0,022), 4.900 | −1,54 % |
| 5 | +0,979 (0,027) | +0,949 (0,039) | −0,6 SE | +0,969 (0,022), 7.700 | −1,22 % |
| 6 | +1,302 (0,025) | +1,300 (0,044) | 0,0 SE | +1,302 (0,022), 10.100 | −0,88 % |

Vier der fünf Paare liegen innerhalb von gut einem Standardfehler. Bei n = 4 weichen die Stichproben um 2,2 Standardfehler voneinander ab; bei fünf Vergleichen kommt das in etwa jedem achten Fall durch Zufall vor. Der Wert der Haupttabelle für n = 4 (−1,58 %) liegt deshalb vermutlich etwas zu tief, die bessere Schätzung ist −1,54 %. An der Antwort auf die Forschungsfrage ändert das nichts. Die Zeilen „Volle Information, beide Stichproben" stehen in `results/phase4_komplett_summary.csv`.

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

### Phase 4: Abweichungen als spielbare Regeln

Jeder Entscheidungspunkt, in dem die informierte Entscheidung von der Basisstrategie abweicht, wird ausgewertet: Hand, Board, tote Karten, EV-Differenz. Daraus:

- Wert der Information getrennt nach Preflop, Flop und River.
- Einfache Regeln, etwa "K5o nur 4x, wenn kein König tot ist" oder "am River callen, wenn weniger als k Dealer-Outs leben".
- Für jede Regelmenge: Anteil des theoretischen Gewinns, den sie einfängt.

Stand 6. Dezember 2026: alle drei Teile sind für n = 2 bis 6 fertig. Regeln werden nur auf den Suchdaten (Startwert 1) angepasst und nur auf der Kontrollstichprobe (Startwert 2) bewertet.

| n | Suchdaten (Verteilungen) | Kontrollstichprobe (Verteilungen) |
|---|---|---|
| 2 | 2.500 | 1.500 |
| 3 | 3.500 | 2.000 |
| 4 | 2.900 | 2.000 |
| 5 | 5.200 | 2.500 |
| 6 | 7.600 | 2.500 |

#### Teil 1: Preflop

Preflop entstehen rund 82 % des Gewinns, deshalb zuerst.

- *Daten:* Der Solver schreibt je Hand zusätzlich die exakten Werte für 4x und für Check (`ev_4x`, `ev_check_base`, `ev_check_river`, `ev_check_inf`). Damit ist jede Preflop-Regel exakt bewertbar, auch dort, wo sie falsch abweicht. Dateien: `results/phase4_nNN.csv` (Regelsuche, Startwert 1, dieselben Verteilungen wie Phase 3) und `results/phase4_test_nNN.csv` (Kontrollstichprobe, Startwert 2).
- *Bewertung in diesem Teil:* Eine Preflop-Regel entscheidet 4x oder Check, danach wird nach der exakten Basisstrategie gespielt. Maßstäbe sind die perfekte Preflop-Entscheidung (danach Basis) und die volle Information auf allen Straßen. Was die Regeln bringen, wenn auch Flop und River von Hand gespielt werden, steht in Teil 3.
- *Auswertung:* `sh build.sh regeln` startet nacheinander `analysis/phase4_preflop.py` (Regeln je Startklasse), `analysis/phase4_verdichten.py` (kurze Formen), `analysis/phase4_komplett.py` (komplette Strategie, Teil 3) und `analysis/phase4_grafiken.py` (Strategiekarten). Ergebnisse in `results/phase4_preflop_summary.csv`, `results/phase4_verdichtet_summary.csv`, `results/phase4_merkregel.csv`, `results/phase4_regeln_nNN.csv` und `results/phase4_grenzen_nNN.csv`.
- *Tote eigene Karten* heißt im Folgenden: offene Karten der Mitspieler mit dem Rang einer der beiden eigenen Karten.

**Regelformen**, von lang nach kurz:

- **Outs-Schwelle je Startklasse:** „4x genau dann, wenn höchstens k eigene Karten tot sind", mit einem k je Startklasse (bei n = 6 sind das 66 Schwellen). Am Tisch nicht spielbar, dient als Bezug.
- **Strategiekarte (Grenztabelle):** Je Reihe (gleiche hohe Karte, suited oder offsuit) und je Zahl toter eigener Karten (0, 1, 2, 3 und mehr) der schwächste Kicker, mit dem noch 4x gespielt wird. Mehr tote eigene Karten senken die Grenze nie. Etwa 25 bis 28 Einträge je n, gezeichnet als 13×13-Karte in `analysis/strategiekarte_nNN.svg`.
- **Merkregel (Zählgrenze):** Punkte = Kickerwert (2 bis 13 für 2 bis König) + tote höhere Karten − w × tote eigene Karten, bei suited 2 Punkte mehr. 4x ab einer Schwelle je hoher Karte. Dazu eine Paar-Regel; Ass hoch und alles andere wie Basis.
- **Verschiebungsregel:** Ohne Rechnen. Die Basisgrenze in den Reihen König, Dame und Bube wandert je nach Zahl toter eigener Karten um eine feste Zahl von Kickern.

**Ergebnis** auf der Kontrollstichprobe, Gewinn gegenüber der Basisstrategie in Prozent der Ante, Standardfehler in Klammern (nach der Preflop-Regel exakte Basisstrategie):

| n | Kontrolle | Merkregel | Strategiekarte | Outs-Schwelle je Klasse | Perfekte Preflop-Entscheidung | Volle Information | Hausvorteil mit Merkregel |
|---|---|---|---|---|---|---|---|
| 2 | 1.500 | 0,13 (0,03) | 0,14 (0,03) | 0,14 (0,03) | 0,17 (0,03) | 0,20 (0,03) | 2,05 % |
| 3 | 2.000 | 0,27 (0,03) | 0,27 (0,03) | 0,27 (0,03) | 0,33 (0,03) | 0,40 (0,03) | 1,92 % |
| 4 | 2.000 | 0,49 (0,04) | 0,49 (0,04) | 0,48 (0,04) | 0,60 (0,04) | 0,71 (0,04) | 1,69 % |
| 5 | 2.500 | 0,63 (0,04) | 0,62 (0,04) | 0,62 (0,04) | 0,78 (0,04) | 0,95 (0,04) | 1,56 % |
| 6 | 2.500 | 0,85 (0,04) | 0,86 (0,04) | 0,86 (0,04) | 1,07 (0,04) | 1,30 (0,04) | 1,34 % |

Spalte „Kontrolle" = Zahl der Verteilungen der Kontrollstichprobe. Der Hausvorteil ohne Zusatzinformation ist 2,19 %.

- **Verdichtung kostet fast nichts:** Merkregel, Strategiekarte und die Schwellen je Startklasse liegen bei jedem n innerhalb eines Standardfehlers beieinander. Alle drei holen 79 bis 86 % der perfekten Preflop-Entscheidung und rund zwei Drittel der vollen Information.
- **Verschiebungsregel:** etwas schwächer, 0,13 / 0,26 / 0,44 / 0,56 / 0,76 % für n = 2 bis 6 (rund 90 % der Schwellen je Startklasse).
- **Kleine Tische:** Mit den größeren Stichproben ist der Gewinn auch bei n = 2 klar von null zu trennen (0,13 %, SE 0,03, vorher 0,09 bei SE 0,05). Die Karten für n = 2 und n = 3 ruhen jetzt auf 5.000 und 10.500 Händen statt auf 1.600 und 5.700.
- **Überanpassung:** gering. Zwischen Suchdaten und Kontrolle bleiben die angepassten Regeln bei n = 4, 5 und 6 um rund 0,03 Prozentpunkte hinter der nicht angepassten perfekten Preflop-Entscheidung zurück, also um weniger als einen Standardfehler. Bei n = 2 und n = 3 bewegen sich beide gleich.

**Merkregel je n** (Gewicht der toten höheren Karten immer 1, suited immer +2 Punkte):

| n | Gewicht w der toten eigenen Karten | 4x ab: König | Dame | Bube | Zehn | Paare bei 0 / 1 / 2 toten eigenen Karten |
|---|---|---|---|---|---|---|
| 2 | 2 | 4 | 8 | 10 | wie Basis | ab 33 / ab 55 / ab 55 |
| 3 | 3 | 4 | 7 | 10 | 12 | ab 33 / ab 44 / ab 66 |
| 4 | 3 | 3 | 7 | 10 | 12 | ab 33 / ab 44 / ab 44 |
| 5 | 3 | 3 | 6 | 10 | 12 | ab 22 / ab 44 / ab 55 |
| 6 | 3 | 2 | 6 | 9 | 12 | ab 22 / ab 44 / ab 55 |

Gegenüber dem Stand vom 5. Dezember haben sich mit den größeren Suchdaten nur n = 2 (Paare) und n = 3 (Gewicht 3 statt 2, Dame ab 7, Paare) geändert. Die Paar-Grenze bei zwei toten eigenen Karten ist ein seltener Fall und schwankt deshalb zwischen den n.

Beispiel für n = 6: K5o mit einem toten König und einem toten Ass hat 5 + 1 − 3 = 3 Punkte, das reicht für 4x (Schwelle 2). Mit zwei toten eigenen Karten und ohne totes Ass sind es 5 − 6 = −1 Punkte, also Check.

**Verschiebungsregel je n** (Kickerstufen, negativ = lockerer als Basis; Basisgrenzen K5o, K2s, Q8o, Q6s, JTo, J8s):

| n | 0 tote eigene | 1 | 2 | 3 und mehr |
|---|---|---|---|---|
| 3 | −1 | +1 | +4 | +6 |
| 4 | −2 | +1 | +4 | +8 |
| 5 | −3 | 0 | +3 | +7 |
| 6 | −3 | −1 | +2 | +7 |

Für n = 2 (höchstens zwei tote Karten): 0 tote eigene wie Basis, sonst +2.

**Weitere Befunde:**

- **Was zählt:** Eine tote eigene Karte senkt den Wert von 4x gegenüber Check um 0,16 bis 0,18 Antes (n = 2 bis 6). Eine tote höhere Karte hebt ihn um 0,04 bis 0,05. Tote niedrigere Karten sind praktisch egal.
- **Woher der Gewinn kommt (n = 6):** 56 % aus dem Verzicht auf schwache 4x-Hände bei toten eigenen Karten, 44 % aus zusätzlichen 4x-Wetten. Bei kleinen Tischen überwiegt der Verzicht deutlich (n = 2: 86 %, n = 3: 80 %).
- **Zählregel je Startklasse** (Punkte = −4 je toter eigener Karte, +1 je toter höherer Karte, Schwelle je Klasse): bei n = 6 +0,92 % (0,04), also 0,06 Prozentpunkte über der Outs-Schwelle. Den Aufwand lohnt das nicht.
- **Verworfen:** Ein Signifikanzfilter je Eintrag der Grenztabelle (nur Abweichungen ab 2 Standardfehlern) senkt den Ertrag auf den Kontrolldaten eher, als dass er hilft.
- **Vergleich mit Stephen How** (Wert von 4x gegenüber Check ohne tote eigene Karte, sechs Spieler): Q8o +23,0 % (er: +26 %), K4o +16,4 % (er: +18 %), 22 +3,8 % (er: +4,7 %). Die Größenordnung stimmt; unsere Werte liegen 1 bis 3 Prozentpunkte darunter. Die Ursache ist offen, weil sein Artikel die Methode nicht beschreibt. Unsere Werte für n = 2 bis 5: Q8o +6,1 / +10,6 / +14,2 / +19,5 %; K4o +1,0 / +4,3 / +8,7 / +13,0 %; 22 −8,3 / −5,3 / −2,7 / +0,5 % (Standardfehler 0,3 bis 0,6).

#### Teil 2: Flop und River

Die exakte Basisstrategie nach dem Preflop kann niemand von Hand spielen: Sie hängt an 22.100 Flops und 2,6 Millionen Boards. Deshalb werden auch Flop und River durch kurze Regeln ersetzt, einmal ohne offene Karten (als Bezug) und einmal mit toten Karten.

**Ausgangspunkt** sind die bekannten einfachen Regeln des Wizard of Odds für das Spiel ohne offene Karten:

- Flop: 2x mit zwei Paaren oder besser, mit verdecktem Paar außer Taschen-Zweien, mit vier Karten zum Flush und verdeckter Zehn oder höher.
- River: 1x mit verdecktem Paar oder besser oder mit weniger als 21 Dealer-Outs.

Ein Dealer-Out ist eine Karte, die dem Dealer als eine seiner zwei Karten eine bessere Hand gibt als die eigene. Exakt über alle 169 Startklassen gerechnet (`sh build.sh regeltest`) haben diese Regeln einen Hausvorteil von 2,454 % (Literatur: 2,43 %).

**Methode:**

- *Merkmale:* Der Solver ordnet jede Flop-Entscheidung einer Zelle zu (Handtyp, Flush-Draw und höchste verdeckte Karte dazu, tote Karten mit dem Rang einer Flopkarte, tote eigene Karten, tote Karten der Draw-Farbe) und jede River-Entscheidung ebenfalls (verdecktes Paar oder besser, Zahl der Dealer-Outs, davon lebend). Der Modus `hist` summiert je Zelle exakt den Wert beider Entscheidungen, getrennt in 10 Blöcken für den Standardfehler.
- *Zwei Durchgänge auf den Suchdaten (Startwert 1):* Durchgang 1 (400 Verteilungen je n) legt die River-Schwellen fest. Durchgang 2 (2.000 Verteilungen, bei n = 2 1.500) sucht Flop-Ausnahmen, wobei der River schon nach den Regeln aus Durchgang 1 gespielt wird. Eine Ausnahme wird nur aufgenommen, wenn ihr Mehrertrag über 0,001 % der Ante und über zwei Standardfehlern liegt.
- *Regeldateien:* `analysis/phase4_flop_river.py` schreibt die Regeln nach `results/regeln_spiel_nNN.txt`. Der Solver liest sie und schreibt je Hand den exakten Check-Wert bei Regelspiel: `ev_check_wiz` (Flop und River nach den Regeln ohne Information), `ev_check_bw` (Flop exakt, River nach Regel ohne Information) und `ev_check_regel` (Flop und River nach den Regeln mit toten Karten). Kontrollsummen im Kopf der Histogrammdateien sichern, dass Tabellen und Regeldatei zusammenpassen.
- *Tests:* `sh build.sh test3` rechnet die Regelwerte für eine Verteilung mit n = 6 und eine mit n = 10 naiv nach (ganzzahlig identisch). Der exakte Wert der Regeln ohne Information wird auf jeder Kontrollstichprobe gegengeprüft (siehe Teil 3).

**Die Regeln:**

Flop (nach Check preflop), für jedes n gleich. 2x mit

- zwei Paaren oder besser, aber nicht mit einem Drilling, der nur auf dem Board liegt,
- verdecktem Paar (eigene Karte paart das Board oder Taschenpaar), außer 22,
- vier Karten zum Flush mit verdeckter Zehn oder höher.

Sonst Check.

River (nach zwei Checks): 1x, wenn weniger als K Dealer-Outs leben, sonst Fold. Lebend heißt: nicht unter den offenen Karten der Mitspieler.

| n | K | K mit verdecktem Paar oder besser |
|---|---|---|
| ohne offene Karten | 21 | 21 |
| 2 | 21 | 20 |
| 3 | 19 | 19 |
| 4 | 18 | 18 |
| 5 | 17 | 17 |
| 6 | 16 | 17 |

Faustregel: K ≈ 22 − n.

**Befunde:**

- **River ohne offene Karten:** „Weniger als 21 Outs" ohne die Sonderregel für das verdeckte Paar ist um 0,036 % der Ante besser als die Wizard-Regel. Mit verdecktem Paar und 21 oder mehr Outs ist Fold richtig.
- **River mit toten Karten:** Verlust gegen die exakte River-Entscheidung der Basisstrategie, in Prozent der Ante (Suchdaten, Durchgang 2):

| n | Wizard-Regel | Unsere Regel ohne Information | Regel mit lebenden Outs | Informiert optimal |
|---|---|---|---|---|
| 2 | −0,140 (0,006) | −0,104 (0,004) | −0,102 (0,004) | +0,019 |
| 3 | −0,137 (0,003) | −0,102 (0,001) | −0,093 (0,003) | +0,048 |
| 4 | −0,136 (0,004) | −0,103 (0,003) | −0,072 (0,002) | +0,082 |
| 5 | −0,144 (0,002) | −0,108 (0,002) | −0,049 (0,004) | +0,117 |
| 6 | −0,137 (0,005) | −0,101 (0,004) | −0,010 (0,003) | +0,165 |

  Bei sechs Spielern gleicht das Zählen der lebenden Outs den Nachteil der einfachen Regel gegen die exakte Basisstrategie fast aus. Die Schwelle muss dabei mit n sinken: Wer bei n = 6 nur die lebenden Outs zählt, aber die Schwelle 21 behält, verliert 1,8 % der Ante.
- **n = 2:** Zwei tote Karten bewegen die River-Entscheidung kaum. Ohne verdecktes Paar häufen sich die Out-Zahlen bei 19/20 und 23/24, dazwischen liegt eine Lücke, die mit zwei toten Karten selten überschritten wird.
- **Flop ohne offene Karten:** Eine Korrektur der Wizard-Regel lohnt sich: mit einem Drilling, der nur auf dem Board liegt, checken (+0,052 % der Ante, SE 0,0004). Sonst ist die Regel in den geprüften Merkmalen schon zellenweise optimal.
- **Flop mit toten Karten:** Keine Ausnahme besteht den Test. Selbst die beste Entscheidung je Merkmalszelle, also eine überangepasste Obergrenze, bringt nur 0,002 / 0,005 / 0,006 / 0,009 / 0,013 % für n = 2 bis 6. Tote Karten ändern die Flop-Entscheidung in diesen Merkmalen praktisch nicht; auch das informierte Optimum liegt am Flop nur 0,01 bis 0,06 % über der Basis.
- **Was am Flop liegen bleibt:** Die einfache Flop-Regel verliert 0,08 bis 0,09 % gegen die exakte Flop-Entscheidung der Basisstrategie. Der Verlust sitzt im verdeckten unteren Paar (0,026), in Händen ohne Paar und ohne Draw (0,013), in Flush-Draws (0,024), im Paar nur auf dem Board (0,009) und bei zwei Paaren oder besser (0,008). Dafür bräuchte man feinere Merkmale wie Kicker und Straight-Draws. Das ist bewusst nicht verfolgt: Es kostet Spielbarkeit und hat mit den offenen Karten nichts zu tun.

Protokolle: `results/phase4_flop_river.txt` (Durchgang 2), `results/phase4_flop_river_durchgang1.txt`, `results/phase4_flop_river_summary.csv`, `results/phase4_flop_river_regeln.csv`.

#### Teil 3: Die komplette spielbare Strategie

`analysis/phase4_komplett.py` ersetzt jede Stufe durch die spielbare Regel und bewertet das Ganze exakt auf der Kontrollstichprobe. Die Kontrollstichprobe wurde dafür mit den endgültigen Regeldateien neu gerechnet; auf den Verteilungen, die es schon gab, stimmen alle alten Spalten exakt mit den alten Dateien überein.

**Ohne offene Karten** (exakt, gilt für jedes n):

| Strategie | Hausvorteil |
|---|---|
| Exakte Basisstrategie (nur mit Rechner) | 2,185 % |
| Basis preflop, Flop exakt, River nach unserer Regel | 2,289 % |
| Von Hand: Basis preflop, Flop und River nach unseren Regeln | 2,374 % |
| Von Hand: Basis preflop, Flop und River nach den Regeln des Wizard of Odds | 2,454 % |

Gegenprobe: Die Kontrollstichproben schätzen den dritten Wert unabhängig davon für n = 2 bis 6 auf 2,372 bis 2,376 %, jeweils höchstens 0,8 Standardfehler vom exakten Wert entfernt.

**Mit offenen Karten** auf der Kontrollstichprobe. Hausvorteil in Prozent der Ante, in Klammern der Standardfehler:

| n | Kontrolle | Von Hand ohne offene Karten | Von Hand: Karte + Regeln | Von Hand: Merkregel + Regeln | Karte, danach exakte Basis | Volle Information | Wert der offenen Karten von Hand |
|---|---|---|---|---|---|---|---|
| 2 | 1.500 | 2,37 | 2,24 (0,03) | 2,25 (0,03) | 2,04 (0,03) | 1,99 (0,03) | 0,14 (0,03) |
| 3 | 2.000 | 2,37 | 2,12 (0,03) | 2,12 (0,03) | 1,91 (0,03) | 1,78 (0,03) | 0,25 (0,03) |
| 4 | 2.000 | 2,37 | 1,88 (0,04) | 1,88 (0,04) | 1,70 (0,04) | 1,47 (0,04) | 0,50 (0,04) |
| 5 | 2.500 | 2,37 | 1,71 (0,04) | 1,70 (0,04) | 1,57 (0,04) | 1,24 (0,04) | 0,66 (0,04) |
| 6 | 2.500 | 2,37 | 1,45 (0,04) | 1,46 (0,04) | 1,33 (0,04) | 0,89 (0,04) | 0,92 (0,04) |

„Karte + Regeln" heißt: Strategiekarte preflop, danach Flop und River nach den Regeln mit toten Karten aus Teil 2. Die letzte Spalte ist die gepaarte Differenz zwischen „Von Hand: Karte + Regeln" und „Von Hand ohne offene Karten" auf denselben Händen.

- **Was ein Spieler von Hand erreicht:** Am Tisch mit sechs Spielern sinkt der Hausvorteil von 2,37 % auf 1,45 % (SE 0,04). Die offenen Karten sind ihm 0,92 % der Ante wert, das sind 71 % dessen, was perfektes Spiel mit dem Rechner aus ihnen holt (1,30 %).
- **Gegen den Rechner ohne Information:** Ab n = 3 schlägt das Spiel von Hand mit offenen Karten die exakte Basisstrategie (bei n = 3: 2,12 % gegen 2,19 %, Differenz 0,07 bei SE 0,03). Bei n = 2 reicht der Gewinn aus zwei offenen Karten nicht, um den Verlust der einfachen Flop- und River-Regeln auszugleichen (2,24 %).
- **Karte oder Merkregel:** gleichwertig, der Unterschied liegt bei jedem n unter einem halben Standardfehler.
- **Preis des Spiels von Hand nach dem Preflop:** 0,12 bis 0,21 % der Ante (Spalte „Karte, danach exakte Basis" gegen „Karte + Regeln"). Er sinkt mit n, weil die River-Regel mit lebenden Outs bei großen Tischen mehr holt: Gegenüber dem River ohne Information bringt sie 0,00 / 0,01 / 0,03 / 0,06 / 0,10 % für n = 2 bis 6.
- **Einschränkung:** Karte und Merkregel sind für das Weiterspiel nach der exakten Basisstrategie angepasst, nicht für das Weiterspiel nach den Regeln. Die Grenze könnte sich dadurch leicht verschieben. Viel ist dort nicht zu holen: Die perfekte Preflop-Entscheidung mit Weiterspiel nach den Regeln käme auf 2,22 / 2,06 / 1,77 / 1,54 / 1,23 % Hausvorteil, und die Karte holt davon, gemessen am Spiel von Hand ohne offene Karten, 79 bis 86 %. Das ist derselbe Anteil wie beim Weiterspiel nach der exakten Basis.

Alle Zeilen stehen in `results/phase4_komplett_summary.csv`. Phase 5 bestätigt diese Werte mit einem unabhängigen Simulator und misst sie rund zehnmal genauer (bei n = 6: 1,438 %, SE 0,003).

**Grafiken:** `analysis/strategiekarte_n02.svg` bis `strategiekarte_n06.svg` (Karte für preflop, Merkregel, Regeln für Flop und River, Hausvorteil je Spielweise) und `analysis/hausvorteil_regeln.svg` (Erwartungswert je Strategie über n).

**Noch offen in Phase 4:**

- Feinere Flop-Merkmale (Kicker, Straight-Draws) für die rund 0,08 %, die die einfache Flop-Regel liegen lässt.
- Preflop-Grenzen direkt für das Weiterspiel nach Regeln anpassen (Suchdaten mit Regeldateien neu rechnen).
- Tische mit n > 6 sind nicht in Regeln gefasst, weil es sie real nicht gibt.

### Phase 5: Praxis (fertig, Stand 6. Dezember 2026)

Frage: Was kostet oder bringt das Spiel je Stunde, wie stark schwankt es, und wie wahrscheinlich ist es, ein Sitzungsbudget zu verlieren?

**Methode.** Die Phasen 2 bis 4 liefern Erwartungswerte. Für die Praxis braucht man die ganze Verteilung des Ergebnisses einer Runde. Der Modus `sim` in `src/uth_collusion.c` spielt deshalb ganze Runden aus: 2n Spielerkarten, Board und Dealer zufällig, jeder Sitz entscheidet nach seiner Strategie, abgerechnet wird je Paarung direkt nach den Regeln. Alle Summen bleiben ganzzahlig in halben Antes.

- *Strategien:* exakte Basisstrategie, von Hand ohne offene Karten, von Hand mit Karte oder Merkregel und den Regeln für Flop und River, Karte mit exakter Basis danach, Regeln des Wizard of Odds. Die Preflop-Tabellen für den Simulator schreibt `analysis/phase5_praxis.py tabellen` aus denselben Funktionen, mit denen Phase 4 bewertet wurde.
- *Umfang:* 1 Milliarde Runden für n = 1, je 200 Millionen für n = 2 bis 6, je 50 Millionen für n = 7 bis 12 (zusammen rund 8 Milliarden Hände, etwa 15 Minuten auf 12 Kernen). Das Ergebnis hängt nicht von der Threadzahl ab.
- *Erwartungswert:* Die Basisstrategie ist exakt bekannt. Für jede andere Strategie wird die Differenz zur Basis auf denselben Runden gemessen; sie streut viel weniger als das Ergebnis selbst. Stichprobeneinheit ist die Runde, weil sich die Sitze Board und Dealer teilen.
- *Sitzungen:* 20.000 Sitzungen je Fall, gezogen aus der simulierten Ergebnisverteilung einer Runde (`results/phase5_hist_nNN.csv`). Eine Normalverteilung wäre hier zu grob, weil das Ergebnis schief verteilt ist.
- *Annahmen:* Ante 5 € (alle Eurobeträge skalieren linear, `ANTE_EUR=10 sh build.sh praxis`). Tempo 60 − 5 n Runden je Stunde, also 55 allein und 30 zu sechst, mindestens 15. Der Wizard of Odds rechnet mit etwa 50 Runden je Stunde, Spieler berichten von 25 bis 35 an vollen Tischen. Wer alle offenen Karten auswertet, spielt eher langsamer.

**Gegenproben des Simulators** (n = 1, 1 Milliarde Runden):

| Größe | Simulation | Soll |
|---|---|---|
| EV der exakten Basisstrategie | −0,021780 (SE 0,00016) | −0,021850 exakt |
| Von Hand ohne offene Karten minus Basis | −0,001899 (SE 0,000007) | −0,001894 exakt |
| Regeln des Wizard of Odds minus Basis | −0,002690 (SE 0,000007) | −0,002686 exakt |
| Anteile 4x / 2x / 1x / Fold | 37,71 / 21,29 / 21,82 / 19,19 % | 37,71 / 21,28 / 21,82 / 19,19 % |
| Durchschnittlicher Gesamteinsatz | 4,1522 Antes | 4,1522 |
| Standardabweichung je Hand | 4,943 Antes | 4,94 (Literatur) |

**Unabhängige Bestätigung von Phase 4, mit kleinerem Fehler.** Phase 4 enumeriert je Verteilung exakt, der Simulator spielt einfach. Beide Wege stimmen überein, und weil der Simulator so viele Runden schafft, sind seine Werte rund zehnmal genauer. Hausvorteil in Prozent der Ante:

| n | Von Hand: Karte + Regeln, Simulation (SE) | Kontrollstichprobe Phase 4 (SE) | Von Hand: Merkregel + Regeln | Karte, danach exakte Basis |
|---|---|---|---|---|
| 2 | 2,244 (0,003) | 2,24 (0,03) | 2,254 (0,003) | 2,051 (0,003) |
| 3 | 2,095 (0,003) | 2,12 (0,03) | 2,104 (0,003) | 1,903 (0,003) |
| 4 | 1,914 (0,003) | 1,88 (0,04) | 1,909 (0,003) | 1,735 (0,003) |
| 5 | 1,683 (0,003) | 1,71 (0,04) | 1,709 (0,003) | 1,532 (0,002) |
| 6 | 1,438 (0,003) | 1,45 (0,04) | 1,444 (0,003) | 1,320 (0,002) |

Alle 15 Vergleiche liegen höchstens einen Standardfehler der Kontrollstichprobe auseinander. Die genaueren Werte zeigen auch: Die Karte ist bei n = 5 um 0,03 Prozentpunkte besser als die Merkregel, sonst liegen beide höchstens 0,01 auseinander. Von Hand ohne offene Karten bleibt es bei 2,375 % (exakt 2,374 %).

**Streuung:**

- Die Standardabweichung je Hand ist 4,94 Antes, für jede der Strategien und jedes n (Unterschiede unter 0,02, im Rauschen).
- Ein Drittel der Varianz kommt vom Royal Flush: Er fällt in einer von rund 32.000 Händen und zahlt über 500 Antes. Ohne ihn liegt die Standardabweichung bei 4,07 Antes. In einer einzelnen Sitzung spürt man also die kleinere Zahl.
- Die Sitze eines Tisches hängen zusammen, weil sie Board und Dealer teilen: Korrelation 0,18, unabhängig von n und Strategie. Ein Team auf sechs Sitzen hat je Runde eine Standardabweichung von 16,6 Antes statt 12,1 bei unabhängigen Sitzen.

**Je Stunde und Sitz** bei 5 € Ante:

| n | Runden je Stunde | Von Hand ohne offene Karten | Von Hand mit offenen Karten | Rechner: volle Information | Streuung je Stunde |
|---|---|---|---|---|---|
| 1 | 55 | −6,53 € | | | 183 € |
| 2 | 50 | −5,94 € | −5,61 € | −4,95 € | 174 € |
| 3 | 45 | −5,34 € | −4,71 € | −3,96 € | 166 € |
| 4 | 40 | −4,75 € | −3,83 € | −3,09 € | 156 € |
| 5 | 35 | −4,16 € | −2,95 € | −2,13 € | 146 € |
| 6 | 30 | −3,56 € | −2,16 € | −1,33 € | 136 € |

- **Die offenen Karten sind von Hand 1,40 € je Stunde und Sitz wert** (sechs Spieler, 5 € Ante). Für ein Team auf allen sechs Sitzen sind das 8,44 € je Stunde; das Team verliert dann im Mittel 12,94 € je Stunde statt 21,38 €.
- **Die Streuung ist viel größer als dieser Wert:** 136 € je Stunde und Sitz, also fast das Hundertfache, und 456 € je Stunde für das Sechser-Team, gut das Fünfzigfache seiner Ersparnis.
- Dass der Verlust je Stunde mit n sinkt, liegt auch ohne offene Karten am Tempo: Volle Tische spielen weniger Runden.

**Sitzungen eines Sitzes** (Beträge in Euro bei 5 € Ante; „Budget verloren" heißt: es reicht irgendwann nicht mehr für eine volle Hand mit 6 Antes; Zufallsfehler der Anteile bis ±0,7 Prozentpunkte):

| Fall | Stunden | Im Plus | 5 % schlechter als | Median | 5 % besser als | Budget 250 € verloren | Budget 500 € verloren |
|---|---|---|---|---|---|---|---|
| Allein, ohne offene Karten (55 Runden/h) | 4 | 43,8 % | −532 | −45 | +478 | 49,8 % | 13,5 % |
| Sechs Spieler, ohne offene Karten (30/h) | 2 | 46,3 % | −265 | −12 | +250 | 15,9 % | 0,2 % |
| Sechs Spieler, ohne offene Karten | 4 | 45,8 % | −382 | −25 | +355 | 33,8 % | 3,8 % |
| Sechs Spieler, ohne offene Karten | 8 | 43,5 % | −565 | −50 | +492 | 51,7 % | 16,0 % |
| Sechs Spieler, mit offenen Karten | 2 | 47,2 % | −265 | −10 | +255 | 15,8 % | 0,2 % |
| Sechs Spieler, mit offenen Karten | 4 | 46,2 % | −382 | −20 | +355 | 32,8 % | 3,6 % |
| Sechs Spieler, mit offenen Karten | 8 | 45,6 % | −548 | −32 | +508 | 50,6 % | 14,9 % |

In einer einzelnen Sitzung sind die offenen Karten nicht zu spüren: Die Chance, im Plus zu enden, steigt nach vier Stunden von 45,8 auf 46,2 %, das liegt im Zufallsfehler der Ziehung. Der Wert zeigt sich erst über viele Sitzungen. Alle Fälle für n = 2 bis 6 und für das Team stehen in `results/phase5_sitzungen.csv`.

**Hypothetische Tische mit positivem Erwartungswert** (perfektes Spiel mit Rechner, Team auf allen Sitzen, 15 Runden je Stunde, 5 € Ante). Erwartungswert aus Phase 3; Streuung und Korrelation der Sitze aus der Simulation der Basisstrategie, das ist eine Näherung:

| n | EV je Hand | Team je Stunde | Streuung je Stunde | N0 | Startkapital für 5 % Ruinrisiko |
|---|---|---|---|---|---|
| 9 | +0,37 % | +2,53 € | 447 € | 470.000 Runden = 31.000 Stunden | 119.000 € |
| 10 | +0,97 % | +7,28 € | 488 € | 67.000 Runden = 4.500 Stunden | 49.000 € |
| 11 | +1,62 % | +13,38 € | 529 € | 23.000 Runden = 1.600 Stunden | 31.000 € |
| 12 | +2,33 % | +21,01 € | 570 € | 11.000 Runden = 740 Stunden | 23.000 € |

N0 ist die Zahl der Runden, nach der der erwartete Gewinn so groß ist wie eine Standardabweichung. Das Startkapital folgt aus der Näherung σ² · ln 20 / (2 μ). Selbst an einem Tisch mit zwölf Spielern, den es nicht gibt, verdienten zwölf Leute zusammen 21 € je Stunde.

**Antwort auf Teilfrage 4: Es lohnt sich nicht.**

- An realen Tischen bleibt das Spiel negativ. Offene Karten senken den Verlust von Hand um 1,40 € je Stunde und Sitz (sechs Spieler, 5 € Ante); die Schwankung einer Stunde ist fast hundertmal so groß.
- Jenseits realer Tische wird es zwar positiv, aber der Stundenlohn bleibt winzig und das nötige Kapital groß.
- Karten zeigen oder sich absprechen ist nach den Hausregeln der meisten Casinos verboten.
- Nicht untersucht: die Trips-Nebenwette und andere Nebenwetten (dort hilft die Information nicht oder sie ist ein anderes Thema), Trinkgelder und Freispiele.

Dateien: `results/phase5_sim_nNN.csv` (ganzzahlige Summen je Strategie), `results/phase5_hist_nNN.csv` (Ergebnisverteilung je Sitz und je Tisch), `results/phase5_summary.csv`, `results/phase5_sitzungen.csv`, `results/phase5_langfristig.csv`, Protokolle `results/phase5_sim.txt` und `results/phase5_praxis.txt`. Grafiken: `analysis/phase5_kosten.svg` (Ergebnis je Stunde nach n) und `analysis/phase5_sitzung.svg` (Verlauf einer Sitzung bei sechs Spielern).

## 4a. Verfeinerung (fertig, Stand 6. Dezember 2026)

Zwei offene Punkte aus Phase 4: Die einfache Flop-Regel verliert rund 0,08 % gegen die exakte Flop-Entscheidung, und Karte und Merkregel waren für das Weiterspiel nach der exakten Basis angepasst, nicht für das Weiterspiel nach den Regeln. `sh build.sh verfeinerung` rechnet beides neu (etwa 30 Minuten auf 12 Kernen), bewertet wird danach mit `sh build.sh phase5`.

**Flop: exakt statt geschätzt.** Der Modus `flopdump` schreibt für einen Spieler ohne offene Karten jede Flop-Situation nach Check preflop mit dem exakten Wert von 2x und von Check mit River nach Regel: 3.312.400 Situationen (`results/fein/n01_flop.csv`, 145 MB, nicht versioniert), 6 Minuten. Das ist die ganze Grundgesamtheit, also gibt es keinen Stichprobenfehler. Gegenproben: Die Summen reproduzieren die exakten Werte aus dem Regeltest (−0,023744 und −0,022893). `analysis/verfeinerung.py flop` zerlegt den Verlust der Phase-4-Regel (0,0852 % der Ante): unteres verdecktes Paar 0,026, Flush-Draw 0,024, offener Straßen-Draw 0,011, zwei Paare oder besser 0,009 (ganz aus 22 auf gepaartem Board), Paar nur auf dem Board 0,007. Obergrenzen je Merkmalssatz: Ränge allein 0,020, mit Farbmerkmalen 0,050, alle Flopränge 0,082.

Drei Änderungen, gefunden auf dieser Grundgesamtheit:

| Änderung | Gewinn, % der Ante (exakt) |
|---|---|
| 22 nur mit Drilling oder besser | 0,009 |
| Unteres Paar auf einfarbigem Flop ohne eigene Karte der Farbe: Check | 0,018 |
| Flush-Draw: 2x, wenn höchstens 3 höhere Karten der Farbe ungesehen sind (mit Straßen-Draw 4) | 0,009 |
| Alle drei | 0,037 |

„Höher" heißt höher als die eigene höchste Karte der Farbe, „ungesehen" weder in der eigenen Hand noch auf dem Flop. Ohne offene Karten sinkt der Hausvorteil von Hand damit von 2,374 % auf 2,338 % (exakt, `results/regeltest_fein_n01.txt`). Der Restverlust am Flop ist 0,049 %. Die Preflop-Entscheidung ohne offene Karten ändert sich dadurch nicht (knappste Klassen: K2s +0,012, J8s +0,013, T9s −0,015 Antes).

Verworfen: Offene Karten der Flush-Farbe als gesehen zu zählen und die Regel für das untere Paar auf Taschenpaare unter zwei Flopkarten auszudehnen, war im Simulator gleich gut oder schlechter. Offene Karten der Farbe nehmen auch eigene Outs weg. Die feine Flop-Regel benutzt die offenen Karten deshalb gar nicht und ist für jedes n gleich (`flop_fein` in `src/uth_collusion.c`, Zeile `FLOPFEIN 3 4` in `results/regeln_fein_nNN.txt`). `sh build.sh test3` prüft sie zusätzlich gegen die naive Enumeration.

**Preflop neu angepasst.** Für das Weiterspiel nach den feinen Regeln braucht man je Preflop-Zelle (Startklasse, tote eigene Karten, tote höhere Karten) den Wert von 4x gegen Check mit Regelspiel. Den liefert der Simulator im Modus `sim … fit` (Startwert 11, je n rund 2 Milliarden Sitze, `results/fein/anpassung_fit_nNN.csv`). `analysis/verfeinerung.py preflop` passt darauf Grenztabelle und Merkregel mit denselben Funktionen wie in Phase 4 an. In der Anpassungsstichprobe bringt die neue Karte 0,003 bis 0,010 Prozentpunkte gegenüber der alten. Die besten River-Schwellen auf diesen Daten sind genau die aus Phase 4 (21/20, 19, 18, 17, 16/17), die River-Regel bleibt also.

Merkregel je n nach der Neuanpassung (Gewicht der toten höheren Karten 1, suited +2):

| n | Gewicht w | König | Dame | Bube | Zehn | Neun | Paare bei 0 / 1 / 2 toten eigenen Karten |
|---|---|---|---|---|---|---|---|
| 2 | 2 | 4 | 8 | 10 | 12 | – | ab 33 / 44 / 55 |
| 3 | 2 | 4 | 8 | 10 | 12 | – | ab 33 / 44 / 55 |
| 4 | 3 | 3 | 7 | 10 | 12 | – | ab 33 / 44 / 55 |
| 5 | 3 | 2 | 6 | 9 | 12 | – | ab 22 / 44 / 55 |
| 6 | 3 | 2 | 6 | 9 | 12 | 15 | ab 22 / 44 / 55 |

**Bewertung** im Simulator mit Startwert 1 (200 Millionen Runden je n, dieselben Runden wie für die Phase-4-Regeln, also gepaart). Hausvorteil in Prozent der Ante:

| n | Von Hand ohne offene Karten | Karte + Regeln vorher | Karte + Regeln verfeinert | Merkregel verfeinert | Gewinn gepaart (SE) | Volle Information |
|---|---|---|---|---|---|---|
| 1 | 2,374 → 2,338 (exakt) | | | | +0,037 (exakt) | |
| 2 | 2,338 | 2,244 | 2,198 | 2,209 | +0,046 (0,001) | 1,98 |
| 3 | 2,338 | 2,095 | 2,054 | 2,059 | +0,041 (0,001) | 1,76 |
| 4 | 2,338 | 1,914 | 1,865 | 1,870 | +0,049 (0,001) | 1,54 |
| 5 | 2,338 | 1,683 | 1,644 | 1,670 | +0,039 (0,001) | 1,22 |
| 6 | 2,338 | 1,438 | 1,400 | 1,403 | +0,038 (0,001) | 0,88 |

Standardfehler der Hausvorteile 0,003 Prozentpunkte. Gegenprobe: Die gepaarte Differenz „ohne offene Karten, verfeinert minus vorher" trifft für alle zwölf n den exakten Wert 0,000366 (höchstens 1,6 Standardfehler daneben), und „verfeinert minus Basis" bei n = 1 liegt 0,5 Standardfehler vom exakten Wert.

- **Fast der ganze Gewinn kommt vom Flop.** Die Flop-Regel allein bringt 0,037. Die Neuanpassung der Karte legt auf den Bewertungsdaten bei n = 2 und n = 4 rund 0,01 drauf, sonst höchstens 0,004. Das bestätigt die Einschätzung aus Phase 4, Teil 3: Viel war preflop nicht zu holen.
- **Sechs Spieler:** Hausvorteil von Hand 1,40 % (SE 0,003) statt 1,44 %. Die offenen Karten sind von Hand 0,94 % der Ante wert, 72 % dessen, was perfektes Spiel aus ihnen holt (1,30 %).
- **Praxis:** Bei 5 € Ante und 30 Runden je Stunde verliert ein Sitz von Hand mit offenen Karten 2,10 € je Stunde, ohne 3,51 €. Die offenen Karten sind also 1,41 € je Stunde wert, bei 136 € Streuung. An der Antwort aus Phase 5 ändert die Verfeinerung nichts.

**Strategiekarten:** `analysis/strategiekarte.py` zeichnet die Karten der verfeinerten Strategie für n = 2 bis 6 aus einer Funktion, deutsch (`analysis/strategiekarte_fein_nNN.svg`) und englisch (`docs/img/strategy_card_N_players.svg`). Flop- und River-Regeln stehen in Worten darauf, mit Erklärung der Dealer-Outs und je einem Rechenbeispiel (Q4 auf K-9-6-3-2: 19 Dealer-Outs, mit `src/eval.c` nachgezählt). Die Karten aus Phase 4 (`analysis/strategiekarte_nNN.svg`) bleiben als Stand von Phase 4 erhalten.

**Abschlussbericht:** `docs/report.md` (englisch) fasst Frage, Methode, Ergebnisse, spielbare Strategie und Praxis als zusammenhängenden Text zusammen.

Dateien: `results/verfeinerung_flop.csv`, `results/verfeinerung_preflop.csv`, `results/verfeinerung_grenzen_nNN.csv`, `results/verfeinerung_merkregel.csv`, `results/verfeinerung_bewertung.csv`, Regeldateien `results/regeln_fein_nNN.txt` und `results/regeln_preflop_fein_nNN.txt`, Protokolle `results/verfeinerung_preflop.txt`, `results/fein/anpassung.txt`.

## 5. Erwartung und offene Punkte

- **Hypothese bestätigt:** Bei n ≤ 6 bleibt das Spiel negativ (siehe Ergebnis Phase 3). Positiv wird es erst ab n = 9, also jenseits realer Tische.
- **Hinweis zur Streuung:** Der Gewinn je Verteilung ist schief verteilt (meist klein, selten groß). Standardfehler aus wenigen hundert Verteilungen sind deshalb eher zu klein; bei n = 3 hat sich der Schätzwert zwischen 500 und 1.900 Verteilungen um 2,5 der damaligen Standardfehler verschoben.
- **Vorarbeit:** Stephen How, "Practical Collusion for Ultimate Texas Hold'em" (discountgambling.net, 15. Januar 2010). Der Artikel nennt keinen berechneten Gesamtwert, nur Werte für einzelne Entscheidungen und in einem Kommentar die grobe Schätzung, perfekte Information für zwei bis sechs Spieler halbiere den Hausvorteil. Unser Wert für n = 6 (Reduktion um rund 60 %) passt in der Größenordnung dazu. Der Vergleich der Einzelwerte (Q8o, K4o, 22 preflop) steht im Abschnitt zu Phase 4, Teil 1.
- **Stichprobengröße:** Für ein 95-%-Intervall von ±0,05 % der Ante sind je nach n zwischen 2.500 (n = 2) und 29.000 (n = 12) Verteilungen nötig, zusammen etwa 4 Stunden Rechenzeit auf 12 Kernen. Die Zielgrößen stehen in `build.sh` (`sh build.sh nacht`); der Lauf ist am 4. und 5. Dezember 2026 gelaufen, n = 2 und n = 3 wurden am 6. Dezember aufgestockt, weil die erste Schätzung (900 und 1.900 Verteilungen) dort zu knapp war.
- **Offen:** Die Zerlegung des Gewinns nach Preflop, Flop und River läuft über Hybridstrategien und ist deshalb von der Reihenfolge abhängig; sie ist als Größenordnung zu lesen.
- **Von Hand erreichbar:** Mit Strategiekarte und den verfeinerten Regeln für Flop und River sinkt der Hausvorteil am Tisch mit sechs Spielern auf 1,40 % (SE 0,003), gegenüber 2,34 % für denselben Spieler ohne offene Karten und 0,88 % bei perfektem Spiel mit dem Rechner. Positiv wird das Spiel von Hand an realen Tischen also erst recht nicht.
- **Praxis:** Bei 5 € Ante sind die offenen Karten am Sechsertisch 1,41 € je Stunde und Sitz wert, bei einer Streuung von 136 € je Stunde. Es lohnt sich nicht (Phase 5).

## 6. Nächste Schritte (in VS Code)

Alle fünf Phasen und die Verfeinerung sind fertig. Was noch offen ist, ist optional:

1. Der Flop verliert noch 0,049 % gegen die exakte Basis. Kicker und Straßen-Draws könnten davon einen Teil holen, aber nur mit deutlich längeren Regeln.
2. n = 4 in Phase 3 vergrößern (`THREADS=12 sh build.sh collusion 4 =5000`, danach `sh build.sh auswertung`), weil dort beide Stichproben am weitesten auseinanderliegen.
3. Die Streuung bei voller Information exakt rechnen statt sie aus der Basisstrategie zu nähern. Dafür müsste der Solver zweite Momente mitführen.
