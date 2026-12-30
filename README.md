# LolloStudio

Suite Windows 10/11 x64 di Oltre il Sentiero — con Lollo.

| Modulo | Funzioni |
| --- | --- |
| ScreenAI | Cattura, analisi IA su richiesta, cronologia e registrazione schermo. |
| LolloViewer | Apertura di foto da Esplora file, navigazione, galleria e copia degli originali. |
| LolloPhoto | Conversione e compressione WebP, GPano 360°, duplicati esatti e simili, quarantena e ripristino. |

## Installazione

Chiudi i moduli già aperti. In ScreenAI usa **Esci** dal menu dell’area di notifica. Avvia `LolloStudio-Setup.exe` e conferma. L’installer opera per l’utente corrente e installa in `%LOCALAPPDATA%\Programs\LolloStudio`. Il pacchetto è senza firma Authenticode. Lo ZIP compilato comprende anche `INSTALLA.bat` e i quattro eseguibili utilizzabili dalla cartella `payload`. I runtime .NET e Python sono inclusi.

- **ScreenAI** rimane nell’area di notifica. Apri il suo menu con il tasto destro sull’icona vicino all’orologio. La freccia accanto ad **Avvia** nel launcher apre il menu con la configurazione di ScreenAI. L’avvio con Windows è attivo per le nuove installazioni e rispetta la preferenza già salvata. `Ctrl+Alt+S` cattura e `Ctrl+Alt+R` avvia o ferma la registrazione. La registrazione richiede FFmpeg, gestito dal modulo. Ollama è facoltativo e richiede un modello vision.
- **LolloViewer** permette di scegliere in Impostazioni se aprire le foto adattate o al 100%. In vista singola, `Canc` sposta la foto corrente nel Cestino. La conferma si può disattivare. LolloViewer è registrato tra le app predefinite. Dal launcher apri **Impostazioni** e assegna a LolloViewer i formati desiderati. JPG, PNG, BMP, TIFF, WebP, GIF (primo fotogramma) e ICO sono formati previsti. HEIC, AVIF e RAW dipendono dai codec Windows e dal file specifico.
- **LolloPhoto** esporta in WebP. La ricerca di duplicati esatti usa SHA-256. Per i simili verifica l’anteprima prima di spostare file in quarantena.

Se hai disattivato l’avvio con Windows in ScreenAI, l’installer rimuove anche un’eventuale voce di avvio residua dal registro dell’utente.

## LolloConvert

Il setup include LolloConvert. Aprilo dalla quarta scheda o dal menu Start per unire PDF, estrarre o ruotare pagine, esportare il testo e convertire immagini, TXT e DOCX in PDF. I DOCX vengono impaginati come testo e i risultati vengono salvati in nuovi file.

**Menu → App predefinite di Windows…** apre le associazioni di Windows. Il vecchio collegamento a un EXE esterno resta disponibile se si usa un launcher privo del modulo.

## Impostazioni e API

ScreenAI usa `%LOCALAPPDATA%\ScreenAI` e LolloViewer usa `%APPDATA%\LolloViewer`. L’aggiornamento conserva le impostazioni e tiene una copia datata dei precedenti binari installati.

ScreenAI cifra `%LOCALAPPDATA%\ScreenAI\open.env` con DPAPI per l’utente Windows corrente. Se rileva un vecchio file accanto a un eseguibile registrato all’avvio, l’installer crea la copia cifrata nella cartella dati. Un eventuale file portatile originale resta nella sua posizione e può ancora contenere chiavi in chiaro. Per aggiornare le chiavi, chiudi ScreenAI, prepara un nuovo `open.env` usando `src/Screen_AI/open.env.example` e mettilo nella cartella dati, poi riavvia. In alternativa sono supportate le variabili d’ambiente. Per migrare a un altro profilo Windows reinserisci le chiavi.

Durante l’analisi, ScreenAI può inviare la cattura ai provider configurati. L’anteprima permette di controllare l’immagine prima di inviarla. Usa **Start → LolloStudio → Disinstalla LolloStudio** per rimuovere i programmi e conservare dati e foto.

## Compilazione e test

Servono Windows x64, .NET SDK 8, Python 3.15 x64 con launcher `py` e accesso a NuGet e PyPI. Esegui `COMPILA-WINDOWS.bat` dalla radice. La build usa un ambiente Python locale e genera lo ZIP e il setup EXE sotto `builds`. La pipeline GitHub Actions esegue lo stesso script su Windows.

Il repository della suite è [baudinolorenzo73/LolloStudio](https://github.com/baudinolorenzo73/LolloStudio).
