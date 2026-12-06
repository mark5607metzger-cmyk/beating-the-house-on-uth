#!/usr/bin/env python3
"""
Grafiken fuer das README (englisch beschriftet).

    docs/img/ev_by_players.svg            Erwartungswert nach Zahl der Spieler mit offenen Karten, aus
                                          results/collusion_summary.csv (perfektes Spiel, Phase 3) und
                                          results/phase5_summary.csv (von Hand spielbare Strategie, Phase 5)
    docs/img/strategy_card_N_players.svg  Strategiekarten fuer 2 bis 6 Spieler (analysis/strategiekarte.py,
                                          englisch; die deutschen stehen in analysis/strategiekarte_fein_nNN.svg)
    docs/img/cost_per_hour.svg            Euro je Stunde und Sitz (phase5_praxis.grafik_kosten, englisch)
    docs/img/session_6_players.svg        Verlauf einer Sitzung am Sechsertisch (phase5_praxis.grafik_sitzung)

PNG-Fassungen erzeugt docs/export_png.py (nur macOS).

Nur Standardbibliothek.  Aufruf:  python3 docs/readme_figures.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "analysis"))
import phase4_grafiken as gr     # noqa: E402
import phase5_praxis as pr       # noqa: E402
import strategiekarte as sk      # noqa: E402

EV0 = -0.021850


def pct(x, digits=2, sign=False):
    s = "{:.{}f}".format(abs(x), digits)
    if x < 0 and float(s) != 0:
        return "−" + s
    return ("+" if sign and x > 0 else "") + s


def ev_kurve():
    perfekt = {int(r["n"]): (100 * float(r["ev"]), 100 * 1.96 * float(r["gain_se"])) for r in gr.lies("collusion_summary.csv")}
    hand = {}
    for r in gr.lies("phase5_summary.csv"):
        n = int(r["n"])
        if r["unit"] == "seat" and n <= 6:
            hand.setdefault(n, {})[r["strategy"]] = 100 * float(r["ev_per_hand"])
    pre = "fein_" if any("fein_ohne" in d for d in hand.values()) else "hand_"
    hand = {n: d[pre + ("ohne" if n == 1 else "karte")] for n, d in hand.items()}
    ns = sorted(perfekt)
    W, H, L, R, T, B = 860, 480, 64, 150, 100, 56
    pw, ph = W - L - R, H - T - B
    y0, y1, step = -2.5, 2.5, 0.5
    X = lambda n: L + pw * (ns.index(n) + 0.5) / len(ns)
    Y = lambda v: T + ph * (y1 - v) / (y1 - y0)
    s = gr.svg_kopf(W, H, "Expected value by number of players whose cards are visible",
                    "Player's expected value per hand in % of the ante. Bars: 95 % confidence interval. Real tables seat at most six players.")
    leg = [(1, "Perfect play with all cards visible (solver)"), (2, "Playable by hand: strategy card + simple rules")]
    x = 24
    for k, name in leg:
        s.append('<circle class="s{}" cx="{}" cy="78" r="5"/>'.format(k, x + 5))
        s.append('<text class="ink2 st" x="{}" y="82">{}</text>'.format(x + 16, gr.esc(name)))
        x += 16 + 5.9 * len(name) + 24
    # reale Tische als ruhige Flaeche
    xr = L + pw * 6 / len(ns)
    s.append('<rect class="f0" x="{}" y="{}" width="{:.1f}" height="{}"/>'.format(L, T, xr - L, ph))
    s.append('<text class="ink2 st" x="{:.1f}" y="{}">real tables</text>'.format(L + 8, T + 16))
    s.append('<text class="ink2 st" x="{:.1f}" y="{}">hypothetical</text>'.format(xr + 8, T + 16))
    v = y0
    while v <= y1 + 1e-9:
        null = abs(v) < 1e-9
        s.append('<line class="{}" x1="{}" x2="{}" y1="{:.1f}" y2="{:.1f}"{}/>'.format(
            "axis" if null else "grid", L, L + pw, Y(v), Y(v), ' stroke-width="1.5"' if null else ""))
        s.append('<text class="ink2 tick" x="{}" y="{:.1f}" text-anchor="end">{} %</text>'.format(L - 8, Y(v) + 4, pct(v, 1, True)))
        v += step
    for n in ns:
        s.append('<text class="ink2 tick" x="{:.1f}" y="{}" text-anchor="middle">{}</text>'.format(X(n), T + ph + 20, n))
    s.append('<text class="ink2 st" x="{:.1f}" y="{}" text-anchor="middle">Players at the table, all hole cards face up</text>'.format(L + pw / 2, H - 12))
    # Bezug: Basisstrategie ohne Zusatzinformation
    s.append('<line class="ln" stroke-width="2" stroke-dasharray="6 5" x1="{}" x2="{}" y1="{:.1f}" y2="{:.1f}"/>'.format(L, L + pw, Y(100 * EV0), Y(100 * EV0)))
    s.append('<text class="ink lab" x="{}" y="{:.1f}">Basic strategy {} %</text>'.format(L + pw + 12, Y(100 * EV0) + 4, pct(100 * EV0)))
    s.append('<text class="ink lab" x="{}" y="{:.1f}">Break-even</text>'.format(L + pw + 12, Y(0) + 4))
    # von Hand
    hs = sorted(hand)
    s.append('<polyline class="l2" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" points="{}"/>'.format(
        " ".join("{:.1f},{:.1f}".format(X(n), Y(hand[n])) for n in hs)))
    for n in hs:
        tip = "By hand, {} player{}: {} % of the ante".format(n, "" if n == 1 else "s", pct(hand[n], 2, True))
        s.append('<circle class="s2 ring" cx="{:.1f}" cy="{:.1f}" r="5"><title>{}</title></circle>'.format(X(n), Y(hand[n]), gr.esc(tip)))
    s.append('<text class="ink lab" x="{:.1f}" y="{:.1f}">By hand {} %</text>'.format(X(6) + 12, Y(hand[6]) + 16, pct(hand[6])))
    # perfektes Spiel
    for n in ns:
        ev, ci = perfekt[n]
        if ci > 0:
            s.append('<line class="l1" stroke-width="1.5" stroke-linecap="round" x1="{0:.1f}" x2="{0:.1f}" y1="{1:.1f}" y2="{2:.1f}"/>'.format(X(n), Y(ev + ci), Y(ev - ci)))
    s.append('<polyline class="l1" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" points="{}"/>'.format(
        " ".join("{:.1f},{:.1f}".format(X(n), Y(perfekt[n][0])) for n in ns)))
    for n in ns:
        ev, ci = perfekt[n]
        tip = "Perfect play, {} player{}: {} % of the ante{}".format(
            n, "" if n == 1 else "s", pct(ev, 2, True), " (exact)" if ci == 0 else " (95 % CI ±{})".format(pct(ci)))
        s.append('<circle class="s1 ring" cx="{:.1f}" cy="{:.1f}" r="5"><title>{}</title></circle>'.format(X(n), Y(ev), gr.esc(tip)))
    s.append('<text class="ink lab" x="{:.1f}" y="{:.1f}" text-anchor="end">6 players: {} %</text>'.format(X(6) - 10, Y(perfekt[6][0]) - 8, pct(perfekt[6][0])))
    s.append('<text class="ink lab" x="{:.1f}" y="{:.1f}" text-anchor="end">first positive at 9: {} %</text>'.format(X(9) - 10, Y(perfekt[9][0]) - 8, pct(perfekt[9][0], 2, True)))
    s.append('<text class="ink lab" x="{}" y="{:.1f}">Perfect play {} %</text>'.format(L + pw + 12, Y(perfekt[12][0]) + 4, pct(perfekt[12][0], 2, True)))
    s.append("</svg>")
    path = os.path.join(ROOT, "docs", "img", "ev_by_players.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    print("geschrieben:", os.path.relpath(path, ROOT))


# ---------------------------------------------------------------- Praxisgrafiken, englisch

def praxis():
    """Die Grafiken aus phase5_praxis.py englisch, rekonstruiert aus den geschriebenen Ergebnisdateien
    (results/phase5_summary.csv und results/phase5_sitzungen.csv), ohne die Sitzungen neu zu ziehen."""
    zeilen = []
    for r in gr.lies("phase5_summary.csv"):
        zeilen.append(dict(n=int(r["n"]), strategie=r["strategy"], einheit=r["unit"], rph=int(r["rounds_per_hour"]),
                           ev=float(r["ev_per_hand"]), sd_eur_h=float(r["sd_eur_per_hour"]),
                           eur_h=float(r["ev_per_hand"]) * int(r["seats"]) * int(r["rounds_per_hour"]) * float(r["ante_eur"])))
    fein = any(z["strategie"] == "fein_karte" for z in zeilen)
    ohne, karte = ("fein_ohne", "fein_karte") if fein else ("hand_ohne", "hand_karte")
    p = pr.grafik_kosten(zeilen, (ohne, karte), "en", os.path.join(ROOT, "docs", "img", "cost_per_hour.svg"))
    print("geschrieben:", os.path.relpath(p, ROOT))
    verlauf, anz = [], 0
    for r in gr.lies("phase5_sitzungen.csv"):
        if int(r["n"]) == 6 and r["strategy"] == karte and r["unit"] == "seat":
            anz = int(r["sessions"])
            verlauf.append(dict(stunden=float(r["hours"]), runden=int(r["rounds"]), vorn=float(r["p_ahead"]),
                                mittel=float(r["mean_antes"]), **{k: float(r[k]) for k in ("q05", "q25", "q50", "q75", "q95")}))
    if verlauf:
        pr.SITZUNGEN = anz
        sd = next(z for z in zeilen if z["n"] == 6 and z["strategie"] == karte and z["einheit"] == "seat")
        p = pr.grafik_sitzung(verlauf, 6, pr.runden_je_stunde(6), sd["sd_eur_h"], "en",
                              os.path.join(ROOT, "docs", "img", "session_6_players.svg"))
        print("geschrieben:", os.path.relpath(p, ROOT))


def main():
    ev_kurve()
    praxis()
    basis, runden = gr.basis_4x(), sk.runden_je_n()
    for n in range(2, 7):
        print("geschrieben:", os.path.relpath(sk.karte(n, "en", basis, runden.get(n, 0)), ROOT))


if __name__ == "__main__":
    main()
