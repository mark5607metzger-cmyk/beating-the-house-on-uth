#!/usr/bin/env python3
"""
Phase 4: Grafiken zur spielbaren Strategie mit offenen Karten (SVG, nur Standardbibliothek).

Liest nur die kleinen Ergebnisdateien, nicht die Rohdaten:
    results/baseline_preflop.csv           Basisstrategie je Startklasse
    results/phase4_grenzen_nNN.csv         Grenztabelle je Reihe (phase4_verdichten.py)
    results/phase4_merkregel.csv           Zaehlgrenze und Verschiebung je n
    results/phase4_verdichtet_summary.csv  Gewinn der Regeln auf der Kontrollstichprobe
    results/phase4_preflop_summary.csv     Massstab volle Information
    results/phase4_komplett_summary.csv    komplette spielbare Strategie (phase4_komplett.py), falls vorhanden
    results/phase4_flop_river_regeln.csv   Flop- und River-Regeln je n (phase4_flop_river.py), falls vorhanden

Schreibt:
    analysis/strategiekarte_nNN.svg   je n: 13x13-Karte der Grenztabelle, daneben die Merkregel und der
                                      Hausvorteil je Strategie, darunter die Regeln fuer Flop und River
    analysis/hausvorteil_regeln.svg   Erwartungswert je Regel ueber n

Aufruf:  python3 analysis/phase4_grafiken.py
"""
import csv
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
OUT = os.path.join(ROOT, "analysis")
RANKS = "23456789TJQKA"
EV0 = -0.021850                # Basisstrategie, exakt aus Phase 2
RANGNAME = {"T": "Zehn", "J": "Bube", "Q": "Dame", "K": "König", "A": "Ass"}

# Farben: Stufen einer blauen Rampe fuer die geordnete Skala (nie .. immer), dazu die
# kategorialen Farben 1 bis 4 fuer die Linien. Hell und dunkel getrennt gewaehlt.
STYLE = """
  .bg{fill:#ffffff} .ink{fill:#191919} .ink2{fill:#666666}
  .grid{stroke:#e7e7e7;stroke-width:1} .axis{stroke:#c2c2c2;stroke-width:1}
  .rahmen{stroke:#191919;stroke-width:2.5;stroke-linecap:round;fill:none}
  .f0{fill:#f3f3f3} .f1{fill:#84b9f3} .f2{fill:#338ced} .f3{fill:#1b64be} .f4{fill:#0e3d7e}
  .t0{fill:#666666} .t1{fill:#191919} .t2{fill:#191919} .t3{fill:#ffffff} .t4{fill:#ffffff}
  .s1{fill:#257de0} .s2{fill:#f47230} .s3{fill:#00b894} .s4{fill:#f2a600} .sn{fill:#c2c2c2}
  .l1{stroke:#257de0;fill:none} .l2{stroke:#f47230;fill:none} .l3{stroke:#00b894;fill:none} .l4{stroke:#f2a600;fill:none}
  .ln{stroke:#c2c2c2;fill:none}
  .ring{stroke:#ffffff;stroke-width:2}
  text{font-family:system-ui,-apple-system,"Segoe UI",sans-serif}
  .t{font-size:16px;font-weight:600} .st{font-size:12px} .tick{font-size:12px;font-variant-numeric:tabular-nums}
  .lab{font-size:12px;font-weight:600} .h{font-size:13px;font-weight:600}
  .zh{font-size:11px;font-weight:600} .zr{font-size:11px}
  @media (prefers-color-scheme: dark){
    .bg{fill:#191919} .ink{fill:#efefef} .ink2{fill:#9c9c9c}
    .grid{stroke:#303030} .axis{stroke:#474747} .rahmen{stroke:#efefef}
    .f0{fill:#242424} .f1{fill:#1757ac} .f2{fill:#257de0} .f3{fill:#6aabf1} .f4{fill:#b6d5f8}
    .t0{fill:#9c9c9c} .t1{fill:#ffffff} .t2{fill:#ffffff} .t3{fill:#0b0b0b} .t4{fill:#0b0b0b}
    .s1{fill:#338ced} .s2{fill:#e76624} .s3{fill:#00a888} .s4{fill:#d28e05} .sn{fill:#474747}
    .l1{stroke:#338ced} .l2{stroke:#e76624} .l3{stroke:#00a888} .l4{stroke:#d28e05} .ln{stroke:#474747}
    .ring{stroke:#191919}
  }
"""


def de(x, digits=2, sign=False):
    s = "{:.{}f}".format(abs(x), digits).replace(".", ",")
    if x < 0 and float(s.replace(",", ".")) != 0:
        return "−" + s
    return ("+" if sign and x > 0 else "") + s


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg_kopf(w, h, titel, unter):
    return ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {0} {1}" width="{0}" height="{1}" role="img">'.format(w, h),
            "<title>{}</title>".format(esc(titel)), "<style>{}</style>".format(STYLE),
            '<rect class="bg" width="{}" height="{}"/>'.format(w, h),
            '<text class="ink t" x="24" y="32">{}</text>'.format(esc(titel)),
            '<text class="ink2 st" x="24" y="52">{}</text>'.format(esc(unter))]


# ---------------------------------------------------------------- Daten

def lies(name):
    path = os.path.join(RESULTS, name)
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def basis_4x():
    return {r["hand"]: r["decision"] == "4x" for r in lies("baseline_preflop.csv")}


def grenze(name, reihe_hi):
    """'K5o+' -> Rang des Kickers, '44+' -> Rang des Paars, 'nie' -> oberhalb aller Stufen."""
    if name in ("nie", ""):
        return 99
    return RANKS.index(name[1])


def stufen_je_hand(n, datei="phase4_grenzen_n{:02d}.csv"):
    """Je Startklasse die Stufe 0..4: nie 4x, nur bei 0 toten eigenen Karten, bis 1, bis 2, immer.
    datei: Grenztabelle aus Phase 4 oder aus der Verfeinerung (verfeinerung_grenzen_nNN.csv)."""
    rows = {r["row"]: r for r in lies(datei.format(n))}
    if not rows:
        return None
    stufe = {}
    for hi in range(12, -1, -1):
        for lo in range(hi, -1, -1):
            if hi == lo:
                r = rows.get("Paare")
                cuts = [grenze(r[k], hi) for k in ("dead0", "dead1", "dead2")] if r else []
                lv = sum(1 for c in cuts if hi >= c)
                stufe[RANKS[hi] * 2] = 4 if lv == 3 else lv
                continue
            for typ in "so":
                r = rows.get(RANKS[hi] + "x" + typ)
                cuts = [grenze(r[k], hi) for k in ("dead0", "dead1", "dead2", "dead3plus")] if r else []
                stufe[RANKS[hi] + RANKS[lo] + typ] = sum(1 for c in cuts if lo >= c)
    return stufe


def gewinne(n):
    """Gewinn auf der Kontrollstichprobe je Regel: {Kurzname: (Gewinn, SE)} und die Stichprobengroesse."""
    out, deals = {}, 0
    for r in lies("phase4_verdichtet_summary.csv"):
        if int(r["n"]) != n:
            continue
        deals = int(r["deals_test"])
        name = r["rule"]
        kurz = ("merk" if name.startswith("ein T je hoher Karte") else
                "karte" if name == "Grenztabelle je Reihe" else
                "outs" if name.startswith("Outs-Schwelle") else
                "schieb" if name == "Verschiebung K/Q/J + Paare" else
                "perfekt" if name.startswith("Perfekte") else None)
        if kurz:
            out[kurz] = (float(r["gain_test"]), float(r["gain_test_se"]))
    for r in lies("phase4_preflop_summary.csv"):
        if int(r["n"]) == n and r["rule"].startswith("Volle Information"):
            out["voll"] = (float(r["gain_test"]), float(r["gain_test_se"]))
    return out, deals


KOMPLETT = (("Spielbare Basis ohne Information", "hand_ohne"),
            ("Karte + exakte Basis danach", "karte_exakt"),
            ("Komplett spielbar: Karte + Regeln mit toten Karten", "komplett_karte"),
            ("Komplett spielbar: Merkregel + Regeln mit toten Karten", "komplett_merk"),
            ("Volle Information", "voll"),
            ("Regeln ohne Information, exakt", "ohne_exakt"),
            ("Regeln des Wizard of Odds, exakt", "wizard_exakt"))


def komplett(n):
    """Komplette spielbare Strategie auf der Kontrollstichprobe: {Kurzname: (Gewinn, SE)} und die
    Stichprobengroesse. Die exakten Werte ohne Information (Zeilen mit n = 1) gelten fuer jedes n."""
    out, deals = {}, 0
    kurz = dict(KOMPLETT)
    for r in lies("phase4_komplett_summary.csv"):
        k = kurz.get(r["strategy"])
        if k is None:
            continue
        if int(r["n"]) == 1 and k.endswith("_exakt"):
            out[k] = (float(r["gain_vs_exact_base"]), 0.0)
        elif int(r["n"]) == n:
            out[k] = (float(r["gain_vs_exact_base"]), float(r["se"]))
            deals = int(r["deals_test"])
    return (out, deals) if deals else ({}, 0)


def flop_river(n):
    for r in lies("phase4_flop_river_regeln.csv"):
        if int(r["n"]) == n:
            return r
    return None


def merkregel(n, datei="phase4_merkregel.csv"):
    for r in lies(datei):
        if int(r["n"]) == n:
            return r
    return None


# ---------------------------------------------------------------- Strategiekarte je n

LEGENDE = ["nie 4x", "4x nur ohne tote eigene Karte", "bei höchstens 1", "bei höchstens 2", "immer 4x"]
ZELLTEXT = ["", "0", "≤ 1", "≤ 2", "4x"]
TIPP = ["nie 4x", "4x nur, wenn keine eigene Karte tot ist", "4x bei höchstens 1 toten eigenen Karte",
        "4x bei höchstens 2 toten eigenen Karten", "immer 4x"]


def zeilen_merkregel(m):
    """Die Merkregel als Textzeilen (Zaehlgrenze je hoher Karte, Paare, Verschiebung)."""
    a, b, c = int(m["count_weight_higher"]), int(m["count_weight_own"]), int(m["count_suited_bonus"])
    z = ["Punkte = Kickerwert (2 bis 13 für 2 bis König)"]
    if a:
        z.append("    + {}tote höhere Karten".format("" if a == 1 else "{} × ".format(a)))
    z.append("    − {} × tote eigene Karten".format(b))
    if c:
        z.append("    + {} bei suited".format(c))
    schw = []
    for key in ("T_K", "T_Q", "T_J", "T_T", "T_9", "T_8"):
        v = m.get(key, "")
        if v != "":
            name = RANGNAME.get(key[2], key[2])
            schw.append("{} {}".format(name, "nie" if v == "never" else "ab " + de(float(v), 0)))
    z.append("4x ab dieser Punktzahl:")
    for i in range(0, len(schw), 2):
        z.append("    " + ",  ".join(schw[i:i + 2]))
    def ab(name):
        return "nie" if name == "nie" else "ab " + name.rstrip("+")
    z.append("Paare: ohne tote eigene Karte 4x {},".format(ab(m["pairs_dead0"])))
    z.append("    bei 1 toten {}, bei 2 toten {}".format(ab(m["pairs_dead1"]), ab(m["pairs_dead2"])))
    z.append("Alles andere wie Basisstrategie.")
    return z


def umbruch(text, breite, einzug="      "):
    """Text auf Zeilen von hoechstens `breite` Pixeln umbrechen (12 px Schrift, etwa 5,9 px je Zeichen)."""
    limit = int(breite / 5.9)
    zeilen, akt = [], ""
    for wort in text.split(" "):
        if akt and len(akt) + 1 + len(wort) > limit:
            zeilen.append(akt)
            akt = einzug + wort
        else:
            akt = wort if not akt else akt + " " + wort
    return zeilen + [akt]


def regeln_flop_river(fr, breite_links, breite_rechts):
    """Die Regeln fuer Flop und River als zwei Spalten von Textzeilen (erste Zeile = Ueberschrift)."""
    ohne = [a for a in fr["flop_exceptions_no_information"].split(" | ") if a]
    mit = [a for a in fr["flop_exceptions_dead_cards"].split(" | ") if a]
    drilling = "nur Drilling auf dem Board: Check"
    links = ["Flop (nach Check preflop): 2x mit"]
    grund = ["zwei Paaren oder besser" + (", aber nicht mit einem Drilling nur auf dem Board" if drilling in ohne else ""),
             "verdecktem Paar (eigene Karte paart das Board oder Taschenpaar), außer 22",
             "vier Karten zum Flush mit verdeckter Zehn oder höher"]
    for g in grund:
        links += umbruch("  • " + g, breite_links)
    aus = [a for a in ohne if a != drilling] + mit
    if aus:
        links.append("Ausnahmen (spätere gehen vor). Tote Flop-Karte = offene Karte mit dem Rang einer Flopkarte:")
        for a in aus:
            links += umbruch("  • " + a, breite_links)
    kl, kp = int(fr["river_live_K"]), int(fr["river_live_K_hidden_pair"])
    k45, k45p = int(fr["river_45_K"]), int(fr["river_45_K_hidden_pair"])
    def satz(k, kp_, was):
        if kp_ >= 40:
            return "mit verdecktem Paar oder besser immer, sonst mit weniger als {} {}".format(k, was)
        if k == kp_:
            return "mit weniger als {} {}".format(k, was)
        return "mit weniger als {} {} (mit verdecktem Paar oder besser: weniger als {})".format(k, was, kp_)
    rechts = ["River (nach zwei Checks): 1x"]
    rechts += umbruch("  • " + satz(kl, kp, "lebenden Dealer-Outs") + ", sonst Fold", breite_rechts)
    rechts += umbruch("Dealer-Out = Karte, die dem Dealer als eine seiner zwei Karten eine bessere Hand gibt als deine. "
                      "Lebend = nicht unter den offenen Karten der Mitspieler.", breite_rechts, "")
    rechts += umbruch("Ohne offene Karten: 1x " + satz(k45, k45p, "Outs") + ".", breite_rechts, "")
    return links, rechts


def strategiekarte(n, basis):
    stufe = stufen_je_hand(n)
    if stufe is None:
        return None
    gew, deals = gewinne(n)
    kom, kdeals = komplett(n)
    fr = flop_river(n) if kom else None
    m = merkregel(n)
    Z, X0, Y0 = 46, 24, 104                      # Zellgroesse, linke obere Ecke der Karte
    PX = X0 + 13 * Z + 32                         # rechte Spalte
    YR = Y0 + 13 * Z + 44                         # Beginn des Blocks mit den Flop- und River-Regeln
    block = regeln_flop_river(fr, PX - X0 - 24, 320) if fr else None
    W, H = PX + 340, YR + (36 + 18 * max(len(block[0]), len(block[1])) if block else 0)
    s = svg_kopf(W, H, "Strategie mit offenen Karten: {} Spieler, {} fremde Karten sichtbar".format(n, 2 * (n - 1)),
                 "Tote eigene Karten = offene Karten der Mitspieler mit dem Rang einer deiner beiden Karten. " +
                 ("Karte: Preflop. Flop und River: Regeln unten." if block else "Nach dem Preflop weiter nach Basisstrategie."))
    # Legende in einer Zeile
    x = X0
    for lv, text in enumerate(LEGENDE):
        s.append('<rect class="f{}" x="{}" y="68" width="14" height="14" rx="3"/>'.format(lv, x))
        s.append('<text class="ink2 st" x="{}" y="80">{}</text>'.format(x + 20, esc(text)))
        x += 20 + 5.9 * len(text) + 20
    s.append('<line class="rahmen" x1="{0}" x2="{1}" y1="75" y2="75"/>'.format(x, x + 20))
    s.append('<text class="ink2 st" x="{}" y="80">Grenze der Basisstrategie</text>'.format(x + 28))

    def klasse(i, j):
        hi, lo = 12 - min(i, j), 12 - max(i, j)
        return RANKS[hi] * 2 if i == j else RANKS[hi] + RANKS[lo] + ("s" if j > i else "o")

    for i in range(13):                           # Zeile i, Spalte j; suited rechts oben
        for j in range(13):
            cls = klasse(i, j)
            lv = stufe[cls]
            x, y = X0 + j * Z, Y0 + i * Z
            tip = "{}: {} (Basisstrategie: {})".format(cls, TIPP[lv], "4x" if basis[cls] else "Check")
            s.append('<g><title>{}</title><rect class="f{}" x="{}" y="{}" width="{}" height="{}" rx="3"/>'.format(
                esc(tip), lv, x + 1, y + 1, Z - 2, Z - 2))
            if ZELLTEXT[lv]:
                s.append('<text class="t{} zh" x="{}" y="{}" text-anchor="middle">{}</text>'.format(lv, x + Z / 2, y + 19, cls))
                s.append('<text class="t{} zr" x="{}" y="{}" text-anchor="middle">{}</text></g>'.format(
                    lv, x + Z / 2, y + 34, ZELLTEXT[lv]))
            else:
                s.append('<text class="t{} zh" x="{}" y="{}" text-anchor="middle">{}</text></g>'.format(lv, x + Z / 2, y + 27, cls))
    # Grenze der Basisstrategie: Kanten zwischen Zellen mit verschiedener Basisentscheidung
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
    s.append('<text class="ink2 st" x="{}" y="{}">Rechts oben suited, links unten offsuit, Diagonale Paare. '
             'Zahl = so viele tote eigene Karten sind für 4x höchstens erlaubt.</text>'.format(X0, Y0 + 13 * Z + 24))

    # rechte Spalte: Hausvorteil je Regel als Balken
    y = Y0 + 12
    s.append('<text class="ink h" x="{}" y="{}">Hausvorteil in % der Ante</text>'.format(PX, y))
    if kom:
        # von Hand spielbare Strategien farbig, Massstaebe grau (nur mit Rechner spielbar)
        ohne = kom.get("ohne_exakt", kom.get("hand_ohne"))
        balken = [("Von Hand ohne offene Karten", ohne[0], None, "sn"),
                  ("Von Hand: diese Karte + Regeln unten", kom["komplett_karte"][0], kom["komplett_karte"][1], "s1"),
                  ("Von Hand: Merkregel + Regeln unten", kom["komplett_merk"][0], kom["komplett_merk"][1], "s1"),
                  ("Rechner: exakte Basisstrategie", 0.0, None, "sn"),
                  ("Rechner: volle Information", kom["voll"][0], kom["voll"][1], "sn")]
        deals = kdeals
    else:
        balken = [("Basisstrategie", 0.0, None, "sn")]
        for key, name in (("merk", "Merkregel (unten)"), ("karte", "Diese Karte"),
                          ("perfekt", "Perfekte Preflop-Entscheidung"), ("voll", "Volle Information, alle Straßen")):
            if key in gew:
                balken.append((name, gew[key][0], gew[key][1], "s1"))
    vmax = max(-(EV0 + b[1]) * 100 for b in balken)
    BW = 230
    y += 14
    for name, g, se, farbe in balken:
        v = -(EV0 + g) * 100
        tip = "{}: Hausvorteil {} %".format(name, de(v))
        if se is not None:
            tip += ", Gewinn gegenüber Basis {} % (SE {})".format(de(g * 100, 2, True), de(se * 100))
        s.append('<text class="ink2 st" x="{}" y="{}">{}</text>'.format(PX, y + 12, esc(name)))
        bw = max(BW * v / vmax, 4)
        s.append('<path class="{}" d="M{x},{y0} h{w} a4,4 0 0 1 4,4 v8 a4,4 0 0 1 -4,4 h-{w} z"><title>{}</title></path>'.format(
            farbe, esc(tip), x=PX, y0=y + 18, w="{:.1f}".format(bw - 4)))
        s.append('<text class="ink lab" x="{:.1f}" y="{}">{} %</text>'.format(PX + bw + 8, y + 31, de(v)))
        y += 46
    if deals:
        s.append('<text class="ink2 st" x="{}" y="{}">Kontrollstichprobe: {} Verteilungen,</text>'.format(
            PX, y + 8, "{:,}".format(deals).replace(",", ".")))
        se = kom["komplett_karte"][1] if kom else gew.get("karte", gew.get("merk", (0, 0)))[1]
        s.append('<text class="ink2 st" x="{}" y="{}">Standardfehler {} Prozentpunkte</text>'.format(PX, y + 24, de(se * 100)))
        y += 24
    # Merkregel
    if m:
        y += 40
        s.append('<text class="ink h" x="{}" y="{}">Merkregel statt Karte (König bis Zehn hoch)</text>'.format(PX, y))
        for zeile in zeilen_merkregel(m):
            y += 19
            einzug = len(zeile) - len(zeile.lstrip())
            s.append('<text class="ink st" x="{}" y="{}">{}</text>'.format(PX + 4 * einzug, y, esc(zeile.strip())))
        y += 19
        s.append('<text class="ink st" x="{}" y="{}">Ass hoch: wie Basisstrategie (immer 4x).</text>'.format(PX, y))
    # Flop und River
    if block:
        s.append('<line class="axis" x1="{}" x2="{}" y1="{}" y2="{}"/>'.format(X0, W - 24, YR - 8, YR - 8))
        for x, zeilen in ((X0, block[0]), (PX, block[1])):
            y = YR + 14
            for k, zeile in enumerate(zeilen):
                einzug = len(zeile) - len(zeile.lstrip())
                s.append('<text class="{}" x="{}" y="{}">{}</text>'.format(
                    "ink h" if k == 0 else "ink st", x + 4 * einzug, y, esc(zeile.strip())))
                y += 18
    s.append("</svg>")
    path = os.path.join(OUT, "strategiekarte_n{:02d}.svg".format(n))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    return path


# ---------------------------------------------------------------- Uebersicht ueber n

def grafik_uebersicht(ns):
    daten = {n: komplett(n)[0] for n in ns}
    voll = all(daten[n] for n in ns)
    if voll:
        serien = [("komplett_merk", "Von Hand: Merkregel + Flop- und River-Regeln"), ("komplett_karte", "Von Hand: Karte + Flop- und River-Regeln"),
                  ("karte_exakt", "Karte, danach exakte Basis (Rechner)"), ("voll", "Volle Information (Rechner)")]
        d0 = daten[ns[0]]
        ohne = d0.get("ohne_exakt")
        for d in daten.values():                  # die exakten Zeilen sind Bezugslinien, keine Serien
            d.pop("ohne_exakt", None)
            d.pop("wizard_exakt", None)
            d.pop("hand_ohne", None)
    else:
        serien = [("merk", "Merkregel"), ("karte", "Strategiekarte"),
                  ("perfekt", "Perfekte Preflop-Entscheidung"), ("voll", "Volle Information, alle Straßen")]
        daten = {n: gewinne(n)[0] for n in ns}
        ohne = None
    W, H, L, R, T, B = 820, 460, 64, 232, 96, 56
    # Legende: umbrechen, wenn sie nicht in eine Zeile passt
    legende, x, zeile_nr = [], 24, 0
    for k, (key, name) in enumerate(serien):
        breite = 16 + 5.9 * len(name) + 20
        if x > 24 and x + breite - 20 > W - 24:
            x, zeile_nr = 24, zeile_nr + 1
        legende.append((x, 75 + 20 * zeile_nr, k, name))
        x += breite
    T, H = T + 20 * zeile_nr, H + 20 * zeile_nr
    pw, ph = W - L - R, H - T - B
    werte = [(EV0 + g + k * 1.96 * se) * 100 for d in daten.values() for g, se in d.values() for k in (-1, 1)] + [EV0 * 100]
    if ohne:
        werte.append((EV0 + ohne[0]) * 100)
    step = 0.2 if max(werte) - min(werte) <= 1.6 else 0.5
    y0 = step * int(min(werte) / step - 1)
    y1 = step * (int(max(werte) / step) if max(werte) < 0 else int(max(werte) / step + 1))
    X = lambda n: L + pw * (ns.index(n) + 0.5) / len(ns)
    Y = lambda v: T + ph * (y1 - v) / (y1 - y0)
    s = svg_kopf(W, H, "Erwartungswert je Strategie nach Zahl der Spieler mit offenen Karten",
                 "In % der Ante, gemessen auf der Kontrollstichprobe (seed 2). Striche: 95-%-Konfidenzintervall.")
    for x, y, k, name in legende:
        s.append('<circle class="s{}" cx="{}" cy="{}" r="5"/>'.format(k + 1, x + 5, y))
        s.append('<text class="ink2 st" x="{}" y="{}">{}</text>'.format(x + 16, y + 4, esc(name)))
    v = y0
    while v <= y1 + 1e-9:
        s.append('<line class="grid" x1="{}" x2="{}" y1="{:.1f}" y2="{:.1f}"/>'.format(L, L + pw, Y(v), Y(v)))
        s.append('<text class="ink2 tick" x="{}" y="{:.1f}" text-anchor="end">{} %</text>'.format(L - 8, Y(v) + 4, de(v, 1)))
        v += step
    for n in ns:
        s.append('<text class="ink2 tick" x="{:.1f}" y="{}" text-anchor="middle">{}</text>'.format(X(n), T + ph + 20, n))
    s.append('<text class="ink2 st" x="{:.1f}" y="{}" text-anchor="middle">Spieler am Tisch (n), alle Karten offen</text>'.format(
        L + pw / 2, H - 12))
    # Basisstrategie als Bezugslinie
    s.append('<line class="ln" stroke-width="2" x1="{}" x2="{}" y1="{:.1f}" y2="{:.1f}"/>'.format(L, L + pw, Y(EV0 * 100), Y(EV0 * 100)))
    enden = [(Y(EV0 * 100), "Exakte Basis {} %".format(de(EV0 * 100)), None)]
    if ohne:
        yo = Y((EV0 + ohne[0]) * 100)
        s.append('<line class="ln" stroke-width="2" stroke-dasharray="6 5" x1="{}" x2="{}" y1="{:.1f}" y2="{:.1f}"/>'.format(L, L + pw, yo, yo))
        enden.append((yo, "Von Hand ohne Karten {} %".format(de((EV0 + ohne[0]) * 100)), None))
    for k, (key, name) in enumerate(serien):
        pts = [(n, daten[n][key]) for n in ns if key in daten[n]]
        if not pts:
            continue
        dx = (k - 1.5) * 5                         # Intervalle leicht versetzt, damit sie sich nicht decken
        for n, (g, se) in pts:
            s.append('<line class="l{0}" stroke-width="1.5" stroke-linecap="round" x1="{1:.1f}" x2="{1:.1f}" y1="{2:.1f}" y2="{3:.1f}"/>'.format(
                k + 1, X(n) + dx, Y((EV0 + g + 1.96 * se) * 100), Y((EV0 + g - 1.96 * se) * 100)))
        s.append('<polyline class="l{}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" points="{}"/>'.format(
            k + 1, " ".join("{:.1f},{:.1f}".format(X(n) + dx, Y((EV0 + g) * 100)) for n, (g, se) in pts)))
        for n, (g, se) in pts:
            tip = "{}, n = {}: EV {} % der Ante, Gewinn gegenüber Basis {} (SE {})".format(
                name, n, de((EV0 + g) * 100), de(g * 100, 2, True), de(se * 100))
            s.append('<circle class="s{} ring" cx="{:.1f}" cy="{:.1f}" r="5"><title>{}</title></circle>'.format(
                k + 1, X(n) + dx, Y((EV0 + g) * 100), esc(tip)))
        n, (g, se) = pts[-1]
        kurz = {"komplett_merk": "Hand, Merkregel", "komplett_karte": "Hand, Karte", "karte_exakt": "Karte + exakte Basis"}.get(
            key, name.split(" (")[0].split(",")[0])
        enden.append((Y((EV0 + g) * 100), "{} {} %".format(kurz, de((EV0 + g) * 100)), k + 1))
    # direkte Beschriftung am rechten Rand, ohne Ueberlappung
    enden.sort()
    yl = None
    for ypos, text, k in enden:
        yl = ypos if yl is None else max(ypos, yl + 16)
        s.append('<text class="ink lab" x="{}" y="{:.1f}">{}</text>'.format(L + pw + 12, yl + 4, esc(text)))
    s.append("</svg>")
    path = os.path.join(OUT, "hausvorteil_regeln.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(s))
    return path


def main():
    basis = basis_4x()
    pfade, ns = [], []
    for n in range(2, 13):
        p = strategiekarte(n, basis)
        if p:
            pfade.append(p)
            ns.append(n)
    if not ns:
        print("Keine Regeltabellen gefunden. Erst erzeugen: sh build.sh regeln")
        return
    pfade.append(grafik_uebersicht(ns))
    for p in pfade:
        print("geschrieben:", os.path.relpath(p, ROOT))


if __name__ == "__main__":
    main()
