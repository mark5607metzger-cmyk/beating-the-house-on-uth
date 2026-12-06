#!/usr/bin/env python3
"""
Grafiken fuer das README (englisch beschriftet).

    docs/img/ev_by_players.svg            Erwartungswert nach Zahl der Spieler mit offenen Karten, aus
                                          results/collusion_summary.csv (perfektes Spiel, Phase 3) und
                                          results/phase5_summary.csv (von Hand spielbare Strategie, Phase 5)
    docs/img/strategy_card_6_players.svg  Strategiekarte fuer den Sechsertisch: dieselben Daten und derselbe
                                          Aufbau wie analysis/strategiekarte_n06.svg, nur englisch beschriftet

PNG-Fassungen erzeugt docs/export_png.py (nur macOS).

Nur Standardbibliothek.  Aufruf:  python3 docs/readme_figures.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "analysis"))
import phase4_grafiken as gr     # noqa: E402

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
        if r["unit"] == "seat" and n <= 6 and r["strategy"] == ("hand_ohne" if n == 1 else "hand_karte"):
            hand[n] = 100 * float(r["ev_per_hand"])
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


# ---------------------------------------------------------------- Strategiekarte, englisch

LEGEND = ["never 4x", "4x only with no dead own card", "with at most 1", "with at most 2", "always 4x"]
TIP = ["never 4x", "4x only if none of your ranks is dead", "4x with at most 1 dead own card",
       "4x with at most 2 dead own cards", "always 4x"]
RANKNAME = {"T": "ten", "J": "jack", "Q": "queen", "K": "king"}
DRILLING = "nur Drilling auf dem Board: Check"


def counting_rule(m):
    """Die Merkregel als englische Textzeilen (wie phase4_grafiken.zeilen_merkregel)."""
    a, b, c = int(m["count_weight_higher"]), int(m["count_weight_own"]), int(m["count_suited_bonus"])
    z = ["Points = kicker value (2 to 13 for deuce to king)"]
    if a:
        z.append("    + {}dead higher cards".format("" if a == 1 else "{} × ".format(a)))
    z.append("    − {} × dead own cards".format(b))
    if c:
        z.append("    + {} if suited".format(c))
    schw = []
    for key in ("T_K", "T_Q", "T_J", "T_T"):
        v = m.get(key, "")
        if v != "":
            schw.append("{} {}".format(RANKNAME[key[2]], "never" if v == "never" else "from " + pct(float(v), 0)))
    z.append("Raise 4x from this score:")
    for i in range(0, len(schw), 2):
        z.append("    " + ",  ".join(schw[i:i + 2]))
    ab = lambda name: "never" if name == "nie" else "from " + name.rstrip("+")
    z.append("Pairs: with no dead own card 4x {},".format(ab(m["pairs_dead0"])))
    z.append("    with 1 dead {}, with 2 dead {}".format(ab(m["pairs_dead1"]), ab(m["pairs_dead2"])))
    z.append("Everything else as in basic strategy.")
    z.append("Ace-high: as in basic strategy (always 4x).")
    return z


def flop_river_rules(fr, breite_links, breite_rechts):
    """Flop- und River-Regeln englisch. Bricht ab, wenn die Regeldaten Ausnahmen enthalten, die hier
    nicht uebersetzt sind: die englische Karte darf nie stillschweigend von den Regeln abweichen."""
    ohne = [a for a in fr["flop_exceptions_no_information"].split(" | ") if a]
    mit = [a for a in fr["flop_exceptions_dead_cards"].split(" | ") if a]
    if [a for a in ohne if a != DRILLING] or mit:
        raise SystemExit("Flop-Ausnahmen ohne englische Fassung: {}".format(ohne + mit))
    links = ["Flop (after checking preflop): bet 2x with"]
    for g in ("two pair or better" + (", but not with trips that lie entirely on the board" if DRILLING in ohne else ""),
              "a hidden pair (a hole card pairs the board, or a pocket pair), except 22",
              "four to a flush with a hidden ten or higher"):
        links += gr.umbruch("  • " + g, breite_links)

    def satz(k, kp, was):
        if kp >= 40:
            return "always with a hidden pair or better, otherwise with fewer than {} {}".format(k, was)
        if k == kp:
            return "with fewer than {} {}".format(k, was)
        return "with fewer than {} {} (with a hidden pair or better: fewer than {})".format(k, was, kp)
    rechts = ["River (after two checks): bet 1x"]
    rechts += gr.umbruch("  • " + satz(int(fr["river_live_K"]), int(fr["river_live_K_hidden_pair"]), "live dealer outs")
                         + ", otherwise fold", breite_rechts)
    rechts += gr.umbruch("Dealer out = a card that, as one of the dealer's two hole cards, beats your hand. "
                         "Live = not among the other players' visible cards.", breite_rechts, "")
    rechts += gr.umbruch("Without visible cards: 1x " + satz(int(fr["river_45_K"]), int(fr["river_45_K_hidden_pair"]), "outs")
                         + ".", breite_rechts, "")
    return links, rechts


def strategy_card(n):
    stufe, basis = gr.stufen_je_hand(n), gr.basis_4x()
    kom, deals = gr.komplett(n)
    fr, m = gr.flop_river(n), gr.merkregel(n)
    if stufe is None or not kom or fr is None or m is None:
        raise SystemExit("Regeltabellen fuer n = {} fehlen. Erst erzeugen: sh build.sh regeln".format(n))
    Z, X0, Y0 = 46, 24, 104
    PX = X0 + 13 * Z + 32
    YR = Y0 + 13 * Z + 44
    block = flop_river_rules(fr, PX - X0 - 24, 320)
    W, H = PX + 340, YR + 36 + 18 * max(len(block[0]), len(block[1]))
    s = gr.svg_kopf(W, H, "Strategy with visible cards: {} players, {} other hole cards visible".format(n, 2 * (n - 1)),
                    "Dead own cards = other players' visible cards with the rank of one of your two cards. "
                    "Card: preflop. Flop and river: rules below.")
    x = X0
    for lv, text in enumerate(LEGEND):
        s.append('<rect class="f{}" x="{}" y="68" width="14" height="14" rx="3"/>'.format(lv, x))
        s.append('<text class="ink2 st" x="{}" y="80">{}</text>'.format(x + 20, gr.esc(text)))
        x += 20 + 5.9 * len(text) + 20
    s.append('<line class="rahmen" x1="{0}" x2="{1}" y1="75" y2="75"/>'.format(x, x + 20))
    s.append('<text class="ink2 st" x="{}" y="80">basic-strategy boundary</text>'.format(x + 28))

    def klasse(i, j):
        hi, lo = 12 - min(i, j), 12 - max(i, j)
        return gr.RANKS[hi] * 2 if i == j else gr.RANKS[hi] + gr.RANKS[lo] + ("s" if j > i else "o")

    for i in range(13):
        for j in range(13):
            cls = klasse(i, j)
            lv = stufe[cls]
            x, y = X0 + j * Z, Y0 + i * Z
            tip = "{}: {} (basic strategy: {})".format(cls, TIP[lv], "4x" if basis[cls] else "check")
            s.append('<g><title>{}</title><rect class="f{}" x="{}" y="{}" width="{}" height="{}" rx="3"/>'.format(
                gr.esc(tip), lv, x + 1, y + 1, Z - 2, Z - 2))
            if gr.ZELLTEXT[lv]:
                s.append('<text class="t{} zh" x="{}" y="{}" text-anchor="middle">{}</text>'.format(lv, x + Z / 2, y + 19, cls))
                s.append('<text class="t{} zr" x="{}" y="{}" text-anchor="middle">{}</text></g>'.format(
                    lv, x + Z / 2, y + 34, gr.ZELLTEXT[lv]))
            else:
                s.append('<text class="t{} zh" x="{}" y="{}" text-anchor="middle">{}</text></g>'.format(lv, x + Z / 2, y + 27, cls))

    def b4(i, j):
        return 0 <= i < 13 and 0 <= j < 13 and basis[klasse(i, j)]
    for i in range(13):
        for j in range(13):
            if not b4(i, j):
                continue
            x, y = X0 + j * Z, Y0 + i * Z
            for di, dj, seg in ((-1, 0, (x, y, x + Z, y)), (1, 0, (x, y + Z, x + Z, y + Z)),
                                (0, -1, (x, y, x, y + Z)), (0, 1, (x + Z, y, x + Z, y + Z))):
                if not b4(i + di, j + dj):
                    s.append('<line class="rahmen" x1="{}" y1="{}" x2="{}" y2="{}"/>'.format(*seg))
    s.append('<text class="ink2 st" x="{}" y="{}">Upper right suited, lower left offsuit, diagonal pairs. '
             'Number = most dead own cards that still allow 4x.</text>'.format(X0, Y0 + 13 * Z + 24))

    # rechte Spalte: Hausvorteil je Strategie; von Hand spielbar farbig, Massstaebe grau
    y = Y0 + 12
    s.append('<text class="ink h" x="{}" y="{}">House edge in % of the ante</text>'.format(PX, y))
    ohne = kom.get("ohne_exakt", kom.get("hand_ohne"))
    balken = [("By hand, no visible cards", ohne[0], None, "sn"),
              ("By hand: this card + rules below", kom["komplett_karte"][0], kom["komplett_karte"][1], "s1"),
              ("By hand: counting rule + rules below", kom["komplett_merk"][0], kom["komplett_merk"][1], "s1"),
              ("Solver: exact basic strategy", 0.0, None, "sn"),
              ("Solver: all visible cards used", kom["voll"][0], kom["voll"][1], "sn")]
    vmax = max(-(EV0 + b[1]) * 100 for b in balken)
    BW = 230
    y += 14
    for name, g, se, farbe in balken:
        v = -(EV0 + g) * 100
        tip = "{}: house edge {} %".format(name, pct(v))
        if se is not None:
            tip += ", gain over basic strategy {} % (SE {})".format(pct(g * 100, 2, True), pct(se * 100))
        s.append('<text class="ink2 st" x="{}" y="{}">{}</text>'.format(PX, y + 12, gr.esc(name)))
        bw = max(BW * v / vmax, 4)
        s.append('<path class="{}" d="M{x},{y0} h{w} a4,4 0 0 1 4,4 v8 a4,4 0 0 1 -4,4 h-{w} z"><title>{}</title></path>'.format(
            farbe, gr.esc(tip), x=PX, y0=y + 18, w="{:.1f}".format(bw - 4)))
        s.append('<text class="ink lab" x="{:.1f}" y="{}">{} %</text>'.format(PX + bw + 8, y + 31, pct(v)))
        y += 46
    s.append('<text class="ink2 st" x="{}" y="{}">Control sample: {:,} deals,</text>'.format(PX, y + 8, deals))
    s.append('<text class="ink2 st" x="{}" y="{}">standard error {} percentage points</text>'.format(
        PX, y + 24, pct(kom["komplett_karte"][1] * 100)))
    y += 64
    s.append('<text class="ink h" x="{}" y="{}">Counting rule instead of the card (king- to ten-high)</text>'.format(PX, y))
    for zeile in counting_rule(m):
        y += 19
        einzug = len(zeile) - len(zeile.lstrip())
        s.append('<text class="ink st" x="{}" y="{}">{}</text>'.format(PX + 4 * einzug, y, gr.esc(zeile.strip())))
    s.append('<line class="axis" x1="{}" x2="{}" y1="{}" y2="{}"/>'.format(X0, W - 24, YR - 8, YR - 8))
    for x, zeilen in ((X0, block[0]), (PX, block[1])):
        y = YR + 14
        for k, zeile in enumerate(zeilen):
            einzug = len(zeile) - len(zeile.lstrip())
            s.append('<text class="{}" x="{}" y="{}">{}</text>'.format(
                "ink h" if k == 0 else "ink st", x + 4 * einzug, y, gr.esc(zeile.strip())))
            y += 18
    s.append("</svg>")
    path = os.path.join(ROOT, "docs", "img", "strategy_card_{}_players.svg".format(n))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    print("geschrieben:", os.path.relpath(path, ROOT))


def main():
    ev_kurve()
    strategy_card(6)


if __name__ == "__main__":
    main()
