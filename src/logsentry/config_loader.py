import os
import yaml
from dotenv import load_dotenv

def load_config(config_path="config/config.yaml"):
    """Loads configuration from YAML and environment variables."""
    load_dotenv()
    
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)
        
    # Validate DB settings
    db_keys = ["DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"]
    for key in db_keys:
        if not os.environ.get(key):
            raise ValueError(f"Missing required environment variable: {key}")
            
    # Validate SMTP settings
    smtp_keys = ["SMTP_USERNAME", "SMTP_PASSWORD"]
    for key in smtp_keys:
        if not os.environ.get(key):
            raise ValueError(f"Missing required environment variable: {key}")
            
    # Add env vars to the config dict for easy access
    config["database"] = {
        "host": os.environ["DB_HOST"],
        "port": os.environ["DB_PORT"],
        "name": os.environ["DB_NAME"],
        "user": os.environ["DB_USER"],
        "password": os.environ["DB_PASSWORD"]
    }
    
    config["email"]["smtp_username"] = os.environ["SMTP_USERNAME"]
    config["email"]["smtp_password"] = os.environ["SMTP_PASSWORD"]
    
    return config
