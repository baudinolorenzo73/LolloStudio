# AGENTS.md

- Lavora nella copia della suite e conserva i progetti originali durante il collaudo.
- Mantieni launcher, installer e moduli nello stesso repository.
- Esegui `Build.ps1` su Windows x64 prima di distribuire. Il comando esegue i test .NET e Python e produce ZIP e setup.
- Conserva la compatibilità con i file di configurazione. Usa foto, credenziali e configurazioni fittizie nelle verifiche.
- Escludi dalle pubblicazioni credenziali, file `open.env`, dati utente, ambienti virtuali e cartelle di compilazione.
- Aggiorna README e CHANGELOG quando cambiano installazione, requisiti o comportamento.
