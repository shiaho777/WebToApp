import json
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
                CREATE TABLE IF NOT EXISTS notices (
                    id INTEGER PRIMARY KEY, app TEXT REFERENCES managers(app) ON DELETE CASCADE, title TEXT NOT NULL,
                    body TEXT NOT NULL, mode TEXT NOT NULL, starts INTEGER NOT NULL, ends INTEGER NOT NULL,
                    audience TEXT NOT NULL, rule TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, release_id INTEGER
                );
                CREATE INDEX IF NOT EXISTS notices_app ON notices(app, active, ends);
                CREATE TABLE IF NOT EXISTS receipts (
                    notice INTEGER REFERENCES notices(id) ON DELETE CASCADE, device TEXT NOT NULL,
                    accepted INTEGER DEFAULT 0, displayed INTEGER DEFAULT 0, opened INTEGER DEFAULT 0,
                    lease INTEGER DEFAULT 0, retry INTEGER DEFAULT 0, PRIMARY KEY(notice, device)
                );
                CREATE TABLE IF NOT EXISTS subscriptions (
                    app TEXT, device TEXT, endpoint TEXT NOT NULL, p256dh TEXT NOT NULL, auth TEXT NOT NULL,
                    PRIMARY KEY(app,device), FOREIGN KEY(app,device) REFERENCES installs(app,device) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS grants (
                    app TEXT, device TEXT, code TEXT NOT NULL, expires INTEGER NOT NULL,
                    PRIMARY KEY(app,device), FOREIGN KEY(app,device) REFERENCES installs(app,device) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS settings (
                    app TEXT REFERENCES managers(app) ON DELETE CASCADE,key TEXT,value TEXT NOT NULL, PRIMARY KEY(app,key)
                );
                CREATE TABLE IF NOT EXISTS codes (
                    app TEXT REFERENCES managers(app) ON DELETE CASCADE,id TEXT,proof TEXT NOT NULL,kind TEXT NOT NULL,
                    slots INTEGER NOT NULL,expires INTEGER NOT NULL,paused INTEGER DEFAULT 0, PRIMARY KEY(app,id),UNIQUE(app,proof)
                );
                CREATE TABLE IF NOT EXISTS channels (
                    app TEXT REFERENCES managers(app) ON DELETE CASCADE,code TEXT,name TEXT NOT NULL,expires INTEGER NOT NULL,
                    active INTEGER DEFAULT 1,visits INTEGER DEFAULT 0,downloads INTEGER DEFAULT 0,PRIMARY KEY(app,code)
                );
                CREATE TABLE IF NOT EXISTS diagnostics (
                    app TEXT REFERENCES managers(app) ON DELETE CASCADE,ref TEXT,device TEXT,platform TEXT,version INTEGER,
                    stage TEXT,note TEXT,created INTEGER NOT NULL,PRIMARY KEY(app,ref)
                );
                CREATE TABLE IF NOT EXISTS domains (
                    app TEXT REFERENCES managers(app) ON DELETE CASCADE,origin TEXT,proof TEXT NOT NULL,verified INTEGER DEFAULT 0,
                    PRIMARY KEY(app,origin)
                );
                CREATE TABLE IF NOT EXISTS previews (
                    app TEXT REFERENCES managers(app) ON DELETE CASCADE,proof TEXT,version INTEGER,platform TEXT,expires INTEGER,
                    PRIMARY KEY(app,proof)
                );
                CREATE TABLE IF NOT EXISTS tickets (
                    app TEXT REFERENCES managers(app) ON DELETE CASCADE,proof TEXT,device TEXT NOT NULL,expires INTEGER NOT NULL,
                    PRIMARY KEY(app,proof)
                );
                CREATE TABLE IF NOT EXISTS first_versions (
                    app TEXT,device TEXT,version INTEGER,PRIMARY KEY(app,device),
                    FOREIGN KEY(app,device) REFERENCES installs(app,device) ON DELETE CASCADE
                );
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
            return (
                db.execute("SELECT 1 FROM managers WHERE app=?", (app,)).fetchone()
                is not None
            )

    def managed_ids(self, app_ids):
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT app FROM managers WHERE app IN (SELECT value FROM json_each(?))",
                (json.dumps(app_ids),),
            )
            return {row["app"] for row in rows}

    def protected(self):
        with closing(self.connect()) as db:
            return {row[0] for row in db.execute("SELECT app FROM managers")}

    @staticmethod
    def log(db, app, actor, action):
        db.execute(
            "INSERT INTO audit(app,actor,action) VALUES(?,?,?)", (app, actor, action)
        )
