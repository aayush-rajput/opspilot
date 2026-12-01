"""SQLite storage for tickets and engineer feedback."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    text       TEXT NOT NULL,
    category   TEXT NOT NULL,
    priority   TEXT NOT NULL,
    status     TEXT NOT NULL,
    answer     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    decision  TEXT NOT NULL CHECK (decision IN ('approve', 'edit', 'reject')),
    comment   TEXT NOT NULL DEFAULT ''
);
"""


@contextmanager
def connect(path: Path):
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:  # commits on success, rolls back on error
            yield connection
    finally:
        connection.close()


def init(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as con:
        con.executescript(SCHEMA)


def save_ticket(path: Path, text: str, category: str, priority: str, status: str,
                answer: str) -> int:
    with connect(path) as con:
        cursor = con.execute(
            "INSERT INTO tickets (text, category, priority, status, answer) VALUES (?,?,?,?,?)",
            (text, category, priority, status, answer),
        )
        return cursor.lastrowid


def save_feedback(path: Path, ticket_id: int, decision: str, comment: str) -> bool:
    """Return False if the ticket does not exist."""
    with connect(path) as con:
        if not con.execute("SELECT 1 FROM tickets WHERE id = ?", (ticket_id,)).fetchone():
            return False
        con.execute(
            "INSERT INTO feedback (ticket_id, decision, comment) VALUES (?,?,?)",
            (ticket_id, decision, comment),
        )
        return True
