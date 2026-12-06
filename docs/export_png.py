#!/usr/bin/env python3
"""
PNG-Fassungen der Grafiken fuer das README (helles Farbschema, doppelte Aufloesung).

GitHub zeigt SVG mit eigenem Dunkelmodus nicht in jedem Fall passend zum Seitenhintergrund an,
deshalb liegen die Bilder des README zusaetzlich als PNG in docs/img/.
Nur macOS: benutzt qlmanage (Quick Look) und sips. Die SVG-Dateien bleiben die Quelle.

Aufruf:  python3 docs/export_png.py
"""
import os
import re
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BILDER = [("docs/img/ev_by_players.svg", "ev_by_players.png"),
          ("docs/img/cost_per_hour.svg", "cost_per_hour.png"),
          ("docs/img/session_6_players.svg", "session_6_players.png")] + \
         [("docs/img/strategy_card_{}_players.svg".format(n), "strategy_card_{}_players.png".format(n)) for n in range(2, 7)]
KANTE = 2000        # Pixel der laengeren Seite


def export(src, ziel, tmp):
    s = open(os.path.join(ROOT, src), encoding="utf-8").read()
    s = re.sub(r"@media \(prefers-color-scheme: dark\)\s*\{(?:[^{}]|\{[^{}]*\})*\}", "", s)     # nur hell
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', s)
    w, h = float(m.group(1)), float(m.group(2))
    q = max(w, h)                                    # Quick Look liefert quadratische Bilder:
    s = s.replace(m.group(0), 'viewBox="{:g} {:g} {:g} {:g}"'.format((w - q) / 2, (h - q) / 2, q, q), 1)   # mittig setzen
    s = re.sub(r'(<svg[^>]*?)\swidth="[^"]*"', r'\1 width="{:g}"'.format(q), s, count=1)
    s = re.sub(r'(<svg[^>]*?)\sheight="[^"]*"', r'\1 height="{:g}"'.format(q), s, count=1)
    name = os.path.basename(ziel)[:-4] + ".svg"
    with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
        f.write(s)
    subprocess.run(["qlmanage", "-t", "-s", str(KANTE), "-o", tmp, os.path.join(tmp, name)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ph, pw = int(round(KANTE * h / q)), int(round(KANTE * w / q))
    subprocess.run(["sips", "-c", str(ph), str(pw), os.path.join(tmp, name + ".png"),          # schneidet um die Mitte
                    "--out", os.path.join(ROOT, "docs", "img", ziel)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("geschrieben: docs/img/{} ({} x {})".format(ziel, pw, ph))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for src, ziel in BILDER:
            export(src, ziel, tmp)


if __name__ == "__main__":
    main()
