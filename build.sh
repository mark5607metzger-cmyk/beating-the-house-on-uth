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
#   phase4               Phase 4: Daten mit den Preflop-Werten je Hand fuer reale Tische (n = 2 bis 6) nach
#                        results/phase4_nNN.csv (Regelsuche, SEED 1) und results/phase4_test_nNN.csv
#                        (Kontrollstichprobe, SEED 2); etwa 2,5 Stunden, fortsetzbar. Danach Regelauswertung.
#   regeln               Phase 4: Preflop-Regeln aus den vorhandenen Phase-4-Daten ableiten und bewerten
#
# Umgebungsvariablen:  THREADS=8   SEED=1   NACHT_ZIELE="n:anzahl ..."
set -e
cd "$(dirname "$0")"
CC="${CC:-cc}"
CFLAGS="${CFLAGS:--O3 -Wall -Wextra -std=gnu11}"
THREADS="${THREADS:-8}"
PHASE4_ZIELE="${PHASE4_ZIELE:-6:7600 5:5200 4:2900 3:1900 2:800}"
PHASE4_TEST="${PHASE4_TEST:-6:2500 5:1700 4:1000 3:650 2:300}"
NACHT_ZIELE="${NACHT_ZIELE:-6:7600 5:5200 4:2900 3:1900 2:800 7:10300 8:11000 9:15000 10:17100 11:22400 12:29100}"
mkdir -p bin results
$CC $CFLAGS -o bin/test_eval tests/test_eval.c src/eval.c
$CC $CFLAGS -pthread -o bin/uth_baseline src/uth_baseline.c src/uth_core.c src/eval.c
$CC $CFLAGS -pthread -o bin/uth_collusion src/uth_collusion.c src/uth_core.c src/eval.c -lm
case "${1:-all}" in
  test) ./bin/test_eval ;;
  run)  ./bin/uth_baseline "$THREADS" results/baseline_preflop.csv ;;
  all)  ./bin/test_eval && ./bin/uth_baseline "$THREADS" results/baseline_preflop.csv ;;
  test3)     ./bin/uth_collusion test quick "$THREADS" && ./bin/uth_collusion check 6 3 && ./bin/uth_collusion check 10 7 ;;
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
        for spec in $PHASE4_TEST; do
          n="${spec%%:*}"; nn=$(printf "%02d" "$n")
          ./bin/uth_collusion run "$n" "=${spec##*:}" "$THREADS" 2 "results/phase4_test_n$nn.csv"
        done
        python3 analysis/phase4_preflop.py ;;
  regeln) python3 analysis/phase4_preflop.py ;;
  *)    echo "Unbekannt: $1 (test|run|all|test3|test3full|collusion|nacht|auswertung|phase4|regeln)"; exit 1 ;;
esac
