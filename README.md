# LolloStudio 1.0.0 — Windows 10/11 x64

Suite modulare, by Lollo / Oltre il Sentiero — con Lollo. Sorgenti recuperati:
- ScreenAI 2.0.1 (Library), adattato alla suite 2.0.2.
- LolloViewer v2 (sorgenti Google Drive), adattato 2.1.0.
- LolloPhoto Optimizer 1.2.0 Windows (Library), mantenuto in Python per non perdere le funzioni già testate.

## 1. Compila una sola volta
Estrai **tutta** la cartella sorgenti. Sul PC Windows x64 installa, se mancanti, [.NET SDK 8](https://dotnet.microsoft.com/download/dotnet/8.0) e [Python 3.12 x64 con launcher py](https://www.python.org/downloads/windows/). Avvia `COMPILA-WINDOWS.bat`. Richiede Internet per NuGet e pip alla prima compilazione. Verranno eseguiti i test poi creati quattro EXE autonomi, con runtime inclusi: non serve installare .NET o Python sul PC di destinazione.
Il risultato è `builds/LolloStudio-Windows-x64.zip` (o nome datato se già presente). In alternativa carica i **sorgenti** nel tuo repository GitHub LolloStudio e avvia Actions > Compila LolloStudio Windows x64 > Run workflow; scarica l'artifact e scompatta.

## 2. Installa
Estrai per intero lo ZIP *compilato*. Chiudi eventuali vecchie istanze (ScreenAI: icona vicino all'orologio > Esci). Avvia `INSTALLA.bat`. Installa per l'utente corrente in `%LOCALAPPDATA%\Programs\LolloStudio`, senza amministratore, con scorciatoie nel menu Start. Crea una copia datata dell'installazione precedente, non delle foto. Se Windows blocca lo script scaricato verifica prima il pacchetto e sblocca il file ZIP dalle proprietà, quindi estrailo di nuovo. Non serve cambiare la politica di esecuzione globale.
- ScreenAI viene avviato e registrato all'accesso Windows; rimane nell'area di notifica, non apre il launcher. Non avvia o contatta i provider IA al login. Ctrl+Alt+S cattura/analizza e Ctrl+Alt+R avvia/ferma la registrazione. Configurazione > Avvio con Windows per disattivare. FFmpeg resta gestito da ScreenAI. OCR tramite la funzione IA di trascrizione, non un motore OCR locale separato.
- LolloViewer viene registrato nell'elenco delle app predefinite, ma **Windows richiede l'intervento dell'utente** per assegnare i tipi di file (non viene modificata la chiave protetta UserChoice). L'installer apre Impostazioni > App > App predefinite: cerca LolloViewer e seleziona per ciascun formato. Dopo l'associazione un doppio clic apre proprio la foto scelta e permette di usare le frecce sulla cartella. Si può anche aprire un singolo file dall'app.
- LolloPhoto si apre solo quando richiesto. Conversione, ricerca duplicati SHA-256, confronto visivo, quarantena con registro di ripristino, GPano 360°, esportazione per il sito. Non modifica gli originali durante l'ottimizzazione.
- LolloStudio mostra i moduli e lo stato ScreenAI.

## Formati
JPG/JPEG, PNG, BMP, TIFF, WebP, GIF (primo fotogramma), ICO. HEIC/HEIF, AVIF e RAW (DNG, CR2/CR3, NEF, ARW, RAF, RW2, ORF, SR2, PEF) dipendono dai decoder Windows installati e dalla specifica fotocamera. Per HEIC/RAW installare le estensioni ufficiali Microsoft Store quando necessarie. SVG, PSD e formati specialistici non sono ancora supportati nativamente; non vengono registrati. Nessun programma può garantire tutti i formati senza codec e verifica dei file. Rotazione solo a video, copia originale senza alterazioni. 
## Dati e chiavi
Impostazioni preesistenti di ScreenAI in `%LOCALAPPDATA%\ScreenAI\settings.json` e LolloViewer in `%APPDATA%\LolloViewer\settings.json` restano negli stessi percorsi. L'installer modifica solo StartWithWindows e conserva un backup del JSON precedente. Le credenziali sono lette da `%LOCALAPPDATA%\ScreenAI\open.env` oppure, per compatibilità portatile, da open.env accanto a ScreenAI.exe. Se la vecchia registrazione di avvio è riconoscibile, l'installer copia localmente il file di configurazione API dal vecchio percorso; altrimenti copia tu il tuo open.env nella cartella dati. **Non pubblicare mai open.env**. Le chiavi non sono cifrate dal programma; la cartella dati dell'utente e le autorizzazioni Windows ne limitano l'accesso, non costituiscono cifratura.
Non sono inclusi token, chiavi reali o foto personali. ScreenAI invia le immagini al provider selezionato solo durante l'analisi quando abilitata; lascia attiva l'anteprima per controllare i dati sensibili. 
Disinstallazione: Start > LolloStudio > Disinstalla LolloStudio (con conferma). Rimuove le registrazioni della suite e conserva le configurazioni e le foto. Scegli un altro visualizzatore dalle impostazioni Windows.
## Verifiche e limiti
- Questa prima versione riguarda Windows. Android e PWA non sono incluse nel pacchetto.
- Test LolloPhoto: 31 passati in ambiente Linux con Pillow 13.
- Test .NET: 7 controlli LolloViewer e 24 controlli offline ScreenAI superati. Compilazione incrociata di launcher, LolloViewer e ScreenAI con SDK .NET 8.0.428: riuscita (zero errori, zero warning).
- Il pacchetto sorgenti non contiene EXE compilati, e il programma Python necessita di PyInstaller su Windows. La compilazione / installazione completa su Windows reale e le prove di apertura da Esplora file, riavvio/logon, hotkey, registrazione e provider restano da eseguire.
- I tre programmi conservano tecnologie e configurazioni originali; la suite coordina lancio e installazione, non condivide automaticamente ogni impostazione e non ha ancora sincronizzazione cloud integrata.
