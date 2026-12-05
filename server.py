#!/usr/bin/env python3
"""Ngtype – motore dell'app di scrittura.

Salva libri e capitoli in un database SQLite (database/ngtype.db), come KDP Book Creator,
e serve l'interfaccia (static/index.html) solo su 127.0.0.1.

Avvio:
  python3 server.py            → apre Ngtype nel browser (porta 8765)
  python3 server.py --app      → usato da Ngtype.app: porta libera, si chiude quando l'app chiude
"""
import json
import os
import re
import shutil
import sqlite3
import sys
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

QUI = os.path.dirname(os.path.abspath(__file__))
STATICI = os.path.join(QUI, "static")
DATI = os.environ.get("NGTYPE_DATI") or os.path.join(QUI, "database")
DB = os.path.join(DATI, "ngtype.db")
BACKUP = os.path.join(DATI, "backup")
BACKUP_DA_TENERE = 20

IMPOSTAZIONI_BASE = {
    "font": "typewriter",      # typewriter | courier | mono
    "dimensione": "19",
    "inchiostro": "nero",      # nero | blu | seppia | rosso
    "carta": "crema",          # bianco | crema | pergamena | grigio | notte
    "suoni": "1",
    "volume": "60",
    "lampada": "0",
    "scorrimento": "1",        # riga attiva al centro, come sul rullo
    "pannello": "1",           # pannello dei capitoli aperto
    "taccuino": "0",           # pannello delle note del libro aperto
    "libro": "",
    "capitolo": "",
}

blocco = threading.Lock()


# ---------------------------------------------------------------- database
def adesso():
    return datetime.now().isoformat(timespec="seconds")


def connetti():
    c = sqlite3.connect(DB, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c


def backup_giornaliero():
    """Una copia al giorno, all'avvio, in database/backup (si tengono le ultime 20)."""
    if not os.path.exists(DB):
        return
    os.makedirs(BACKUP, exist_ok=True)
    oggi = datetime.now().strftime("%Y-%m-%d")
    if any(n.startswith(f"ngtype_{oggi}") for n in os.listdir(BACKUP)):
        return
    dest = os.path.join(BACKUP, f"ngtype_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.db")
    src = sqlite3.connect(DB)
    out = sqlite3.connect(dest)
    with out:
        src.backup(out)
    src.close()
    out.close()
    copie = sorted(n for n in os.listdir(BACKUP) if n.startswith("ngtype_") and n.endswith(".db"))
    for vecchia in copie[:-BACKUP_DA_TENERE]:
        os.remove(os.path.join(BACKUP, vecchia))


def init_db():
    os.makedirs(DATI, exist_ok=True)
    backup_giornaliero()
    c = connetti()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS libri (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titolo TEXT NOT NULL DEFAULT '',
            autore TEXT NOT NULL DEFAULT '',
            ordine INTEGER NOT NULL DEFAULT 0,
            creato TEXT, modificato TEXT,
            note TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS capitoli (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            libro_id INTEGER NOT NULL REFERENCES libri(id) ON DELETE CASCADE,
            ordine INTEGER NOT NULL DEFAULT 0,
            titolo TEXT NOT NULL DEFAULT '',
            testo TEXT NOT NULL DEFAULT '',
            creato TEXT, modificato TEXT);
        CREATE INDEX IF NOT EXISTS capitoli_libro ON capitoli(libro_id, ordine);
        CREATE TABLE IF NOT EXISTS impostazioni (chiave TEXT PRIMARY KEY, valore TEXT);
    """)
    # i database creati prima delle note non hanno la colonna: la aggiungo
    if "note" not in [r[1] for r in c.execute("PRAGMA table_info(libri)")]:
        c.execute("ALTER TABLE libri ADD COLUMN note TEXT NOT NULL DEFAULT ''")
    if c.execute("SELECT COUNT(*) FROM libri").fetchone()[0] == 0:
        t = adesso()
        cur = c.execute("INSERT INTO libri (titolo, ordine, creato, modificato) VALUES (?, 0, ?, ?)",
                        ("Quaderno delle idee", t, t))
        c.execute("INSERT INTO capitoli (libro_id, ordine, titolo, testo, creato, modificato) VALUES (?, 0, ?, '', ?, ?)",
                  (cur.lastrowid, "Prima idea", t, t))
    c.commit()
    return c


DBC = None  # connessione unica, protetta da `blocco`


def q(sql, args=()):
    with blocco:
        return [dict(r) for r in DBC.execute(sql, args).fetchall()]


def ex(sql, args=()):
    with blocco:
        cur = DBC.execute(sql, args)
        DBC.commit()
        return cur.lastrowid


def parole(testo):
    return len(re.findall(r"\S+", testo or ""))


def tocca_libro(libro_id):
    ex("UPDATE libri SET modificato = ? WHERE id = ?", (adesso(), libro_id))


# ---------------------------------------------------------------- API
class Errore(Exception):
    def __init__(self, codice, msg):
        super().__init__(msg)
        self.codice = codice


def capitolo_o_404(cid):
    r = q("SELECT * FROM capitoli WHERE id = ?", (cid,))
    if not r:
        raise Errore(404, "Capitolo non trovato")
    return r[0]


def libro_o_404(lid):
    r = q("SELECT * FROM libri WHERE id = ?", (lid,))
    if not r:
        raise Errore(404, "Libro non trovato")
    return r[0]


def elenco_libri():
    libri = q("SELECT id, titolo, autore, ordine, modificato FROM libri ORDER BY ordine, id")
    conti = {r["libro_id"]: r for r in q(
        "SELECT libro_id, COUNT(*) AS capitoli, COALESCE(SUM(LENGTH(testo)), 0) AS caratteri FROM capitoli GROUP BY libro_id")}
    for l in libri:
        k = conti.get(l["id"], {})
        l["capitoli"] = k.get("capitoli", 0)
        l["caratteri"] = k.get("caratteri", 0)
    return libri


def elenco_capitoli(lid, con_testo=False):
    righe = q("SELECT id, libro_id, ordine, titolo, testo, modificato FROM capitoli WHERE libro_id = ? ORDER BY ordine, id", (lid,))
    for r in righe:
        r["caratteri"] = len(r["testo"])
        r["parole"] = parole(r["testo"])
        if not con_testo:
            del r["testo"]
    return righe


def nuovo_capitolo(lid, titolo, dopo=None):
    libro_o_404(lid)
    t = adesso()
    with blocco:
        ids = [r[0] for r in DBC.execute("SELECT id FROM capitoli WHERE libro_id = ? ORDER BY ordine, id", (lid,))]
        pos = ids.index(dopo) + 1 if dopo in ids else len(ids)
        if not titolo:
            titolo = f"Capitolo {len(ids) + 1}"
        cur = DBC.execute("INSERT INTO capitoli (libro_id, ordine, titolo, testo, creato, modificato) VALUES (?, 0, ?, '', ?, ?)",
                          (lid, titolo, t, t))
        ids.insert(pos, cur.lastrowid)
        for i, cid in enumerate(ids):
            DBC.execute("UPDATE capitoli SET ordine = ? WHERE id = ?", (i, cid))
        DBC.execute("UPDATE libri SET modificato = ? WHERE id = ?", (t, lid))
        DBC.commit()
        return cur.lastrowid


def testo_campo(corpo, nome, massimo):
    v = corpo.get(nome)
    if v is None:
        return None
    if not isinstance(v, str):
        raise Errore(400, f"Campo {nome} non valido")
    if len(v) > massimo:
        raise Errore(413, f"Campo {nome} troppo lungo")
    return v


def api(metodo, parti, corpo):
    """parti = percorso dopo /api/, già diviso."""
    if parti == ["ping"]:
        return {"app": "ngtype", "db": DB}

    if parti == ["impostazioni"]:
        if metodo == "GET":
            imp = dict(IMPOSTAZIONI_BASE)
            imp.update({r["chiave"]: r["valore"] for r in q("SELECT chiave, valore FROM impostazioni") if r["chiave"] in IMPOSTAZIONI_BASE})
            return imp
        if metodo == "PUT":
            for k, v in corpo.items():
                if k in IMPOSTAZIONI_BASE:
                    ex("INSERT INTO impostazioni (chiave, valore) VALUES (?, ?) ON CONFLICT(chiave) DO UPDATE SET valore = excluded.valore",
                       (k, str(v)[:200]))
            return {"ok": True}

    if parti == ["backup"] and metodo == "GET":
        return {"app": "ngtype", "versione": 1, "esportato": adesso(),
                "libri": [{"titolo": l["titolo"], "autore": l["autore"], "note": l["note"],
                           "capitoli": [{"titolo": c["titolo"], "testo": c["testo"]} for c in elenco_capitoli(l["id"], con_testo=True)]}
                          for l in q("SELECT id, titolo, autore, note FROM libri ORDER BY ordine, id")]}

    if parti == ["importa"] and metodo == "POST":
        # i libri del backup si aggiungono come libri nuovi: niente viene sovrascritto
        libri = corpo.get("libri")
        if not isinstance(libri, list):
            raise Errore(400, "Backup non valido")
        n = 0
        for lb in libri:
            if not isinstance(lb, dict):
                continue
            t = adesso()
            ordine = q("SELECT COALESCE(MAX(ordine), -1) + 1 AS o FROM libri")[0]["o"]
            lid = ex("INSERT INTO libri (titolo, autore, ordine, creato, modificato, note) VALUES (?, ?, ?, ?, ?, ?)",
                     (str(lb.get("titolo") or "Libro importato")[:300], str(lb.get("autore") or "")[:300], ordine, t, t,
                      str(lb.get("note") or "")))
            caps = [c for c in (lb.get("capitoli") or []) if isinstance(c, dict)] or [{"titolo": "Capitolo 1", "testo": ""}]
            for i, c in enumerate(caps):
                ex("INSERT INTO capitoli (libro_id, ordine, titolo, testo, creato, modificato) VALUES (?, ?, ?, ?, ?, ?)",
                   (lid, i, str(c.get("titolo") or "")[:300], str(c.get("testo") or ""), t, t))
            n += 1
        return {"ok": True, "libri": n}

    if parti == ["libri"]:
        if metodo == "GET":
            return elenco_libri()
        if metodo == "POST":
            titolo = (testo_campo(corpo, "titolo", 300) or "").strip() or "Nuovo libro"
            t = adesso()
            ordine = q("SELECT COALESCE(MAX(ordine), -1) + 1 AS o FROM libri")[0]["o"]
            lid = ex("INSERT INTO libri (titolo, autore, ordine, creato, modificato) VALUES (?, ?, ?, ?, ?)",
                     (titolo, (testo_campo(corpo, "autore", 300) or "").strip(), ordine, t, t))
            nuovo_capitolo(lid, "Capitolo 1")
            return libro_o_404(lid)

    if len(parti) >= 2 and parti[0] == "libri" and parti[1].isdigit():
        lid = int(parti[1])
        if len(parti) == 2:
            if metodo == "GET":
                return libro_o_404(lid)
            if metodo == "PUT":
                libro_o_404(lid)
                for campo in ("titolo", "autore"):
                    v = testo_campo(corpo, campo, 300)
                    if v is not None:
                        ex(f"UPDATE libri SET {campo} = ?, modificato = ? WHERE id = ?", (v.strip(), adesso(), lid))
                # le note del libro: testo libero, senza tagli
                v = testo_campo(corpo, "note", 5_000_000)
                if v is not None:
                    ex("UPDATE libri SET note = ? WHERE id = ?", (v, lid))
                return libro_o_404(lid)
            if metodo == "DELETE":
                libro_o_404(lid)
                ex("DELETE FROM libri WHERE id = ?", (lid,))
                return {"ok": True}
        if parti[2:] == ["capitoli"]:
            if metodo == "GET":
                libro_o_404(lid)
                return elenco_capitoli(lid)
            if metodo == "POST":
                dopo = corpo.get("dopo")
                cid = nuovo_capitolo(lid, (testo_campo(corpo, "titolo", 300) or "").strip(), dopo if isinstance(dopo, int) else None)
                return capitolo_o_404(cid)
        if parti[2:] == ["completo"] and metodo == "GET":
            l = libro_o_404(lid)
            l["capitoli"] = elenco_capitoli(lid, con_testo=True)
            return l
        if parti[2:] == ["ordine"] and metodo == "PUT":
            ids = corpo.get("ids")
            attuali = {r["id"] for r in q("SELECT id FROM capitoli WHERE libro_id = ?", (lid,))}
            if not isinstance(ids, list) or set(ids) != attuali or len(ids) != len(attuali):
                raise Errore(400, "Ordine non valido")
            with blocco:
                for i, cid in enumerate(ids):
                    DBC.execute("UPDATE capitoli SET ordine = ? WHERE id = ?", (i, cid))
                DBC.commit()
            return {"ok": True}

    if len(parti) == 2 and parti[0] == "capitoli" and parti[1].isdigit():
        cid = int(parti[1])
        if metodo == "GET":
            return capitolo_o_404(cid)
        if metodo == "PUT":
            c = capitolo_o_404(cid)
            titolo = testo_campo(corpo, "titolo", 300)
            testo = testo_campo(corpo, "testo", 20_000_000)
            t = adesso()
            if titolo is not None:
                ex("UPDATE capitoli SET titolo = ?, modificato = ? WHERE id = ?", (titolo, t, cid))
            if testo is not None:
                ex("UPDATE capitoli SET testo = ?, modificato = ? WHERE id = ?", (testo, t, cid))
            tocca_libro(c["libro_id"])
            return {"ok": True, "modificato": t}
        if metodo == "DELETE":
            c = capitolo_o_404(cid)
            ex("DELETE FROM capitoli WHERE id = ?", (cid,))
            if not q("SELECT id FROM capitoli WHERE libro_id = ?", (c["libro_id"],)):
                nuovo_capitolo(c["libro_id"], "Capitolo 1")
            tocca_libro(c["libro_id"])
            return {"ok": True}

    raise Errore(404, "Richiesta sconosciuta")


# ---------------------------------------------------------------- HTTP
TIPI = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
        ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}

PORTA = 0


class Gestore(BaseHTTPRequestHandler):
    server_version = "Ngtype"
    sys_version = ""

    def log_message(self, fmt, *args):
        pass

    def host_valido(self):
        # contro il "DNS rebinding": si accettano solo richieste rivolte a 127.0.0.1 / localhost
        return self.headers.get("Host", "") in (f"127.0.0.1:{PORTA}", f"localhost:{PORTA}")

    def invia(self, codice, dati, tipo="application/json; charset=utf-8"):
        if not isinstance(dati, bytes):
            dati = json.dumps(dati, ensure_ascii=False).encode("utf-8")
        self.send_response(codice)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dati)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(dati)

    def gestisci(self, metodo):
        if not self.host_valido():
            return self.invia(403, {"errore": "Host non valido"})
        percorso = urlparse(self.path).path
        if percorso.startswith("/api/"):
            # un'intestazione personalizzata non può arrivare da altri siti senza permesso (CORS)
            if self.headers.get("X-Ngtype") != "1":
                return self.invia(403, {"errore": "Richiesta non permessa"})
            corpo = {}
            n = int(self.headers.get("Content-Length") or 0)
            if n:
                try:
                    corpo = json.loads(self.rfile.read(n).decode("utf-8"))
                except ValueError:
                    return self.invia(400, {"errore": "JSON non valido"})
                if not isinstance(corpo, dict):
                    return self.invia(400, {"errore": "JSON non valido"})
            try:
                return self.invia(200, api(metodo, [p for p in percorso[5:].split("/") if p], corpo))
            except Errore as e:
                return self.invia(e.codice, {"errore": str(e)})
            except Exception as e:  # noqa: BLE001
                print(f"{adesso()} errore: {e!r}", file=sys.stderr)
                return self.invia(500, {"errore": "Errore interno"})
        if metodo != "GET":
            return self.invia(405, {"errore": "Metodo non permesso"})
        nome = "index.html" if percorso in ("/", "") else percorso.lstrip("/")
        file = os.path.realpath(os.path.join(STATICI, nome))
        if not file.startswith(os.path.realpath(STATICI) + os.sep) or not os.path.isfile(file):
            return self.invia(404, {"errore": "Non trovato"})
        with open(file, "rb") as f:
            self.invia(200, f.read(), TIPI.get(os.path.splitext(file)[1], "application/octet-stream"))

    def do_GET(self): self.gestisci("GET")
    def do_POST(self): self.gestisci("POST")
    def do_PUT(self): self.gestisci("PUT")
    def do_DELETE(self): self.gestisci("DELETE")


def main():
    global DBC, PORTA
    modo_app = "--app" in sys.argv
    DBC = init_db()
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", 0 if modo_app else 8765), Gestore)
    except OSError:
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Gestore)
    srv.daemon_threads = True
    PORTA = srv.server_address[1]
    if modo_app:
        # Ngtype.app legge la porta da qui; quando l'app chiude lo stdin, il motore si spegne.
        print(f"PORTA {PORTA}", flush=True)

        def sorveglia():
            sys.stdin.read()
            srv.shutdown()
        threading.Thread(target=sorveglia, daemon=True).start()
    else:
        url = f"http://127.0.0.1:{PORTA}/"
        print(f"Ngtype è aperto su {url}\nDatabase: {DB}\nPer chiudere premi Ctrl+C.")
        if not os.environ.get("NGTYPE_SENZA_BROWSER"):
            threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        with blocco:
            DBC.close()


if __name__ == "__main__":
    main()
