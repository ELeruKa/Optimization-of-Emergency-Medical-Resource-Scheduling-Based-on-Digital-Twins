import sqlite3
from pathlib import Path

from app.config import settings


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS ems_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    district TEXT NOT NULL,
    calls INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS twin_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    avg_response_min REAL NOT NULL,
    max_response_min REAL NOT NULL,
    utilization_ratio REAL NOT NULL,
    fairness_index REAL NOT NULL
);
"""


def get_connection() -> sqlite3.Connection:
    """Create SQLite connection for lightweight state persistence in prototype."""
    db_path = Path(settings.sqlite_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()
