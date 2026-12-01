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
                CREATE TABLE IF NOT EXISTS builds (
                    app TEXT REFERENCES managers(app) ON DELETE CASCADE, platform TEXT NOT NULL,
                    version INTEGER NOT NULL, label TEXT NOT NULL, sha TEXT NOT NULL, signature TEXT NOT NULL,
                    bytes INTEGER NOT NULL, published INTEGER NOT NULL,
                    PRIMARY KEY(app,platform,version)
                );
                CREATE TABLE IF NOT EXISTS releases (
                    id INTEGER PRIMARY KEY, app TEXT NOT NULL, platform TEXT NOT NULL, version INTEGER NOT NULL,
                    notes TEXT NOT NULL, audience TEXT NOT NULL, minimum INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY(app,platform,version) REFERENCES builds(app,platform,version) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS installs (
                    app TEXT REFERENCES managers(app) ON DELETE CASCADE, device TEXT NOT NULL, proof TEXT NOT NULL,
                    platform TEXT NOT NULL, version INTEGER NOT NULL, channel TEXT NOT NULL, tag TEXT NOT NULL DEFAULT '',
                    region TEXT NOT NULL, first_seen INTEGER NOT NULL, seen INTEGER NOT NULL,
                    PRIMARY KEY(app,device)
                );
                CREATE INDEX IF NOT EXISTS installs_seen ON installs(app,seen);
                CREATE TABLE IF NOT EXISTS budgets (
                    bucket TEXT NOT NULL, day INTEGER NOT NULL, uses INTEGER NOT NULL, PRIMARY KEY(bucket,day)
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
