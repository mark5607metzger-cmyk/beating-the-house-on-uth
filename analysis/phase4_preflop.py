#!/usr/bin/env python3
"""
Phase 4, Teil 1: spielbare Preflop-Regeln aus den toten Karten.

Daten: results/phase4_nNN.csv (Regelsuche, seed 1) und results/phase4_test_nNN.csv
(Kontrollstichprobe, seed 2), erzeugt mit  sh build.sh phase4.  Jede Zeile ist eine
Spielerhand mit den exakten Werten  ev_4x  und  ev_check_base  (Check, danach
Basisstrategie) auf ihrer Verteilung. Die toten Karten einer Hand sind die uebrigen
Haende derselben Verteilung.

Eine Preflop-Regel entscheidet nur 4x oder Check; danach wird nach Basisstrategie
weitergespielt. Ihr Gewinn gegenueber der Basisstrategie ist damit je Hand exakt bekannt:
    D = ev_4x - ev_check_base;   Regel weicht ab  ->  +D (Check wird 4x) oder -D (4x wird Check)

Regelfamilien (Schwellen je Startklasse, angepasst auf seed 1, bewertet auf seed 2):
    Outs-Schwelle   4x genau dann, wenn hoechstens k Karten der eigenen Raenge tot sind
    Outs-Tabelle    Entscheidung je Kombination (tote Karten des hohen, des niedrigen Rangs);
                    Kombinationen mit zu wenig Daten folgen der Outs-Schwelle
    Zaehlregel      Punkte = -W_OWN * tote eigene Raenge + tote hoehere Karten;
                    4x genau dann, wenn Punkte >= Schwelle der Klasse. Die Gewichte folgen der
                    Regression unten: eine tote Karte der eigenen Raenge kostet rund viermal so
                    viel, wie eine tote hoehere Karte bringt; tote niedrigere Karten sind fast egal.
Massstaebe:
    perfekte Preflop-Entscheidung (danach Basis)  und  volle Information auf allen Strassen

Nur Standardbibliothek.  Aufruf:  python3 analysis/phase4_preflop.py
"""
import collections
import csv
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
RANKS = "23456789TJQKA"
W_OWN = 4                  # Gewicht einer toten Karte der eigenen Raenge in der Zaehlregel
MIN_CELL = 20              # Outs-Tabelle: kleinere Zellen folgen der Outs-Schwelle


def lade(path, n):
    """Haende mit Merkmalen der toten Karten; nur vollstaendige Verteilungen."""
    deals = collections.defaultdict(dict)
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            try:
                key = (int(r["seed"]), int(r["deal"]))
                seat = int(r["seat"])
                vals = (r["hand"], r["pre_base"] == "4x", float(r["ev_4x"]), float(r["ev_check_base"]),
                        float(r["ev_check_inf"]), float(r["ev_base"]), float(r["ev_inf"]),
                        # nur in Dateien mit Regelspalten (Solver mit Regeldatei), sonst None
                        tuple(float(r[k]) if r.get(k) else None for k in ("ev_check_wiz", "ev_check_bw", "ev_check_regel")))
            except (KeyError, ValueError, TypeError):
                continue
            if int(r["n"]) == n and len(vals[0]) == 4:
                deals[key][seat] = vals
    hands = []
    for key, seats in deals.items():
        if len(seats) != n:
            continue
        cards = {s: ((RANKS.index(v[0][0]), v[0][1]), (RANKS.index(v[0][2]), v[0][3])) for s, v in seats.items()}
        for s, v in seats.items():
            (ra, sa), (rb, sb) = cards[s]
            hi, lo = max(ra, rb), min(ra, rb)
            dead = [c for t, cc in cards.items() if t != s for c in cc]
            cls = RANKS[hi] + RANKS[lo] + ("" if hi == lo else ("s" if sa == sb else "o"))
            dhi = sum(1 for c, _ in dead if c == hi)
            dlo = sum(1 for c, _ in dead if c == lo) if lo != hi else 0
            over = sum(1 for c, _ in dead if c > hi)
            under = sum(1 for c, _ in dead if c < lo)
            hands.append(dict(deal=key, cls=cls, base4=v[1], t4=v[2], cb=v[3], ci=v[4], D=v[2] - v[3],
                              dhi=dhi, dlo=dlo, own=dhi + dlo, over=over, under=under,
                              punkte=-W_OWN * (dhi + dlo) + over,
                              gain_all=v[6] - v[5], ev_base=v[5],
                              cw=v[7][0], cbw=v[7][1], cr=v[7][2]))
    return hands


def mittel_se(per_deal, n):
    """Mittel je Hand und Standardfehler, Stichprobeneinheit ist die Verteilung."""
    xs = [v / n for v in per_deal.values()]
    m = sum(xs) / len(xs)
    var = sum((x - m) ** 2 for x in xs) / (len(xs) - 1)
    return m, math.sqrt(var / len(xs))


def bewerte(hands, n, entscheide):
    """Gewinn einer Preflop-Regel gegenueber der Basisstrategie (danach Basis)."""
    per_deal = collections.defaultdict(float)
    for h in hands:
        per_deal[h["deal"]] += 0.0
        r4 = entscheide(h)
        if r4 != h["base4"]:
            per_deal[h["deal"]] += h["D"] if r4 else -h["D"]
    return mittel_se(per_deal, n)


# ---------------------------------------------------------------- Regeln anpassen

def schwelle_anpassen(train, merkmal, hoch_ist_gut):
    """Je Klasse die Schwelle, die auf den Trainingsdaten den Ertrag maximiert.
    hoch_ist_gut=False: 4x genau dann, wenn merkmal <= k;  True: 4x genau dann, wenn merkmal >= k.
    Rueckgabe {klasse: k}; k = None heisst Basisentscheidung behalten."""
    by = collections.defaultdict(list)
    for h in train:
        by[h["cls"]].append(h)
    regeln = {}
    for cls, hs in by.items():
        base4 = hs[0]["base4"]
        werte = sorted({h[merkmal] for h in hs})
        basis_ertrag = sum(h["D"] for h in hs) if base4 else 0.0
        best, best_k = basis_ertrag, None
        for k in werte:
            if hoch_ist_gut:
                e = sum(h["D"] for h in hs if h[merkmal] >= k)
            else:
                e = sum(h["D"] for h in hs if h[merkmal] <= k)
            if e > best + 1e-12:
                best, best_k = e, k
        nie = 0.0                                   # nie 4x
        if nie > best + 1e-12:
            best, best_k = nie, "nie"
        regeln[cls] = best_k
    return regeln


def schwelle_regel(regeln, merkmal, hoch_ist_gut):
    def f(h):
        k = regeln.get(h["cls"])
        if k is None:
            return h["base4"]
        if k == "nie":
            return False
        return h[merkmal] >= k if hoch_ist_gut else h[merkmal] <= k
    return f


def tabelle_anpassen(train):
    zellen = collections.defaultdict(list)
    for h in train:
        zellen[(h["cls"], h["dhi"], h["dlo"])].append(h["D"])
    return {k: (sum(v) > 0) for k, v in zellen.items() if len(v) >= MIN_CELL}


def tabelle_regel(tab, rueckfall):
    """Zellen mit zu wenig Daten folgen der Outs-Schwelle statt der Basisstrategie: Gerade die
    seltenen Zellen mit vielen toten eigenen Karten sind die teuersten."""
    def f(h):
        e = tab.get((h["cls"], h["dhi"], h["dlo"]))
        return rueckfall(h) if e is None else e
    return f


def regression(train):
    """Kleinste Quadrate fuer D mit Klassenkonstante: Steigungen fuer tote eigene Raenge,
    tote hoehere und tote niedrigere Karten, nur Klassen nahe der Grenze."""
    by = collections.defaultdict(list)
    for h in train:
        by[h["cls"]].append(h)
    rows = []
    for hs in by.values():
        pos = sum(1 for h in hs if h["D"] > 0) / len(hs)
        if not 0.05 <= pos <= 0.95:
            continue
        m = [sum(h[k] for h in hs) / len(hs) for k in ("own", "over", "under", "D")]
        for h in hs:
            rows.append([h["own"] - m[0], h["over"] - m[1], h["under"] - m[2], h["D"] - m[3]])
    a = [[sum(r[i] * r[j] for r in rows) for j in range(3)] + [sum(r[i] * r[3] for r in rows)] for i in range(3)]
    for i in range(3):                                  # Gauss-Elimination 3x3
        p = a[i][i]
        a[i] = [x / p for x in a[i]]
        for j in range(3):
            if j != i:
                a[j] = [x - a[j][i] * y for x, y in zip(a[j], a[i])]
    return [a[i][3] for i in range(3)], len(rows)


# ---------------------------------------------------------------- Ausgabe

def text_outs(k, base4):
    if k is None:
        return "wie Basis ({})".format("4x" if base4 else "Check")
    if k == "nie":
        return "nie 4x"
    return "4x bei hoechstens {} toten eigenen Raengen".format(k)


def text_punkte(k, base4):
    if k is None:
        return "wie Basis ({})".format("4x" if base4 else "Check")
    if k == "nie":
        return "nie 4x"
    return "4x ab {:+d} Punkten".format(k)


def auswerten(n):
    ptrain = os.path.join(RESULTS, "phase4_n{:02d}.csv".format(n))
    ptest = os.path.join(RESULTS, "phase4_test_n{:02d}.csv".format(n))
    if not (os.path.exists(ptrain) and os.path.exists(ptest)):
        return False
    train, test = lade(ptrain, n), lade(ptest, n)
    if len(train) < 1000 or len(test) < 500:
        return False
    ntr, nte = len({h["deal"] for h in train}), len({h["deal"] for h in test})
    print("=" * 100)
    print("n = {} Spieler: Regelsuche auf {} Verteilungen ({} Haende, seed 1), Kontrolle auf {} Verteilungen ({} Haende, seed 2)".format(
        n, ntr, len(train), nte, len(test)))

    beta, nreg = regression(train)
    print("\nEinfluss je toter Karte auf D = EV(4x) - EV(Check), Klassen nahe der Grenze ({} Haende):".format(nreg))
    print("  eigener Rang {:+.4f}   hoehere Karte {:+.4f}   niedrigere Karte {:+.4f}   (Antes)".format(*beta))
    print("  Zaehlregel: Punkte = -{} * tote eigene Raenge + tote hoehere Karten".format(W_OWN))

    outs = schwelle_anpassen(train, "own", False)
    punkte = schwelle_anpassen(train, "punkte", True)
    tab = tabelle_anpassen(train)
    regeln = [
        ("Outs-Schwelle je Klasse", schwelle_regel(outs, "own", False)),
        ("Outs-Tabelle je Klasse", tabelle_regel(tab, schwelle_regel(outs, "own", False))),
        ("Zaehlregel je Klasse", schwelle_regel(punkte, "punkte", True)),
        ("Perfekte Preflop-Entscheidung", lambda h: h["D"] > 0),
    ]
    # Massstab: volle Information auf allen Strassen
    def voll(hands):
        per = collections.defaultdict(float)
        for h in hands:
            per[h["deal"]] += h["gain_all"]
        return mittel_se(per, n)
    v_tr, _ = voll(train)
    v_te, v_te_se = voll(test)
    perfekt_te, _ = bewerte(test, n, regeln[-1][1])

    print("\nGewinn gegenueber der Basisstrategie in % der Ante (Preflop-Regel, danach Basisstrategie)")
    print("  {:<32s} {:>10s} {:>22s} {:>16s} {:>16s}".format("Regel", "Regelsuche", "Kontrolle (SE)", "von Preflop-Max", "von voller Info"))
    zeilen = []
    for name, f in regeln:
        g_tr, _ = bewerte(train, n, f)
        g_te, se = bewerte(test, n, f)
        print("  {:<32s} {:>9.3f}  {:>12.3f} ({:.3f}) {:>15.0f}% {:>15.0f}%".format(
            name, 100 * g_tr, 100 * g_te, 100 * se, 100 * g_te / perfekt_te, 100 * g_te / v_te))
        zeilen.append((name, g_tr, g_te, se, g_te / perfekt_te, g_te / v_te))
    print("  {:<32s} {:>9.3f}  {:>12.3f} ({:.3f}) {:>15s} {:>15.0f}%".format(
        "Volle Information, alle Strassen", 100 * v_tr, 100 * v_te, 100 * v_te_se, "", 100))
    zeilen.append(("Volle Information, alle Strassen", v_tr, v_te, v_te_se, float("nan"), 1.0))

    # Regelliste je Klasse mit Beitrag auf der Kontrollstichprobe
    by_tr = collections.defaultdict(list)
    for h in train:
        by_tr[h["cls"]].append(h)
    beitrag_o, beitrag_p = collections.defaultdict(float), collections.defaultdict(float)
    fo, fp = regeln[0][1], regeln[2][1]
    for h in test:
        for f, acc in ((fo, beitrag_o), (fp, beitrag_p)):
            r4 = f(h)
            if r4 != h["base4"]:
                acc[h["cls"]] += (h["D"] if r4 else -h["D"]) / len(test)
    liste = []
    for cls, hs in by_tr.items():
        base4 = hs[0]["base4"]
        if outs[cls] is None and punkte[cls] is None:
            continue
        liste.append((beitrag_p[cls], cls, base4, len(hs) / len(train), sum(h["D"] for h in hs) / len(hs),
                      outs[cls], punkte[cls], beitrag_o[cls]))
    liste.sort(reverse=True)
    print("\nRegeln je Startklasse, sortiert nach Beitrag der Zaehlregel auf der Kontrollstichprobe (% der Ante je Hand):")
    print("  {:<5s} {:<6s} {:>7s}  {:<42s} {:>8s}  {:<20s} {:>8s}".format(
        "Hand", "Basis", "Anteil", "Outs-Schwelle", "Beitrag", "Zaehlregel", "Beitrag"))
    for bp, cls, base4, anteil, md, ko, kp, bo in liste[:30]:
        print("  {:<5s} {:<6s} {:>6.2f}%  {:<42s} {:>7.3f}   {:<20s} {:>7.3f}".format(
            cls, "4x" if base4 else "Check", 100 * anteil, text_outs(ko, base4), 100 * bo, text_punkte(kp, base4), 100 * bp))
    print("  ... {} Klassen mit Regel insgesamt, vollstaendige Liste in results/phase4_regeln_n{:02d}.csv".format(len(liste), n))

    with open(os.path.join(RESULTS, "phase4_regeln_n{:02d}.csv".format(n)), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hand", "base", "share_of_hands", "mean_D_train", "outs_rule_max_dead_own", "outs_rule_gain_test",
                    "count_rule_min_points", "count_rule_gain_test"])
        for bp, cls, base4, anteil, md, ko, kp, bo in sorted(liste, key=lambda x: x[1]):
            w.writerow([cls, "4x" if base4 else "check", "{:.5f}".format(anteil), "{:.5f}".format(md),
                        "" if ko is None else ko, "{:.6f}".format(bo), "" if kp is None else kp, "{:.6f}".format(bp)])
    with open(os.path.join(RESULTS, "phase4_preflop_summary.csv"), "a", newline="") as f:
        w = csv.writer(f)
        for name, g_tr, g_te, se, a, b in zeilen:
            w.writerow([n, ntr, nte, name, "{:.6f}".format(g_tr), "{:.6f}".format(g_te), "{:.6f}".format(se),
                        "{:.4f}".format(a), "{:.4f}".format(b)])

    # Vergleich mit Stephen How: Wert von 4x gegen Check (danach optimal) ohne tote eigene Raenge
    print("\nWert von 4x gegenueber Check (danach informiert optimal), keine eigene Karte tot, in % der Ante:")
    for cls in ("Q8o", "K4o", "22"):
        v = [h["t4"] - h["ci"] for h in train + test if h["cls"] == cls and h["own"] == 0]
        if len(v) > 1:
            m = sum(v) / len(v)
            se = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1) / len(v))
            print("  {:<4s} {:+.1f} (SE {:.1f}, {} Haende)".format(cls, 100 * m, 100 * se, len(v)))
    return True


def main():
    summary = os.path.join(RESULTS, "phase4_preflop_summary.csv")
    with open(summary, "w", newline="") as f:
        csv.writer(f).writerow(["n", "deals_train", "deals_test", "rule", "gain_train", "gain_test", "gain_test_se",
                                "share_of_preflop_max", "share_of_full_information"])
    done = [n for n in range(2, 13) if auswerten(n)]
    if not done:
        print("Keine Phase-4-Daten gefunden. Erst erzeugen: sh build.sh phase4")
    else:
        print("\ngeschrieben: results/phase4_preflop_summary.csv und results/phase4_regeln_nNN.csv fuer n =",
              ", ".join(str(n) for n in done))


if __name__ == "__main__":
    main()
