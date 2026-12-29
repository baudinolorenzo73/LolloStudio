# LolloConvert 1.0.0

App locale per Windows x64. Apri **LolloConvert** dalla quarta scheda di LolloStudio 1.0.6, oppure dal menu Start.

| Comando | Risultato |
| --- | --- |
| Unisci PDF | Combina due o più PDF nell'ordine della lista. |
| Estrai pagine | Crea un PDF dalle pagine indicate, ad esempio `1,3-5`. |
| Ruota pagine | Ruota di 90°, 180° o 270° tutto il PDF o un intervallo. |
| PDF → TXT | Estrae il testo selezionabile in un file UTF-8. |
| Immagini → PDF | Crea una pagina A4 per file JPG, PNG, WebP, BMP o TIFF. Usa il primo fotogramma dei file multipagina. |
| DOCX / TXT → PDF | Esporta paragrafi e testo delle tabelle con una nuova impaginazione. |

Usa **Su** e **Giù** per ordinare più file. Ogni risultato viene salvato con un nome nuovo. I documenti restano sul PC. Per le scansioni prive di testo serve OCR. Il flusso DOCX esporta il testo e il contenuto delle tabelle in una nuova impaginazione. I PDF protetti da password vengono segnalati.

## Compilazione

Dalla radice di LolloStudio avvia `COMPILA-WINDOWS.bat`. L'eseguibile autonomo viene generato in `payload/Modules/LolloConvert` e incluso nell'installer.
