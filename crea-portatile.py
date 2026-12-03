#!/usr/bin/env python3
"""Crea la versione portatile di Ngtype: un solo file HTML con dentro caratteri, icona e sql.js.

  python3 crea-portatile.py

Scrive Ngtype.html (da scaricare e aprire con un doppio clic) e docs/index.html (per GitHub Pages).
"""
import base64
import os

QUI = os.path.dirname(os.path.abspath(__file__))


def leggi(*parti, modo="r"):
    with open(os.path.join(QUI, *parti), modo, **({} if "b" in modo else {"encoding": "utf-8"})) as f:
        return f.read()


html = leggi("static", "index.html")
font = leggi("static", "font-dm.css")
icona = "data:image/svg+xml;base64," + base64.b64encode(leggi("static", "icona.svg", modo="rb")).decode()
sqljs = leggi("vendor", "sql-wasm.js")
wasm = base64.b64encode(leggi("vendor", "sql-wasm.wasm", modo="rb")).decode()
licenza = leggi("vendor", "sqljs.LICENSE")

assert "</script" not in sqljs
sostituzioni = [
    ('<link rel="stylesheet" href="font-dm.css">', "<style>\n" + font + "</style>"),
    ('<link rel="icon" type="image/svg+xml" href="icona.svg">', f'<link rel="icon" type="image/svg+xml" href="{icona}">'),
    ('<img class="logo" src="icona.svg" alt="Ngtype">', f'<img class="logo" src="{icona}" alt="Ngtype">'),
    ("<script>\n'use strict';",
     "<script>/* sql.js 1.10.3 – SQLite nel browser\n" + licenza + "*/\n" + sqljs + "\n</script>\n"
     "<script>/* sql.js wasm */\nconst SQL_WASM_B64 = \"" + wasm + "\";\n</script>\n"
     "<script>\n'use strict';"),
]
for vecchio, nuovo in sostituzioni:
    assert html.count(vecchio) == 1, vecchio
    html = html.replace(vecchio, nuovo)

for dest in ("Ngtype.html", os.path.join("docs", "index.html")):
    os.makedirs(os.path.dirname(os.path.join(QUI, dest)) or QUI, exist_ok=True)
    with open(os.path.join(QUI, dest), "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Creato {dest} ({len(html) // 1024} KB)")
