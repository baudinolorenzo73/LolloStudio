# LolloPhoto Optimizer 1.2.0 — Windows

**Oltre il Sentiero — con Lollo**  
*Camminare. Osservare. Meravigliarsi.*

Ottimizzatore locale di fotografie e panorami per il sito web. Non invia immagini a servizi esterni. **La conversione non modifica mai gli originali**; lo spostamento dei duplicati identici è una funzione separata e richiede conferma esplicita.

## Avvio rapido (Windows 10/11)

1. Installa **Python 3.11 o superiore** da [python.org](https://www.python.org/downloads/windows/) e abilita il *Python Launcher*.
2. Estrai questo ZIP in una cartella Windows (es. `D:\LolloPhoto`).
3. Avvia **`Avvia_LolloPhoto.bat`** con un doppio clic. Al primo avvio, Pillow viene installato tramite pip se non è già presente (serve Internet solo per installarla).
4. Seleziona **Origine** (la tua cartella `foto` o `panorami-360`) e **Destinazione**, in una posizione diversa.
5. Premi **1 ANALIZZA CARTELLA** per leggere tipi, risoluzioni e dimensioni.
6. Premi **2 ESPORTA PER IL SITO** per generare copie web, miniature e catalogo.
   - Se la cartella **Destinazione non esiste**, il programma chiede **Sì/No** prima di crearla (risposta predefinita: No).
   - Se rispondi **No**, non viene creata alcuna cartella e l'esportazione non parte.
   - Se rispondi **Sì**, crea la cartella principale e le sottocartelle necessarie durante l'esportazione.
   - Se la cartella esiste già, la riutilizza senza richiedere conferma. La sovrascrittura delle copie già presenti resta disattivata finché non abiliti l'apposita casella.

### Novità v1.2.0: gestione errori grandi fotografie e ricerca visiva

**Problema DecompressionBombError (schermata originale, 201.326.592 pixel):**
- L'analisi non deve più interrompersi: i file che Pillow considera pericolosi sono **saltati**, riportando nome ed errore nella tabella e nel rapporto.
- Casella **JPEG enormi ATTENDIBILI (max 260 MP)**: disattivata per sicurezza. Se hai scattato personalmente un JPEG panoramico e sai che è affidabile, puoi attivarla; il programma chiede una conferma in fase di esportazione e usa la decodifica JPEG ridotta quando disponibile. Non disabilita senza limiti la protezione Pillow; immagini non gestibili sono saltate. Non si applica ai PNG/TIFF estremamente grandi. Meglio iniziare con l'opzione disattivata.
- In caso di problemi di memoria anche con file attendibili, lascia l'opzione disattivata e valuta una conversione con un software specializzato prima dell'importazione.

**Conteggio di 4.710 contro 1.792:** la vecchia ricerca identici leggeva **tutti i tipi di file**, non soltanto le foto. Ora l'opzione **Solo fotografie (duplicati)** è selezionata per impostazione predefinita. Puoi disattivarla per SHA-256 su altri file. I file nascosti e quelli che iniziano con `.trashed-` sono esclusi.

**4 CERCA FOTO SIMILI (nuova funzione):**
1. Analizza JPEG, PNG, WebP e altri formati foto supportati.
2. Propone gruppi **visivamente simili** utilizzando dHash a 128 bit, colore medio e proporzioni. Non prova che le immagini siano la stessa fotografia, e può perdere corrispondenze se il ritaglio è molto diverso.
3. Seleziona un file: le anteprime del file da conservare e di quello selezionato appaiono affiancate.
4. **CONSERVA SELEZIONATO** imposta l'originale da lasciare. **SELEZIONA / DESELEZIONA DA SPOSTARE** marca un'eventuale copia dopo una verifica VISIVA.
5. **SPOSTA SOLO SELEZIONATE** avvia una quarantena dedicata **solo dopo conferma esplicita**. Nessuna fotografia simile viene mai spostata automaticamente. La copia conservata deve rimanere nella sorgente; ogni copia viene verificata con SHA-256 e registrata.
6. **RIPRISTINA DA REGISTRO** ripristina le immagini nella posizione precedente senza sovrascrivere file esistenti. Si può salvare anche il report `foto-simili.json` e `foto-simili.csv`.
7. **Soglia dHash:** 12 predefinita. Valori più piccoli = confronto più severo; valori più grandi = più possibili falsi positivi. Consigliato 8–12.

**Attenzione:** la modalità **simili** presenta solo suggerimenti; anche due scatti ravvicinati ma distinti possono somigliarsi. Confronta personalmente prima di scegliere qualunque spostamento. Lo spostamento su altro supporto può richiedere spazio e tempo; gli originali vengono copiati, verificati e rimossi dalla posizione iniziale solo dopo l'avvenuta copia corretta.

### Confronto qualità e ricerca duplicati

- **Qualità WebP**: cursore e campo numerico, da 1 a 100 (predefinita 82).
- **ANTEPRIMA E CONFRONTO**: dopo l'analisi, seleziona una foto. Vedi originale e WebP, dimensioni e **risparmio reale in percentuale**, senza scrivere file.
- **3 CERCA DUPLICATI IDENTICI**: legge ricorsivamente la cartella di origine e rileva file byte-per-byte identici, anche con nomi o estensioni diverse. Calcola SHA-256 solo tra file della stessa dimensione; **non** rileva fotografie visivamente simili ricompressi diversamente.
- Salva un rapporto leggibile con Excel (`duplicati-identici.csv`) e un report JSON. La ricerca SHA-256 non deduce duplicazione visiva.

### Spostare i duplicati, conservando una copia

1. Premi **3 CERCA DUPLICATI IDENTICI** e attendi la fine (non spostare da una scansione incompleta).
2. Nella finestra dei gruppi, ogni file ha un'etichetta **CONSERVA** o **SPOSTA**. L'app propone di conservare il primo in ogni gruppo. Per cambiare la scelta, seleziona il file e premi **CONSERVA SELEZIONATO**.
3. Premi **SPOSTA COPIE IN ECCESSO**; indica una cartella di destinazione **esterna** all'origine (esempio: `D:\Foto_Duplicati`). Se non esiste, il programma chiede conferma prima di crearla.
4. Leggi il riepilogo di numero di copie e spazio. Conferma con **Sì** solo se sei d'accordo; l'opzione predefinita è **No**.
5. Il programma crea una sottocartella datata `LolloDuplicati_...`, preserva i percorsi relativi e crea `registro-ripristino.json`. Per ogni duplicato controlla nuovamente SHA-256, lo copia nella quarantena, ne verifica l'integrità e **solo allora elimina il file in eccesso dalla posizione originale**. Una copia verificata rimane sempre nell'origine.
6. Per tornare indietro, apri **RIPRISTINA DA REGISTRO** dalla finestra duplicati (riaprila da **CERCA DUPLICATI IDENTICI**), scegli il registro JSON della quarantena, conferma. **Non sovrascrive i file già presenti** in origine.

**Importante:** lo spostamento libera spazio nella cartella originale, ma se la quarantena è sullo stesso disco **non libera spazio sul disco**. Per liberare spazio effettivo occorre trasferire la quarantena su un supporto diverso o valutarne la rimozione manuale, dopo aver verificato i file.

La quarantena non deve essere una sottocartella dell'origine, altrimenti sarebbe nuovamente scandita. Su Google Drive per desktop, lo spostamento può anche sincronizzarsi nel cloud: attendi che la sincronizzazione sia terminata e verifica prima di cancellare qualsiasi cosa manualmente. Il programma non cancella mai la cartella di quarantena.

Per le cartelle su Google Drive, usa una cartella accessibile da Esplora file (Google Drive per desktop, o una copia locale). Un percorso virtuale interno a Total Commander potrebbe non essere accessibile alle applicazioni Windows.

## Risultati

```text
LolloPhoto_Web/
  web/                 immagini WebP per il sito (nomi e sottocartelle conservati)
  miniature/           anteprime leggere, senza metadati GPS/GPano (opzionali)
  catalogo-foto.json   elenco file, categorie, dimensioni e percorsi relativi
  rapporto-foto.csv    tabella leggibile anche con Excel (separatore ;)
```

Il **catalogo-foto.json** permette al sito e alla futura app di associare immagini alle scene senza inserire a mano i nomi. I percorsi sono relativi alla cartella di destinazione, quindi possono essere copiati in un sito statico Cloudflare Pages.

## Impostazioni predefinite

| Funzione | Valore |
|---|---|
| Qualità WebP | **82%** |
| Foto tradizionali | max 1920 px larghezza |
| Panorami | max 4096 px larghezza |
| Miniature | max 640 px larghezza, qualità 82 per impostazione iniziale |
| Originali | mai modificati dalla conversione; duplicati spostabili solo su conferma |
| Dati EXIF/GPS | non esportati nelle copie web |
| Metadati GPano | ricreati e riscalati nelle copie sferiche |
| Sostituzione copie esistenti | **disattivata** per impostazione iniziale |

Le dimensioni sono **limiti massimi**, non ingrandimenti: immagini più piccole restano della dimensione originale.

### Miniature: servono davvero?

**Sì, per la galleria e la modalità «Passo leggero» del sito.** Il programma le crea automaticamente (default attivo) a larghezza massima 640 px, in WebP, senza EXIF/GPS e senza metadati GPano: sono immagini statiche di anteprima, non panorami navigabili. Per ogni fotografia produce una miniatura corrispondente; se esiste già non viene rigenerata, salvo che tu selezioni «Sovrascrivi SOLO le copie già generate». Puoi disattivare la casella se vuoi soltanto le foto WebP principali. Non devi predisporre manualmente la cartella `miniature`.

**Cartella destinazione:** scrivi un nuovo percorso, per esempio `D:\OltreIlSentiero\Foto_Web`. Quando premi «Esporta», la finestra chiede se vuoi crearlo. In caso di risposta negativa non avviene alcuna esportazione.

### Riconoscimento 360°

- **Sfera 360° completa**: XMP GPano equirettangolare con copertura orizzontale e verticale completa.
- **360° con ritaglio verticale**: copertura orizzontale 360° ma cielo/suolo parziali, come alcuni Photo Sphere Google.
- **Panorama GPano parziale**: il file include proiezione e campo visivo, ma non una sfera completa.
- **Panorama orizzontale**: immagine molto larga, senza dati GPano.
- **Possibile 360°**: aspetto ~2:1, ma mancano metadati: **non** viene automaticamente dichiarata sfera.
- **GPano non valido**: dati XMP incompleti o incoerenti; vengono lasciati fuori dal WebP i tag GPano non verificabili.

Una panoramica classica non viene mai trasformata artificialmente in una sfera. Le sferiche che hanno un orientamento EXIF non standard sono marcate per revisione anziché esportate con una geometria scorretta. La generazione GPano scrive soltanto i tag geometrici necessari, non le coordinate GPS.

**WebP e 360°:** i tag GPano sono conservati in XMP nel WebP ed è verificata la loro presenza dopo la scrittura. Il visualizzatore del sito deve supportare WebP (i browser moderni lo supportano), e può consultare `catalogo-foto.json` per ritagli e proiezioni. Alcune piattaforme che riconoscono le Photo Sphere solo in JPEG possono non identificarle come 360° tramite WebP: per tali piattaforme occorre mantenere l'originale JPEG o preparare un'esportazione JPEG separata.

## Compila EXE Windows

Esegui **`Crea_EXE_Windows.bat`** in Windows: installa PyInstaller e genera `dist\LolloPhotoOptimizer.exe`, utilizzabile senza installare Python sul PC di destinazione. La compilazione richiede Windows e le dipendenze disponibili localmente o tramite Internet.

Lo ZIP contiene **codice Python funzionante e script di compilazione Windows**, non un `.exe` già compilato. Per sviluppare o controllare il programma usa `python -m lollophoto`.

## Uso da terminale (opzionale)

```powershell
py -3 -m lollophoto --analizza "G:\Il mio Drive\Oltre il Sentiero — con Lollo\foto\panorami-360"
py -3 -m lollophoto --esporta "D:\FotoOriginali" --destinazione "D:\LolloPhoto_Web" --qualita 82
py -3 -m lollophoto --duplicati "D:\FotoOriginali" --solo-immagini --destinazione "D:\LolloPhoto_Reports"
py -3 -m lollophoto --simili "D:\FotoOriginali" --soglia-simili 12 --destinazione "D:\LolloPhoto_Reports"
```

Per i test automatici: `py -3 -m pip install pytest`, poi `py -3 -m pytest -q`.

## Note di sicurezza e limiti

- Non modificare la cartella di destinazione mentre il programma lavora. L'esportazione è sequenziale e usa file temporanei prima di sostituire le copie generate.
- Se viene interrotta, produce un catalogo con lo stato; gli originali rimangono intatti.
- Foto molto grandi possono richiedere molta RAM durante l'ottimizzazione.
- I file **HEIC/HEIF** non sono inclusi in questa versione e vanno prima convertiti in JPG/PNG (senza cambiare i Photo Sphere originali).
- La classificazione in base ai metadati non identifica il luogo fotografato. Il riconoscimento del territorio richiede una verifica umana o informazioni descrittive aggiuntive.
- Non c'è upload automatico su Drive né pubblicazione online: controlli tu cosa esportare e pubblicare.
- L'opzione **Sovrascrivi SOLO le copie già generate** non tocca mai le foto di origine. Solo le azioni confermate **SPOSTA COPIE IN ECCESSO** e **SPOSTA SOLO SELEZIONATE** possono spostare file dalla cartella originale, con copia verificata e registro di ripristino.

## Fonti tecniche

- [Google Photo Sphere XMP metadata](https://developers.google.com/streetview/spherical-metadata)
- [Pillow — supporto WebP e XMP](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html)

## Verifiche v1.2.0

- 31 test automatici superati (riconoscimento visivo, SHA-256, spostamento/ripristino, errori fuori limite, GPano).
- Test GUI eseguito su interfaccia grafica virtualizzata con anteprime affiancate (non su Windows reale).
- Test su 3 fotografie panoramiche dell'archivio: 24,31 MB originali, 3,70 MB WebP complessivi, con GPano mantenuto dove presente e nessun dato GPS/EXIF nelle copie.
- **EXE non incluso**: puoi crearlo in Windows con `Crea_EXE_Windows.bat`. La build e il collaudo su Windows sono da eseguire sul tuo PC.
