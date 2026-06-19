# LogSentry

LogSentry is a real-time log monitoring and analysis system for Linux servers. It tails one or more log files (syslog, Nginx/Apache access logs, or JSON-structured application logs), parses each line into structured data, persists it to PostgreSQL, evaluates alert rules, and generates daily summary reports.

## Key Features

- **Robust Rotation Handling**: Tracks file inodes to seamlessly handle log rotation (e.g., via `logrotate`), including both rename/create and `copytruncate` rotation modes without dropping or duplicating data.
- **Batch Processing**: Groups inserts to PostgreSQL for high performance.
- **Alerting Engine**: Evaluates rule thresholds over sliding time windows and sends email alerts.
- **Daily Reporting**: Generates severity breakdowns and charts via a cron-scheduled script.
- **Extensible Parsers**: Supports multiple formats natively, designed to easily add more.

## Architecture

LogSentry runs as a background daemon process. It watches multiple log files using a polling loop to detect new lines or file rotations. The `LogWatcher` passes lines to a format-specific `LogParser`, which emits structured `LogEntry` objects. These are batched and inserted into PostgreSQL by the `LogRepository`. A parallel `AlertManager` thread periodically evaluates the database against configured rules and triggers the `EmailNotifier`.

## Setup (WSL / Ubuntu)

1. Ensure PostgreSQL is running. For local development, you can use the provided docker-compose:
   ```bash
   docker-compose up -d
   ```
2. Initialize the environment:
   ```bash
   ./scripts/setup.sh
   ```
   This will create a Python virtual environment, install dependencies, create a `.env` template, apply the database schema, and create `logs/` and `reports/` directories.
3. Edit the `.env` file with your database and SMTP credentials.
4. Edit `config/config.yaml` to specify which log files to tail and define alert rules. Note: The daemon process must have read permissions for the target log files (e.g., `sudo usermod -aG adm $USER` for `/var/log/*` files).

## Usage

Start the daemon:
```bash
./scripts/start_monitor.sh
```

Check status:
```bash
./scripts/status.sh
```

Stop the daemon:
```bash
./scripts/stop_monitor.sh
```

### CLI

Activate the virtual environment:
```bash
source venv/bin/activate
```

Search logs:
```bash
python main.py search --severity ERROR --since "2026-06-19 00:00"
```

Tail logs:
```bash
python main.py tail --source nginx_access --limit 10
```

Generate report:
```bash
python main.py report --date 2026-06-19
```
