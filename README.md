<div align="center">
  <img src="docs/images/logo.png" alt="LogSentry Logo" width="250"/>
  <h1>LogSentry</h1>
  <p><em>Real-time log monitoring and analysis system for Linux servers.</em></p>
  
  <p>
    <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
    <img src="https://img.shields.io/badge/PostgreSQL-316192?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL" />
    <img src="https://img.shields.io/badge/Bash-4EAA25?style=for-the-badge&logo=gnu-bash&logoColor=white" alt="Bash" />
    <img src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker" />
  </p>
</div>

---

**LogSentry** is a high-performance daemon that tails multiple log files (syslog, Nginx/Apache access logs, JSON application logs), parses each line into structured data, persists it to PostgreSQL, evaluates alert rules, and generates comprehensive daily summary reports.

## ✨ Key Features

- 🔄 **Robust Rotation Handling:** Tracks file inodes to seamlessly handle log rotation (e.g., via `logrotate`), including both rename/create and `copytruncate` rotation modes without dropping or duplicating data.
- ⚡ **Batch Processing:** Groups inserts to PostgreSQL for high performance and minimal overhead.
- 🚨 **Alerting Engine:** Evaluates rule thresholds over sliding time windows and sends email alerts instantly.
- 📊 **Daily Reporting:** Generates severity breakdowns and charts via a cron-scheduled script.
- 🧩 **Extensible Parsers:** Supports multiple formats natively, designed to easily add more.

## 🛠️ Tech Stack

- **Core Logic:** Python 3.12
- **Database:** PostgreSQL (with `psycopg2`)
- **Automation & Daemons:** Bash Scripts
- **Containerization:** Docker & Docker Compose (for local PostgreSQL setup)
- **Testing:** Pytest

## 📐 Architecture

```mermaid
graph TD;
    A[Log Files] -->|tails| B(LogWatcher)
    B -->|raw lines| C{LogParser}
    C -->|structured entries| D[LogRepository]
    D -->|batches| E[(PostgreSQL)]
    
    F[AlertManager] -->|polls| E
    F -->|threshold breached| G[EmailNotifier]
    
    H[Cron Job] -->|daily| I[ReportGenerator]
    I -->|queries| E
    I -->|emails| J[Summary Report]
```

## 🚀 Setup (Linux / WSL)

1. **Ensure PostgreSQL is running.** For local development, you can use the provided docker-compose:
   ```bash
   docker-compose up -d
   ```

2. **Initialize the environment:**
   ```bash
   ./scripts/setup.sh
   ```
   *This will create a Python virtual environment, install dependencies, create a `.env` template, apply the database schema, and create `logs/` and `reports/` directories.*

3. **Configure Environment:** Edit the `.env` file with your database and SMTP credentials.

4. **Configure Logging & Alerts:** Edit `config/config.yaml` to specify which log files to tail and define alert rules. 
   *(Note: The daemon process must have read permissions for the target log files. E.g., `sudo usermod -aG adm $USER` for `/var/log/*` files).*

## 💻 Usage

### Daemon Management

**Start the daemon:**
```bash
./scripts/start_monitor.sh
```

**Check status:**
```bash
./scripts/status.sh
```

**Stop the daemon:**
```bash
./scripts/stop_monitor.sh
```

### CLI Tools

Activate the virtual environment:
```bash
source venv/bin/activate
```

**Search logs:**
```bash
python main.py search --severity ERROR --since "2026-06-19 00:00"
```

**Tail logs:**
```bash
python main.py tail --source nginx_access --limit 10
```

**Generate report:**
```bash
python main.py report --date 2026-06-19
```
