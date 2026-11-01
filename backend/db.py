"""SQLite storage. Swap for PostgreSQL by replacing connect() and the placeholders if you deploy at scale."""
import os, sqlite3
from flask import g, current_app
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, pw TEXT, email TEXT, token_version INTEGER DEFAULT 0, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, user_id INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP, inputs TEXT, results TEXT);
CREATE TABLE IF NOT EXISTS wishlist(id INTEGER PRIMARY KEY, user_id INTEGER, model TEXT, country TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(user_id, model, country));
CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY, user_id INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP, model TEXT, country TEXT, helpful INTEGER, category TEXT, inputs TEXT);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, user_id INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP, name TEXT);
CREATE TABLE IF NOT EXISTS ux_feedback(id INTEGER PRIMARY KEY, user_id INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP, rating INTEGER, comment TEXT, area TEXT);
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY, author_id INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP, tag TEXT DEFAULT 'launch', title TEXT, body TEXT, bike_model TEXT);
CREATE TABLE IF NOT EXISTS post_reactions(post_id INTEGER, user_id INTEGER, kind TEXT, PRIMARY KEY(post_id, user_id));
CREATE TABLE IF NOT EXISTS post_comments(id INTEGER PRIMARY KEY, post_id INTEGER, user_id INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP, body TEXT);
CREATE TABLE IF NOT EXISTS app_settings(key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX IF NOT EXISTS ix_history_user ON history(user_id);
CREATE INDEX IF NOT EXISTS ix_wishlist_user ON wishlist(user_id);
"""
def connect(path):
    c = sqlite3.connect(path); c.row_factory = sqlite3.Row; return c
def init_db(path):
    c = connect(path); c.executescript(SCHEMA)
    cols = {r["name"] for r in c.execute("PRAGMA table_info(users)")}    # migrate databases made by older versions
    for name, ddl in [("email", "TEXT"), ("token_version", "INTEGER DEFAULT 0"), ("created", "TEXT"), ("is_admin", "INTEGER DEFAULT 0"), ("notify", "INTEGER DEFAULT 1")]:
        if name not in cols: c.execute(f"ALTER TABLE users ADD COLUMN {name} {ddl}")
    c.commit(); c.close()
def get_db():
    if "db" not in g: g.db = connect(current_app.config["DB_PATH"])
    return g.db
def close_db(_=None):
    d = g.pop("db", None)
    if d is not None: d.close()
