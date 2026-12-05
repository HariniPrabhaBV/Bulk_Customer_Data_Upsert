
import os
from pathlib import Path
from dotenv import load_dotenv
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

try:
    CLOUD_DB = st.secrets.get("mysql", {})
except Exception:
    CLOUD_DB = {}


def get_setting(key, default=""):
    return CLOUD_DB.get(
        key,
        os.getenv(key.upper(), default)
    )


DB_CONFIG = {
    "host": get_setting("host", "localhost"),
    "port": int(get_setting("port", "3306")),
    "user": get_setting("user", "root"),
    "password": get_setting("password", ""),
    "database": get_setting("database", "customer_management"),
}

BATCH_SIZE = int(os.getenv("BATCH_SIZE", "1000"))

if BATCH_SIZE <= 0:
    raise ValueError("Batch size must be greater than zero.")

INPUT_FILE = BASE_DIR / os.getenv(
    "INPUT_FILE", "data/customers.csv"
)

INVALID_FILE = BASE_DIR / os.getenv(
    "INVALID_FILE", "output/invalid_records.csv"
)

FAILED_FILE = BASE_DIR / os.getenv(
    "FAILED_FILE", "output/failed_records.csv"
)

LOG_FILE = BASE_DIR / os.getenv(
    "LOG_FILE", "logs/upsert.log"
)

for folder in ["data", "output", "logs"]:
    (BASE_DIR / folder).mkdir(parents=True, exist_ok=True)

print("Configuration loaded successfully!")
