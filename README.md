<p align="center">
  <img src="risorse/icona.png" alt="Icona di Ngtype" width="120">
</p>

<h1 align="center">Ngtype</h1>

<p align="center">
  Un foglio di carta e una macchina da scrivere, per buttare giù idee e scrivere i capitoli di un libro.<br>
  Senza fronzoli: moderno, sobrio, a tutto schermo.
</p>

<p align="center">
  <img src="risorse/schermata.jpg" alt="Ngtype con il pannello dei capitoli aperto" width="720">
</p>

---

## Perché

Per scrivere servono un foglio e un po' di silenzio. Ngtype mostra solo quello: un foglio di carta,
il carattere di una macchina da scrivere e una testina da cui escono le lettere. Il resto (capitoli,
conteggi, impostazioni) sta in una barra sottile e compare quando serve.

## Funzionalità

- **Libri e capitoli**: più libri o quaderni, capitoli da riordinare con le frecce o trascinandoli
- **Note del libro**: un taccuino a destra del foglio per le idee da usare più avanti; resta chiuso finché non serve
  e non finisce nel PDF
- **Salvataggio automatico** in un database SQLite, con una copia di sicurezza al giorno (le ultime 20)
- **Conteggi**: parole e caratteri del capitolo, del libro e della selezione, cartelle editoriali da 1.800 caratteri
- **Effetto macchina da scrivere**: testina, lettere «battute», rullo che tiene la riga a metà schermo,
  suoni dei tasti, del ritorno carrello e del campanello (sintetizzati, senza file audio)
- **Lampada**: la stanza si fa buia e un cono di luce calda parte dalla testina
- **Solo il foglio** a tutto schermo, per concentrarsi
- **Fogli e inchiostri**: carta bianca, crema, pergamena, grigia o notturna; inchiostro nero, blu, seppia o rosso
- **PDF** del capitolo, del libro o dei capitoli scelti, in A4, A5 o Letter, su carta bianca con lo stesso carattere
- **Backup** in un file `.ngtype` che si apre sia nell'app sia nella versione portatile

<p align="center">
  <img src="risorse/schermata-lampada.jpg" alt="Ngtype con la lampada accesa" width="720">
</p>

## Due modi di usarla

### 1. Versione portatile (qualsiasi computer)

Scarica [`Ngtype.html`](Ngtype.html) e aprilo con un doppio clic, oppure usala online da GitHub Pages.
È un solo file, con dentro tutto quello che serve; non installa niente.

- In **Chrome** ed **Edge** la prima volta ti chiede una cartella: ci scrive `database/ngtype.db`,
  lo stesso database dell'app per Mac (SQLite nel browser con [sql.js](https://github.com/sql-js/sql.js)).
  Se scegli la cartella dell'app, le due versioni condividono gli stessi testi.
- In **Safari** e **Firefox**, che non permettono di scrivere nelle cartelle, i testi restano nel browser.
  Esporta un backup ogni tanto dalle impostazioni.
- Il PDF passa dalla finestra di stampa del browser: scegli «Salva come PDF».

### 2. App per macOS

Una vera app con icona nel Dock, che salva il PDF direttamente e chiude salvando quello che hai scritto.
Serve Python 3 (già presente se hai gli strumenti di sviluppo: `xcode-select --install`).

```bash
git clone https://github.com/giuseppenugara/ngtype.git
cd ngtype
./crea-app.sh
open Ngtype.app
```

I testi finiscono in `database/ngtype.db`, accanto ai sorgenti. Il menu **Ngtype → Mostra il database nel Finder**
ti porta al file.

**Su un altro Mac** basta copiare `Ngtype.app`: lì i testi vanno in `Documenti/Ngtype/database`
(macOS può chiedere una volta il permesso di accedere a Documenti). Per portarti dietro quello che hai scritto,
copia anche il file `ngtype.db` in quella cartella, oppure usa il backup `.ngtype` dalle impostazioni.
La prima volta apri l'app con il tasto destro → Apri, perché non è firmata da Apple. Anche lì serve Python 3.

Senza costruire l'app puoi anche lanciare `python3 server.py`: Ngtype si apre nel browser.

## Tasti

| | |
|---|---|
| `⌘S` | salva subito |
| `⌘P` | esporta PDF |
| `⌘⇧C` | apri / chiudi il pannello dei capitoli |
| `⌘⇧O` | apri / chiudi le note del libro (`Esc` per tornare al foglio) |
| `⌘⇧N` | nuovo capitolo |
| `⌘⌥↑` / `⌘⌥↓` | capitolo precedente / successivo |
| `⌘L` | lampada |
| `⌘⇧F` | solo il foglio (`Esc` per uscire) |
| `⌘⇧K` | suoni sì / no |
| `Tab` | rientro |

## Com'è fatta

| File | Cosa fa |
|---|---|
| `static/index.html` | l'interfaccia (HTML, CSS e JavaScript, senza framework) |
| `server.py` | il motore dell'app: Python con le sole librerie incluse, SQLite, solo su `127.0.0.1` |
| `mac/main.swift` | la finestra nativa per macOS (WebKit), il PDF e il backup |
| `crea-app.sh` | costruisce `Ngtype.app` |
| `crea-portatile.py` | costruisce `Ngtype.html` e `docs/index.html` (GitHub Pages) |
| `vendor/` | sql.js 1.10.3 (licenza MIT) |

Dopo una modifica a `static/index.html` rilancia `./crea-app.sh` e `python3 crea-portatile.py`.

## Crediti

- Caratteri dell'interfaccia: DM Sans e DM Mono (SIL Open Font License 1.1)
- Database nel browser: [sql.js](https://github.com/sql-js/sql.js) (MIT)
- Sul foglio: American Typewriter e Courier New, già presenti su macOS
- Ispirata all'idea di Platen: un foglio e una macchina da scrivere, niente di più
