import sqlite3
from contextlib import closing, contextmanager


class CloudStore:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS managers (
                    app TEXT PRIMARY KEY, owner INTEGER NOT NULL,
                    suspended INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS audit (
                    id INTEGER PRIMARY KEY, app TEXT NOT NULL, actor INTEGER NOT NULL,
                    action TEXT NOT NULL, happened INTEGER NOT NULL DEFAULT (strftime('%s','now'))
                );
                CREATE TABLE IF NOT EXISTS recoveries (
                    app TEXT PRIMARY KEY REFERENCES managers(app) ON DELETE CASCADE,
                    owner INTEGER NOT NULL, proof TEXT NOT NULL, expires INTEGER NOT NULL
                );
            """)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @contextmanager
    def transaction(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def managed(self, app):
        with closing(self.connect()) as db:
            return db.execute("SELECT 1 FROM managers WHERE app=?", (app,)).fetchone() is not None

    def protected(self):
        with closing(self.connect()) as db:
            return {row[0] for row in db.execute("SELECT app FROM managers")}

    @staticmethod
    def log(db, app, actor, action):
        db.execute("INSERT INTO audit(app,actor,action) VALUES(?,?,?)", (app, actor, action))
