#!/usr/bin/env python3
"""
Phase 5: Praxisbewertung. Was kostet oder bringt das Spiel je Stunde, wie stark schwankt es,
und wie wahrscheinlich ist es, ein Sitzungsbudget zu verlieren?

Grundlage ist der Modus  uth_collusion sim  (ganze Runden ausspielen, Summen ganzzahlig in halben
Antes): results/phase5_sim_nNN.csv (Summen je Strategie) und results/phase5_hist_nNN.csv
(Verteilung des Ergebnisses je Sitz und je Tisch).

    python3 analysis/phase5_praxis.py tabellen   Preflop-Tabellen results/regeln_preflop_nNN.txt fuer den
                                                 Simulator schreiben (Strategiekarte und Merkregel je n)
    python3 analysis/phase5_praxis.py            Auswertung, results/phase5_summary.csv,
                                                 results/phase5_sitzungen.csv, results/phase5_langfristig.csv
                                                 und die Grafiken analysis/phase5_kosten.svg, phase5_sitzung.svg

Annahmen (oben in dieser Datei oder per Umgebungsvariable): ANTE_EUR = 5, Runden je Stunde
60 - 5 n (55 allein, 30 am vollen Tisch mit sechs Spielern, mindestens 15). Der Wizard of Odds
rechnet mit etwa 50 Runden je Stunde, Spieler berichten von 25 bis 35 an vollen Tischen.

Erwartungswerte: Die Basisstrategie ist exakt bekannt (-0,021850). Fuer jede andere Strategie wird die
gepaarte Differenz zur Basis auf denselben Runden gemessen; sie streut viel weniger als das Ergebnis.
Stichprobeneinheit ist die Runde, weil sich die Sitze Board und Dealer teilen.

Nur Standardbibliothek.
"""
import csv
import itertools
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase4_grafiken as gr     # noqa: E402

ROOT = gr.ROOT
RESULTS = gr.RESULTS
OUT = gr.OUT
RANKS = gr.RANKS
EV0 = -0.021850
ANTE_EUR = float(os.environ.get("ANTE_EUR", "5"))
SIM_OWN, SIM_OVER = 7, 16                      # wie in src/uth_collusion.c
SITZUNGEN = int(os.environ.get("SITZUNGEN", "20000"))
STUNDEN_MAX = 8
BUDGETS = (50, 100, 200)                       # Sitzungsbudget in Antes je Sitz
de = gr.de

NAMEN = {"basis_exakt": "Rechner: exakte Basisstrategie",
         "hand_ohne": "Von Hand ohne offene Karten",
         "wizard": "Von Hand, Regeln des Wizard of Odds",
         "hand_karte": "Von Hand: Karte + Regeln",
         "hand_merk": "Von Hand: Merkregel + Regeln",
         "karte_exakt": "Karte, danach exakte Basis (Rechner)",
         "voll": "Rechner: volle Information"}


def runden_je_stunde(n):
    return max(15, 60 - 5 * n)


# ---------------------------------------------------------------- Preflop-Tabellen fuer den Simulator

def klassen():
    """Klassenname -> Index wie hole_class() in src/uth_core.c."""
    out = {}
    for hi in range(13):
        for lo in range(hi + 1):
            if hi == lo:
                out[RANKS[hi] * 2] = hi * 13 + hi
            else:
                out[RANKS[hi] + RANKS[lo] + "s"] = hi * 13 + lo
                out[RANKS[hi] + RANKS[lo] + "o"] = lo * 13 + hi
    return out


def tabellen():
    import phase4_komplett as pk
    basis = gr.basis_4x()
    index = klassen()
    name = {i: c for c, i in index.items()}
    for n in range(2, 13):
        karte, merk = pk.karte_regel(n), pk.merk_regel(n)
        if karte is None or merk is None:
            continue
        kb, mb = [], []
        for c in range(169):
            for own in range(SIM_OWN):
                h = dict(cls=name[c], own=own, over=0, base4=basis[name[c]])
                kb.append("1" if karte(h) else "0")
                for over in range(SIM_OVER):
                    h["over"] = over
                    mb.append("1" if merk(h) else "0")
        path = os.path.join(RESULTS, "regeln_preflop_n{:02d}.txt".format(n))
        with open(path, "w") as f:
            f.write("# Preflop-Tabellen fuer uth_collusion sim, n = {}: [Klasse][tote eigene Karten]([tote hoehere Karten])\n".format(n))
            f.write("KARTE " + "".join(kb) + "\n")
            f.write("MERK " + "".join(mb) + "\n")
        print("geschrieben:", os.path.relpath(path, ROOT))


# ---------------------------------------------------------------- Daten aus dem Simulator

def lies_sim(n):
    """{Strategie: Kennzahlen in Antes} aus den ganzzahligen Summen (halbe Antes)."""
    out = {}
    for r in gr.lies("phase5_sim_n{:02d}.csv".format(n)):
        R = int(r["rounds"])
        S = R * n
        sx, sxx, sXX, sd, sDD = (int(r[k]) for k in ("sum_x", "sum_xx", "sum_XX", "sum_d", "sum_DD"))
        var_seat = (sxx - sx * sx / S) / (S - 1) / 4
        var_tab = (sXX - sx * sx / R) / (R - 1) / 4
        var_d = (sDD - sd * sd / R) / (R - 1) / 4
        akt = [int(r[k]) / S for k in ("n_4x", "n_2x", "n_1x", "n_fold")]
        out[r["strategy"]] = dict(
            rounds=R, ev_sim=sx / S / 2, ev_sim_se=math.sqrt(var_tab / R) / n,
            diff=sd / S / 2, diff_se=math.sqrt(var_d / R) / n,
            ev=EV0 + sd / S / 2, ev_se=math.sqrt(var_d / R) / n,
            sd=math.sqrt(var_seat), sd_tab=math.sqrt(var_tab),
            corr=(var_tab / (n * var_seat) - 1) / (n - 1) if n > 1 else 0.0,
            akt=akt, einsatz=2 + 4 * akt[0] + 2 * akt[1] + akt[2],
            overflow=int(r["team_overflow"]) / R)
    return out


def lies_hist(n):
    """{(Strategie, Einheit): {halbe Antes: Anzahl}}"""
    out = {}
    for r in gr.lies("phase5_hist_n{:02d}.csv".format(n)):
        out.setdefault((r["strategy"], r["unit"]), {})[int(r["half_antes"])] = int(r["count"])
    return out


def phase4_werte():
    """Gewinn gegen die exakte Basis aus Phase 4: {(n, Name): (Gewinn, SE)}"""
    return {(int(r["n"]), r["strategy"]): (float(r["gain_vs_exact_base"]), float(r["se"]))
            for r in gr.lies("phase4_komplett_summary.csv")}


def phase3_werte():
    """Volle Information je n: (EV, SE). Fuer n <= 6 aus beiden Stichproben, sonst aus Phase 3."""
    out = {int(r["n"]): (float(r["ev"]), float(r["gain_se"])) for r in gr.lies("collusion_summary.csv")}
    for (n, name), (g, se) in phase4_werte().items():
        if name == "Volle Information, beide Stichproben":
            out[n] = (EV0 + g, se)
    return out


# ---------------------------------------------------------------- Sitzungen: Ziehen aus der Ergebnisverteilung

def sitzungen(hist, runden_h, sitze, rng):
    """Zieht SITZUNGEN Sitzungen von STUNDEN_MAX Stunden aus der Verteilung einer Runde.
    Liefert je halber Stunde die sortierten Endstaende (in Antes) und je Budget den Anteil der
    Sitzungen, in denen das Geld bis dahin nicht mehr fuer eine volle Hand (6 Antes je Sitz) reichte."""
    vals = sorted(hist)
    cw = list(itertools.accumulate(hist[v] for v in vals))
    punkte = [int(round(runden_h * k / 2)) for k in range(1, 2 * STUNDEN_MAX + 1)]
    staende = [[] for _ in punkte]
    tiefs = [[] for _ in punkte]
    for _ in range(SITZUNGEN):
        cum = list(itertools.accumulate(rng.choices(vals, cum_weights=cw, k=punkte[-1])))
        tief, vor = 0, 0
        for i, p in enumerate(punkte):
            tief = min(tief, min(cum[vor:p]))
            vor = p
            staende[i].append(cum[p - 1] / 2)
            tiefs[i].append(tief / 2)
    out = []
    for i, p in enumerate(punkte):
        xs = sorted(staende[i])
        q = lambda a: xs[min(len(xs) - 1, int(a * len(xs)))]
        ruin = [sum(1 for t in tiefs[i] if t <= -(b - 6) * sitze) / SITZUNGEN for b in BUDGETS]
        out.append(dict(stunden=(i + 1) / 2, runden=p, vorn=sum(1 for x in xs if x > 0) / len(xs),
                        mittel=sum(xs) / len(xs), q05=q(0.05), q25=q(0.25), q50=q(0.50), q75=q(0.75), q95=q(0.95), ruin=ruin))
    return out


# ---------------------------------------------------------------- Grafiken

def achse(lo, hi, ziel=6):
    """Runde Schrittweite und Grenzen fuer eine Achse."""
    roh = (hi - lo) / ziel
    mag = 10 ** math.floor(math.log10(roh))
    step = min((s for s in (1, 2, 2.5, 5, 10)), key=lambda s: abs(s * mag - roh)) * mag
    return step * math.floor(lo / step + 1e-9), step * math.ceil(hi / step - 1e-9), step


def eur(x, digits=2):
    return de(x, digits) + " €"


def tz(x):
    """Ganze Zahl mit Tausenderpunkten."""
    return "{:,.0f}".format(x).replace(",", ".")


def grafik_kosten(zeilen):
    """Erwartetes Ergebnis je Stunde und Sitz in Euro nach Zahl der Spieler."""
    serien = [("hand_ohne", "Von Hand ohne offene Karten", "n"), ("hand_karte", "Von Hand mit offenen Karten (Karte + Regeln)", 1),
              ("voll", "Rechner: volle Information", 2)]
    ns = sorted({z["n"] for z in zeilen if z["n"] <= 6})
    wert = {(z["n"], z["strategie"]): z for z in zeilen if z["einheit"] == "seat"}
    for n in ns:                                   # ein Spieler allein hat keine offenen Karten
        if (n, "hand_karte") not in wert and n == 1:
            wert[(n, "hand_karte")] = wert[(n, "hand_ohne")]
    W, H, L, R, T, B = 820, 440, 64, 250, 96, 56
    pw, ph = W - L - R, H - T - B
    ys = [wert[(n, k)]["eur_h"] for n in ns for k, _, _ in serien if (n, k) in wert] + [0.0]
    y0, y1, step = achse(min(ys), max(ys))
    X = lambda n: L + pw * (ns.index(n) + 0.5) / len(ns)
    Y = lambda v: T + ph * (y1 - v) / (y1 - y0)
    s = gr.svg_kopf(W, H, "Erwartetes Ergebnis je Stunde und Sitz nach Zahl der Spieler",
                    "Euro bei {} Ante, 60 − 5 n Runden je Stunde. Der Abstand zur grauen Linie ist der Wert der offenen Karten.".format(eur(ANTE_EUR, 0)))
    x = 24
    for key, name, k in serien:
        s.append('<circle class="s{}" cx="{}" cy="75" r="5"/>'.format(k, x + 5))
        s.append('<text class="ink2 st" x="{}" y="79">{}</text>'.format(x + 16, gr.esc(name)))
        x += 16 + 5.9 * len(name) + 20
    v = y0
    while v <= y1 + 1e-9:
        s.append('<line class="{}" x1="{}" x2="{}" y1="{:.1f}" y2="{:.1f}"/>'.format("axis" if abs(v) < 1e-9 else "grid", L, L + pw, Y(v), Y(v)))
        s.append('<text class="ink2 tick" x="{}" y="{:.1f}" text-anchor="end">{}</text>'.format(L - 8, Y(v) + 4, eur(v, 0 if step >= 1 else 1)))
        v += step
    for n in ns:
        s.append('<text class="ink2 tick" x="{:.1f}" y="{}" text-anchor="middle">{}</text>'.format(X(n), T + ph + 20, n))
    s.append('<text class="ink2 st" x="{:.1f}" y="{}" text-anchor="middle">Spieler am Tisch (n), alle Karten offen</text>'.format(L + pw / 2, H - 12))
    enden = []
    for key, name, k in serien:
        pts = [(n, wert[(n, key)]) for n in ns if (n, key) in wert]
        s.append('<polyline class="l{}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" points="{}"/>'.format(
            k, " ".join("{:.1f},{:.1f}".format(X(n), Y(z["eur_h"])) for n, z in pts)))
        for n, z in pts:
            tip = "{}, n = {}: {} je Stunde ({} Runden, EV {} % der Ante je Runde), Streuung je Stunde {}".format(
                name, n, eur(z["eur_h"]), z["rph"], de(100 * z["ev"]), eur(z["sd_eur_h"], 0))
            s.append('<circle class="s{} ring" cx="{:.1f}" cy="{:.1f}" r="5"><title>{}</title></circle>'.format(k, X(n), Y(z["eur_h"]), gr.esc(tip)))
        n, z = pts[-1]
        kurz = {"hand_ohne": "Ohne offene Karten", "hand_karte": "Mit offenen Karten", "voll": "Volle Information"}[key]
        enden.append((Y(z["eur_h"]), "{} {}".format(kurz, eur(z["eur_h"]))))
    enden.sort()
    yl = None
    for ypos, text in enden:
        yl = ypos if yl is None else max(ypos, yl + 16)
        s.append('<text class="ink lab" x="{}" y="{:.1f}">{}</text>'.format(L + pw + 12, yl + 4, gr.esc(text)))
    s.append("</svg>")
    path = os.path.join(OUT, "phase5_kosten.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    return path


def grafik_sitzung(verlauf, n, rph, sd_h):
    """Faecher der Sitzungsergebnisse ueber die Zeit fuer einen Sitz, in Euro."""
    W, H, L, R, T, B = 820, 440, 72, 190, 96, 56
    pw, ph = W - L - R, H - T - B
    pts = [dict(stunden=0, q05=0, q25=0, q50=0, q75=0, q95=0, mittel=0, vorn=0)] + verlauf
    E = lambda v: v * ANTE_EUR
    y0, y1, step = achse(E(min(p["q05"] for p in pts)), E(max(p["q95"] for p in pts)))
    X = lambda h: L + pw * h / STUNDEN_MAX
    Y = lambda v: T + ph * (y1 - v) / (y1 - y0)
    s = gr.svg_kopf(W, H, "Wie eine Sitzung verläuft: {} Spieler, von Hand mit offenen Karten".format(n),
                    "Stand eines Sitzes in Euro bei {} Ante und {} Runden je Stunde. {} gezogene Sitzungen.".format(
                        eur(ANTE_EUR, 0), rph, tz(SITZUNGEN)))
    leg = [("f1", 0.4, "90 % der Sitzungen"), ("f1", 0.9, "die mittlere Hälfte")]
    x = 24
    for cls, op, name in leg:
        s.append('<rect class="{}" opacity="{}" x="{}" y="68" width="14" height="14" rx="2"/>'.format(cls, op, x))
        s.append('<text class="ink2 st" x="{}" y="79">{}</text>'.format(x + 20, name))
        x += 20 + 5.9 * len(name) + 24
    s.append('<line class="l1" stroke-width="2" x1="{}" x2="{}" y1="75" y2="75"/>'.format(x, x + 18))
    s.append('<text class="ink2 st" x="{}" y="79">Median</text>'.format(x + 24))
    x += 24 + 5.9 * 6 + 24
    s.append('<line class="ln" stroke-width="2" stroke-dasharray="6 5" x1="{}" x2="{}" y1="75" y2="75"/>'.format(x, x + 18))
    s.append('<text class="ink2 st" x="{}" y="79">Erwartungswert</text>'.format(x + 24))
    v = y0
    while v <= y1 + 1e-9:
        s.append('<line class="{}" x1="{}" x2="{}" y1="{:.1f}" y2="{:.1f}"/>'.format("axis" if abs(v) < 1e-9 else "grid", L, L + pw, Y(v), Y(v)))
        s.append('<text class="ink2 tick" x="{}" y="{:.1f}" text-anchor="end">{}</text>'.format(L - 8, Y(v) + 4, eur(v, 0)))
        v += step
    for h in range(0, STUNDEN_MAX + 1):
        s.append('<text class="ink2 tick" x="{:.1f}" y="{}" text-anchor="middle">{}</text>'.format(X(h), T + ph + 20, h))
    s.append('<text class="ink2 st" x="{:.1f}" y="{}" text-anchor="middle">Stunden am Tisch</text>'.format(L + pw / 2, H - 12))

    def band(lo, hi, op):
        oben = ["{:.1f},{:.1f}".format(X(p["stunden"]), Y(E(p[hi]))) for p in pts]
        unten = ["{:.1f},{:.1f}".format(X(p["stunden"]), Y(E(p[lo]))) for p in reversed(pts)]
        s.append('<polygon class="f1" opacity="{}" points="{}"/>'.format(op, " ".join(oben + unten)))
    band("q05", "q95", 0.4)
    band("q25", "q75", 0.9)
    s.append('<polyline class="ln" stroke-width="2" stroke-dasharray="6 5" points="{}"/>'.format(
        " ".join("{:.1f},{:.1f}".format(X(p["stunden"]), Y(E(p["mittel"]))) for p in pts)))
    s.append('<polyline class="l1" stroke-width="2" stroke-linejoin="round" points="{}"/>'.format(
        " ".join("{:.1f},{:.1f}".format(X(p["stunden"]), Y(E(p["q50"]))) for p in pts)))
    for p in pts[1:]:
        if p["stunden"] != int(p["stunden"]):
            continue
        tip = "Nach {} Stunden ({} Runden): Median {}, mittlere Hälfte {} bis {}, 90 % zwischen {} und {}, im Plus {} %".format(
            int(p["stunden"]), p["runden"], eur(E(p["q50"]), 0), eur(E(p["q25"]), 0), eur(E(p["q75"]), 0),
            eur(E(p["q05"]), 0), eur(E(p["q95"]), 0), de(100 * p["vorn"], 0))
        s.append('<rect x="{:.1f}" y="{}" width="{:.1f}" height="{}" fill="transparent"><title>{}</title></rect>'.format(
            X(p["stunden"]) - pw / STUNDEN_MAX / 2, T, pw / STUNDEN_MAX, ph, gr.esc(tip)))
        s.append('<circle class="s1 ring" cx="{:.1f}" cy="{:.1f}" r="4"><title>{}</title></circle>'.format(X(p["stunden"]), Y(E(p["q50"])), gr.esc(tip)))
    e = pts[-1]
    enden = sorted([(Y(E(e["q95"])), "95 %: {}".format(eur(E(e["q95"]), 0))), (Y(E(e["q75"])), "75 %: {}".format(eur(E(e["q75"]), 0))),
                    (Y(E(e["q50"])), "Median {}".format(eur(E(e["q50"]), 0))), (Y(E(e["q25"])), "25 %: {}".format(eur(E(e["q25"]), 0))),
                    (Y(E(e["q05"])), "5 %: {}".format(eur(E(e["q05"]), 0)))])
    yl = None
    for ypos, text in enden:
        yl = ypos if yl is None else max(ypos, yl + 16)
        s.append('<text class="ink lab" x="{}" y="{:.1f}">{}</text>'.format(L + pw + 12, yl + 4, gr.esc(text)))
    s.append("</svg>")
    path = os.path.join(OUT, "phase5_sitzung.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    return path


# ---------------------------------------------------------------- Auswertung

def main():
    sims = {n: lies_sim(n) for n in range(1, 13)}
    sims = {n: s for n, s in sims.items() if s}
    if 1 not in sims:
        print("Keine Simulationsdaten gefunden. Erst erzeugen: sh build.sh phase5")
        return 1
    p4w, p3w = phase4_werte(), phase3_werte()
    fehler = 0

    # ---- 1. Gegenproben gegen bekannte Werte
    print("1. Gegenproben des Simulators (Werte in Antes je Hand)")
    b = sims[1]["basis_exakt"]
    print("   n = 1, {} Runden".format(tz(b["rounds"])))
    print("   {:<52s} {:>10s} {:>10s} {:>8s}".format("Größe", "Simulation", "Soll", "Abw."))
    soll = [("EV exakte Basisstrategie", b["ev_sim"], EV0, b["ev_sim_se"])]
    for key, name in (("hand_ohne", "Regeln ohne Information, exakt"), ("wizard", "Regeln des Wizard of Odds, exakt")):
        if (1, name) in p4w:
            soll.append(("{} minus Basis".format(NAMEN[key]), sims[1][key]["diff"], p4w[(1, name)][0], sims[1][key]["diff_se"]))
    for name, ist, s, se in soll:
        z = (ist - s) / se
        fehler += abs(z) > 4
        print("   {:<52s} {:>+10.6f} {:>+10.6f} {:>+6.1f} SE".format(name, ist, s, z))
    # Sollwerte aus Phase 2, dort auf vier Stellen gerundet; Toleranz = 4 Standardfehler + Rundung
    for name, ist, s, streu in (("Anteil 4x preflop", b["akt"][0], 0.3771, 0.5), ("Anteil 2x am Flop", b["akt"][1], 0.2128, 0.5),
                                ("Anteil 1x am River", b["akt"][2], 0.2182, 0.5), ("Anteil Fold", b["akt"][3], 0.1919, 0.5),
                                ("Durchschnittlicher Gesamteinsatz", b["einsatz"], 4.1522, 1.7)):
        fehler += abs(ist - s) > 4 * streu / math.sqrt(b["rounds"]) + 6e-5
        print("   {:<52s} {:>10.4f} {:>10.4f}".format(name, ist, s))
    print("   {:<52s} {:>10.4f} {:>10s}".format("Standardabweichung je Hand", b["sd"], "4,94 (Lit.)"))
    print("\n   Von Hand mit offenen Karten: Simulation gegen die exakt enumerierte Kontrollstichprobe aus Phase 4")
    print("   {:>2s} {:<34s} {:>12s} {:>9s} {:>12s} {:>9s} {:>8s}".format("n", "Strategie", "Simulation", "(SE)", "Phase 4", "(SE)", "Abw."))
    for n in sorted(sims):
        for key, name in (("hand_karte", "Komplett spielbar: Karte + Regeln mit toten Karten"),
                          ("hand_merk", "Komplett spielbar: Merkregel + Regeln mit toten Karten"),
                          ("karte_exakt", "Karte + exakte Basis danach")):
            if (n, name) not in p4w or key not in sims[n]:
                continue
            g, se = p4w[(n, name)]
            d = sims[n][key]
            z = (d["diff"] - g) / math.hypot(se, d["diff_se"])
            fehler += abs(z) > 4
            print("   {:>2d} {:<34s} {:>+11.4f}% {:>8.4f}  {:>+11.3f}% {:>8.3f}  {:>+6.1f} SE".format(
                n, NAMEN[key], 100 * d["diff"], 100 * d["diff_se"], 100 * g, 100 * se, z))
    print("   " + ("GEGENPROBEN BESTANDEN" if not fehler else "GEGENPROBEN FEHLGESCHLAGEN: {} Abweichungen".format(fehler)))

    # ---- 2. Streuung
    print("\n2. Streuung je Runde (Antes)")
    print("   {:>2s} {:<28s} {:>9s} {:>10s} {:>12s} {:>14s}".format("n", "Strategie", "SD Sitz", "Korr.", "SD Tisch", "SD Tisch/√n"))
    for n in sorted(sims):
        for key in (("hand_ohne",) if n == 1 or n > 6 else ("hand_ohne", "hand_karte")):
            d = sims[n][key]
            print("   {:>2d} {:<28s} {:>9.3f} {:>10.3f} {:>12.3f} {:>14.3f}".format(
                n, NAMEN[key].replace("Von Hand", "Hand").replace(": Karte + Regeln", " mit Karten"), d["sd"], d["corr"], d["sd_tab"], d["sd_tab"] / math.sqrt(n)))
    hist1 = lies_hist(1)
    h = hist1[("hand_ohne", "seat")]
    tot = sum(h.values())
    m = sum(x * c for x, c in h.items()) / tot
    var = sum((x - m) ** 2 * c for x, c in h.items()) / tot / 4
    var_gross = sum((x - m) ** 2 * c for x, c in h.items() if x >= 800) / tot / 4
    p_gross = sum(c for x, c in h.items() if x >= 800) / tot
    print("   Royal Flush (Ergebnis ab 400 Antes): eine von {} Händen, {:.0f} % der Varianz. Ohne sie: SD {:.2f} Antes.".format(
        tz(1 / p_gross), 100 * var_gross / var, math.sqrt(var - var_gross)))

    # ---- 3. Je Stunde
    zeilen = []
    for n in sorted(sims):
        rph = runden_je_stunde(n)
        for key in ("basis_exakt", "wizard", "hand_ohne", "hand_karte", "hand_merk", "karte_exakt", "voll"):
            if key == "voll":
                if n not in p3w or n == 1:
                    continue
                ev, ev_se = p3w[n]
                ref = sims[n]["karte_exakt" if n <= 6 else "basis_exakt"]      # Streuung: naechste gespielte Strategie
            else:
                if n == 1 and key in ("hand_karte", "hand_merk", "karte_exakt"):
                    continue
                if n > 6 and key not in ("basis_exakt", "hand_ohne"):
                    continue
                ref = sims[n][key]
                ev, ev_se = (EV0, 0.0) if key == "basis_exakt" else (ref["ev"], ref["ev_se"])
            for einheit, sitze, sd in (("seat", 1, ref["sd"]), ("table", n, ref["sd_tab"])):
                zeilen.append(dict(n=n, strategie=key, einheit=einheit, sitze=sitze, rph=rph, ev=ev, ev_se=ev_se, sd=sd,
                                   corr=ref["corr"], ev_h=ev * sitze * rph, sd_h=sd * math.sqrt(rph),
                                   eur_h=ev * sitze * rph * ANTE_EUR, sd_eur_h=sd * math.sqrt(rph) * ANTE_EUR))
    with open(os.path.join(RESULTS, "phase5_summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "strategy", "unit", "seats", "rounds_per_hour", "ev_per_hand", "ev_se", "sd_per_round", "seat_correlation",
                    "ev_per_hour_antes", "sd_per_hour_antes", "ante_eur", "eur_per_hour", "sd_eur_per_hour"])
        for z in zeilen:
            w.writerow([z["n"], z["strategie"], z["einheit"], z["sitze"], z["rph"], "{:.6f}".format(z["ev"]), "{:.6f}".format(z["ev_se"]),
                        "{:.4f}".format(z["sd"]), "{:.4f}".format(z["corr"]), "{:.4f}".format(z["ev_h"]), "{:.3f}".format(z["sd_h"]),
                        "{:g}".format(ANTE_EUR), "{:.3f}".format(z["eur_h"]), "{:.2f}".format(z["sd_eur_h"])])
    print("\n3. Je Stunde und Sitz bei {} Ante (Tempo 60 − 5 n Runden je Stunde)".format(eur(ANTE_EUR, 0)))
    print("   {:>2s} {:>7s} {:<38s} {:>10s} {:>9s} {:>12s} {:>12s}".format("n", "Runden", "Strategie", "EV/Hand", "(SE)", "Euro/Stunde", "SD/Stunde"))
    for z in zeilen:
        if z["einheit"] != "seat" or z["n"] > 6 or z["strategie"] in ("wizard", "hand_merk"):
            continue
        print("   {:>2d} {:>7d} {:<38s} {:>+9.3f}% {:>8.3f}  {:>+11.2f}  {:>11.0f}".format(
            z["n"], z["rph"], NAMEN[z["strategie"]], 100 * z["ev"], 100 * z["ev_se"], z["eur_h"], z["sd_eur_h"]))
    print("\n   Team auf allen Sitzen (von Hand mit offenen Karten), je Stunde:")
    print("   {:>2s} {:>12s} {:>12s} {:>22s}".format("n", "Euro/Stunde", "SD/Stunde", "Ersparnis gegen ohne"))
    ohne1 = sims[1]["hand_ohne"]["ev"]
    for z in zeilen:
        if z["einheit"] == "table" and z["strategie"] == "hand_karte":
            print("   {:>2d} {:>+12.2f} {:>12.0f} {:>+22.2f}".format(z["n"], z["eur_h"], z["sd_eur_h"], (z["ev"] - ohne1) * z["sitze"] * z["rph"] * ANTE_EUR))

    # ---- 4. Sitzungen
    rng = random.Random(20261206)
    faelle = [(1, "hand_ohne", "seat")] + [(6, "hand_ohne", "seat")] * (6 in sims) + [(n, "hand_karte", "seat") for n in range(2, 7) if n in sims] + \
             [(n, "hand_karte", "table") for n in range(2, 7) if n in sims]
    verlaeufe = {}
    with open(os.path.join(RESULTS, "phase5_sitzungen.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "strategy", "unit", "seats", "hours", "rounds", "sessions", "p_ahead", "mean_antes", "q05", "q25", "q50", "q75", "q95"] +
                   ["p_ruin_budget_{}_antes_per_seat".format(b) for b in BUDGETS])
        for n, key, einheit in faelle:
            hist = lies_hist(n).get((key, einheit))
            if not hist:
                continue
            sitze = n if einheit == "table" else 1
            v = sitzungen(hist, runden_je_stunde(n), sitze, rng)
            verlaeufe[(n, key, einheit)] = v
            for p in v:
                w.writerow([n, key, einheit, sitze, p["stunden"], p["runden"], SITZUNGEN, "{:.4f}".format(p["vorn"]), "{:.2f}".format(p["mittel"])] +
                           ["{:.1f}".format(p[k]) for k in ("q05", "q25", "q50", "q75", "q95")] + ["{:.4f}".format(r) for r in p["ruin"]])
    print("\n4. Sitzungen eines Sitzes ({} gezogene Sitzungen je Zeile, Zufallsfehler der Anteile bis ±{:.1f} Prozentpunkte)".format(
        tz(SITZUNGEN), 100 * 1.96 * math.sqrt(0.25 / SITZUNGEN)))
    print("   Beträge in Euro bei {} Ante. Budget verloren = es reicht nicht mehr für eine volle Hand (6 Antes).".format(eur(ANTE_EUR, 0)))
    print("   {:>2s} {:<22s} {:>4s} {:>7s} {:>8s} {:>8s} {:>8s} {:>8s}   Budget verloren: {}".format(
        "n", "Strategie", "Std.", "im Plus", "5 %", "Median", "95 %", "Mittel", " / ".join(eur(b * ANTE_EUR, 0) for b in BUDGETS)))
    for (n, key, einheit), v in verlaeufe.items():
        if einheit != "seat":
            continue
        for p in v:
            if p["stunden"] not in (2, 4, 8):
                continue
            print("   {:>2d} {:<22s} {:>4.0f} {:>6.1f}% {:>8.0f} {:>8.0f} {:>8.0f} {:>8.1f}   {}".format(
                n, "ohne offene Karten" if key == "hand_ohne" else "mit offenen Karten", p["stunden"], 100 * p["vorn"],
                p["q05"] * ANTE_EUR, p["q50"] * ANTE_EUR, p["q95"] * ANTE_EUR, p["mittel"] * ANTE_EUR,
                " / ".join("{:.1f}%".format(100 * r) for r in p["ruin"])))

    # ---- 5. Langfristig: wo das Spiel positiv waere
    print("\n5. Hypothetische Tische mit positivem Erwartungswert (perfektes Spiel mit Rechner, Team auf allen Sitzen)")
    print("   Streuung und Zusammenhang der Sitze aus der Simulation der Basisstrategie; das ist eine Näherung.")
    print("   {:>2s} {:>9s} {:>8s} {:>10s} {:>14s} {:>12s} {:>16s} {:>14s}".format(
        "n", "EV/Hand", "Runden/h", "Euro/h", "SD Euro/h", "N0 Runden", "N0 Stunden", "Kapital 5 %"))
    with open(os.path.join(RESULTS, "phase5_langfristig.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "ev_per_hand", "ev_se", "rounds_per_hour", "table_ev_per_round", "table_sd_per_round", "eur_per_hour", "sd_eur_per_hour",
                    "n0_rounds", "n0_hours", "bankroll_antes_5pct_ruin", "bankroll_eur_5pct_ruin"])
        for n in sorted(sims):
            if n not in p3w or p3w[n][0] <= 0:
                continue
            ev, ev_se = p3w[n]
            d = sims[n]["basis_exakt"]
            rph = runden_je_stunde(n)
            mu, sd = ev * n, d["sd_tab"]
            n0 = (sd / mu) ** 2
            kapital = sd * sd * math.log(20) / (2 * mu)
            w.writerow([n, "{:.6f}".format(ev), "{:.6f}".format(ev_se), rph, "{:.5f}".format(mu), "{:.3f}".format(sd),
                        "{:.2f}".format(mu * rph * ANTE_EUR), "{:.0f}".format(sd * math.sqrt(rph) * ANTE_EUR),
                        "{:.0f}".format(n0), "{:.0f}".format(n0 / rph), "{:.0f}".format(kapital), "{:.0f}".format(kapital * ANTE_EUR)])
            print("   {:>2d} {:>+8.2f}% {:>8d} {:>+10.2f} {:>14.0f} {:>12s} {:>16s} {:>12s} €".format(
                n, 100 * ev, rph, mu * rph * ANTE_EUR, sd * math.sqrt(rph) * ANTE_EUR, tz(n0), tz(n0 / rph), tz(kapital * ANTE_EUR)))
    print("   N0 = Runden, nach denen der erwartete Gewinn so groß ist wie eine Standardabweichung.")
    print("   Kapital 5 % = Startkapital des Teams für 5 % Ruinrisiko auf Dauer (Näherung σ² · ln 20 / (2 μ)).")

    pfade = [grafik_kosten(zeilen)]
    if (6, "hand_karte", "seat") in verlaeufe:
        pfade.append(grafik_sitzung(verlaeufe[(6, "hand_karte", "seat")], 6, runden_je_stunde(6), sims[6]["hand_karte"]["sd"]))
    print()
    for p in ("results/phase5_summary.csv", "results/phase5_sitzungen.csv", "results/phase5_langfristig.csv"):
        print("geschrieben:", p)
    for p in pfade:
        print("geschrieben:", os.path.relpath(p, ROOT))
    return 1 if fehler else 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "tabellen":
        tabellen()
    else:
        sys.exit(main())
