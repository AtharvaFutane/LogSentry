import sys
import time
import logging
import threading
from collections import namedtuple
from logsentry.config_loader import load_config
from logsentry.db.connection import get_connection_pool, close_connection_pool
from logsentry.db.repository import LogRepository
from logsentry.parsers.factory import ParserFactory
from logsentry.watcher import LogWatcher
from logsentry.alerts.manager import AlertManager
from logsentry.alerts.notifier import EmailNotifier
from logsentry.models import AlertRule

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("logsentry.daemon")

Source = namedtuple('Source', ['id', 'file_path', 'name'])

def run_watcher(source_config, parser, repo, poll_interval, batch_size):
    # Lookup source ID from DB (requires repo to fetch it)
    # Simple hack for v1: get all sources and match by name
    conn = get_connection_pool().getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, file_path FROM log_sources WHERE name = %s", (source_config["name"],))
            row = cur.fetchone()
            if not row:
                # If source not in DB, insert it
                cur.execute(
                    "INSERT INTO log_sources (name, file_path, format) VALUES (%s, %s, %s) RETURNING id",
                    (source_config["name"], source_config["path"], source_config["format"])
                )
                source_id = cur.fetchone()[0]
                conn.commit()
                row = (source_id, source_config["name"], source_config["path"])
    finally:
        get_connection_pool().putconn(conn)
        
    source = Source(id=row[0], file_path=row[2], name=row[1])
    logger.info(f"Starting watcher for {source.name} ({source.file_path})")
    
    watcher = LogWatcher(
        source=source,
        parser=parser,
        repository=repo,
        poll_interval=poll_interval,
        batch_size=batch_size
    )
    
    # Error handling wrapper
    while True:
        try:
            watcher.start()
        except Exception as e:
            logger.error(f"Watcher for {source.name} crashed: {e}. Restarting in 5s...")
            time.sleep(5)

def run_alert_manager(config, repo):
    email_config = config["email"]
    notifier = EmailNotifier(
        smtp_host=email_config["smtp_host"],
        smtp_port=email_config["smtp_port"],
        username=email_config["smtp_username"],
        password=email_config["smtp_password"],
        from_addr=email_config["from_addr"],
        to_addrs=email_config["to_addrs"]
    )
    
    # Parse alert rules from config
    # In a real system, these might also sync to DB, but for now we read from config and mock IDs
    rules = []
    for i, r_conf in enumerate(config["alerts"]["rules"], 1):
        rules.append(AlertRule(
            id=i,
            name=r_conf["name"],
            severity=r_conf["severity"],
            threshold_count=r_conf["threshold_count"],
            window_minutes=r_conf["window_minutes"]
        ))
        
    # Also ensure rules exist in DB for alert_history FK constraint
    conn = get_connection_pool().getconn()
    try:
        with conn.cursor() as cur:
            for rule in rules:
                cur.execute(
                    """INSERT INTO alert_rules (id, name, severity, threshold_count, window_minutes) 
                       VALUES (%s, %s, %s, %s, %s) ON CONFLICT (id) DO UPDATE
                       SET name=EXCLUDED.name, severity=EXCLUDED.severity, 
                           threshold_count=EXCLUDED.threshold_count, window_minutes=EXCLUDED.window_minutes""",
                    (rule.id, rule.name, rule.severity, rule.threshold_count, rule.window_minutes)
                )
        conn.commit()
    finally:
        get_connection_pool().putconn(conn)

    manager = AlertManager(rules, repo, notifier)
    interval = config["alerts"].get("evaluation_interval_seconds", 30)
    
    logger.info(f"Starting alert manager (interval {interval}s)")
    while True:
        try:
            manager.evaluate_all()
        except Exception as e:
            logger.error(f"Alert manager evaluation failed: {e}")
        time.sleep(interval)

def main():
    logger.info("Starting LogSentry Daemon")
    try:
        config = load_config()
    except Exception as e:
        logger.critical(f"Failed to load config: {e}")
        sys.exit(1)
        
    try:
        get_connection_pool()
    except Exception as e:
        logger.critical(f"Failed to initialize database: {e}")
        sys.exit(1)
        
    repo = LogRepository()
    
    threads = []
    
    # Start watchers
    poll_interval = config.get("watcher", {}).get("poll_interval_seconds", 2)
    batch_size = config.get("watcher", {}).get("batch_size", 100)
    
    for source_config in config["sources"]:
        try:
            parser = ParserFactory.get_parser(source_config["format"])
            t = threading.Thread(
                target=run_watcher,
                args=(source_config, parser, repo, poll_interval, batch_size),
                daemon=True
            )
            t.start()
            threads.append(t)
        except Exception as e:
            logger.error(f"Failed to start watcher for {source_config['name']}: {e}")
            
    # Start alert manager
    alert_thread = threading.Thread(
        target=run_alert_manager,
        args=(config, repo),
        daemon=True
    )
    alert_thread.start()
    threads.append(alert_thread)
    
    try:
        # Keep main thread alive
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("LogSentry stopping...")
    finally:
        close_connection_pool()

if __name__ == "__main__":
    main()
