import psycopg2
from psycopg2.pool import ThreadedConnectionPool
from logsentry.config_loader import load_config

_pool = None

def get_connection_pool():
    global _pool
    if _pool is None:
        config = load_config()
        db_config = config["database"]
        try:
            _pool = ThreadedConnectionPool(
                1, 20,
                host=db_config["host"],
                port=db_config["port"],
                dbname=db_config["name"],
                user=db_config["user"],
                password=db_config["password"]
            )
        except psycopg2.Error as e:
            raise RuntimeError(f"Error connecting to PostgreSQL database: {e}")
    return _pool

def close_connection_pool():
    global _pool
    if _pool is not None:
        _pool.closeall()
        _pool = None
