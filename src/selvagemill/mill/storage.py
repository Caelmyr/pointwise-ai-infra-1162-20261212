from contextlib import closing
import json
import sqlite3
from uuid import uuid4

from .contracts import Absent


def connect(path, shared=False):
    db = sqlite3.connect(path, timeout=3, uri=shared)
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('CREATE TABLE IF NOT EXISTS stock (name TEXT PRIMARY KEY, version INTEGER NOT NULL, data TEXT NOT NULL)')
    except sqlite3.Error:
        db.close()
        raise
    return db


class Store:
    def __init__(self, path):
        self.path = path
        self.shared = False

    @classmethod
    def rehearsal(cls):
        store = cls(f'file:rehearsal-{uuid4().hex}?mode=memory&cache=shared')
        store.shared = True
        return store

    def connection(self):
        return connect(self.path, self.shared)

    def open(self, name, factory):
        row = factory()
        with closing(self.connection()) as db, db:
            try:
                db.execute('INSERT INTO stock VALUES (?,0,?)', (name, json.dumps(row,sort_keys=True)))
            except sqlite3.IntegrityError as exc:
                raise ValueError('stock already exists') from exc
        return row['stock']

    def command(self, name, transform, write):
        with closing(self.connection()) as db, db:
            if write:
                db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT version,data FROM stock WHERE name=?',(name,)).fetchone()
            if row is None:
                raise Absent('unknown stock')
            version, raw = row
            record = json.loads(raw)
            result = transform(record)
            if write:
                staged = json.dumps(record, sort_keys=True)
                if staged != raw:
                    db.execute('UPDATE stock SET version=?,data=? WHERE name=?',(version+1,staged,name))
            return result

    def series(self):
        with closing(self.connection()) as db:
            return [{'stock': name, 'version': version}
                    for name,version in db.execute('SELECT name,version FROM stock ORDER BY name')]
