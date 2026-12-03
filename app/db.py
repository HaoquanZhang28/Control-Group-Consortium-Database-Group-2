"""Database access: a read-only SQLite connection plus helpers that run the
project's SQL files in database/queries/ with named parameters."""

import sqlite3
from functools import lru_cache
from pathlib import Path

from flask import g

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "database" / "controlGroupConsortium.db"
QUERY_DIR = ROOT / "database" / "queries"


def get_db():
    """One read-only connection per request; rows behave like dicts."""
    if "db" not in g:
        g.db = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@lru_cache(maxsize=None)
def load_sql(name):
    """Read database/queries/<name>.sql once and cache it."""
    return (QUERY_DIR / f"{name}.sql").read_text(encoding="utf-8")


def run_sql(sql, params):
    """Execute SQL with named parameters and return a list of dicts.
    Extra keys in params are ignored by sqlite3, so every query can be given
    the same parameter dict."""
    cur = get_db().execute(sql, params)
    return [dict(row) for row in cur.fetchall()]


def run_query(name, params):
    return run_sql(load_sql(name), params)


def scalar(sql, params):
    row = get_db().execute(sql, params).fetchone()
    return row[0] if row and row[0] is not None else 0
