"""Optional local SQLite write-ahead journal.

A completed event, its normalized payload, its original response and any newly
compiled rules are one durable row. Replay uses stored ASTs, not a provider.
Only one application process may own this database; SQLite is not a distributed
sequencer. Pending HTTP requests are not journaled.
"""
import json
import sqlite3
from pathlib import Path


def encode(value):
    return json.dumps(value, ensure_ascii=True, separators=(',', ':'), allow_nan=False)


class Journal:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=2.0)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('''CREATE TABLE IF NOT EXISTS completed (
            position INTEGER PRIMARY KEY, session_id TEXT NOT NULL,
            seq TEXT NOT NULL, event TEXT NOT NULL, status INTEGER NOT NULL,
            body TEXT NOT NULL, compiled TEXT, UNIQUE(session_id, seq))''')
        self.db.commit()

    def append(self, event, status, body, compiled=None):
        with self.db:
            self.db.execute('INSERT INTO completed(session_id,seq,event,status,body,compiled) VALUES (?,?,?,?,?,?)',
                (event['session_id'],str(event['seq']),encode(event),status,encode(body),encode(compiled) if compiled is not None else None))

    def rows(self):
        for raw,status,body,compiled in self.db.execute('SELECT event,status,body,compiled FROM completed ORDER BY position'):
            yield json.loads(raw),status,json.loads(body),json.loads(compiled) if compiled is not None else None

    def close(self):
        self.db.close()
