#!/usr/bin/env python3
"""
Phase 4, Teil 4: die komplette spielbare Strategie auf der Kontrollstichprobe.

Bisher wurde nach der Preflop-Regel mit der exakten Basisstrategie weitergespielt, die am Flop
und River niemand von Hand spielen kann. Hier wird jede Stufe durch eine spielbare Regel ersetzt
und exakt bewertet. Daten: results/phase4_test_nNN.csv (seed 2), gerechnet mit der Regeldatei
results/regeln_spiel_nNN.txt (Spalten ev_check_wiz, ev_check_bw, ev_check_regel).

Strategien (Gewinn je Hand gegen die exakte Basisstrategie, deren EV -0,021850 exakt bekannt ist):
    Spielbare Basis        Preflop nach Basistabelle, Flop und River nach den Regeln ohne Information
    Karte + Basis exakt    Strategiekarte preflop, danach exakte Basis (nicht von Hand spielbar)
    Karte + Regeln ohne    Strategiekarte preflop, Flop und River nach den Regeln ohne Information
    Komplett mit Karte     Strategiekarte preflop, Flop und River nach den Regeln mit toten Karten
    Komplett mit Merkregel Merkregel preflop, Flop und River nach den Regeln mit toten Karten
    Volle Information      Obergrenze
Dazu je n die volle Information auf beiden unabhaengigen Stichproben (seed 1 und seed 2) und ihr
gewichtetes Mittel.
Dazu die exakten Werte der Regeln ohne Information fuer n = 1 (sh build.sh regeltest), die fuer
jedes n gelten: results/regeltest_n01.txt (Regeln dieses Projekts) und
results/regeltest_wizard_n01.txt (Regeln des Wizard of Odds).

Nur Standardbibliothek.  Aufruf:  python3 analysis/phase4_komplett.py
"""
import collections
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase4_preflop as p4      # noqa: E402
import phase4_grafiken as gr     # noqa: E402

RESULTS = p4.RESULTS
RANKS = p4.RANKS
EV0 = -0.021850


def karte_regel(n, datei="phase4_grenzen_n{:02d}.csv"):
    """Strategiekarte: 4x genau dann, wenn die Zahl toter eigener Karten die Stufe der Hand nicht uebersteigt."""
    stufe = gr.stufen_je_hand(n, datei)
    if stufe is None:
        return None

    def f(h):
        lv = stufe[h["cls"]]
        return lv == 4 or (lv > 0 and h["own"] <= lv - 1)
    return f


def merk_regel(n, datei="phase4_merkregel.csv"):
    """Merkregel (Zaehlgrenze je hoher Karte, Paare nach toten eigenen Karten, sonst Basis)."""
    m = gr.merkregel(n, datei)
    if m is None:
        return None
    a, b, c = int(m["count_weight_higher"]), int(m["count_weight_own"]), int(m["count_suited_bonus"])
    schwelle = {}
    for key, hi in (("T_K", 11), ("T_Q", 10), ("T_J", 9), ("T_T", 8), ("T_9", 7), ("T_8", 6)):
        v = m.get(key, "")
        if v != "":
            schwelle[hi] = None if v == "never" else float(v)
    paare = [99 if m[k] == "nie" else RANKS.index(m[k][0]) for k in ("pairs_dead0", "pairs_dead1", "pairs_dead2")]

    def f(h):
        cls = h["cls"]
        hi, lo = RANKS.index(cls[0]), RANKS.index(cls[1])
        if hi == lo:
            return hi >= paare[min(h["own"], 2)]
        if hi not in schwelle:
            return h["base4"]
        t = schwelle[hi]
        if t is None:
            return False
        return lo + 2 + a * h["over"] - b * h["own"] + (c if cls[2] == "s" else 0) >= t
    return f


def regeltest(name):
    """Exakter EV der Regeln ohne Information aus der Ausgabe von  uth_collusion regeltest, sonst None."""
    path = os.path.join(RESULTS, name)
    if not os.path.exists(path):
        return None
    with open(path) as f:
        text = f.read().replace("\r", "\n")
    if "REGELTEST BESTANDEN" not in text:
        return None
    for line in text.split("\n"):
        if line.strip().startswith("Flop und River nach Regel ohne Information:"):
            return float(line.split(":")[1])
    return None


def auswerten(n, summary, exakt):
    path = os.path.join(RESULTS, "phase4_test_n{:02d}.csv".format(n))
    if not os.path.exists(path):
        return False
    hands = p4.lade(path, n)
    if len(hands) < 500 or hands[0]["cr"] is None:
        return False
    karte, merk = karte_regel(n), merk_regel(n)
    if karte is None or merk is None:
        return False
    nd = len({h["deal"] for h in hands})

    def gewinn(wert):
        per = collections.defaultdict(float)
        for h in hands:
            per[h["deal"]] += wert(h) - h["ev_base"]
        return p4.mittel_se(per, n)

    strategien = [
        ("Spielbare Basis ohne Information", lambda h: h["t4"] if h["base4"] else h["cw"]),
        ("Basis preflop und Flop exakt, River nach Regel ohne Information", lambda h: h["t4"] if h["base4"] else h["cbw"]),
        ("Karte + exakte Basis danach", lambda h: h["t4"] if karte(h) else h["cb"]),
        ("Karte + Regeln ohne Information danach", lambda h: h["t4"] if karte(h) else h["cw"]),
        ("Komplett spielbar: Karte + Regeln mit toten Karten", lambda h: h["t4"] if karte(h) else h["cr"]),
        ("Komplett spielbar: Merkregel + Regeln mit toten Karten", lambda h: h["t4"] if merk(h) else h["cr"]),
        ("Basis preflop + Regeln mit toten Karten danach", lambda h: h["t4"] if h["base4"] else h["cr"]),
        # Obergrenze fuer jede Preflop-Regel, wenn danach nach den Regeln mit toten Karten gespielt wird
        ("Perfekte Preflop-Entscheidung + Regeln mit toten Karten danach", lambda h: max(h["t4"], h["cr"])),
        ("Volle Information", lambda h: h["ev_base"] + h["gain_all"]),
    ]
    print("=" * 100)
    print("n = {} Spieler: Kontrollstichprobe {} Verteilungen ({} Haende, seed 2)".format(n, nd, len(hands)))
    print("  {:<64s} {:>10s} {:>9s} {:>12s}".format("Strategie", "Gewinn", "(SE)", "Hausvorteil"))
    out = {}
    for name, f in strategien:
        g, se = gewinn(f)
        out[name] = (g, se)
        print("  {:<64s} {:>+9.3f}% {:>8.3f}  {:>10.2f} %".format(name, 100 * g, 100 * se, -100 * (EV0 + g)))
        summary.writerow([n, nd, name, "{:.6f}".format(g), "{:.6f}".format(se), "{:.6f}".format(EV0 + g)])
    if exakt is not None:
        g, se = out["Spielbare Basis ohne Information"]
        z = (EV0 + g - exakt) / se
        print("  Gegenprobe: Regeln ohne Information exakt {:.6f}, hier {:.6f}, Abweichung {:+.1f} SE{}".format(
            exakt, EV0 + g, z, "" if abs(z) < 3.5 else "   WARNUNG: Regeldatei und Regeltest passen nicht zusammen"))
    # Wert der Information fuer einen Spieler, der von Hand spielt: gepaart auf denselben Haenden
    per = collections.defaultdict(float)
    for h in hands:
        per[h["deal"]] += (h["t4"] if karte(h) else h["cr"]) - (h["t4"] if h["base4"] else h["cw"])
    g, se = p4.mittel_se(per, n)
    print("  {:<64s} {:>+9.3f}% {:>8.3f}".format("Komplett mit Karte minus spielbare Basis (Wert der offenen Karten)", 100 * g, 100 * se))
    summary.writerow([n, nd, "Komplett mit Karte minus spielbare Basis", "{:.6f}".format(g), "{:.6f}".format(se), ""])
    beide_stichproben(n, hands, summary)
    return True


def beide_stichproben(n, hands, summary):
    """Volle Information auf Suchdaten (seed 1, = Phase 3) und Kontrolle (seed 2): die beiden Stichproben
    sind unabhaengig, also ist ihr gewichtetes Mittel die beste Schaetzung von EV(n)."""
    path = os.path.join(RESULTS, "phase4_n{:02d}.csv".format(n))
    if not os.path.exists(path):
        return
    teile = []
    for hs in (p4.lade(path, n), hands):
        per = collections.defaultdict(float)
        for h in hs:
            per[h["deal"]] += h["gain_all"]
        teile.append((len(per),) + p4.mittel_se(per, n))
    (n1, g1, s1), (n2, g2, s2) = teile
    z = (g2 - g1) / (s1 * s1 + s2 * s2) ** 0.5
    w1, w2 = 1 / (s1 * s1), 1 / (s2 * s2)
    g, se = (w1 * g1 + w2 * g2) / (w1 + w2), (1 / (w1 + w2)) ** 0.5
    print("  Volle Information: Suchdaten {:+.3f}% ({:.3f}, {} Verteilungen), Kontrolle {:+.3f}% ({:.3f}), "
          "Differenz {:+.1f} SE".format(100 * g1, 100 * s1, n1, 100 * g2, 100 * s2, z))
    print("  {:<64s} {:>+9.3f}% {:>8.3f}  {:>10.2f} %".format(
        "Volle Information, beide Stichproben ({} Verteilungen)".format(n1 + n2), 100 * g, 100 * se, -100 * (EV0 + g)))
    summary.writerow([n, n1 + n2, "Volle Information, beide Stichproben", "{:.6f}".format(g), "{:.6f}".format(se),
                      "{:.6f}".format(EV0 + g)])


def main():
    with open(os.path.join(RESULTS, "phase4_komplett_summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "deals_test", "strategy", "gain_vs_exact_base", "se", "ev"])
        exakt, wizard = regeltest("regeltest_n01.txt"), regeltest("regeltest_wizard_n01.txt")
        print("Exakt fuer einen Spieler ohne Information (gilt fuer jedes n), Hausvorteil in % der Ante:")
        print("  exakte Basisstrategie {:.3f}".format(-100 * EV0))
        for name, v in (("Regeln ohne Information, exakt", exakt), ("Regeln des Wizard of Odds, exakt", wizard)):
            if v is not None:
                print("  {:<32s} {:.3f}".format(name, -100 * v))
                w.writerow([1, 0, name, "{:.6f}".format(v - EV0), "0.000000", "{:.6f}".format(v)])
        done = [n for n in range(2, 13) if auswerten(n, w, exakt)]
    if not done:
        print("Keine Kontrolldaten mit Regelspalten gefunden. Erst erzeugen: sh build.sh phase4spiel")
    else:
        print("\ngeschrieben: results/phase4_komplett_summary.csv fuer n =", ", ".join(str(n) for n in done))


if __name__ == "__main__":
    main()
