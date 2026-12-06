#!/usr/bin/env python3
"""
Phase 4, Teil 3: spielbare Regeln fuer Flop und River.

Die exakte Basisstrategie ist am Flop und River nicht von Hand spielbar. Ausgangspunkt sind die
einfachen Regeln des Wizard of Odds (ohne Information):
    Flop 2x:   zwei Paare oder besser; verdecktes Paar ausser 22; Vier zum Flush mit verdeckter
               Zehn oder hoeher
    River 1x:  verdecktes Paar oder besser; oder weniger als 21 Dealer-Outs
Daraus werden zwei Regelsaetze:
    ohne Information (fuer alle n gleich, aus allen n gemeinsam angepasst):
        River 1x:  weniger als K Dealer-Outs aus den 45 unbekannten Karten, K getrennt fuer Haende
                   mit und ohne verdecktes Paar
        Flop 2x:   Regel des Wizard mit wenigen Ausnahmen ohne tote Karten (KANDIDATEN_OHNE)
    mit offenen Mitspielerkarten (je n):
        River 1x:  weniger als K lebende Dealer-Outs (tote Karten zaehlen nicht mit)
        Flop 2x:   wie ohne Information, dazu Ausnahmen je nach toten Karten (KANDIDATEN_MIT)

Daten: Merkmalssummen aus  uth_collusion hist  (results/hist_flop_nNN.csv, hist_river_nNN.csv,
Suchdaten seed 1). Jede Regel, die nur von den Merkmalen abhaengt, laesst sich daraus exakt
bewerten. Ausgabe: Regeldateien results/regeln_spiel_nNN.txt fuer den Solver,
results/phase4_flop_river_summary.csv und results/phase4_flop_river_regeln.csv. Bewertet wird am
Ende auf der Kontrollstichprobe (phase4_komplett.py), nicht hier.

Aufruf:  python3 analysis/phase4_flop_river.py [river|alles]
    river  erster Durchgang: River-Schwellen anpassen, die Flop-Tabellen bleiben Wizard.
           Die Merkmalssummen muessen ohne Regeldatei gerechnet sein.
    alles  zweiter Durchgang: Flop-Ausnahmen anpassen. Die Merkmalssummen muessen mit den
           Regeldateien des ersten Durchgangs gerechnet sein (die Kontrollsummen pruefen das);
           die River-Schwellen bleiben, wie sie in den Regeldateien stehen.
"""
import collections
import csv
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
RANKS = "23456789TJQKA"
FK_T, FK_F, FK_D1, FK_D2, FK_D3 = 95, 14, 4, 3, 4
FK_INFO = FK_D1 * FK_D2 * FK_D3
FK_BASE = FK_T * FK_F
FK_N = FK_BASE * FK_INFO
RK_O = 48


# ---------------------------------------------------------------- Merkmale

def key_teile(key):
    d3 = key % FK_D3
    key //= FK_D3
    d2 = key % FK_D2
    key //= FK_D2
    d1 = key % FK_D1
    bk = key // FK_D1
    return bk // FK_F, bk % FK_F, d1, d2, d3


def wizard_flop(T, F):
    return T in (2, 3) or (4 <= T < 56 and (T - 4) // 4 != 0) or T >= 56 or F >= 9


def wizard_river(hp, outs):
    return bool(hp) or outs < 21


def gruppe(T, F):
    """Grobe, am Tisch erkennbare Gruppe einer Flop-Situation."""
    fd = "" if F == 0 else (", Flush-Draw mit Zehn+" if F >= 9 else ", Flush-Draw unter Zehn")
    if T == 0:
        return "nichts" + fd
    if T == 1:
        return "nur Paar auf dem Board" + fd
    if T == 2:
        return "nur Drilling auf dem Board"
    if T == 3:
        return "zwei Paare oder besser"
    if T < 56:
        r, h = (T - 4) // 4, (T - 4) % 4
        if r == 0:
            return "Taschenpaar 22" + fd
        return ("Taschenpaar, {} Flopkarten hoeher".format(h) if h else "Ueberpaar") + fd
    r, h = (T - 56) // 3, (T - 56) % 3
    return ("verdecktes " + ("Top-Paar", "mittleres Paar", "unteres Paar")[h]) + fd


# ---------------------------------------------------------------- Daten

def lies_hist(path):
    """Kopfzeile mit den Kontrollwerten und die Zeilen als Listen von Ganzzahlen."""
    with open(path, newline="") as f:
        kopf = f.readline()
        meta = dict(kv.split("=") for kv in kopf.lstrip("# ").strip().split(","))
        meta = {k: int(v) for k, v in meta.items()}
        rd = csv.reader(f)
        names = next(rd)
        rows = [[int(x) for x in r] for r in rd]
    return meta, names, rows


def mittel_se(xs):
    m = sum(xs) / len(xs)
    if len(xs) < 2:
        return m, float("nan")
    return m, math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1) / len(xs))


class River:
    def __init__(self, n):
        self.meta, _, rows = lies_hist(os.path.join(RESULTS, "hist_river_n{:02d}.csv".format(n)))
        self.nb = self.meta["batches"]
        # je Batch: s[hp][o_live][o45], sb gesamt
        self.s = [collections.defaultdict(int) for _ in range(self.nb)]
        self.sb = [0] * self.nb
        for b, hp, ol, o45, w, s, wb, sb in rows:
            self.s[b][(hp, ol, o45)] += s
            self.sb[b] += sb
        self.den = self.meta["denom"] * self.meta["deals"] * n / self.nb     # je Batch: Antes je Hand

    def gewinn(self, regel, live):
        """Gewinn gegen die exakte Basis am River (Antes je Hand), Mittel und SE ueber die Batches.
        regel(hp, outs) -> 1x;  live: Outs aus lebenden Karten statt aus allen 45."""
        xs = []
        for b in range(self.nb):
            t = sum(v for (hp, ol, o45), v in self.s[b].items() if regel(hp, ol if live else o45))
            xs.append((t - self.sb[b]) / self.den)
        return mittel_se(xs)

    def rand(self, live):
        """Summen je (hp, Outs) ueber alle Batches."""
        m = [[0] * RK_O for _ in range(2)]
        for b in range(self.nb):
            for (hp, ol, o45), v in self.s[b].items():
                m[hp][ol if live else o45] += v
        return m

    def beste_schwellen(self, live):
        """K je hp: 1x genau dann, wenn Outs < K."""
        ks = []
        for zeile in self.rand(live):
            best, bk, lauf = 0, 0, 0
            for o in range(RK_O):
                lauf += zeile[o]
                if lauf > best:
                    best, bk = lauf, o + 1
            ks.append(bk)
        return ks


class Flop:
    FELDER = ("cnt", "cntb", "sa", "sb_all", "sb_bet", "sw_all", "sw_bet", "si_all")

    def __init__(self, n):
        self.meta, names, rows = lies_hist(os.path.join(RESULTS, "hist_flop_n{:02d}.csv".format(n)))
        self.nb = self.meta["batches"]
        self.zellen = [collections.defaultdict(lambda: [0] * 8) for _ in range(self.nb)]   # nur Check preflop nach Basis
        for r in rows:
            if r[1] == 0:
                z = self.zellen[r[0]][r[2]]
                for i in range(8):
                    z[i] += r[3 + i]
        self.den = self.meta["denom"] * self.meta["deals"] * n / self.nb
        self.alle = collections.defaultdict(lambda: [0] * 8)
        for b in range(self.nb):
            for k, z in self.zellen[b].items():
                a = self.alle[k]
                for i in range(8):
                    a[i] += z[i]

    def gewinn(self, regel, feld_all, feld_bet):
        """Gewinn einer Flop-Regel gegen die exakte Basis-Flopentscheidung bei fester River-Fortsetzung.
        regel(key) -> 2x;  feld_all / feld_bet: Index der Summe 2x minus Check (alle / wo Basis 2x setzt)."""
        xs = []
        for b in range(self.nb):
            t = sum((z[feld_all] if regel(k) else 0) - z[feld_bet] for k, z in self.zellen[b].items())
            xs.append(t / self.den)
        return mittel_se(xs)


def regel_pfad(n):
    return os.path.join(RESULTS, "regeln_spiel_n{:02d}.txt".format(n))


def lies_regeln(n):
    """Regeldatei als Tabellen: FLOPW[bk], FLOPI[key], RIVERW[hp][o], RIVERI[hp][o]."""
    t = {}
    with open(regel_pfad(n)) as f:
        for line in f:
            name, bits = line.split()
            t[name] = [c == "1" for c in bits]
    for name in ("RIVERW", "RIVERI"):
        t[name] = [t[name][:RK_O], t[name][RK_O:]]
    return t


def schwelle(zeile):
    """Schwelle K einer River-Zeile der Regeldatei (1x genau dann, wenn Outs < K)."""
    k = 0
    while k < RK_O and zeile[k]:
        k += 1
    assert not any(zeile[k:]), "River-Tabelle ist keine Schwelle"
    return k


def pruefe(river, flop, rw, fw):
    """Die Kontrollsummen des Solvers muessen sich aus den Merkmalssummen exakt ergeben.
    rw(hp, outs aus 45), fw(T, F): die Regeln ohne Information, mit denen der Solver gerechnet hat."""
    r = sum(v for b in range(river.nb) for (hp, ol, o45), v in river.s[b].items() if rw(hp, o45)) - sum(river.sb)
    f = sum((z[5] if fw(*key_teile(k)[:2]) else 0) - z[6] for k, z in flop.alle.items())
    ok = r == flop.meta["sum_river_rule"] and f == flop.meta["sum_flop_rule"]
    print("  Kontrollsummen (Regeln ohne Information aus den Merkmalssummen = direkte Rechnung des Solvers): {}".format(
        "exakt gleich" if ok else "FEHLER: River {} gegen {}, Flop {} gegen {}".format(
            r, flop.meta["sum_river_rule"], f, flop.meta["sum_flop_rule"])))
    return ok


# ---------------------------------------------------------------- Flop-Regeln

# Ausnahmen von der Regel des Wizard: (Text, Bedingung, Entscheidung). Spaetere Ausnahmen gehen vor.
# d1 = tote Flop-Karten (offene Karten der Mitspieler mit dem Rang einer Flopkarte), d2 = tote eigene Karten,
# d3 = tote Karten der Draw-Farbe. Welche Ausnahmen gelten, entscheidet der Ertrag auf den Suchdaten.

def unteres_paar(T):
    return T >= 56 and (T - 56) % 3 == 2


def kandidaten_ohne():
    """Ausnahmen, die keine toten Karten brauchen."""
    k = [("nur Drilling auf dem Board: Check", lambda T, F, d1, d2, d3: T == 2, False),
         ("Taschenpaar 22: 2x", lambda T, F, d1, d2, d3: 4 <= T < 8, True),
         ("Flush-Draw mit verdeckter Neun ohne Paar: 2x", lambda T, F, d1, d2, d3: T in (0, 1) and F == 8, True),
         ("Flush-Draw mit verdeckter Zehn ohne Paar: Check", lambda T, F, d1, d2, d3: T in (0, 1) and F == 9, False),
         ("Flush-Draw mit verdeckter Zehn oder Bube ohne Paar: Check", lambda T, F, d1, d2, d3: T in (0, 1) and F in (9, 10), False)]
    for r in range(0, 5):
        k.append(("unteres verdecktes Paar bis {} ohne Flush-Draw: Check".format(RANKS[r]),
                  lambda T, F, d1, d2, d3, r=r: unteres_paar(T) and (T - 56) // 3 <= r and F == 0, False))
    return k


def kandidaten_mit():
    """Ausnahmen je nach toten Karten."""
    k = []
    for d in (1, 2, 3):
        k.append(("Taschenpaar 22: 2x ab {} toten Flop-Karten".format(d),
                  lambda T, F, d1, d2, d3, d=d: 4 <= T < 8 and d1 >= d, True))
        k.append(("Flush-Draw mit Zehn+ ohne Paar: Check ab {} toten Karten der Farbe".format(d),
                  lambda T, F, d1, d2, d3, d=d: T in (0, 1) and F >= 9 and d3 >= d, False))
        k.append(("Flush-Draw unter Zehn ohne Paar: 2x ab {} toten Flop-Karten".format(d),
                  lambda T, F, d1, d2, d3, d=d: T in (0, 1) and 1 <= F < 9 and d1 >= d, True))
        k.append(("unteres verdecktes Paar ohne Flush-Draw: Check bei höchstens {} toten Flop-Karten und einer toten eigenen Karte".format(d - 1),
                  lambda T, F, d1, d2, d3, d=d: unteres_paar(T) and F == 0 and d1 <= d - 1 and d2 >= 1, False))
        k.append(("unteres verdecktes Paar ohne Flush-Draw: 2x ab {} toten Flop-Karten".format(d),
                  lambda T, F, d1, d2, d3, d=d: unteres_paar(T) and F == 0 and d1 >= d, True))
        k.append(("Taschenpaar unter allen Flopkarten: Check bei höchstens {} toten Flop-Karten und einer toten eigenen Karte".format(d - 1),
                  lambda T, F, d1, d2, d3, d=d: 8 <= T < 56 and (T - 4) % 4 == 3 and F == 0 and d1 <= d - 1 and d2 >= 1, False))
        k.append(("nichts, kein Draw: 2x ab {} toten Flop-Karten".format(d),
                  lambda T, F, d1, d2, d3, d=d: T == 0 and F == 0 and d1 >= d, True))
        k.append(("nur Paar auf dem Board, kein Draw: 2x ab {} toten Flop-Karten".format(d),
                  lambda T, F, d1, d2, d3, d=d: T == 1 and F == 0 and d1 >= d, True))
        k.append(("nur Drilling auf dem Board: 2x ab {} toten Flop-Karten".format(d),
                  lambda T, F, d1, d2, d3, d=d: T == 2 and d1 >= d, True))
    return k


def flop_regel(ausnahmen):
    def f(key):
        T, F, d1, d2, d3 = key_teile(key)
        bet = wizard_flop(T, F)
        for _, bed, wert in ausnahmen:
            if bed(T, F, d1, d2, d3):
                bet = wert
        return bet
    return f


def mehrertrag(flops, feld, fa, fb):
    """Ertrag der Regel fb gegen fa (Summe des Felds ueber die Zellen, in denen sie sich unterscheiden),
    gemeinsam ueber mehrere n: Mittel und SE ueber die Batches, Antes je Hand."""
    den = sum(fl.den for fl in flops)
    xs = []
    for b in range(flops[0].nb):
        xs.append(sum(z[feld] * (int(fb(k)) - int(fa(k))) for fl in flops for k, z in fl.zellen[b].items()) / den)
    return mittel_se(xs)


def waehle_ausnahmen(flops, feld, start, kandidaten):
    """Gierig: nimm je Schritt die Ausnahme mit dem groessten Mehrertrag auf den Suchdaten, solange
    er mindestens 2 Standardfehler ueber null liegt und 0,001 % der Ante uebersteigt."""
    gewaehlt, rest = [], list(kandidaten)
    while rest:
        best = None
        fa = flop_regel(start + gewaehlt)
        for kand in rest:
            m, se = mehrertrag(flops, feld, fa, flop_regel(start + gewaehlt + [kand]))
            if m > 1e-5 and m > 2 * se and (best is None or m > best[0]):
                best = (m, se, kand)
        if best is None:
            break
        gewaehlt.append(best[2])
        rest = [k for k in rest if k is not best[2]]
        print("    + {:<100s} {:+.4f} % (SE {:.4f})".format(best[2][0], 100 * best[0], 100 * best[1]))
    if not gewaehlt:
        print("    keine Ausnahme lohnt sich")
    return gewaehlt


def bericht_flop(flop, feld, regel, titel):
    """Wo die Regel am Flop Wert liegen laesst: je Gruppe und Zahl toter Karten der Ertrag, wenn die
    Zelle gegen die Regel entscheidet."""
    g = collections.defaultdict(lambda: [0, 0, 0, 0])      # cnt, cnt Basis-2x, Summe 2x minus Check, cnt Regel-2x
    for k, z in flop.alle.items():
        T, F, d1, d2, d3 = key_teile(k)
        e = g[(gruppe(T, F), d1, d2, d3)]
        e[0] += z[0]
        e[1] += z[1]
        e[2] += z[feld] * (-1 if regel(k) else 1)
        e[3] += z[0] if regel(k) else 0
    total = sum(z[0] for z in flop.alle.values())
    zeilen = sorted(((s / flop.den / flop.nb, name, d1, d2, d3, cnt / total, r2 / cnt if cnt else 0, cntb / cnt if cnt else 0)
                     for (name, d1, d2, d3), (cnt, cntb, s, r2) in g.items()), reverse=True)
    print("  " + titel)
    print("    {:<52s} {:>3s} {:>3s} {:>3s} {:>8s} {:>9s} {:>9s} {:>9s}".format(
        "Gruppe", "d1", "d2", "d3", "Anteil", "Regel 2x", "Basis 2x", "Ertrag"))
    for ertrag, name, d1, d2, d3, anteil, pr, pb in zeilen[:16]:
        if ertrag <= 0:
            break
        print("    {:<52s} {:>3d} {:>3d} {:>3d} {:>7.3f}% {:>8.0f}% {:>8.0f}% {:>+9.4f}".format(
            name, d1, d2, d3, 100 * anteil, 100 * pr, 100 * pb, 100 * ertrag))


# ---------------------------------------------------------------- Ausgabe

def schreibe_regeln(n, k45, kl, ohne, mit):
    r0, r1 = flop_regel(ohne), flop_regel(ohne + mit)
    fw = "".join("1" if r0(bk * FK_INFO) else "0" for bk in range(FK_BASE))
    fi = "".join("1" if r1(k) else "0" for k in range(FK_N))
    rw = "".join("1" if o < k45[hp] else "0" for hp in range(2) for o in range(RK_O))
    ri = "".join("1" if o < kl[hp] else "0" for hp in range(2) for o in range(RK_O))
    with open(regel_pfad(n), "w") as f:
        f.write("FLOPW {}\nFLOPI {}\nRIVERW {}\nRIVERI {}\n".format(fw, fi, rw, ri))


def zeile(name, g, se=None):
    if se is None:
        print("    {:<72s} {:+.4f}".format(name, 100 * g))
    else:
        print("    {:<72s} {:+.4f} (SE {:.4f})".format(name, 100 * g, 100 * se))


def main():
    modus = sys.argv[1] if len(sys.argv) > 1 else "alles"
    ns = [n for n in range(2, 13) if os.path.exists(os.path.join(RESULTS, "hist_river_n{:02d}.csv".format(n)))
          and os.path.exists(os.path.join(RESULTS, "hist_flop_n{:02d}.csv".format(n)))]
    if not ns:
        print("Keine Merkmalssummen gefunden. Erst erzeugen: sh build.sh phase4spiel")
        return
    rivers = {n: River(n) for n in ns}
    flops = {n: Flop(n) for n in ns}
    print("Merkmalssummen (seed 1): " + ", ".join("n = {}: {} Verteilungen".format(n, flops[n].meta["deals"]) for n in ns))
    print("Alle Werte in % der Ante je Hand, SE aus {} Teilstichproben.".format(flops[ns[0]].nb))

    # Regeln, mit denen die Merkmalssummen gerechnet wurden, und River-Schwellen
    if modus == "river":
        for n in ns:
            if not pruefe(rivers[n], flops[n], wizard_river, wizard_flop):
                sys.exit(1)
        gesamt = [[sum(rivers[n].rand(False)[hp][o] for n in ns) for o in range(RK_O)] for hp in range(2)]
        k45 = []
        for z in gesamt:
            best, bk, lauf = 0, 0, 0
            for o in range(RK_O):
                lauf += z[o]
                if lauf > best:
                    best, bk = lauf, o + 1
            k45.append(bk)
        kl = {n: rivers[n].beste_schwellen(True) for n in ns}
    else:
        k45, kl = None, {}
        for n in ns:
            if not os.path.exists(regel_pfad(n)):
                print("Regeldatei fuer n = {} fehlt. Erst den ersten Durchgang rechnen (Modus river).".format(n))
                sys.exit(1)
            t = lies_regeln(n)
            k = [schwelle(t["RIVERW"][0]), schwelle(t["RIVERW"][1])]
            if k45 is not None and k != k45:
                print("Die Regeldateien haben verschiedene River-Schwellen ohne Information.")
                sys.exit(1)
            k45 = k
            kl[n] = [schwelle(t["RIVERI"][0]), schwelle(t["RIVERI"][1])]
            if not pruefe(rivers[n], flops[n], lambda hp, o, t=t: t["RIVERW"][hp][o], lambda T, F, t=t: t["FLOPW"][T * FK_F + F]):
                sys.exit(1)

    # Flop ohne Information: gemeinsam ueber alle n, Fortsetzung River nach der Regel ohne Information
    ohne, mit = [], {n: [] for n in ns}
    if modus == "alles":
        print("\nFlop ohne Information, Ausnahmen von der Regel des Wizard (alle n gemeinsam):")
        ohne = waehle_ausnahmen([flops[n] for n in ns], 5, [], kandidaten_ohne())

    summary_f = open(os.path.join(RESULTS, "phase4_flop_river_summary.csv"), "w", newline="")
    summary = csv.writer(summary_f)
    summary.writerow(["n", "deals", "rule", "gain", "se"])
    texte = []
    for n in ns:
        river, flop = rivers[n], flops[n]
        deals = flop.meta["deals"]
        den = flop.meta["denom"] * deals * n
        print("=" * 110)
        print("n = {} Spieler, {} Verteilungen".format(n, deals))
        kb = river.beste_schwellen(True)
        ergebnisse = [
            ("River Wizard ohne Information: verdecktes Paar+ oder < 21 Outs aus 45",) + river.gewinn(wizard_river, False),
            ("River ohne Information: < {} Outs aus 45, mit verdecktem Paar < {}".format(*k45),) + river.gewinn(lambda hp, o: o < k45[hp], False),
            ("River Wizard, aber nur lebende Outs zaehlen (< 21)",) + river.gewinn(wizard_river, True),
            ("River mit toten Karten: < {} lebende Outs, mit verdecktem Paar < {}".format(*kl[n]),) + river.gewinn(lambda hp, o: o < kl[n][hp], True),
            ("River informiert optimal (Obergrenze)", flop.meta["sum_river_inf"] / den, None),
        ]
        print("\n  River, Gewinn gegen die exakte Basisstrategie (Flop nach Basis):")
        for name, g, se in ergebnisse:
            zeile(name, g, se)
        if modus == "alles" and kb != kl[n]:
            print("    (beste Schwellen auf diesen Daten waeren {} und {}; es bleibt bei der Regeldatei)".format(*kb))

        print("\n  Flop, Gewinn gegen die exakte Basis-Flopentscheidung bei gleicher River-Fortsetzung:")
        fl = [("Flop Wizard ohne Information (River nach Regel ohne Information)",) + flop.gewinn(flop_regel([]), 5, 6)]
        if modus == "alles":
            fl.append(("Flop ohne Information mit Ausnahmen (River nach Regel ohne Information)",) + flop.gewinn(flop_regel(ohne), 5, 6))
        for name, g, se in fl:
            zeile(name, g, se)
        if modus == "alles":
            bericht_flop(flop, 7, flop_regel(ohne), "Wo die Regel ohne Information Wert liegen laesst (River mit lebenden Outs):")
            print("  Ausnahmen mit toten Karten (Fortsetzung: River nach der Regel mit lebenden Outs):")
            mit[n] = waehle_ausnahmen([flop], 7, ohne, kandidaten_mit())
            m, se = mehrertrag([flop], 7, flop_regel(ohne), flop_regel(ohne + mit[n]))
            fa = flop_regel(ohne)
            zellweise = sum(max(z[7], 0) - (z[7] if fa(k) else 0) for k, z in flop.alle.items()) / den
            fl.append(("Flop Ausnahmen mit toten Karten gegen die Regel ohne Information", m, se))
            fl.append(("Flop je Merkmalszelle beste Entscheidung gegen die Regel ohne Information (ueberangepasst)", zellweise, None))
            for name, g, se in fl[-2:]:
                zeile(name, g, se)
        fl.append(("Flop informiert optimal gegen exakte Basis (Obergrenze)", flop.meta["sum_flop_inf"] / den, None))
        zeile(*fl[-1])
        for name, g, se in ergebnisse + fl:
            summary.writerow([n, deals, name, "{:.6f}".format(g), "" if se is None else "{:.6f}".format(se)])
        schreibe_regeln(n, k45, kl[n], ohne, mit[n])
        texte.append([n, deals, k45[0], k45[1], kl[n][0], kl[n][1], " | ".join(a[0] for a in ohne), " | ".join(a[0] for a in mit[n])])
    summary_f.close()
    with open(os.path.join(RESULTS, "phase4_flop_river_regeln.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["n", "deals", "river_45_K", "river_45_K_hidden_pair", "river_live_K", "river_live_K_hidden_pair",
                    "flop_exceptions_no_information", "flop_exceptions_dead_cards"])
        w.writerows(texte)
    print("\ngeschrieben: results/regeln_spiel_nNN.txt, results/phase4_flop_river_summary.csv und "
          "results/phase4_flop_river_regeln.csv fuer n =", ", ".join(str(n) for n in ns))


if __name__ == "__main__":
    main()
