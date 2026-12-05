# Ngtype

Un foglio di carta e una macchina da scrivere, per buttare giù idee e scrivere i capitoli dei libri.
Stile «Ardesia»: nero neutro, un solo accento crema (come l'icona), niente vetro. Icona crema NgLab con la macchina da scrivere.

## Avvio
Doppio clic su **Ngtype.app**. Si chiude con ⌘Q o chiudendo la finestra; prima di chiudere salva quello che hai scritto.
Puoi tenerla nel Dock (tasto destro sull'icona → Opzioni → Mantieni nel Dock).

Senza l'app, dal Terminale: `python3 server.py` (si apre nel browser).

**Versione portatile**: `Ngtype.html` è un file unico che si apre con un doppio clic su qualsiasi computer.
In Chrome/Edge chiede una cartella e scrive `database/ngtype.db` (lo stesso database dell'app: scegli questa
cartella per condividere i testi, ma non tenere aperte app e versione portatile insieme). In Safari/Firefox
salva nel browser: esporta un backup ogni tanto. Si rigenera con `python3 crea-portatile.py`.

## Uso
- A sinistra una barra di icone (passaci sopra per il nome): capitoli, lampada, suoni, solo il foglio; in basso PDF e impostazioni.
- In alto il libro e il capitolo aperti. In basso a destra la pillola con le parole: passaci sopra per i dettagli (caratteri, libro, cartelle, ultimo salvataggio). Il pallino è verde quando è tutto salvato, crema mentre salva, rosso se c'è un problema.
- **Libro**: apri il pannello dei capitoli (icona in alto o ⌘⇧C) e scegli dall'elenco. "+ Nuovo" crea un libro o un quaderno; "Modifica" cambia titolo e autore (o elimina il libro).
- **Capitoli**: "+ Capitolo" ne aggiunge uno dopo quello aperto. Si riordinano con ↑ ↓ o trascinandoli; ✕ elimina.
- **Note**: l'icona del blocco note (o ⌘⇧O) apre a destra il taccuino del libro, per le idee da usare più avanti.
  Ogni libro ha le sue note; si salvano da sole, «+ Data» scrive la data di oggi, Esc torna al foglio.
  Non finiscono nel PDF ma sono nel backup `.ngtype`.
- Il titolo del capitolo si scrive direttamente sul foglio. Invio passa al testo.
- Salva da solo mentre scrivi.
- Se selezioni del testo, la pillola conta anche la selezione.
- **Esporta PDF**: questo capitolo, tutto il libro o i capitoli che scegli; A4, A5 o Letter; frontespizio facoltativo.
  Carta bianca, inchiostro nero, stesso carattere del foglio.
- ⚙ **Impostazioni**: carattere (macchina da scrivere, Courier, DM Mono), grandezza, foglio (bianco, crema, pergamena, grigio,
  notte con inchiostro chiaro), inchiostro (nero, blu, seppia, rosso),
  rullo (la riga che scrivi resta a metà schermo), suoni e volume, **backup** (esporta / importa un file `.ngtype`;
  l'importazione aggiunge libri nuovi, non sovrascrive niente).

## Tasti
| | |
|---|---|
| ⌘S | salva subito |
| ⌘P | esporta PDF |
| ⌘⇧C | apri / chiudi il pannello dei capitoli |
| ⌘⇧O | apri / chiudi le note del libro (Esc torna al foglio) |
| ⌘⇧N | nuovo capitolo |
| ⌘⌥↑ / ⌘⌥↓ | capitolo precedente / successivo |
| ⌘L | lampada (stanza buia, luce calda sul foglio) |
| ⌘⇧F | solo il foglio (Esc per uscire) |
| ⌘⇧K | suoni sì / no |
| ⌃⌘F | schermo intero |
| Tab | rientro |

## Dove finiscono i dati
- `database/ngtype.db`: database SQLite, come KDP Book Creator (tabelle `libri` con le note, `capitoli`, `impostazioni`).
- `database/backup/`: una copia al giorno, all'avvio; si tengono le ultime 20.
- Menu **Ngtype → Mostra il database nel Finder** apre la cartella con il file selezionato.
- **App copiata su un altro Mac**: se la cartella `database` di questo progetto lì non c'è, l'app usa
  `Documenti/Ngtype/database` (macOS può chiedere una volta il permesso per Documenti). Per portare i testi,
  copia `ngtype.db` in quella cartella o importa un backup `.ngtype`. Prima apertura: tasto destro → Apri.
  Serve Python 3 (`xcode-select --install`).
- Registro degli errori: `~/Library/Logs/Ngtype.log`

## Modificare l'app
- `server.py`: il motore (Python, solo librerie già incluse)
- `static/index.html`: l'interfaccia (colori «Ardesia» in cima al CSS); `static/font-dm.css`: DM Sans e DM Mono incorporati
- `mac/main.swift`: la finestra nativa (Dock, menu, PDF)
- `risorse/icona.svg`: l'icona (c'è anche la variante `icona-arancio.svg`)

- `crea-portatile.py`: crea `Ngtype.html` e `docs/index.html` (GitHub Pages) con dentro caratteri, icona e sql.js (`vendor/`)

Dopo una modifica lancia `./crea-app.sh` per ricostruire Ngtype.app e `python3 crea-portatile.py` per la versione portatile.
