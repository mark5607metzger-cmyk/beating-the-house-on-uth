#!/usr/bin/env python3
"""
Strategiekarten der verfeinerten spielbaren Strategie (SVG, nur Standardbibliothek), deutsch und englisch
aus derselben Zeichenfunktion.

Liest nur kleine Ergebnisdateien:
    results/baseline_preflop.csv               Basisstrategie je Startklasse (Grenzlinie auf der Karte)
    results/verfeinerung_grenzen_nNN.csv       Grenztabelle je Reihe fuer das Weiterspiel nach Regeln
    results/verfeinerung_merkregel.csv         Zaehlgrenze und Paare je n
    results/regeln_fein_nNN.txt                River-Schwellen (Zeilen RIVERI, RIVERW) und FLOPFEIN k0 k1
    results/phase5_summary.csv                 Hausvorteil je Strategie aus dem Simulator (Startwert 1)
    results/regeltest_fein_n01.txt             exakter Wert der Regeln ohne offene Karten

Schreibt:
    analysis/strategiekarte_fein_nNN.svg       deutsch, n = 2 bis 6
    docs/img/strategy_card_N_players.svg       englisch, n = 2 bis 6

Die Flop- und River-Regeln stehen in Worten auf der Karte, mit Erklaerung der Dealer-Outs und einem
Rechenbeispiel. Das Beispiel (Q4 auf K-9-6-3-2: 19 Dealer-Outs) ist mit src/eval.c nachgezaehlt.

Aufruf:  python3 analysis/strategiekarte.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase4_grafiken as gr     # noqa: E402
import phase4_komplett as pk     # noqa: E402

ROOT = gr.ROOT
EV0 = gr.EV0
BEISPIEL_OUTS = 19               # Q4 auf K-9-6-3-2 ohne Flush-Moeglichkeit, mit eval.c gezaehlt

TEXT = {
    "de": {
        "titel": "Strategie mit offenen Karten: {n} Spieler, {k} fremde Karten sichtbar",
        "unter": "Tote eigene Karten = offene Karten der Mitspieler mit dem Rang einer deiner beiden Karten. "
                 "Karte: Preflop. Flop und River: Regeln unten.",
        "legende": ["nie 4x", "4x nur ohne tote eigene Karte", "bei höchstens 1", "bei höchstens 2", "immer 4x"],
        "tipp": ["nie 4x", "4x nur, wenn keine eigene Karte tot ist", "4x bei höchstens 1 toten eigenen Karte",
                 "4x bei höchstens 2 toten eigenen Karten", "immer 4x"],
        "grenze": "Grenze der Basisstrategie",
        "basis": "Basisstrategie",
        "check": "Check",
        "unter_karte": "Rechts oben suited, links unten offsuit, Diagonale Paare. "
                       "Zahl = so viele tote eigene Karten sind für 4x höchstens erlaubt.",
        "balken_titel": "Hausvorteil in % der Ante",
        "balken": ["Von Hand ohne offene Karten (exakt)", "Von Hand: diese Karte + Regeln unten",
                   "Von Hand: Merkregel + Regeln unten", "Rechner: exakte Basisstrategie",
                   "Rechner: alle offenen Karten genutzt"],
        "tip_balken": "{}: Hausvorteil {} %",
        "tip_se": ", Standardfehler {}",
        "quelle": ["Simulator: {} Mio. Runden,", "Standardfehler {} Prozentpunkte"],
        "merk_titel": "Merkregel statt Karte (König hoch und tiefer)",
        "punkte": "Punkte = Kickerwert (2 bis 13 für 2 bis König)",
        "hoeher": "    + {}tote höhere Karten",
        "eigene": "    − {} × tote eigene Karten",
        "suited": "    + {} bei suited",
        "ab_punkte": "4x ab dieser Punktzahl:",
        "rang": {"K": "König", "Q": "Dame", "J": "Bube", "T": "Zehn", "9": "Neun", "8": "Acht"},
        "nie": "nie", "ab": "ab ",
        "paare1": "Paare: ohne tote eigene Karte 4x {},",
        "paare2": "    bei 1 toten {}, bei 2 toten {}",
        "rest": ["Alles andere wie Basisstrategie.", "Ass hoch: wie Basisstrategie (immer 4x)."],
        "flop_titel": "Flop (nur nach Check preflop): 2x setzen mit",
        "flop": [
            "zwei Paaren oder besser (auch Straße, Flush), wenn mindestens eine deiner Karten dazugehört. "
            "Mit einem Paar Zweien auf der Hand brauchst du dafür einen Drilling oder besser.",
            "einem Paar mit einer deiner Karten: Taschenpaar außer 22, oder eine deiner Karten paart eine Flopkarte. "
            "Ausnahme: Paarst du die niedrigste Flopkarte, sind alle drei Flopkarten von einer Farbe und hast du "
            "keine Karte dieser Farbe, dann Check.",
            "vier Karten zu einem Flush mit mindestens einer deiner Karten, wenn höchstens {k0} höhere Karten "
            "dieser Farbe ungesehen sind (mit zusätzlichem Straßen-Draw höchstens {k1}). Höher heißt: höher als "
            "deine höchste Karte dieser Farbe. Ungesehen heißt: weder in deiner Hand noch auf dem Flop; "
            "die offenen Karten der Mitspieler zählen hier nicht mit.",
        ],
        "flop_bsp": "Beispiel: Du hast B♥ 5♣, Flop A♥ 8♥ 3♥. Höhere Herz: D, K, A. Das Ass liegt auf dem Flop, "
                    "ungesehen sind 2, also 2x.",
        "flop_sonst": "Sonst Check.",
        "river_titel": "River (nur nach zwei Checks): 1x setzen mit",
        "river_satz": "weniger als {k} lebenden Dealer-Outs, sonst Fold.",
        "river_hp": "Mit verdecktem Paar oder besser (Taschenpaar oder eine deiner Karten paart das Board): "
                    "weniger als {kp}.",
        "outs_erkl": "Dealer-Out = eine Karte, mit der der Dealer dich schlägt, wenn er sie zusammen mit den "
                     "fünf Boardkarten hat. Lebend = weder in deiner Hand noch unter den offenen Karten der Mitspieler.",
        "river_bsp": "Beispiel: Du hast D 4, Board K 9 6 3 2 (kein Flush möglich). Outs: jedes Ass (4) und je drei "
                     "Zweien, Dreien, Sechsen, Neunen und Könige (15), zusammen 19.",
        "bsp_immer": "Bei {n} Spielern ist die Schwelle {k}: 19 ist weniger, also 1x, auch wenn keine dieser Karten offen liegt.",
        "bsp_tot": "Bei {n} Spielern ist die Schwelle {k}: 1x nur, wenn mindestens {d} dieser 19 Karten offen bei "
                   "den Mitspielern liegen, sonst Fold.",
        "river_ohne": "Ohne offene Karten: 1x mit weniger als {k} Outs.",
        "tausend": ".",
        "datei": "strategiekarte_fein_n{:02d}.svg",
    },
    "en": {
        "titel": "Strategy with visible cards: {n} players, {k} other hole cards visible",
        "unter": "Dead own cards = other players' visible cards with the rank of one of your two cards. "
                 "Chart: preflop. Flop and river: rules below.",
        "legende": ["never 4x", "4x only with no dead own card", "with at most 1", "with at most 2", "always 4x"],
        "tipp": ["never 4x", "4x only if none of your ranks is dead", "4x with at most 1 dead own card",
                 "4x with at most 2 dead own cards", "always 4x"],
        "grenze": "basic-strategy boundary",
        "basis": "basic strategy",
        "check": "check",
        "unter_karte": "Upper right suited, lower left offsuit, diagonal pairs. "
                       "Number = most dead own cards that still allow 4x.",
        "balken_titel": "House edge in % of the ante",
        "balken": ["By hand, no visible cards (exact)", "By hand: this chart + rules below",
                   "By hand: counting rule + rules below", "Computer: exact basic strategy",
                   "Computer: all visible cards used"],
        "tip_balken": "{}: house edge {} %",
        "tip_se": ", standard error {}",
        "quelle": ["Simulator: {} million rounds,", "standard error {} percentage points"],
        "merk_titel": "Counting rule instead of the chart (king-high and lower)",
        "punkte": "Points = kicker value (2 to 13 for deuce to king)",
        "hoeher": "    + {}dead higher cards",
        "eigene": "    − {} × dead own cards",
        "suited": "    + {} if suited",
        "ab_punkte": "Raise 4x from this score:",
        "rang": {"K": "king", "Q": "queen", "J": "jack", "T": "ten", "9": "nine", "8": "eight"},
        "nie": "never", "ab": "from ",
        "paare1": "Pairs: with no dead own card 4x {},",
        "paare2": "    with 1 dead {}, with 2 dead {}",
        "rest": ["Everything else as in basic strategy.", "Ace-high: as in basic strategy (always 4x)."],
        "flop_titel": "Flop (only after checking preflop): bet 2x with",
        "flop": [
            "two pair or better (straights and flushes included) that uses at least one of your cards. "
            "With a pair of deuces in your hand you need three of a kind or better.",
            "a pair that uses one of your cards: a pocket pair other than 22, or one of your cards pairs a flop card. "
            "Exception: if you pair the lowest flop card, all three flop cards share a suit and you hold no card "
            "of that suit, check.",
            "four to a flush that includes at least one of your cards, if at most {k0} higher cards of that suit "
            "are unseen (at most {k1} if you also have a straight draw). Higher means higher than your highest card "
            "of that suit. Unseen means neither in your hand nor on the flop; the other players' visible cards do "
            "not count here.",
        ],
        "flop_bsp": "Example: you hold J♥ 5♣, flop A♥ 8♥ 3♥. Higher hearts: Q, K, A. The ace is on the flop, "
                    "so 2 are unseen: bet 2x.",
        "flop_sonst": "Otherwise check.",
        "river_titel": "River (only after checking twice): bet 1x with",
        "river_satz": "fewer than {k} live dealer outs, otherwise fold.",
        "river_hp": "With a hidden pair or better (a pocket pair, or one of your cards pairs the board): "
                    "fewer than {kp}.",
        "outs_erkl": "Dealer out = a card that beats you if the dealer holds it together with the five board cards. "
                     "Live = neither in your hand nor among the other players' visible cards.",
        "river_bsp": "Example: you hold Q 4, board K 9 6 3 2 (no flush possible). Outs: every ace (4) and three "
                     "each of the deuces, threes, sixes, nines and kings (15), 19 in all.",
        "bsp_immer": "At {n} players the threshold is {k}: 19 is fewer, so bet 1x even if none of these cards is visible.",
        "bsp_tot": "At {n} players the threshold is {k}: bet 1x only if at least {d} of these 19 cards are among the "
                   "visible cards, otherwise fold.",
        "river_ohne": "Without visible cards: bet 1x with fewer than {k} outs.",
        "tausend": ",",
        "datei": "strategy_card_{}_players.svg",
    },
}


def zahl(x, digits, lang, sign=False):
    s = gr.de(x, digits, sign)
    return s.replace(",", ".") if lang == "en" else s


# ---------------------------------------------------------------- Daten

def regeldatei(n):
    """River-Schwellen und Flush-Grenzen aus results/regeln_fein_nNN.txt:
    {'K': .., 'Kp': .., 'K45': .., 'K45p': .., 'k0': .., 'k1': ..}."""
    out = {}
    with open(os.path.join(gr.RESULTS, "regeln_fein_n{:02d}.txt".format(n)), encoding="utf-8") as f:
        for z in f:
            t = z.split()
            if not t:
                continue
            if t[0] in ("RIVERI", "RIVERW"):
                bits = t[1]
                h = len(bits) // 2
                k = [len(bits[i * h:(i + 1) * h]) - len(bits[i * h:(i + 1) * h].lstrip("1")) for i in (0, 1)]
                # die Schwelle muss eine echte Grenze sein: nur Einsen bis K, danach nur Nullen
                for i in (0, 1):
                    teil = bits[i * h:(i + 1) * h]
                    if "1" in teil[k[i]:]:
                        raise SystemExit("River-Regel in regeln_fein_n{:02d}.txt ist keine einfache Schwelle".format(n))
                if t[0] == "RIVERI":
                    out["K"], out["Kp"] = k
                else:
                    out["K45"], out["K45p"] = k
            elif t[0] == "FLOPFEIN":
                out["k0"], out["k1"] = int(t[1]), int(t[2])
    return out


def balken_werte(n):
    """Hausvorteil je Strategie: Liste (Index in TEXT['balken'], Gewinn gegenueber EV0, SE oder None, Farbe)."""
    sim = {r["strategy"]: r for r in gr.lies("phase5_summary.csv") if int(r["n"]) == n and r["unit"] == "seat"}
    ohne = pk.regeltest("regeltest_fein_n01.txt")
    if ohne is None or not all(k in sim for k in ("fein_karte", "fein_merk", "voll")):
        return None
    g = lambda k: (float(sim[k]["ev_per_hand"]) - EV0, float(sim[k]["ev_se"]))
    werte = [(0, ohne - EV0, None, "sn"), (1,) + g("fein_karte") + ("s1",), (2,) + g("fein_merk") + ("s1",),
             (3, 0.0, None, "sn"), (4,) + g("voll") + ("sn",)]
    return werte


def runden_je_n():
    """Simulierte Runden je n aus dem Protokoll results/phase5_sim.txt."""
    out = {}
    path = os.path.join(gr.RESULTS, "phase5_sim.txt")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for z in f:
                if z.startswith("Simulation n = "):
                    t = z.split()
                    out[int(t[3].rstrip(":"))] = int(t[4])
    return out


# ---------------------------------------------------------------- Textbausteine

def zeilen_merkregel(m, T):
    a, b, c = int(m["count_weight_higher"]), int(m["count_weight_own"]), int(m["count_suited_bonus"])
    z = [T["punkte"]]
    if a:
        z.append(T["hoeher"].format("" if a == 1 else "{} × ".format(a)))
    z.append(T["eigene"].format(b))
    if c:
        z.append(T["suited"].format(c))
    schw = []
    for key in ("T_K", "T_Q", "T_J", "T_T", "T_9", "T_8"):
        v = m.get(key, "")
        if v != "":
            schw.append("{} {}".format(T["rang"][key[2]], T["nie"] if v == "never" else T["ab"] + str(int(float(v)))))
    z.append(T["ab_punkte"])
    for i in range(0, len(schw), 2):
        z.append("    " + ",  ".join(schw[i:i + 2]))
    ab = lambda name: T["nie"] if name == "nie" else T["ab"] + name.rstrip("+")
    z.append(T["paare1"].format(ab(m["pairs_dead0"])))
    z.append(T["paare2"].format(ab(m["pairs_dead1"]), ab(m["pairs_dead2"])))
    return z + T["rest"]


def regeltexte(n, R, T, breite_links, breite_rechts):
    """Flop links, River rechts: Listen von (Klasse, Text)-Zeilen."""
    links = [("h", T["flop_titel"])]
    for k, satz in enumerate(T["flop"]):
        zeilen = gr.umbruch("{}. ".format(k + 1) + satz.format(k0=R["k0"], k1=R["k1"]), breite_links, "    ")
        links += [("st", z) for z in zeilen]
    links += [("st2", z) for z in gr.umbruch(T["flop_bsp"], breite_links, "")]
    links.append(("st", T["flop_sonst"]))
    rechts = [("h", T["river_titel"])]
    rechts += [("st", z) for z in gr.umbruch(T["river_satz"].format(k=R["K"]), breite_rechts, "")]
    if R["Kp"] != R["K"]:
        rechts += [("st", z) for z in gr.umbruch(T["river_hp"].format(kp=R["Kp"]), breite_rechts, "")]
    rechts += [("st2", z) for z in gr.umbruch(T["outs_erkl"], breite_rechts, "")]
    bsp = T["river_bsp"] + " " + (T["bsp_immer"].format(n=n, k=R["K"]) if BEISPIEL_OUTS < R["K"] else
                                  T["bsp_tot"].format(n=n, k=R["K"], d=BEISPIEL_OUTS - R["K"] + 1))
    rechts += [("st2", z) for z in gr.umbruch(bsp, breite_rechts, "")]
    rechts += [("st2", z) for z in gr.umbruch(T["river_ohne"].format(k=R["K45"]), breite_rechts, "")]
    return links, rechts


# ---------------------------------------------------------------- Karte

def karte(n, lang, basis, runden):
    T = TEXT[lang]
    stufe = gr.stufen_je_hand(n, "verfeinerung_grenzen_n{:02d}.csv")
    m = gr.merkregel(n, "verfeinerung_merkregel.csv")
    werte = balken_werte(n)
    if stufe is None or m is None or werte is None:
        raise SystemExit("Daten der Verfeinerung fuer n = {} fehlen. Erst: sh build.sh verfeinerung, "
                         "dann sh build.sh phase5".format(n))
    R = regeldatei(n)
    if R["K45"] != R["K45p"]:
        raise SystemExit("River ohne Information mit eigener Schwelle fuer verdeckte Paare: Kartentext fehlt")
    Z, X0, Y0 = 46, 24, 104
    PX = X0 + 13 * Z + 32
    BR = 340
    W = PX + BR
    links, rechts = regeltexte(n, R, T, PX - X0 - 32, BR - 24)
    YR = Y0 + 13 * Z + 52
    H = YR + 30 + 18 * max(len(links), len(rechts))
    s = gr.svg_kopf(W, H, T["titel"].format(n=n, k=2 * (n - 1)), T["unter"])
    s[2] = s[2].replace("</style>", " .st2{font-size:12px;font-style:italic}</style>")
    x = X0
    for lv, text in enumerate(T["legende"]):
        s.append('<rect class="f{}" x="{}" y="68" width="14" height="14" rx="3"/>'.format(lv, x))
        s.append('<text class="ink2 st" x="{}" y="80">{}</text>'.format(x + 20, gr.esc(text)))
        x += 20 + 5.9 * len(text) + 20
    s.append('<line class="rahmen" x1="{0:.0f}" x2="{1:.0f}" y1="75" y2="75"/>'.format(x, x + 20))
    s.append('<text class="ink2 st" x="{:.0f}" y="80">{}</text>'.format(x + 28, gr.esc(T["grenze"])))

    def klasse(i, j):
        hi, lo = 12 - min(i, j), 12 - max(i, j)
        return gr.RANKS[hi] * 2 if i == j else gr.RANKS[hi] + gr.RANKS[lo] + ("s" if j > i else "o")

    for i in range(13):                           # Zeile i, Spalte j; suited rechts oben
        for j in range(13):
            cls = klasse(i, j)
            lv = stufe[cls]
            x, y = X0 + j * Z, Y0 + i * Z
            tip = "{}: {} ({}: {})".format(cls, T["tipp"][lv], T["basis"], "4x" if basis[cls] else T["check"])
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
    s.append('<text class="ink2 st" x="{}" y="{}">{}</text>'.format(X0, Y0 + 13 * Z + 24, gr.esc(T["unter_karte"])))

    # rechte Spalte: Hausvorteil; von Hand spielbar farbig, Massstaebe grau
    y = Y0 + 12
    s.append('<text class="ink h" x="{}" y="{}">{}</text>'.format(PX, y, gr.esc(T["balken_titel"])))
    vmax = max(-(EV0 + w[1]) * 100 for w in werte)
    BW = 230
    y += 14
    for idx, g, se, farbe in werte:
        name = T["balken"][idx]
        v = -(EV0 + g) * 100
        tip = T["tip_balken"].format(name, zahl(v, 2, lang))
        if se:
            tip += T["tip_se"].format(zahl(se * 100, 3, lang))
        s.append('<text class="ink2 st" x="{}" y="{}">{}</text>'.format(PX, y + 12, gr.esc(name)))
        bw = max(BW * v / vmax, 4)
        s.append('<path class="{}" d="M{x},{y0} h{w} a4,4 0 0 1 4,4 v8 a4,4 0 0 1 -4,4 h-{w} z"><title>{}</title></path>'.format(
            farbe, gr.esc(tip), x=PX, y0=y + 18, w="{:.1f}".format(bw - 4)))
        s.append('<text class="ink lab" x="{:.1f}" y="{}">{} %</text>'.format(PX + bw + 8, y + 31, zahl(v, 2, lang)))
        y += 46
    se_karte = werte[1][2]
    if runden:
        s.append('<text class="ink2 st" x="{}" y="{}">{}</text>'.format(
            PX, y + 8, gr.esc(T["quelle"][0].format(zahl(runden / 1e6, 0, lang)))))
        s.append('<text class="ink2 st" x="{}" y="{}">{}</text>'.format(
            PX, y + 24, gr.esc(T["quelle"][1].format(zahl(se_karte * 100, 3, lang)))))
        y += 24
    y += 40
    s.append('<text class="ink h" x="{}" y="{}">{}</text>'.format(PX, y, gr.esc(T["merk_titel"])))
    for zeile in zeilen_merkregel(m, T):
        y += 19
        einzug = len(zeile) - len(zeile.lstrip())
        s.append('<text class="ink st" x="{}" y="{}">{}</text>'.format(PX + 4 * einzug, y, gr.esc(zeile.strip())))
    if y > YR - 20:
        raise SystemExit("Rechte Spalte zu lang fuer n = {}".format(n))

    # Flop und River in Worten
    s.append('<line class="axis" x1="{}" x2="{}" y1="{}" y2="{}"/>'.format(X0, W - 24, YR - 12, YR - 12))
    for x, zeilen in ((X0, links), (PX, rechts)):
        y = YR + 10
        for k, (art, zeile) in enumerate(zeilen):
            einzug = len(zeile) - len(zeile.lstrip())
            klasse_txt = {"h": "ink h", "st": "ink st", "st2": "ink2 st2"}[art]
            if art == "h" and k:
                y += 8
            s.append('<text class="{}" x="{}" y="{}">{}</text>'.format(klasse_txt, x + 4 * einzug, y, gr.esc(zeile.strip())))
            y += 22 if art == "h" else 18
    s.append("</svg>")
    ordner = os.path.join(ROOT, "analysis") if lang == "de" else os.path.join(ROOT, "docs", "img")
    path = os.path.join(ordner, T["datei"].format(n))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    return path


def main():
    basis = gr.basis_4x()
    runden = runden_je_n()
    for n in range(2, 7):
        for lang in ("de", "en"):
            print("geschrieben:", os.path.relpath(karte(n, lang, basis, runden.get(n, 0)), ROOT))


if __name__ == "__main__":
    main()
