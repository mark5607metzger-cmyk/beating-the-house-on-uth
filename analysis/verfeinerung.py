#!/usr/bin/env python3
"""
Verfeinerung nach Phase 5: feinere Flop-Regel und Preflop-Grenzen fuer das Weiterspiel nach Regeln.

Modus flop (Grundlage: uth_collusion flopdump, ein Spieler ohne Information, exakt):
    results/fein/n01_flop.csv     je Startklasse (Vertreterhand) und Flop: 2x (a2) und Check mit River nach
                                  Regel (w1), exakte Summen in halben Antes, dazu Merkmale
    results/fein/n01_klassen.csv  je Startklasse 4x und die Check-Werte
  Zerlegt den Verlust der Flop-Regel aus Phase 4 nach Handtypen, misst die Obergrenze verschiedener
  Merkmalsmengen und den exakten Gewinn jeder Teilregel der feinen Regel, waehlt die Schwellen k0, k1 und
  sagt den exakten Wert der feinen Regel voraus (Gegenprobe: uth_collusion regeltest mit der Regeldatei).
  Prueft ausserdem, ob sich die Preflop-Entscheidung ohne Information bei Weiterspiel nach Regeln aendert.
  Schreibt results/regeln_fein_nNN.txt (n = 1 bis 6) und results/verfeinerung_flop.csv.
  Keine Stichprobe: Die Daten sind die ganze Grundgesamtheit fuer einen Spieler, Ueberanpassung im
  statistischen Sinn gibt es hier nicht. Die Regel wird danach fuer n = 2 bis 6 im Simulator bewertet.

Modus preflop (Grundlage: uth_collusion sim ... fit, Startwert 11, nur zum Anpassen):
    results/fein/anpassung_fit_nNN.csv   je Zelle (Startklasse, tote eigene Karten, tote hoehere Karten) die
                                         Summe von 4x minus Check mit Weiterspiel nach den feinen Regeln, beides
                                         auf denselben Karten ausgespielt; je River-Zelle 1x minus Fold
  Passt Strategiekarte (Grenztabelle je Reihe) und Merkregel (Zaehlgrenze) wie in Phase 4 an, aber fuer das
  Weiterspiel nach Regeln. Schreibt results/verfeinerung_grenzen_nNN.csv, results/verfeinerung_merkregel.csv,
  results/verfeinerung_preflop.csv und die Preflop-Tabellen results/regeln_preflop_fein_nNN.txt.
  Bewertet wird spaeter auf unabhaengigen Runden (sh build.sh phase5, Startwert 1).

Nur Standardbibliothek.  Aufruf:  python3 analysis/verfeinerung.py flop | preflop
"""
import collections
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase4_grafiken as gr        # noqa: E402
import phase4_komplett as pk        # noqa: E402
import phase4_verdichten as vd      # noqa: E402
import phase5_praxis as pp          # noqa: E402

ROOT, RESULTS, RANKS = gr.ROOT, gr.RESULTS, gr.RANKS
FEIN = os.path.join(RESULTS, "fein")
EV0 = -0.021850
DEN1 = 1326 * 41951448000           # Nenner der Flopdump-Summen: Haende * Flops * Turn/River * Dealer * 2
K0_WERTE, K1_WERTE = (2, 3, 4, 5), (3, 4, 5, 6)
SIM_OWN, SIM_OVER = pp.SIM_OWN, pp.SIM_OVER


# ---------------------------------------------------------------- Modus flop

def klassenname(c):
    x, y = c // 13, c % 13
    return RANKS[x] * 2 if x == y else (RANKS[x] + RANKS[y] + "s" if x > y else RANKS[y] + RANKS[x] + "o")


def lies_klassen():
    kl = {}
    with open(os.path.join(FEIN, "n01_klassen.csv"), newline="") as f:
        for r in csv.DictReader(f):
            kl[int(r["class"])] = dict(weight=int(r["weight"]), pre=r["pre_bas"] == "1", t4=int(r["t4"]),
                                       wiz=int(r["chk_wiz"]), bw=int(r["chk_bw"]), denom=int(r["denom"]))
    return kl


def zeilen_dump():
    """Die Zeilen von results/fein/n01_flop.csv nacheinander (3,3 Millionen, nicht alle im Speicher)."""
    with open(os.path.join(FEIN, "n01_flop.csv"), newline="") as f:
        next(f)
        for line in f:
            c, h1, h2, f1, f2, f3, T, F, cat, S, bbet, a2, w1 = (int(x) for x in line.split(","))
            yield (c, h1, h2, (f1, f2, f3), T, F, cat, S, bbet, a2, w1)


def merkmale(z):
    """Lesbare Merkmale einer Flop-Situation (wie flop_typ und flop_fein in src/uth_collusion.c)."""
    c, h1, h2, f, T, F, cat, S, bbet, a2, w1 = z
    r1, r2 = h1 // 4, h2 // 4
    fr = sorted((x // 4 for x in f), reverse=True)
    su = f[0] % 4
    mono = f[1] % 4 == su and f[2] % 4 == su
    m = dict(T=T, F=F, cat=cat, S=S, hi=max(r1, r2), lo=min(r1, r2), suited=h1 % 4 == h2 % 4, ftop=fr[0], fmid=fr[1],
             flop=tuple(fr), mono=mono, eigene_farbe=mono and (h1 % 4 == su or h2 % 4 == su), hoeher=-1)
    if F:
        cnt = collections.Counter(x % 4 for x in (h1, h2) + f)
        fs = [s for s, v in cnt.items() if v == 4][0]
        top = max(x // 4 for x in (h1, h2) if x % 4 == fs)
        seen = {x // 4 for x in (h1, h2) + f if x % 4 == fs}
        m["hoeher"] = sum(1 for q in range(top + 1, 13) if q not in seen)
    return m


def regel_phase4(m):
    """Flop-Regel aus Phase 4 (fuer jedes n gleich)."""
    T = m["T"]
    return T == 3 or (4 <= T < 56 and (T - 4) // 4 != 0) or T >= 56 or m["F"] >= 9


def regel_fein(m, k0, k1, teile=("22", "unten", "flush")):
    """Feine Flop-Regel wie flop_fein in src/uth_collusion.c; teile: welche Aenderungen gelten."""
    T = m["T"]
    if T == 3:
        return not ("22" in teile and m["hi"] == 0 and m["lo"] == 0 and m["cat"] < 3)
    if T == 2:
        return False
    if 4 <= T < 56:
        return m["hi"] != 0
    if T >= 56:
        unten = (T - 56) % 3 == 2
        return not ("unten" in teile and unten and m["mono"] and not m["eigene_farbe"])
    if m["F"] == 0:
        return False
    if "flush" not in teile:
        return m["F"] >= 9
    return m["hoeher"] <= (k1 if m["S"] else k0)


def gruppe(m):
    T = m["T"]
    if T == 3:
        return "zwei Paare oder besser"
    if T == 2:
        return "Drilling nur auf dem Board"
    if 4 <= T < 56:
        return "Taschenpaar"
    if T >= 56:
        return ["oberes Paar", "mittleres Paar", "unteres Paar"][(T - 56) % 3]
    b = "nur Board-Paar" if T == 1 else "kein Paar"
    if m["F"]:
        return b + ", Flush-Draw"
    if m["S"] == 2:
        return b + ", offener Strassen-Draw"
    if m["S"] == 1:
        return b + ", Bauchschuss"
    return b


MENGEN = [("Handtyp, Flush-Draw (wie Phase 4)", lambda m: (m["T"], m["F"])),
          ("+ Strassen-Draw", lambda m: (m["T"], m["F"], m["S"])),
          ("+ beide verdeckten Raenge", lambda m: (m["T"], m["F"], m["S"], m["hi"], m["lo"])),
          ("+ suited", lambda m: (m["T"], m["F"], m["S"], m["hi"], m["lo"], m["suited"])),
          ("+ Flop einfarbig, eigene Farbe, hoehere Flushkarten",
           lambda m: (m["T"], m["F"], m["S"], m["hi"], m["lo"], m["suited"], m["mono"], m["eigene_farbe"], m["hoeher"])),
          ("+ alle Raenge des Flops",
           lambda m: (m["T"], m["F"], m["S"], m["hi"], m["lo"], m["suited"], m["mono"], m["eigene_farbe"], m["hoeher"], m["flop"]))]
TEILE = [("22: 2x nur mit Drilling oder besser", ("22",)),
         ("unteres Paar auf einfarbigem Flop ohne eigene Karte der Farbe: Check", ("unten",)),
         ("Flush-Draw nach hoeheren fehlenden Karten der Farbe", ("flush",)),
         ("alle drei zusammen", ("22", "unten", "flush"))]


def ist_flush(m):
    """Zeilen, deren Entscheidung von k0, k1 abhaengt."""
    return m["T"] in (0, 1) and m["F"] > 0


def modus_flop():
    kl = lies_klassen()
    sw, sb = collections.Counter(), collections.Counter()     # Gegenprobe je Klasse
    chk_fest = collections.Counter()                          # Check-Werte der feinen Regel ohne Flush-Draw-Zeilen
    flush_alle = []                                           # (Klasse, hoeher, S, a2, w1) fuer alle Klassen
    flush_feld = []                                           # (Merkmale, Wert, ...) nur Klassen mit Check preflop
    alt = opt = 0
    verlust, anteil = collections.Counter(), collections.Counter()
    mengen = [collections.Counter() for _ in MENGEN]
    teil_fest = collections.Counter()                         # Teilregeln ohne Flush-Draw-Zeilen: Summe der Werte bei 2x
    nz = 0
    for z in zeilen_dump():
        nz += 1
        m = merkmale(z)
        c, bbet, a2, w1 = z[0], z[8], z[9], z[10]
        r4 = regel_phase4(m)
        sw[c] += a2 if r4 else w1
        sb[c] += a2 if bbet else w1
        if ist_flush(m):
            flush_alle.append((c, m["hoeher"], m["S"], a2, w1))
        else:
            chk_fest[c] += a2 if regel_fein(m, 0, 0) else w1
        if kl[c]["pre"]:
            continue
        w = kl[c]["weight"]
        v = w * (a2 - w1)
        alt += v if r4 else 0
        opt += max(v, 0)
        g = gruppe(m)
        verlust[g] += max(v, 0) - (v if r4 else 0)
        anteil[g] += w
        for i, (_, key) in enumerate(MENGEN):
            mengen[i][key(m)] += v
        if ist_flush(m):
            flush_feld.append((m, v, r4))
        else:
            for name, t in TEILE:
                teil_fest[name] += v if regel_fein(m, 0, 0, t) else 0

    print("Flopdump: {} Flop-Situationen aus {} Startklassen (ein Spieler, ohne Information, exakt)".format(nz, len(kl)))
    falsch = [c for c in kl if sw[c] != kl[c]["wiz"] or sb[c] != kl[c]["bw"]]
    ev = lambda chk: sum(k["weight"] * (k["t4"] if k["pre"] else chk[c]) for c, k in kl.items()) / DEN1
    print("  Gegenprobe gegen den Solver: {} Klassen weichen ab. Regeln aus Phase 4: {:.6f} (Regeltest -0.023744), "
          "Flop exakt: {:.6f} (-0.022893)".format(len(falsch), ev(sw), ev(sb)))
    if falsch:
        print("FEHLER: Flopdump und Regeldatei passen nicht zusammen")
        return 1
    pct = lambda x: 100 * x / DEN1

    print("\n1. Verlust der Flop-Regel aus Phase 4 gegen die beste Flop-Entscheidung bei River nach Regel: {:.4f} % der Ante".format(pct(opt - alt)))
    for g, l in sorted(verlust.items(), key=lambda x: -x[1]):
        if pct(l) >= 0.0005:
            print("   {:<38s} {:.4f} %   (Anteil der Flops {:.1f} %)".format(g, pct(l), 100 * anteil[g] / (1326 * 19600)))

    print("\n2. Was Merkmalsmengen hoechstens holen (beste Entscheidung je Zelle, eine Obergrenze)")
    for (name, _), s in zip(MENGEN, mengen):
        print("   {:<52s} {:>7d} Zellen  holt {:.4f} % von {:.4f} %".format(name, len(s), pct(sum(max(x, 0) for x in s.values()) - alt), pct(opt - alt)))

    print("\n3. Schwellen fuer den Flush-Draw: 2x, wenn hoechstens k0 hoehere Karten der Farbe weder auf dem Board noch in der")
    print("   eigenen Hand liegen, mit zusaetzlichem Strassen-Draw hoechstens k1 (Gewinn gegen Phase 4 in % der Ante)")
    alt_f = sum(v for m, v, r4 in flush_feld if r4)
    gitter = {}
    for k0 in K0_WERTE:
        for k1 in K1_WERTE:
            if k1 >= k0:
                gitter[(k0, k1)] = pct(sum(v for m, v, _ in flush_feld if regel_fein(m, k0, k1)) - alt_f)
    print("   k0 \\ k1 " + "".join("{:>9d}".format(k1) for k1 in K1_WERTE))
    for k0 in K0_WERTE:
        print("   {:>7d} ".format(k0) + "".join("{:>+9.4f}".format(gitter[(k0, k1)]) if (k0, k1) in gitter else "{:>9s}".format("")
                                            for k1 in K1_WERTE))
    k0, k1 = max(gitter, key=gitter.get)
    print("   gewaehlt: k0 = {}, k1 = {}".format(k0, k1))

    print("\n4. Gewinn der Teilregeln gegen die Flop-Regel aus Phase 4 (exakt, in % der Ante)")
    zeilen_csv = []
    neu = None
    for name, t in TEILE:
        s2 = teil_fest[name] + sum(v for m, v, _ in flush_feld if regel_fein(m, k0, k1, t))
        g = pct(s2 - alt)
        neu = s2
        zeilen_csv.append([name, "{:.6f}".format(g / 100)])
        print("   {:<70s} {:+.4f}".format(name, g))
    print("   Restverlust gegen die beste Flop-Entscheidung: {:.4f} % (vorher {:.4f} %)".format(pct(opt - neu), pct(opt - alt)))

    chk = collections.Counter(chk_fest)
    for c, hoeher, S, a2, w1 in flush_alle:
        chk[c] += a2 if hoeher <= (k1 if S else k0) else w1
    ev_fein = ev(chk)
    ev_pre = sum(k["weight"] * max(k["t4"], chk[c]) for c, k in kl.items()) / DEN1
    print("\n5. Exakter Wert ohne Information, Preflop nach Basisstrategie: {:.6f} Antes je Hand, Hausvorteil {:.3f} %".format(ev_fein, -100 * ev_fein))
    print("   (Gegenprobe: REGELDATEI=results/regeln_fein_n01.txt sh build.sh regeltest muss denselben Wert liefern)")
    print("   Beste Preflop-Entscheidung bei Weiterspiel nach den feinen Regeln: {:.6f}".format(ev_pre))
    wechsel = [klassenname(c) for c, k in kl.items() if (k["t4"] > chk[c]) != k["pre"]]
    print("   Startklassen, die dafuer wechseln: {}".format(", ".join(wechsel) if wechsel else "keine, die Basisstrategie bleibt"))
    knapp = sorted(kl, key=lambda c: abs(kl[c]["t4"] - chk[c]) / kl[c]["denom"])[:6]
    print("   knappste Klassen (4x minus Check, Antes): " + ", ".join(
        "{} {:+.4f}".format(klassenname(c), (kl[c]["t4"] - chk[c]) / kl[c]["denom"]) for c in knapp))

    # Regeldateien: Tabellen aus Phase 4 bleiben (River), dazu FLOPFEIN; n = 1 ohne Information
    for n in range(1, 7):
        quelle = os.path.join(RESULTS, "regeln_spiel_n{:02d}.txt".format(n if n >= 2 else 6))
        if not os.path.exists(quelle):
            continue
        zeilen_r = [z for z in open(quelle).read().splitlines() if not z.startswith("FLOPFEIN")]
        if n == 1:
            rw = [z for z in zeilen_r if z.startswith("RIVERW ")][0].split(" ", 1)[1]
            zeilen_r = [("RIVERI " + rw) if z.startswith("RIVERI ") else z for z in zeilen_r]
        zeilen_r.append("FLOPFEIN {} {}".format(k0, k1))
        with open(os.path.join(RESULTS, "regeln_fein_n{:02d}.txt".format(n)), "w") as f:
            f.write("\n".join(zeilen_r) + "\n")
    with open(os.path.join(RESULTS, "verfeinerung_flop.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["part", "value"])
        w.writerows(zeilen_csv)
        w.writerow(["k0", k0])
        w.writerow(["k1", k1])
        w.writerow(["ev_exact_no_information", "{:.6f}".format(ev_fein)])
        w.writerow(["loss_vs_best_flop_before", "{:.6f}".format((opt - alt) / DEN1)])
        w.writerow(["loss_vs_best_flop_after", "{:.6f}".format((opt - neu) / DEN1)])
    print("\ngeschrieben: results/regeln_fein_n01.txt bis _n06.txt, results/verfeinerung_flop.csv")
    return 0


# ---------------------------------------------------------------- Modus preflop

def lies_fit(n):
    path = os.path.join(FEIN, "anpassung_fit_n{:02d}.csv".format(n))
    if not os.path.exists(path):
        return None, None
    name = {i: c for c, i in pp.klassen().items()}
    basis = gr.basis_4x()
    hands, river = [], collections.defaultdict(lambda: [0, 0])
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            a, b, c, cnt, s = int(r["a"]), int(r["b"]), int(r["c"]), int(r["count"]), int(r["sum"])
            if r["kind"] == "pre":
                cls = name[a]
                hands.append(dict(cls=cls, own=b, over=c, D=s / 2, count=cnt, base4=basis[cls], deal=0))
            else:
                river[(a, b)] = [cnt, s / 2]
    vd.vorbereiten(hands)
    return hands, river


def gewinn(hands, f, nh):
    """Gewinn einer Preflop-Regel gegen die Basis preflop, beide mit Weiterspiel nach Regeln (Antes je Hand)."""
    return sum(h["D"] for h in hands if f(h)) / nh - sum(h["D"] for h in hands if h["base4"]) / nh


def schreibe_grenzen(n, tab, basis, za, zb, z_gr, bon_gr):
    with open(os.path.join(RESULTS, "verfeinerung_grenzen_n{:02d}.csv".format(n)), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row", "base", "dead0", "dead1", "dead2", "dead3plus", "count_weight_higher", "count_weight_own",
                    "count_T", "count_T_shared"])

        def namen(r, grenzen):
            return [("" if r == "P" and d > 2 else vd.hand_name(r, g)) for d, g in enumerate(grenzen)]

        def schwelle(gr_, r):
            return "" if r not in gr_ else ("never" if gr_[r] is None else "{:g}".format(gr_[r]))
        for r in sorted(tab, key=lambda x: (x == "P", -x[0] if x != "P" else 0, x[1] if x != "P" else "")):
            w.writerow([vd.reihen_name(r), vd.hand_name(r, basis[r])] + namen(r, tab[r]) + [za, zb, schwelle(z_gr, r), schwelle(bon_gr, r)])


def modus_preflop():
    basis = vd.basis_grenzen()
    b4 = gr.basis_4x()
    merk_zeilen, summary = [], []
    for n in range(2, 7):
        hands, river = lies_fit(n)
        if not hands:
            continue
        nh = sum(h["count"] for h in hands)
        print("=" * 100)
        print("n = {}: {} Sitze aus der Anpassungssimulation (Startwert 11), {} Zellen".format(n, pp.tz(nh), len(hands)))
        G = vd.ertraege(hands)
        tab = vd.tabelle_anpassen(G, basis)
        paare = tab.get("P")
        zaehl = {}
        for a, b in vd.GEWICHTE:
            g_ = vd.zaehl_anpassen(hands, basis, a, b, nh)
            zaehl[(a, b)] = (gewinn(hands, vd.zaehl_regel(g_, a, b, paare, basis), nh), g_)
        (za, zb), (_, z_gr) = max(zaehl.items(), key=lambda kv: kv[1][0])
        bon = {c: vd.zaehl_anpassen(hands, basis, za, zb, nh, c) for c in range(0, 5)}
        zc = max(bon, key=lambda c: gewinn(hands, vd.zaehl_regel(bon[c], za, zb, paare, basis), nh))
        schreibe_grenzen(n, tab, basis, za, zb, z_gr, bon[zc])
        t_hoch = {r[0]: t for r, t in bon[zc].items() if r[1] == "o"}
        merk_zeilen.append([n, nh, za, zb, zc] +
                           [("" if hi not in t_hoch else "never" if t_hoch[hi] is None else "{:g}".format(t_hoch[hi])) for hi in range(11, 5, -1)] +
                           [vd.hand_name("P", g) for g in (paare or [basis["P"]] * 3)[:3]])

        # Vergleich auf den Anpassungsdaten (in der Stichprobe; bewertet wird in sh build.sh phase5)
        alt_karte = pk.karte_regel(n)
        alt_merk = pk.merk_regel(n)
        regeln = [("Karte aus Phase 4 (fuer exaktes Weiterspiel)", alt_karte),
                  ("Merkregel aus Phase 4", alt_merk),
                  ("Karte neu angepasst", vd.tabellen_regel(tab, basis)),
                  ("Merkregel neu angepasst ({}/{}, suited +{})".format(za, zb, zc), vd.zaehl_regel(bon[zc], za, zb, paare, basis)),
                  ("Perfekte Preflop-Entscheidung je Zelle", lambda h: h["D"] > 0)]
        print("  Gewinn gegen die Basis preflop, jeweils mit Weiterspiel nach den feinen Regeln (in der Stichprobe, % der Ante):")
        for name, f in regeln:
            g = gewinn(hands, f, nh)
            summary.append([n, nh, name, "{:.6f}".format(g)])
            print("    {:<52s} {:+.4f}".format(name, 100 * g))
        print("  Grenztabelle (schwaechste Hand mit 4x; Punkt = wie Basis):")
        vd.zeige_tabelle(tab, basis)
        # River: beste Schwelle K je verdecktem Paar aus den River-Zellen (Haende, die preflop und am Flop checken)
        for hp in (0, 1):
            werte = [river.get((hp, o), [0, 0.0]) for o in range(48)]
            lauf, best, best_k = 0.0, -1e300, 0
            for k in range(49):
                if lauf > best:
                    best, best_k = lauf, k
                if k < 48:
                    lauf += werte[k][1]
            print("  River {}: beste Schwelle K = {} (1x mit weniger als K lebenden Outs)".format(
                "mit verdecktem Paar oder besser" if hp else "ohne verdecktes Paar", best_k))

    if not merk_zeilen:
        print("Keine Anpassungsdaten. Erst erzeugen: sh build.sh verfeinerung")
        return 1
    with open(os.path.join(RESULTS, "verfeinerung_merkregel.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "seats_fit", "count_weight_higher", "count_weight_own", "count_suited_bonus",
                    "T_K", "T_Q", "T_J", "T_T", "T_9", "T_8", "pairs_dead0", "pairs_dead1", "pairs_dead2"])
        w.writerows(merk_zeilen)
    with open(os.path.join(RESULTS, "verfeinerung_preflop.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "seats_fit", "rule", "gain_vs_base_preflop_in_sample"])
        w.writerows(summary)

    # Preflop-Tabellen fuer den Simulator: OHNE (Basis, siehe Modus flop), KARTE, MERK
    index = pp.klassen()
    name = {i: c for c, i in index.items()}
    for n in [z[0] for z in merk_zeilen]:
        karte = pk.karte_regel(n, "verfeinerung_grenzen_n{:02d}.csv")
        merk = pk.merk_regel(n, "verfeinerung_merkregel.csv")
        kb, mb = [], []
        for c in range(169):
            for own in range(SIM_OWN):
                h = dict(cls=name[c], own=own, over=0, base4=b4[name[c]])
                kb.append("1" if karte(h) else "0")
                for over in range(SIM_OVER):
                    h["over"] = over
                    mb.append("1" if merk(h) else "0")
        with open(os.path.join(RESULTS, "regeln_preflop_fein_n{:02d}.txt".format(n)), "w") as f:
            f.write("# Preflop-Tabellen der Verfeinerung fuer uth_collusion sim, n = {}: OHNE [Klasse], KARTE [Klasse][tote eigene], "
                    "MERK [Klasse][tote eigene][tote hoehere]\n".format(n))
            f.write("OHNE " + "".join("1" if b4[name[c]] else "0" for c in range(169)) + "\n")
            f.write("KARTE " + "".join(kb) + "\n")
            f.write("MERK " + "".join(mb) + "\n")
    print("\ngeschrieben: results/verfeinerung_grenzen_nNN.csv, results/verfeinerung_merkregel.csv, "
          "results/verfeinerung_preflop.csv, results/regeln_preflop_fein_nNN.txt")
    return 0


if __name__ == "__main__":
    modus = sys.argv[1] if len(sys.argv) > 1 else ""
    if modus == "flop":
        sys.exit(modus_flop())
    if modus == "preflop":
        sys.exit(modus_preflop())
    print(__doc__)
    sys.exit(2)
