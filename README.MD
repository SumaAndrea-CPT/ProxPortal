# ProxPortal

**Progetto finale - Modulo M340**

ProxPortal è una web app basata su Flask per la gestione di richieste di macchine virtuali tramite Proxmox. L'app fornisce autenticazione, interfacce per creare/rivedere richieste VM e servizi che interagiscono con l'API di Proxmox.

---

## Panoramica

- **Tecnologie principali:** Python, Flask, ProxMox
- **Obiettivo:** Permettere agli utenti autenticati di inviare richieste di creazione VM e gestire il ciclo di vita delle richieste attraverso un'interfaccia web semplice.

## 📁 Struttura del progetto

- `app.py` — entrypoint dell'app Flask
- `config/` — configurazioni (es. `proxmox_config.py`)
- `models/` — definizione dei modelli e connessione al DB
- `routes/` — blueprint e gestione delle rotte (`api.py`, `auth.py`, `page.py`, `default.py`)
- `services/` — logica per comunicare con Proxmox (`proxmox_service.py`)
- `templates/` — template Jinja2 per le pagine HTML
- `migrations/` — script Alembic per migrazioni DB
- `instance/` — directory per file locali/secret
- `requirements.txt` — dipendenze Python
- `test/` — test o richieste HTTP d'esempio

---

## 🛠️ Avvio progetto

1. Estrarre le VM px1 e px2 dallo zip.

2. Aprire le VM estratte con Oracle VirtualBox ed avviarle

3. All'interno del Browser, digitare il seguente indirizzo: `192.168.56.102`

Una volta inserito l'IP, si verrà reindirizzati al sito web dove sarà possibile testare il prodotto.
Per maggiori informazioni sull'utilizzo della piattaforma, consultare il video tutorial di riferimento.
