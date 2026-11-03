"""SQLite database lifecycle. Database scope is not authentication or access control."""
import hashlib
import os
from pathlib import Path
import sqlite3
from uuid import UUID
from .schema import migration_sql


def _connect(path):
    conn=sqlite3.connect(str(path),timeout=5,isolation_level=None)
    conn.row_factory=sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    if conn.execute('PRAGMA foreign_keys').fetchone()[0]!=1:
        conn.close(); raise RuntimeError('SQLite foreign keys are disabled')
    return conn


def migrate(conn):
    sql=migration_sql(); digest=hashlib.sha256(sql.encode()).hexdigest()
    conn.execute('CREATE TABLE IF NOT EXISTS schema_migration(version INTEGER PRIMARY KEY, checksum TEXT NOT NULL, applied_at TEXT NOT NULL)')
    rows=conn.execute('SELECT version,checksum FROM schema_migration').fetchall()
    if rows:
        if len(rows)!=1 or rows[0]['version']!=1 or rows[0]['checksum']!=digest: raise RuntimeError('Unknown or changed schema migration')
        return
    try:
        conn.executescript('BEGIN IMMEDIATE;\n'+sql+f"\nINSERT INTO schema_migration VALUES(1,'{digest}',strftime('%Y-%m-%dT%H:%M:%fZ','now'));\nCOMMIT;")
    except Exception:
        if conn.in_transaction: conn.rollback()
        raise


def initialize(path,org_id,name):
    if not name.strip(): raise ValueError('org_id and name required')
    try:
        if str(UUID(org_id,version=4))!=org_id: raise ValueError()
    except (ValueError,TypeError,AttributeError): raise ValueError('org_id must be a canonical UUIDv4')
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600); os.close(fd)
    conn=_connect(path)
    try:
        migrate(conn)
        conn.execute('BEGIN IMMEDIATE')
        conn.execute('INSERT INTO organization(org_id,name) VALUES(?,?)',(org_id,name))
        conn.commit()
    except Exception:
        if conn.in_transaction: conn.rollback()
        conn.close(); raise
    return conn


def open_db(path,org_id):
    path=Path(path)
    if not path.is_file(): raise FileNotFoundError(path)
    conn=_connect(path)
    try:
        row=conn.execute('SELECT org_id FROM organization WHERE singleton=1').fetchone()
        if row is None or row['org_id']!=org_id: raise ValueError('Database organization mismatch')
        migrate(conn)
        return conn
    except Exception:
        conn.close(); raise


def backup(conn,destination):
    if conn.in_transaction: raise ValueError('Cannot back up an active write transaction')
    destination=Path(destination); destination.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600); os.close(fd)
    target=_connect(destination)
    try:
        conn.backup(target)
        if target.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or target.execute('PRAGMA foreign_key_check').fetchall(): raise RuntimeError('Backup integrity failed')
    finally: target.close()
    return destination


def restore(backup_path,destination,org_id):
    source=open_db(backup_path,org_id)
    try: return backup(source,destination)
    finally: source.close()
