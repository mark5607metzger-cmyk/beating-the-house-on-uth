#!/usr/bin/env python3
"""
Auswertung Phase 3: Erwartungswert EV(n) bei n offenen Spielerhaenden.

Liest alle results/collusion_n*.csv (eine Zeile je Spielerhand), fasst je Verteilung
zusammen (Stichprobeneinheit ist die Verteilung, nicht die einzelne Hand) und schreibt

    results/collusion_summary.csv      Tabelle je n mit Stichprobengroesse und Standardfehler
    analysis/ev_kurve.svg              EV(n) mit 95-%-Konfidenzintervall
    analysis/gewinn_nach_strasse.svg   Gewinn durch Information, zerlegt nach Preflop / Flop / River

Nur Standardbibliothek, laeuft mit jedem Python 3.  Aufruf:  python3 analysis/auswertung.py
"""
import csv
import glob
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
OUT = os.path.dirname(os.path.abspath(__file__))
Z95 = 1.96
ZIEL_CI = 0.0005          # angestrebte halbe Breite des 95-%-Intervalls: 0,05 % der Ante


def de(x, digits=2, sign=False):
    """Zahl mit Dezimalkomma."""
    s = ("{:+." if sign else "{:.") + str(digits) + "f}"
    return s.format(x).replace(".", ",").replace("-", "−")


def basis_ev():
    """EV der Basisstrategie aus der Phase-2-Tabelle (exakt bis auf die Rundung der CSV)."""
    path = os.path.join(RESULTS, "baseline_preflop.csv")
    try:
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        return sum(int(r["combos"]) * float(r["ev_optimal"]) for r in rows) / 1326.0
    except (OSError, KeyError, ValueError):
        return -0.021850


def lade():
    """Alle Zeilen einlesen, doppelte (n, seed, deal, seat) nur einmal zaehlen."""
    deals = {}
    for path in sorted(glob.glob(os.path.join(RESULTS, "collusion_n*.csv"))):
        with open(path, newline="") as f:
            for r in csv.DictReader(f):
                try:
                    key = (int(r["n"]), int(r["seed"]), int(r["deal"]))
                    seat = int(r["seat"])
                    val = (float(r["gain"]), float(r["gain_river"]), float(r["gain_flop"]),
                           float(r["gain_preflop"]), float(r["ev_base"]),
                           1.0 if r["pre_base"] != r["pre_inf"] else 0.0,
                           float(r["flop_dev"]), float(r["river_dev"]))
                except (KeyError, ValueError, TypeError):
                    continue                      # abgebrochene letzte Zeile eines Laufs
                deals.setdefault(key, {})[seat] = val
    return deals


def mittel_se(xs):
    m = sum(xs) / len(xs)
    if len(xs) < 2:
        return m, float("nan")
    var = sum((x - m) ** 2 for x in xs) / (len(xs) - 1)
    return m, math.sqrt(var / len(xs))


def auswerten(deals, ev0):
    per_n = {}
    for (n, _seed, _deal), seats in deals.items():
        if len(seats) != n:
            continue                              # unvollstaendige Verteilung verwerfen
        cols = list(zip(*seats.values()))
        per_n.setdefault(n, []).append([sum(c) / n for c in cols])
    out = []
    # n = 1 ist exakt: keine toten Karten, Gewinn null (Pflichttest in uth_collusion test full)
    out.append(dict(n=1, dead=0, deals=0, hands=0, gain=0.0, gain_se=0.0, ev=ev0, lo=ev0, hi=ev0,
                    river=0.0, river_se=0.0, flop=0.0, flop_se=0.0, pre=0.0, pre_se=0.0,
                    ctrl=ev0, ctrl_se=0.0, pre_dev=0.0, flop_dev=0.0, river_dev=0.0, sd=0.0, need=0))
    for n in sorted(per_n):
        if n == 1:
            continue
        d = per_n[n]
        g, g_se = mittel_se([x[0] for x in d])
        r, r_se = mittel_se([x[1] for x in d])
        f, f_se = mittel_se([x[2] for x in d])
        p, p_se = mittel_se([x[3] for x in d])
        c, c_se = mittel_se([x[4] for x in d])
        sd = g_se * math.sqrt(len(d)) if len(d) > 1 else float("nan")
        out.append(dict(n=n, dead=2 * (n - 1), deals=len(d), hands=len(d) * n, gain=g, gain_se=g_se,
                        ev=ev0 + g, lo=ev0 + g - Z95 * g_se, hi=ev0 + g + Z95 * g_se,
                        river=r, river_se=r_se, flop=f, flop_se=f_se, pre=p, pre_se=p_se,
                        ctrl=c, ctrl_se=c_se,
                        pre_dev=sum(x[5] for x in d) / len(d),
                        flop_dev=sum(x[6] for x in d) / len(d),
                        river_dev=sum(x[7] for x in d) / len(d),
                        sd=sd, need=int(math.ceil((Z95 * sd / ZIEL_CI) ** 2)) if sd == sd else 0))
    return out


def schreibe_csv(rows):
    path = os.path.join(RESULTS, "collusion_summary.csv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "dead_cards", "deals", "hands", "gain", "gain_se", "ev", "ev_ci95_lo", "ev_ci95_hi",
                    "gain_preflop", "gain_preflop_se", "gain_flop", "gain_flop_se", "gain_river", "gain_river_se",
                    "base_control", "base_control_se", "preflop_dev_share", "flop_dev_share", "river_dev_share",
                    "sd_per_deal", "deals_for_ci_0.05pct"])
        for r in rows:
            w.writerow([r["n"], r["dead"], r["deals"], r["hands"]] +
                       ["{:.6f}".format(r[k]) for k in ("gain", "gain_se", "ev", "lo", "hi", "pre", "pre_se",
                                                         "flop", "flop_se", "river", "river_se", "ctrl", "ctrl_se",
                                                         "pre_dev", "flop_dev", "river_dev", "sd")] + [r["need"]])
    return path


def drucke(rows, ev0):
    print("Basisstrategie ohne Zusatzinformation: EV = {:+.6f} Antes".format(ev0))
    print()
    print("  n  tote K.  Verteil.   Gewinn    SE       EV(n)     95-%-Intervall          Preflop   Flop     River    Kontrolle Basis")
    for r in rows:
        print("{:3d}  {:6d}  {:8d}  {:+.5f}  {:.5f}  {:+.5f}  [{:+.5f}, {:+.5f}]   {:.5f}  {:.5f}  {:.5f}  {:+.4f} (SE {:.4f})".format(
            r["n"], r["dead"], r["deals"], r["gain"], r["gain_se"], r["ev"], r["lo"], r["hi"],
            r["pre"], r["flop"], r["river"], r["ctrl"], r["ctrl_se"]))
    print()
    pos = [r["n"] for r in rows if r["ev"] > 0]
    sicher = [r["n"] for r in rows if r["lo"] > 0]
    neg = [r["n"] for r in rows if r["hi"] < 0]
    if neg:
        print("Sicher negativ (95-%-Intervall ganz unter null): n = {}".format(", ".join(str(n) for n in neg)))
    if pos:
        print("Erster positiver Schaetzwert: n = {}".format(min(pos)))
    if sicher:
        print("Erstes n mit 95-%-Intervall ganz ueber null: n = {}".format(min(sicher)))
    if not pos:
        print("Kein n mit positivem Erwartungswert in den Daten.")
    print()
    print("Stichprobe fuer ein 95-%-Intervall von +-0,05 % der Ante (aus der gemessenen Streuung):")
    for r in rows[1:]:
        print("  n = {:2d}: Streuung je Verteilung {:.5f}, noetig {:6d} Verteilungen, vorhanden {:6d}".format(
            r["n"], r["sd"], r["need"], r["deals"]))


# ---------------------------------------------------------------- Grafiken (SVG, ohne Zusatzpakete)

STYLE = """
  .bg{fill:#ffffff} .ink{fill:#191919} .ink2{fill:#666666}
  .grid{stroke:#e7e7e7;stroke-width:1} .axis{stroke:#c2c2c2;stroke-width:1}
  .s1{fill:#257de0} .s2{fill:#f47230} .s3{fill:#00b894}
  .l1{stroke:#257de0;fill:none} .ring{stroke:#ffffff;stroke-width:2}
  text{font-family:system-ui,-apple-system,"Segoe UI",sans-serif}
  .t{font-size:16px;font-weight:600} .st{font-size:12px} .tick{font-size:12px;font-variant-numeric:tabular-nums}
  .lab{font-size:12px;font-weight:600}
  @media (prefers-color-scheme: dark){
    .bg{fill:#191919} .ink{fill:#efefef} .ink2{fill:#9c9c9c}
    .grid{stroke:#303030} .axis{stroke:#474747}
    .s1{fill:#338ced} .s2{fill:#e76624} .s3{fill:#00a888}
    .l1{stroke:#338ced} .ring{stroke:#191919}
  }
"""


def schoene_ticks(lo, hi, ziel=6):
    span = hi - lo
    for step in (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50):
        if span / step <= ziel:
            break
    a = math.floor(lo / step) * step
    b = math.ceil(hi / step) * step
    ticks, v = [], a
    while v <= b + 1e-9:
        ticks.append(round(v, 6))
        v += step
    return ticks, step


def svg_kopf(w, h, titel, unter):
    return ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {0} {1}" width="{0}" height="{1}" role="img">'.format(w, h),
            "<title>{}</title>".format(titel), "<style>{}</style>".format(STYLE),
            '<rect class="bg" width="{}" height="{}"/>'.format(w, h),
            '<text class="ink t" x="24" y="32">{}</text>'.format(titel),
            '<text class="ink2 st" x="24" y="52">{}</text>'.format(unter)]


def grafik_ev(rows):
    W, H, L, R, T, B = 760, 440, 64, 32, 96, 56
    pw, ph = W - L - R, H - T - B
    nmax = max(r["n"] for r in rows)
    ticks, step = schoene_ticks(min(r["lo"] for r in rows) * 100, max(max(r["hi"] for r in rows) * 100, 0.5))
    y0, y1 = ticks[0], ticks[-1]
    X = lambda n: L + pw * (n - 0.5) / nmax
    Y = lambda v: T + ph * (y1 - v) / (y1 - y0)
    digits = 1 if step < 1 else 0
    s = svg_kopf(W, H, "Erwartungswert je Hand nach Zahl der offenen Spielerhände",
                 "Optimales Spiel mit Kenntnis aller 2n Spielerkarten, in % der Ante. "
                 "Striche: 95-%-Konfidenzintervall, n = 1 exakt.")
    for t in ticks:
        s.append('<line class="{}" x1="{}" x2="{}" y1="{:.1f}" y2="{:.1f}"/>'.format(
            "axis" if abs(t) < 1e-9 else "grid", L, W - R, Y(t), Y(t)))
        s.append('<text class="ink2 tick" x="{}" y="{:.1f}" text-anchor="end">{} %</text>'.format(
            L - 8, Y(t) + 4, de(t, digits, True) if abs(t) > 1e-9 else "0"))
    # reale Tische bis 6 Plaetze, darueber hypothetisch
    if nmax > 6:
        xg = (X(6) + X(7)) / 2
        s.append('<line class="grid" x1="{0:.1f}" x2="{0:.1f}" y1="{1}" y2="{2}"/>'.format(xg, T - 22, T + ph))
        s.append('<text class="ink2 st" x="{:.1f}" y="{}" text-anchor="end">reale Tische (bis 6 Plätze)</text>'.format(xg - 8, T - 10))
        s.append('<text class="ink2 st" x="{:.1f}" y="{}">hypothetisch</text>'.format(xg + 8, T - 10))
    for r in rows:
        s.append('<text class="ink2 tick" x="{:.1f}" y="{}" text-anchor="middle">{}</text>'.format(X(r["n"]), T + ph + 20, r["n"]))
    s.append('<text class="ink2 st" x="{:.1f}" y="{}" text-anchor="middle">Spieler am Tisch (n), alle Karten offen</text>'.format(L + pw / 2, H - 12))
    # Konfidenzintervalle, Linie, Punkte
    # Notiz (offen, bewusst nicht umgesetzt): n = 7 und n = 8 sollen in dieser Grafik als reale Tische
    # gelten statt als hypothetisch, die Grenze der Flaeche also zwischen n = 8 und n = 9 liegen.
    for r in rows:
        if r["hi"] > r["lo"]:
            s.append('<line class="l1" stroke-width="2" stroke-linecap="round" x1="{0:.1f}" x2="{0:.1f}" y1="{1:.1f}" y2="{2:.1f}"/>'.format(
                X(r["n"]), Y(r["hi"] * 100), Y(r["lo"] * 100)))
    s.append('<polyline class="l1" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" points="{}"/>'.format(
        " ".join("{:.1f},{:.1f}".format(X(r["n"]), Y(r["ev"] * 100)) for r in rows)))
    for r in rows:
        tip = "n = {}: EV {} % der Ante".format(r["n"], de(r["ev"] * 100, 2, True))
        if r["deals"]:
            tip += ", 95-%-Intervall {} bis {} %, {} Verteilungen".format(
                de(r["lo"] * 100, 2, True), de(r["hi"] * 100, 2, True), r["deals"])
        else:
            tip += " (exakt)"
        s.append('<circle class="s1 ring" cx="{:.1f}" cy="{:.1f}" r="5"><title>{}</title></circle>'.format(
            X(r["n"]), Y(r["ev"] * 100), tip))
    # wenige direkte Beschriftungen: Start, erster positiver Wert, Ende
    lab = {rows[0]["n"], rows[-1]["n"]}
    pos = [r["n"] for r in rows if r["ev"] > 0]
    if pos:
        lab.add(min(pos))
    for r in rows:
        if r["n"] in lab:
            s.append('<text class="ink lab" x="{:.1f}" y="{:.1f}" text-anchor="middle">{} %</text>'.format(
                X(r["n"]), Y(r["hi"] * 100) - 12, de(r["ev"] * 100, 2 if r["deals"] else 3, True)))
    s.append("</svg>")
    path = os.path.join(OUT, "ev_kurve.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    return path


def grafik_strassen(rows):
    rows = [r for r in rows if r["n"] > 1]
    W, H, L, R, T, B = 760, 440, 64, 32, 96, 56
    pw, ph = W - L - R, H - T - B
    ticks, step = schoene_ticks(0, max(r["gain"] for r in rows) * 100)
    y1 = ticks[-1]
    slot = pw / len(rows)
    bw = min(24, slot * 0.6)
    Y = lambda v: T + ph * (y1 - v) / y1
    digits = 1 if step < 1 else 0
    s = svg_kopf(W, H, "Gewinn durch Information nach Entscheidungspunkt",
                 "Mehrertrag gegenüber der Basisstrategie in % der Ante, zerlegt über Hybridstrategien")
    teile = (("pre", "s1", "Preflop"), ("flop", "s2", "Flop"), ("river", "s3", "River"))
    x = 24
    for _key, cls, name in teile:                 # Legende in Stapelreihenfolge von unten nach oben
        s.append('<rect class="{}" x="{}" y="{}" width="10" height="10" rx="2"/>'.format(cls, x, T - 28))
        s.append('<text class="ink2 st" x="{}" y="{}">{}</text>'.format(x + 16, T - 19, name))
        x += 16 + 7 * len(name) + 16
    for t in ticks:
        s.append('<line class="{}" x1="{}" x2="{}" y1="{:.1f}" y2="{:.1f}"/>'.format(
            "axis" if t == 0 else "grid", L, W - R, Y(t), Y(t)))
        s.append('<text class="ink2 tick" x="{}" y="{:.1f}" text-anchor="end">{} %</text>'.format(
            L - 8, Y(t) + 4, de(t, digits) if t else "0"))
    for i, r in enumerate(rows):
        cx = L + slot * (i + 0.5)
        x0 = cx - bw / 2
        base = 0.0
        tip = "n = {}: gesamt {} %, Preflop {} %, Flop {} %, River {} %".format(
            r["n"], de(r["gain"] * 100, 2), de(r["pre"] * 100, 2), de(r["flop"] * 100, 2), de(r["river"] * 100, 2))
        s.append("<g><title>{}</title>".format(tip))
        for k, (key, cls, _name) in enumerate(teile):
            ya, yb = Y(base), Y(base + r[key] * 100)
            base += r[key] * 100
            h = ya - yb
            if k < len(teile) - 1:
                if h > 3:                          # 2 px Luecke in Flaechenfarbe zwischen den Segmenten
                    s.append('<rect class="{}" x="{:.1f}" y="{:.1f}" width="{:.1f}" height="{:.1f}"/>'.format(cls, x0, yb + 2, bw, h - 2))
            elif h > 0.5:                          # oberstes Segment: 4 px gerundetes Datenende
                rr = min(4, h)
                s.append('<path class="{}" d="M{:.1f},{:.1f} v{:.1f} a{r},{r} 0 0 1 {r},-{r} h{:.1f} a{r},{r} 0 0 1 {r},{r} v{:.1f} z"/>'.format(
                    cls, x0, ya, -(h - rr), bw - 2 * rr, h - rr, r=rr))
        s.append("</g>")
        s.append('<text class="ink lab" x="{:.1f}" y="{:.1f}" text-anchor="middle">{}</text>'.format(
            cx, Y(r["gain"] * 100) - 8, de(r["gain"] * 100, 2)))
        s.append('<text class="ink2 tick" x="{:.1f}" y="{}" text-anchor="middle">{}</text>'.format(cx, T + ph + 20, r["n"]))
    s.append('<text class="ink2 st" x="{:.1f}" y="{}" text-anchor="middle">Spieler am Tisch (n), alle Karten offen</text>'.format(L + pw / 2, H - 12))
    s.append("</svg>")
    path = os.path.join(OUT, "gewinn_nach_strasse.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    return path


def main():
    ev0 = basis_ev()
    rows = auswerten(lade(), ev0)
    if len(rows) < 2:
        print("Keine Daten in results/collusion_n*.csv. Erst Laeufe starten: sh build.sh collusion N ANZAHL")
        return
    drucke(rows, ev0)
    print()
    for p in (schreibe_csv(rows), grafik_ev(rows), grafik_strassen(rows)):
        print("geschrieben:", os.path.relpath(p, ROOT))


if __name__ == "__main__":
    main()
