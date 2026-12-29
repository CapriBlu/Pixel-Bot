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
