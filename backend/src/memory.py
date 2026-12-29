"""One shared conversation history for a single Aparna device."""
import logging
import os
import sqlite3
import time
from contextlib import contextmanager, closing
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

DEFAULT = Path(__file__).resolve().parents[1] / "data" / "aparna_memory.db"
log = logging.getLogger(__name__)


@contextmanager
def database():
    from .guest import active
    guest = active.get()
    path = guest.database if guest else Path(os.getenv("APARNA_MEMORY_PATH") or DEFAULT)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=0.5)) as db, db:
        db.row_factory = sqlite3.Row
        db.executescript("""
            PRAGMA foreign_keys=ON;
            PRAGMA secure_delete=ON;
            CREATE TABLE IF NOT EXISTS revision (id INTEGER PRIMARY KEY, version INTEGER);
            INSERT OR IGNORE INTO revision VALUES (1,0);
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY, updated REAL, summary TEXT, closed INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS session_language (
                session INTEGER PRIMARY KEY REFERENCES sessions ON DELETE CASCADE,
                language TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS turns (
                id INTEGER PRIMARY KEY, session INTEGER REFERENCES sessions ON DELETE CASCADE,
                user TEXT, assistant TEXT, intent TEXT, topic TEXT, draft TEXT);
            CREATE TABLE IF NOT EXISTS facts (
                session INTEGER REFERENCES sessions ON DELETE CASCADE,
                name TEXT, value TEXT, PRIMARY KEY(session,name));
        """)
        yield db


def load():
    try:
        with database() as db:
            db.execute("BEGIN")
            version = db.execute("SELECT version FROM revision").fetchone()[0]
            sessions = []
            active = None
            last_language = None
            for row in db.execute("SELECT * FROM sessions ORDER BY id DESC"):
                if not sessions and not row["closed"]:
                    if time.time() - row["updated"] < 900:
                        active = row["id"]
                    saved = db.execute("SELECT language FROM session_language WHERE session=?", (row["id"],)).fetchone()
                    if saved:
                        last_language = saved[0]
                    else:
                        # Conversations created before language tracking.
                        turn = db.execute("SELECT assistant FROM turns WHERE session=? AND assistant<>'' ORDER BY id DESC LIMIT 1",
                                          (row["id"],)).fetchone()
                        if turn:
                            last_language = "ta-IN" if any("஀" <= c <= "௿" for c in turn[0]) else "en-IN"
                facts = dict(db.execute("SELECT name,value FROM facts WHERE session=? ORDER BY rowid DESC LIMIT 20", (row["id"],)))
                sessions.append(dict(id=row["id"], summary=row["summary"], facts=facts,
                                     updated=datetime.fromtimestamp(row["updated"]).isoformat(timespec="minutes")))
            turns = [dict(r) for r in db.execute(
                "SELECT session,user,assistant,intent,topic FROM turns ORDER BY id DESC LIMIT 10")]
            draft = db.execute("SELECT draft FROM turns WHERE draft<>'' ORDER BY id DESC LIMIT 1").fetchone()
            destination = db.execute(
                "SELECT topic FROM turns WHERE intent='map_result' ORDER BY id DESC LIMIT 1").fetchone()
            return version, dict(active=active, last_language=last_language, sessions=sessions, turns=turns[::-1],
                                 last_map=destination[0] if destination else "",
                                 last_draft=draft[0] if draft else "")
    except (OSError, sqlite3.Error):
        log.warning("Conversation memory unavailable")
        return None, {}


def remember_map(snapshot, place):
    version, context = snapshot
    plan = SimpleNamespace(tab="map_result", query=place, summary="", facts={},
                           language=context.get("last_language") or "en-IN")
    save(version, context.get("active"), "", plan, "")


def save(version, active, user, plan, answer, draft=""):
    if version is None:
        return
    try:
        with database() as db:
            # A forget command or another completed turn invalidates stale model output.
            if not db.execute("UPDATE revision SET version=version+1 WHERE version=?", (version,)).rowcount:
                return
            now = time.time()
            if active is None:
                active = db.execute("INSERT INTO sessions(updated,summary) VALUES (?, '')", (now,)).lastrowid
                db.execute("DELETE FROM sessions WHERE id NOT IN (SELECT id FROM sessions ORDER BY id DESC LIMIT 3)")
            db.execute("UPDATE sessions SET updated=?,summary=coalesce(nullif(?,''),summary) WHERE id=?",
                       (now, plan.summary, active))
            db.execute("INSERT INTO turns(session,user,assistant,intent,topic,draft) VALUES (?,?,?,?,?,?)",
                       (active, user[:1000], answer[:600], plan.tab, plan.query, draft))
            db.execute("INSERT OR REPLACE INTO session_language VALUES (?,?)", (active, plan.language))
            for key, value in plan.facts.items():
                key = key.strip().casefold()
                if key and value.strip():
                    if db.execute("SELECT 1 FROM facts WHERE name=? AND value=?", (key, value.strip())).fetchone():
                        continue
                    db.execute("DELETE FROM facts WHERE name=?", (key,))
                    db.execute("INSERT INTO facts VALUES (?,?,?)", (active, key, value.strip()))
    except (OSError, sqlite3.Error):
        log.warning("Conversation turn could not be saved")


def control(action):
    with database() as db:
        db.execute("UPDATE revision SET version=version+1")
        if action == "clear":
            db.execute("DELETE FROM sessions")
        elif action == "forget":
            db.execute("DELETE FROM sessions WHERE id=(SELECT max(id) FROM sessions)")
        elif action == "new":
            db.execute("UPDATE sessions SET closed=1 WHERE id=(SELECT max(id) FROM sessions)")
