import sqlite3
import os
import time
import uuid

DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(__file__), "data", "sandbox.db"))


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_conn()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS customers (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            country TEXT NOT NULL,
            kyc_status TEXT NOT NULL DEFAULT 'pending',
            kyc_reason TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS transfers (
            id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            amount REAL NOT NULL,
            send_currency TEXT NOT NULL,
            receive_currency TEXT NOT NULL,
            locked_rate REAL NOT NULL,
            fee REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending_settlement',
            created_at TEXT NOT NULL,
            resolve_after REAL NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        );

        CREATE TABLE IF NOT EXISTS audit_log (
            id TEXT PRIMARY KEY,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            event TEXT NOT NULL,
            from_status TEXT,
            to_status TEXT,
            occurred_at TEXT NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()


def new_id():
    return uuid.uuid4().hex[:12]


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
