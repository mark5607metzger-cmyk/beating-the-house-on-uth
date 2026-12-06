#!/bin/sh
# Baut und startet das Projekt.  Aufruf:  sh build.sh [Ziel]  (Standard: all)
#
#   test                 Evaluator-Tests (etwa 2 Sekunden)
#   run                  Basis-Solver Phase 2, schreibt results/baseline_preflop.csv
#   all                  test + run
#   test3                Phase 3: Schnelltest n = 1 (13 Startklassen) und naive Gegenprobe fuer n = 6 und n = 10
#   test3full            Phase 3: Pflichttest n = 1 ueber alle 169 Startklassen (einige Minuten)
#   collusion N ANZAHL   Phase 3: ANZAHL weitere Verteilungen mit N Spielern, haengt an results/collusion_nNN.csv an
#   collusion N =ZIEL    Phase 3: auffuellen, bis ZIEL Verteilungen vorhanden sind (Abbruch und Neustart jederzeit moeglich)
#   nacht                Phase 3: langer Lauf fuer n = 2 bis 12 auf die Zielgroessen unten (95-%-Intervall
#                        von etwa +-0,05 % der Ante), danach Auswertung. Abbrechen und neu starten ist erlaubt.
#   auswertung           Zusammenfassung und Grafiken aus allen results/collusion_n*.csv
#   phase4               Phase 4 komplett fuer reale Tische (n = 2 bis 6), etwa 10 Stunden, die Datenlaeufe sind
#                        fortsetzbar: Suchdaten results/phase4_nNN.csv (SEED 1), dann phase4spiel, dann die
#                        Kontrollstichprobe results/phase4_test_nNN.csv (SEED 2) mit den Regeldateien, dann regeln.
#   phase4spiel          Phase 4: spielbare Regeln fuer Flop und River suchen (etwa 3 Stunden). Zwei Durchgaenge
#                        Merkmalssummen auf den Suchdeals (SEED 1): erst die River-Schwellen, dann damit die
#                        Flop-Ausnahmen. Schreibt results/regeln_spiel_nNN.txt. Die Kontrollstichprobe haengt
#                        an diesen Regeldateien: nach einem neuen Lauf results/phase4_test_n*.csv neu rechnen.
#   regeltest            Regeln ohne Information fuer n = 1 exakt bewerten (alle 169 Startklassen, etwa 1 Stunde).
#                        Mit REGELDATEI=results/regeln_spiel_n06.txt nach results/regeltest_n01.txt, ohne
#                        Regeldatei die Regeln des Wizard of Odds nach results/regeltest_wizard_n01.txt
#   regeln               Phase 4: Preflop-Regeln aus den vorhandenen Phase-4-Daten ableiten und bewerten,
#                        auf Merkregeln verdichten, die komplette spielbare Strategie bewerten und die
#                        Strategiekarten (analysis/strategiekarte_nNN.svg) zeichnen
#
#   phase5               Phase 5: ganze Runden ausspielen (n = 1 bis 12, etwa 15 Minuten auf 12 Kernen), danach
#                        die Praxisauswertung (Euro je Stunde, Streuung, Sitzungen). Schreibt results/phase5_*.
#   praxis               nur die Praxisauswertung und ihre Grafiken (etwa eine Minute). ANTE_EUR=5 aendert die Ante.
#
#   verfeinerung         nach Phase 5 (etwa 30 Minuten auf 12 Kernen): feinere Flop-Regel aus allen Flop-Situationen
#                        eines Spielers (Modus flopdump, exakt), exakte Gegenprobe mit regeltest, dann Anpassungslaeufe
#                        im Simulator (Startwert 11) und neue Preflop-Grenzen fuer das Weiterspiel nach Regeln.
#                        Schreibt results/regeln_fein_nNN.txt und results/regeln_preflop_fein_nNN.txt; bewertet wird
#                        danach mit sh build.sh phase5 (Startwert 1).
# Umgebungsvariablen:  THREADS=8   SEED=1   NACHT_ZIELE="n:anzahl ..."   REGELDATEI=results/regeln_spiel_n06.txt
set -e
cd "$(dirname "$0")"
CC="${CC:-cc}"
CFLAGS="${CFLAGS:--O3 -Wall -Wextra -std=gnu11}"
THREADS="${THREADS:-8}"
PHASE4_ZIELE="${PHASE4_ZIELE:-6:7600 5:5200 4:2900 3:3500 2:2500}"
PHASE4_TEST="${PHASE4_TEST:-6:2500 5:2500 4:2000 3:2000 2:1500}"
PHASE4_HIST1="${PHASE4_HIST1:-6:400 5:400 4:400 3:400 2:400}"
PHASE4_HIST2="${PHASE4_HIST2:-6:2000 5:2000 4:2000 3:2000 2:1500}"
FEIN_RUNDEN="${FEIN_RUNDEN:-2:1000000000 3:667000000 4:500000000 5:400000000 6:333000000}"
PHASE5_RUNDEN="${PHASE5_RUNDEN:-1:1000000000 2:200000000 3:200000000 4:200000000 5:200000000 6:200000000 7:50000000 8:50000000 9:50000000 10:50000000 11:50000000 12:50000000}"
REGELN="python3 analysis/phase4_preflop.py && python3 analysis/phase4_verdichten.py && python3 analysis/phase4_komplett.py && python3 analysis/phase4_grafiken.py"
NACHT_ZIELE="${NACHT_ZIELE:-6:7600 5:5200 4:2900 3:3500 2:2500 7:10300 8:11000 9:15000 10:17100 11:22400 12:29100}"
mkdir -p bin results
$CC $CFLAGS -o bin/test_eval tests/test_eval.c src/eval.c
$CC $CFLAGS -pthread -o bin/uth_baseline src/uth_baseline.c src/uth_core.c src/eval.c
$CC $CFLAGS -pthread -o bin/uth_collusion src/uth_collusion.c src/uth_core.c src/eval.c -lm
# Phase 4: Merkmalssummen und Regelsuche fuer Flop und River, zwei Durchgaenge
phase4spiel() {
  for spec in $PHASE4_HIST1; do
    ./bin/uth_collusion hist "${spec%%:*}" "${spec##*:}" "$THREADS" 1 results/hist
  done
  python3 analysis/phase4_flop_river.py river
  for spec in $PHASE4_HIST2; do
    n="${spec%%:*}"; nn=$(printf "%02d" "$n")
    ./bin/uth_collusion hist "$n" "${spec##*:}" "$THREADS" 1 results/hist "results/regeln_spiel_n$nn.txt"
  done
  python3 analysis/phase4_flop_river.py alles
}
case "${1:-all}" in
  test) ./bin/test_eval ;;
  run)  ./bin/uth_baseline "$THREADS" results/baseline_preflop.csv ;;
  all)  ./bin/test_eval && ./bin/uth_baseline "$THREADS" results/baseline_preflop.csv ;;
  test3)     ./bin/uth_collusion test quick "$THREADS" && ./bin/uth_collusion check 6 3 && ./bin/uth_collusion check 10 7 &&
             ./bin/uth_collusion check 10 8 100 results/regeln_fein_n06.txt ;;
  test3full) ./bin/uth_collusion test full "$THREADS" ;;
  collusion)
        if [ -z "$2" ] || [ -z "$3" ]; then echo "Aufruf: sh build.sh collusion N ANZAHL  oder  N =ZIEL"; exit 1; fi
        ./bin/uth_collusion run "$2" "$3" "$THREADS" "${SEED:-1}" ;;
  nacht)
        # Zielgroessen n:Verteilungen aus der gemessenen Streuung (siehe sh build.sh auswertung)
        for spec in $NACHT_ZIELE; do
          ./bin/uth_collusion run "${spec%%:*}" "=${spec##*:}" "$THREADS" "${SEED:-1}"
        done
        python3 analysis/auswertung.py ;;
  auswertung) python3 analysis/auswertung.py ;;
  phase4)
        for spec in $PHASE4_ZIELE; do
          n="${spec%%:*}"; nn=$(printf "%02d" "$n")
          ./bin/uth_collusion run "$n" "=${spec##*:}" "$THREADS" 1 "results/phase4_n$nn.csv"
        done
        phase4spiel
        for spec in $PHASE4_TEST; do
          n="${spec%%:*}"; nn=$(printf "%02d" "$n")
          ./bin/uth_collusion run "$n" "=${spec##*:}" "$THREADS" 2 "results/phase4_test_n$nn.csv" "results/regeln_spiel_n$nn.txt"
        done
        eval "$REGELN" ;;
  phase4spiel) phase4spiel ;;
  regeltest)
        if [ -n "$REGELDATEI" ]; then ./bin/uth_collusion regeltest "$THREADS" "$REGELDATEI" | tee results/regeltest_n01.txt
        else ./bin/uth_collusion regeltest "$THREADS" | tee results/regeltest_wizard_n01.txt; fi ;;
  regeln) eval "$REGELN" ;;
  phase5)
        python3 analysis/phase5_praxis.py tabellen
        for spec in $PHASE5_RUNDEN; do
          n="${spec%%:*}"; nn=$(printf "%02d" "$n")
          regel="results/regeln_spiel_n$nn.txt"; [ -f "$regel" ] || regel="results/regeln_spiel_n06.txt"
          pre="results/regeln_preflop_n$nn.txt"; [ "$n" -ge 2 ] && [ -f "$pre" ] || pre="-"
          fein="results/regeln_fein_n$nn.txt"; [ -f "$fein" ] || fein="results/regeln_fein_n06.txt"; [ -f "$fein" ] || fein="-"
          prefein="results/regeln_preflop_fein_n$nn.txt"; [ "$n" -ge 2 ] && [ -f "$prefein" ] || prefein="-"
          ./bin/uth_collusion sim "$n" "${spec##*:}" "$THREADS" 1 results/phase5 "$regel" "$pre" "$fein" "$prefein"
        done | tee results/phase5_sim.txt
        python3 analysis/phase5_praxis.py | tee results/phase5_praxis.txt ;;
  praxis) python3 analysis/phase5_praxis.py | tee results/phase5_praxis.txt ;;
  verfeinerung)
        mkdir -p results/fein
        ./bin/uth_collusion flopdump "$THREADS" results/regeln_spiel_n06.txt results/fein/n01
        python3 analysis/verfeinerung.py flop | tee results/verfeinerung_flop.txt
        ./bin/uth_collusion regeltest "$THREADS" results/regeln_fein_n01.txt | tee results/regeltest_fein_n01.txt
        for spec in $FEIN_RUNDEN; do
          n="${spec%%:*}"; nn=$(printf "%02d" "$n")
          ./bin/uth_collusion sim "$n" "${spec##*:}" "$THREADS" 11 results/fein/anpassung "results/regeln_spiel_n$nn.txt" \
            "results/regeln_preflop_n$nn.txt" "results/regeln_fein_n$nn.txt" - fit
        done | tee results/fein/anpassung.txt
        python3 analysis/verfeinerung.py preflop | tee results/verfeinerung_preflop.txt ;;
  *)    echo "Unbekannt: $1 (test|run|all|test3|test3full|collusion|nacht|auswertung|phase4|phase4spiel|regeltest|regeln|phase5|praxis|verfeinerung)"; exit 1 ;;
esac
