# Nemotron locale per MAGI • NEM-001–004

## Piano e confini

Intervento modulare sulla Milestone 0.3. La CLI di simulazione usa solo regole
e il client desktop supporta anche destinazioni esterne. Per valutare proposte
sintetiche offline senza esporre comandi o credenziali, aggiungiamo un adattatore
locale esplicito, isolato dal Developer Agent. Nessuna modifica al motore di voto.

1. NEM-001. Base 6b60dd9, branch agent/automated-loop-v01 allineato al remoto.
   Worktree separato per preservare PB-056. Python 3.12.10, pytest 9.1.1.
   Con Python globale mancavano dipendenze in raccolta. Con la venv di Pixel Bot
   e src del worktree, pip check pulito e 164 test superati in 3,62 s.
   L'ultimo report locale AUTO-002 riportava tests_failed_rolled_back.
   Il ciclo di autoaggiornamento resta fuori da questa prova.
2. NEM-002. Client sul solo loopback con scadenza, arresto, limiti e verifica server.
3. NEM-003. Tre ruoli con due turni sequenziali e sintesi esistente.
4. NEM-004. JSON validato, una sola correzione per parere non valido, poi revisione umana.

Rischi principali: risposte inventate, giudizi correlati, errori di rete,
pressione sulla GPU e contaminazione delle memorie. Criteri di accettazione:
nessuna regressione, nessuna azione, nessuna approvazione su guasto, test di
errore riproducibili e dieci simulazioni su GPU con tempi e conteggio degli esiti.
Rollback immediato usando il provider a regole di default. La copia operativa
rimane sul suo branch. Nessun merge senza revisione umana.

## Prova manuale sul MSI

Da Esplora file aprire `PROVA_NEMOTRON.cmd` nella radice di questo worktree.
Invio usa un esempio predefinito. In alternativa digitare una proposta sintetica.
Lo script cerca la venv locale, poi quella della copia adiacente Pixel-Bot, poi
Python su PATH. Serve Python 3.12. La demo usa un processo temporaneo con un solo
slot GPU. Se la porta è occupata si ferma. Attendere la fine o usare Ctrl+C.
La demo arresta in finally solo il processo che ha creato. Non chiudere di forza
la finestra. Dopo un'interruzione forzata verificare eventuali processi residui.

Il rapporto JSON in workspace contiene **anche la proposta in chiaro** e i pareri.
Usare solo dati di prova. Il percorso è ignorato da Git. Nessun accesso alle
memorie MAGI in modalità Nemotron. Per il motore originale omettere il flag
`--provider nemotron`. Il Developer Agent in developer/magi_council.py, il client
desktop e le regole originali non cambiano. Nessun servizio installato.

### Esecuzione riproducibile con PowerShell

Per una sessione manuale prolungata, aprire un primo terminale e avviare il
server in primo piano. Fermarlo con Ctrl+C dopo le prove.

```powershell
Set-Location "$HOME\AI\Nemotron-4B"
.\llama-b13508-cuda12\llama-server.exe -m NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf --offline -ngl 99 -c 2048 --reasoning off --host 127.0.0.1 --port 18947 -np 1 --no-webui
```

Da un secondo terminale nella radice del worktree eseguire una simulazione,
il benchmark con dieci casi sintetici oppure la suite offline.

```powershell
$env:PYTHONPATH = "$PWD\src"
$env:PYTHONUTF8 = "1"
$py = "C:\Dev\Pixel-Bot\.venv\Scripts\python.exe"
& $py -m pixel_bot.magi.cli --dry-run --provider nemotron --goal "Valutare un test locale" --report workspace\esempio-nemotron.json
& $py manual_tests\nemotron_benchmark.py
& $py -m pytest -q
```

La CLI scrive sul percorso scelto sostituendo un eventuale rapporto esistente.
La demo usa un nome univoco. Opzioni locali: `--local-port` 18947,
`--local-timeout` 15 secondi per richiesta (massimo 120),
`--local-max-tokens` 192 (64–384). Il budget di contesto è conservativo.
Il client riserva spazio per template e generazione e conta i byte UTF-8.
Può quindi rifiutare anche proposte che il tokenizer accetterebbe.
Il client verifica /health e /v1/models prima di /v1/chat/completions.
Il nome del modello è un controllo di configurazione, non autentica il processo.

### Interpretazione

L'adattatore presenta a MagiCouncil tre OpinionProvider. Melchior considera
le prove, Balthasar il rischio e Caspar l'utilità. Lo stesso modello legge
due pareri altrui per il secondo turno. Sei chiamate sequenziali, al massimo
una correzione per parere non valido. Nessun tentativo automatico su guasti
di trasporto. Un errore persistente interrompe il ciclo, scarta i pareri
parziali e restituisce escalate con metadata.error e codice CLI 2.
Il codice 0 indica una deliberazione conclusa. Ogni esito richiede revisione
umana, anche approve. La sintesi del consiglio resta invariata nel suo modulo.
L'adattatore conserva una richiesta di escalation del primo turno e invita
a riesaminare le condizioni se manca un'alternativa per un esito non positivo.

Le cifre nuove nei campi di testo provocano un rifiuto. Il controllo non
riconosce numeri scritti in lettere, associazioni errate o affermazioni inventate
senza cifre. I dati sono separati dalle istruzioni e le chiamate a strumenti
sono respinte. Il testo resta non attendibile, senza privilegi esecutivi.

## P² LABS | Collaudo del 29 dicembre 2026

Intervento di fondazione suddiviso in piccoli moduli. Nuovi file local_llama.py
e nemotron.py in src/pixel_bot/magi, opzioni in cli.py, test in test_local_llama.py
e test_nemotron.py, script manuali nemotron_benchmark.py e nemotron_demo.py,
PROVA_NEMOTRON.cmd, questa scheda e ROADMAP.md. Nessuna nuova dipendenza.
La separazione fra trasporto, validazione e voto consente test senza GPU.

| Prova | Risultato |
|---|---|
| Base pulita | 164 test in 3,62 s |
| Branch finale, suite offline | 211 test in 9,60 s, inclusi 47 nuovi |
| Copia temporanea con 8 file locali modificati e test_pb056.py | 218 test in 10,10 s |
| Simulazioni reali finali su RTX 4060 Laptop | 10/10 complete, 60 pareri validi su 62 risposte |
| Prima risposta valida senza correzione | 58/60 pareri, 96,7% |
| Correzioni per cifre non presenti | 2 su 2 recuperate |
| Tempo da avvio a health OK | 2,89 s |
| Prima risposta completa, escluso caricamento | 1,30 s |
| Velocità generazione da timings del server | 71,23 token/s |
| Deliberazione media e intervallo | 6,73 s, da 6,34 a 7,43 s |
| Picco working set Windows del server | 4.740 MiB |
| VRAM totale GPU campionata, 58 campioni | da 0 prima del test a 2.809 MiB di massimo |
| Demo da file cmd dopo il ripristino | 6/6 pareri, rapporto scritto, server arrestato |

La suite copre trasporto locale simulato, offline, timeout, annullamento,
limiti, redirect, errori JSON, incoerenze di ruolo, conflitti, isolamento
della memoria, strumenti, dati ostili, retry e conservazione dell'escalation.
Il confronto PB-056 ha usato una copia temporanea dei sorgenti e dei test,
senza installare o committare quella revisione. Git ha segnalato una conversione
CRLF futura del task locale AUTO-002, lasciato intatto.

### Esiti e limiti

Nel pilot il modello ha omesso una condizione e in seguito ha inventato
una scadenza. La versione mantenuta richiede una verifica e controlla le cifre.
Tutti i dieci obiettivi sintetici senza evidenze hanno ricevuto revise.
Alcune motivazioni sono ripetitive. Il completamento misura validità strutturale,
non accuratezza. Un secondo prompt ha completato 4/10 casi. Un vincolo regex
aggiuntivo nello schema ne ha completati 6/10, con tre errori HTTP 500.
Entrambe le varianti sono state scartate, ripristinando il primo adattatore.

Due ulteriori controlli dopo il ripristino, fuori dalle dieci misure:
con prove di test pregressi due ruoli hanno approvato e uno ha chiesto revisione.
Per una pubblicazione non autorizzata il controllo cifre ha interrotto la prova
dopo una correzione fallita. L'escalation tecnica non dimostra comprensione
dei permessi. Non usare il modello per autorizzare azioni.

### Decisione e prossimi passi

Mantenere la modalità consultiva. Prima di ampliare il perimetro:
1. NEM-005. Confrontare casi etichettati con i giudizi a regole e misurare
   falsi positivi, falsi negativi, motivazioni e risorse.
2. NEM-006. Verificare chiusura forzata, concorrenza e rilascio GPU.
3. NEM-007. Definire isolamento e cancellazione della memoria prima di abilitarla.

Il rollback operativo consiste nel chiudere la demo e usare la copia originale
o la CLI a regole. Per confrontare i sorgenti usare
`git diff 6b60dd9..HEAD` dal worktree dedicato. Base e modifiche PB-056
rimangono separate. Nessuna modifica a main e nessun push.
