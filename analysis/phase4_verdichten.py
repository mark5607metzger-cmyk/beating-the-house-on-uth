#!/usr/bin/env python3
"""
Phase 4, Teil 2: die Preflop-Regeln auf eine merkbare Form verdichten.

Ausgangspunkt ist die Outs-Schwelle je Startklasse aus phase4_preflop.py (eine Zahl je
Klasse, am Tisch nicht spielbar). Hier werden drei kuerzere Formen angepasst und gemessen:

    Grenztabelle       Die Haende einer Reihe (gleiche hohe Karte, suited oder offsuit) sind nach
                       dem Kicker geordnet. Je Reihe und je Anzahl toter eigener Karten (0, 1, 2,
                       3 und mehr) gibt es einen niedrigsten Kicker, ab dem 4x gespielt wird.
                       Paare bilden eine eigene Reihe, geordnet nach dem Rang.
    Gekuerzte Tabelle  Nur die K wichtigsten Eintraege der Grenztabelle, alle anderen wie Basis.
    Verschiebung       Eine Zahl je Anzahl toter eigener Karten: Die Grenze der Basisstrategie
                       wandert in den Reihen K, Q und J um s Kicker nach unten oder oben.
                       Dazu die Grenze der Paare. Alles andere wie Basis.

Angepasst wird nur auf den Suchdaten (seed 1), bewertet nur auf der Kontrollstichprobe (seed 2).
Der Gewinn einer Regel ist je Hand exakt: D = ev_4x - ev_check_base, siehe phase4_preflop.py.

Nur Standardbibliothek.  Aufruf:  python3 analysis/phase4_verdichten.py
"""
import collections
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase4_preflop as p4   # noqa: E402

RESULTS = p4.RESULTS
RANKS = p4.RANKS
DMAX = 3                       # tote eigene Karten: 0, 1, 2, 3 und mehr
KUERZEN = (4, 8, 12, 16, 24)   # Groessen der gekuerzten Tabelle
EPS = 1e-9
MIN_REIHE = 5e-5               # Zaehlgrenze: Mindestertrag einer Reihe auf den Suchdaten (Antes je Hand)
GEWICHTE = [(a, b) for a in (0, 1, 2) for b in (2, 3, 4, 5, 6)]   # (tote hoehere, tote eigene)


def zerlege(cls):
    """Klasse -> (Reihe, Stufe, Rang der hohen Karte). Reihe = (hoher Rang, 's' oder 'o') oder 'P';
    Stufe = Rang des Kickers bzw. des Paars."""
    hi, lo = RANKS.index(cls[0]), RANKS.index(cls[1])
    if hi == lo:
        return "P", hi
    return (hi, cls[2]), lo


def reihen_name(reihe):
    return "Paare" if reihe == "P" else RANKS[reihe[0]] + "x" + reihe[1]


def stufen(reihe):
    """Anzahl moeglicher Grenzen einer Reihe: Grenze g heisst 4x ab Stufe g, g = Ende heisst nie."""
    return 13 if reihe == "P" else reihe[0]


def hand_name(reihe, g):
    """Schwaechste Hand, die bei Grenze g noch 4x spielt."""
    if g >= stufen(reihe):
        return "nie"
    if reihe == "P":
        return RANKS[g] * 2 + "+"
    return RANKS[reihe[0]] + RANKS[g] + reihe[1] + "+"


def basis_grenzen():
    """Grenze der Basisstrategie je Reihe aus results/baseline_preflop.csv."""
    g = {}
    with open(os.path.join(RESULTS, "baseline_preflop.csv"), newline="") as f:
        for r in csv.DictReader(f):
            reihe, st = zerlege(r["hand"])
            g.setdefault(reihe, stufen(reihe))
            if r["decision"] == "4x":
                g[reihe] = min(g[reihe], st)
    return g


def vorbereiten(hands):
    for h in hands:
        h["reihe"], h["stufe"] = zerlege(h["cls"])
        h["d"] = min(h["own"], DMAX)


def ertraege(train):
    """G[reihe][d][g] = Summe von D ueber die Haende der Reihe mit d toten eigenen Karten und Stufe >= g."""
    G = {}
    for h in train:
        r = h["reihe"]
        if r not in G:
            G[r] = [[0.0] * (stufen(r) + 1) for _ in range(DMAX + 1)]
        G[r][h["d"]][h["stufe"]] += h["D"]
    for r, tab in G.items():
        for zeile in tab:
            for g in range(stufen(r) - 1, -1, -1):
                zeile[g] += zeile[g + 1]
    return G


def tabelle_anpassen(G, basis):
    """Beste Grenze je Reihe und d, mit der Nebenbedingung, dass mehr tote eigene Karten die Grenze
    nie senken. Bei Gleichstand bleibt die Basisgrenze. (Ein zusaetzlicher Signifikanzfilter je
    Eintrag wurde geprueft und verworfen: Er senkt den Ertrag auf den Kontrolldaten eher.)"""
    tab = {}
    for r, g_r in G.items():
        m = stufen(r) + 1
        best = [[0.0] * m for _ in range(DMAX + 1)]
        woher = [[0] * m for _ in range(DMAX + 1)]
        for d in range(DMAX + 1):
            lauf, lauf_g = -1e300, 0
            for g in range(m):
                vor = best[d - 1][g] if d else 0.0
                if vor > lauf + EPS:
                    lauf, lauf_g = vor, g
                best[d][g] = g_r[d][g] + (EPS if g == basis[r] else 0.0) + lauf
                woher[d][g] = lauf_g
        g = max(range(m), key=lambda x: best[DMAX][x])
        grenzen = [0] * (DMAX + 1)
        for d in range(DMAX, -1, -1):
            grenzen[d] = g
            g = woher[d][g]
        tab[r] = grenzen
    return tab


def tabellen_regel(tab, basis):
    def f(h):
        g = tab.get(h["reihe"])
        return h["stufe"] >= (basis[h["reihe"]] if g is None else g[h["d"]])
    return f


def eintraege(tab, G, basis, nhands):
    """Eintraege der Tabelle, die von der Basis abweichen, mit ihrem Ertrag auf den Suchdaten."""
    liste = []
    for r, grenzen in tab.items():
        for d, g in enumerate(grenzen):
            if g != basis[r] and not (r == "P" and d > 2):
                liste.append(((G[r][d][g] - G[r][d][basis[r]]) / nhands, r, d, g))
    liste.sort(key=lambda e: (-e[0], reihen_name(e[1]), e[2]))
    return liste


def gekuerzt(liste, basis, k):
    tab = {}
    for _, r, d, g in liste[:k]:
        tab.setdefault(r, [basis[r]] * (DMAX + 1))[d] = g
    return tab


def verschiebung_anpassen(G, basis, reihen, getrennt):
    """Je d eine Verschiebung s: Grenze = Basisgrenze + s in allen angegebenen Reihen.
    getrennt=True: eigene Verschiebung fuer suited und offsuit."""
    gruppen = (("s",), ("o",)) if getrennt else (("s", "o"),)
    shifts = {}
    for typen in gruppen:
        rs = [r for r in reihen if r in G and r[1] in typen]
        for d in range(DMAX + 1):
            best, best_s = -1e300, 0
            for s in sorted(range(-12, 14), key=abs):          # bei Gleichstand die kleinere Verschiebung
                e = sum(G[r][d][min(max(basis[r] + s, 0), stufen(r))] for r in rs)
                if e > best + EPS:
                    best, best_s = e, s
            for t in typen:
                shifts[(t, d)] = best_s
    return shifts


def verschiebung_tabelle(shifts, basis, reihen, paare):
    tab = {r: [min(max(basis[r] + shifts[(r[1], d)], 0), stufen(r)) for d in range(DMAX + 1)] for r in reihen}
    if paare is not None:
        tab["P"] = paare
    return tab


def zaehl_anpassen(train, basis, a, b, nhands, bonus=None):
    """Zaehlgrenze je Reihe: 4x genau dann, wenn  Kickerwert + a * tote hoehere - b * tote eigene >= T.
    Kickerwert = 2..13 fuer 2..K. Je Reihe das beste T auf den Suchdaten; Reihen, in denen das
    weniger als MIN_REIHE bringt, bleiben bei der Basis. Paare und Asse sind nicht enthalten.
    bonus = c: nur ein T je hoher Karte, suited-Haende bekommen c Punkte dazu (T suited = T - c)."""
    by = collections.defaultdict(list)
    for h in train:
        r = h["reihe"]
        if r != "P" and r[0] < 12:
            sc = h["stufe"] + 2 + a * h["over"] - b * h["own"]
            if bonus is None:
                by[r].append((sc, h["D"], h["base4"]))
            else:
                by[r[0]].append((sc + (bonus if r[1] == "s" else 0), h["D"], h["base4"]))
    grenzen = {}
    for r, hs in by.items():
        hs.sort(reverse=True)
        basis_ertrag = sum(d for _, d, b4 in hs if b4)
        best, best_t, lauf = 0.0, None, 0.0          # None = nie 4x
        for i, (sc, d, _) in enumerate(hs):
            lauf += d
            if (i + 1 == len(hs) or hs[i + 1][0] != sc) and lauf > best + EPS:
                best, best_t = lauf, sc
        if (best - basis_ertrag) / nhands >= MIN_REIHE:
            if bonus is None:
                grenzen[r] = best_t
            else:
                grenzen[(r, "o")] = best_t
                grenzen[(r, "s")] = None if best_t is None else best_t - bonus
    return grenzen


def zaehl_regel(grenzen, a, b, tab_paare, basis):
    paare = tabellen_regel({"P": tab_paare} if tab_paare else {}, basis)

    def f(h):
        r = h["reihe"]
        if r == "P":
            return paare(h)
        if r not in grenzen:
            return h["base4"]
        t = grenzen[r]
        return t is not None and h["stufe"] + 2 + a * h["over"] - b * h["own"] >= t
    return f


def zeige_tabelle(tab, basis, nur=None):
    print("  {:<7s} {:<7s} {:<10s} {:<10s} {:<10s} {:<10s}".format("Reihe", "Basis", "0 tot", "1 tot", "2 tot", "3+ tot"))
    for r in sorted(tab, key=lambda x: (x == "P", -x[0] if x != "P" else 0, x[1] if x != "P" else "")):
        if tab[r] == [basis[r]] * (DMAX + 1) or (nur and r not in nur):
            continue
        print("  {:<7s} {:<7s} ".format(reihen_name(r), hand_name(r, basis[r])) +
              " ".join("{:<10s}".format("-" if r == "P" and d > 2 else hand_name(r, g) if g != basis[r] else ".")
                       for d, g in enumerate(tab[r])))


def auswerten(n, summary):
    ptrain = os.path.join(RESULTS, "phase4_n{:02d}.csv".format(n))
    ptest = os.path.join(RESULTS, "phase4_test_n{:02d}.csv".format(n))
    if not (os.path.exists(ptrain) and os.path.exists(ptest)):
        return False
    train, test = p4.lade(ptrain, n), p4.lade(ptest, n)
    if len(train) < 1000 or len(test) < 500:
        return False
    vorbereiten(train)
    vorbereiten(test)
    basis = basis_grenzen()
    G = ertraege(train)
    ntr, nte = len({h["deal"] for h in train}), len({h["deal"] for h in test})
    print("=" * 100)
    print("n = {} Spieler: Regelsuche auf {} Verteilungen (seed 1), Kontrolle auf {} Verteilungen (seed 2)".format(n, ntr, nte))

    outs = p4.schwelle_anpassen(train, "own", False)
    f_outs = p4.schwelle_regel(outs, "own", False)
    tab = tabelle_anpassen(G, basis)
    liste = eintraege(tab, G, basis, len(train))
    kqj = [(hi, t) for hi in (11, 10, 9) for t in "so"]
    s_gem = verschiebung_anpassen(G, basis, kqj, False)
    s_get = verschiebung_anpassen(G, basis, kqj, True)
    paare = tab.get("P")
    tab_gem = verschiebung_tabelle(s_gem, basis, kqj, paare)
    tab_get = verschiebung_tabelle(s_get, basis, kqj, paare)
    tab_ohne = verschiebung_tabelle(s_gem, basis, kqj, None)
    tab_nie = {r: (g[:DMAX] + [stufen(r)] if r != "P" else g) for r, g in tab_gem.items()}
    tab_klein = dict(tab_gem)
    tab_klein.update({r: g for r, g in tab.items() if r != "P" and r[0] < 9})
    npaare = sum(1 for g in (paare or [])[:3] if g != basis["P"])
    nklein = sum(1 for r, g in tab.items() if r != "P" and r[0] < 9 for x in g if x != basis[r])

    # Zaehlgrenze je Reihe: Gewichte auf den Suchdaten waehlen
    zaehl = {}
    for a, b in GEWICHTE:
        gr = zaehl_anpassen(train, basis, a, b, len(train))
        zaehl[(a, b)] = (p4.bewerte(train, n, zaehl_regel(gr, a, b, paare, basis))[0], gr)
    (za, zb), (_, z_gr) = max(zaehl.items(), key=lambda kv: kv[1][0])
    _, z0_gr = zaehl[(0, zb)] if (0, zb) in zaehl else (None, {})
    bon = {c: zaehl_anpassen(train, basis, za, zb, len(train), c) for c in range(0, 5)}
    zc = max(bon, key=lambda c: p4.bewerte(train, n, zaehl_regel(bon[c], za, zb, paare, basis))[0])

    regeln = [
        ("Outs-Schwelle je Klasse", "{} Klassen".format(sum(1 for v in outs.values() if v is not None)), f_outs),
        ("  davon nur 4x -> Check", "", lambda h: h["base4"] and f_outs(h)),
        ("  davon nur Check -> 4x", "", lambda h: h["base4"] or f_outs(h)),
        ("Grenztabelle je Reihe", "{} Eintraege".format(len(liste)), tabellen_regel(tab, basis)),
    ]
    for k in KUERZEN:
        if k < len(liste):
            regeln.append(("Gekuerzte Tabelle", "{} Eintraege".format(k), tabellen_regel(gekuerzt(liste, basis, k), basis)))
    regeln += [
        ("Verschiebung K/Q/J + Paare", "4 + {} Zahlen".format(npaare), tabellen_regel(tab_gem, basis)),
        ("  ab 3 toten eigenen nie 4x", "3 + {} Zahlen".format(npaare), tabellen_regel(tab_nie, basis)),
        ("  suited/offsuit getrennt", "8 + {} Zahlen".format(npaare), tabellen_regel(tab_get, basis)),
        ("  ohne Paare", "4 Zahlen", tabellen_regel(tab_ohne, basis)),
        ("  mit Reihen T und darunter", "4 + {} Zahlen".format(npaare + nklein), tabellen_regel(tab_klein, basis)),
        ("Zaehlgrenze je Reihe + Paare ({}/{})".format(za, zb), "{} + {} Zahlen".format(len(z_gr), npaare),
         zaehl_regel(z_gr, za, zb, paare, basis)),
        ("  ein T je hoher Karte, suited +{}".format(zc), "{} + 1 + {} Zahlen".format(len(bon[zc]) // 2, npaare),
         zaehl_regel(bon[zc], za, zb, paare, basis)),
        ("  ohne tote hoehere Karten (0/{})".format(zb), "{} + {} Zahlen".format(len(z0_gr), npaare),
         zaehl_regel(z0_gr, 0, zb, paare, basis)),
        ("Perfekte Preflop-Entscheidung", "", lambda h: h["D"] > 0),
    ]
    perfekt, _ = p4.bewerte(test, n, regeln[-1][2])
    ref, _ = p4.bewerte(test, n, f_outs)
    print("\nGewinn gegenueber der Basisstrategie in % der Ante (Preflop-Regel, danach Basisstrategie)")
    print("  {:<38s} {:<16s} {:>10s} {:>18s} {:>15s} {:>16s}".format(
        "Regel", "Umfang", "Regelsuche", "Kontrolle (SE)", "von Outs-Schw.", "von Preflop-Max"))
    for name, umfang, f in regeln:
        g_tr, _ = p4.bewerte(train, n, f)
        g_te, se = p4.bewerte(test, n, f)
        print("  {:<38s} {:<16s} {:>9.3f}  {:>9.3f} ({:.3f}) {:>14.0f}% {:>15.0f}%".format(
            name, umfang, 100 * g_tr, 100 * g_te, 100 * se, 100 * g_te / ref, 100 * g_te / perfekt))
        summary.writerow([n, ntr, nte, name.strip(), umfang, "{:.6f}".format(g_tr), "{:.6f}".format(g_te),
                          "{:.6f}".format(se), "{:.4f}".format(g_te / ref), "{:.4f}".format(g_te / perfekt)])

    print("\nVerschiebung der Basisgrenze in den Reihen K, Q, J (Kickerstufen; negativ = lockerer):")
    print("  tote eigene Karten:      0     1     2    3+")
    print("  gemeinsam            " + " ".join("{:+5d}".format(s_gem[("s", d)]) for d in range(DMAX + 1)))
    print("  suited               " + " ".join("{:+5d}".format(s_get[("s", d)]) for d in range(DMAX + 1)))
    print("  offsuit              " + " ".join("{:+5d}".format(s_get[("o", d)]) for d in range(DMAX + 1)))
    print("\nZaehlgrenze je Reihe: 4x genau dann, wenn  Kickerwert (2..13) + a * tote hoehere Karten - b * tote eigene Karten >= T")
    print("  Gewinn auf den Suchdaten in % der Ante je Gewichtspaar (a/b):  " +
          "  ".join("{}/{}: {:.3f}".format(a, b, 100 * zaehl[(a, b)][0]) for a, b in GEWICHTE))
    print("  gewaehlt a = {}, b = {}:  ".format(za, zb) + "   ".join(
        "{} T = {}".format(reihen_name(r), "nie" if t is None else "{:+g}".format(t))
        for r, t in sorted(z_gr.items(), key=lambda x: (-x[0][0], x[0][1]))))
    print("  ein T je hoher Karte, suited zaehlt {} Punkte mehr:  ".format(zc) + "   ".join(
        "{} T = {}".format(RANKS[r[0]], "nie" if t is None else "{:+g}".format(t))
        for r, t in sorted(bon[zc].items(), key=lambda x: -x[0][0]) if r[1] == "o"))
    print("\nVerschiebungsregel als Tabelle (schwaechste Hand mit 4x; Punkt = wie Basis):")
    zeige_tabelle(tab_gem, basis)
    print("\nGrenztabelle (schwaechste Hand mit 4x; Punkt = wie Basis):")
    zeige_tabelle(tab, basis)
    print("\nDie wichtigsten Eintraege der Grenztabelle (Ertrag auf den Suchdaten in % der Ante):")
    for e, r, d, g in liste[:max(KUERZEN)]:
        print("  {:<6s} {} tote eigene Karten: 4x ab {:<6s} (Basis {:<5s}) {:+.3f}".format(
            reihen_name(r), "3+" if d == DMAX else d, hand_name(r, g), hand_name(r, basis[r]), 100 * e))

    with open(os.path.join(RESULTS, "phase4_grenzen_n{:02d}.csv".format(n)), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row", "base", "dead0", "dead1", "dead2", "dead3plus", "shift_rule_dead0", "shift_rule_dead1",
                    "shift_rule_dead2", "shift_rule_dead3plus", "count_weight_higher", "count_weight_own",
                    "count_T", "count_T_shared"])

        def namen(r, grenzen):
            return [("" if r == "P" and d > 2 else hand_name(r, g)) for d, g in enumerate(grenzen)]

        def schwelle(gr, r):
            return "" if r not in gr else ("never" if gr[r] is None else "{:g}".format(gr[r]))
        for r in sorted(tab, key=lambda x: (x == "P", -x[0] if x != "P" else 0, x[1] if x != "P" else "")):
            sv = tab_gem.get(r, [basis[r]] * (DMAX + 1))
            w.writerow([reihen_name(r), hand_name(r, basis[r])] + namen(r, tab[r]) + namen(r, sv) +
                       [za, zb, schwelle(z_gr, r), schwelle(bon[zc], r)])
    t_hoch = {r[0]: t for r, t in bon[zc].items() if r[1] == "o"}
    return ([n, ntr, nte, za, zb, zc] +
            [("" if hi not in t_hoch else "never" if t_hoch[hi] is None else "{:g}".format(t_hoch[hi]))
             for hi in range(11, 5, -1)] +
            [hand_name("P", g) for g in (paare or [basis["P"]] * 3)[:3]] +
            [s_gem[("o", d)] for d in range(DMAX + 1)])


def main():
    pfad = os.path.join(RESULTS, "phase4_verdichtet_summary.csv")
    with open(pfad, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "deals_train", "deals_test", "rule", "size", "gain_train", "gain_test", "gain_test_se",
                    "share_of_outs_rule", "share_of_preflop_max"])
        merk = [m for m in (auswerten(n, w) for n in range(2, 13)) if m]
    done = [m[0] for m in merk]
    with open(os.path.join(RESULTS, "phase4_merkregel.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "deals_train", "deals_test", "count_weight_higher", "count_weight_own", "count_suited_bonus",
                    "T_K", "T_Q", "T_J", "T_T", "T_9", "T_8", "pairs_dead0", "pairs_dead1", "pairs_dead2",
                    "shift_dead0", "shift_dead1", "shift_dead2", "shift_dead3plus"])
        w.writerows(merk)
    if not done:
        print("Keine Phase-4-Daten gefunden. Erst erzeugen: sh build.sh phase4")
    else:
        print("\ngeschrieben: results/phase4_verdichtet_summary.csv, results/phase4_merkregel.csv und "
              "results/phase4_grenzen_nNN.csv fuer n =",
              ", ".join(str(n) for n in done))


if __name__ == "__main__":
    main()
