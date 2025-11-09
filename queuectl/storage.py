import sqlite3
from datetime import datetime
import json

class QueueDB:
    def __init__(self, db_path='queuectl.db'):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.execute('PRAGMA journal_mode=WAL')
        self.init_schema()

    def init_schema(self):
        self.conn.execute('''CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            command TEXT NOT NULL,
            state TEXT NOT NULL DEFAULT 'pending',
            attempts INTEGER DEFAULT 0,
            max_retries INTEGER NOT NULL DEFAULT 3,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            next_attempt_at DATETIME
        )''')
        self.conn.execute('''CREATE TABLE IF NOT EXISTS dlq (
            id TEXT PRIMARY KEY,
            command TEXT NOT NULL,
            attempts INTEGER NOT NULL,
            max_retries INTEGER NOT NULL,
            failed_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )''')
        self.conn.commit()

    def add_job(self, job):
        cur = self.conn.cursor()
        cur.execute('''INSERT OR REPLACE INTO jobs 
                       (id, command, state, attempts, max_retries, created_at, updated_at, next_attempt_at)
                       VALUES (?, ?, 'pending', 0, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, NULL)''',
                    (job['id'], job['command'], job['max_retries']))
        self.conn.commit()

    def get_next_job(self):
        cur = self.conn.cursor()
        now_str = datetime.now().isoformat()
        cur.execute('''SELECT id, command, state, attempts, max_retries, created_at, updated_at, next_attempt_at 
                       FROM jobs 
                       WHERE state IN ('pending', 'failed') 
                       AND (next_attempt_at IS NULL OR next_attempt_at <= ?) 
                       ORDER BY created_at ASC 
                       LIMIT 1''', (now_str,))
        row = cur.fetchone()
        if row:
            job_id = row[0]
            # Atomically lock by updating to processing
            cur.execute('UPDATE jobs SET state = "processing", updated_at = CURRENT_TIMESTAMP WHERE id = ?', (job_id,))
            self.conn.commit()
            # Re-fetch
            cur.execute('''SELECT id, command, state, attempts, max_retries, created_at, updated_at, next_attempt_at 
                           FROM jobs WHERE id = ?''', (job_id,))
            row = cur.fetchone()
            columns = ['id', 'command', 'state', 'attempts', 'max_retries', 'created_at', 'updated_at', 'next_attempt_at']
            return dict(zip(columns, row))
        return None

    def update_job_state(self, job_id, state, attempts=None, next_attempt_at=None):
        cur = self.conn.cursor()
        now_str = datetime.now().isoformat()
        params = [now_str, state, job_id]
        sql = 'UPDATE jobs SET updated_at = ?, state = ?'
        if attempts is not None:
            sql += ', attempts = ?'
            params.insert(2, attempts)
        if next_attempt_at:
            sql += ', next_attempt_at = ?'
            params.insert(-1, next_attempt_at)
        sql += ' WHERE id = ?'
        cur.execute(sql, params)
        self.conn.commit()
        return cur.rowcount > 0

    def move_to_dlq(self, job_id):
        cur = self.conn.cursor()
        cur.execute('SELECT command, attempts, max_retries FROM jobs WHERE id = ?', (job_id,))
        row = cur.fetchone()
        if row:
            cmd, att, maxr = row
            cur.execute('INSERT INTO dlq (id, command, attempts, max_retries) VALUES (?, ?, ?, ?)',
                        (job_id, cmd, att, maxr))
            cur.execute('DELETE FROM jobs WHERE id = ?', (job_id,))
            self.conn.commit()
            return True
        return False

    def get_dlq_job(self, job_id):
        cur = self.conn.cursor()
        cur.execute('SELECT id, command, attempts, max_retries, failed_at FROM dlq WHERE id = ?', (job_id,))
        row = cur.fetchone()
        if row:
            columns = ['id', 'command', 'attempts', 'max_retries', 'failed_at']
            return dict(zip(columns, row))
        return None

    def retry_dlq_job(self, job_id):
        dlq_job = self.get_dlq_job(job_id)
        if dlq_job:
            # Reset attempts and add back
            temp_job = {
                'id': job_id,
                'command': dlq_job['command'],
                'max_retries': dlq_job['max_retries']
            }
            self.add_job(temp_job)
            # Remove from DLQ
            cur = self.conn.cursor()
            cur.execute('DELETE FROM dlq WHERE id = ?', (job_id,))
            self.conn.commit()
            return True
        return False

    def list_jobs(self, state=None):
        cur = self.conn.cursor()
        if state:
            cur.execute('''SELECT id, command, state, attempts, max_retries, created_at, updated_at, next_attempt_at 
                           FROM jobs WHERE state = ? ORDER BY created_at DESC''', (state,))
        else:
            cur.execute('''SELECT id, command, state, attempts, max_retries, created_at, updated_at, next_attempt_at 
                           FROM jobs ORDER BY created_at DESC''')
        rows = cur.fetchall()
        columns = ['id', 'command', 'state', 'attempts', 'max_retries', 'created_at', 'updated_at', 'next_attempt_at']
        return [dict(zip(columns, row)) for row in rows]

    def list_dlq(self):
        cur = self.conn.cursor()
        cur.execute('SELECT id, command, attempts, max_retries, failed_at FROM dlq ORDER BY failed_at DESC')
        rows = cur.fetchall()
        columns = ['id', 'command', 'attempts', 'max_retries', 'failed_at']
        return [dict(zip(columns, row)) for row in rows]

    def get_status(self):
        cur = self.conn.cursor()
        states = ['pending', 'processing', 'completed', 'failed']
        stats = {}
        for s in states:
            cur.execute('SELECT COUNT(*) FROM jobs WHERE state = ?', (s,))
            stats[s] = cur.fetchone()[0]
        cur.execute('SELECT COUNT(*) FROM dlq')
        stats['dead'] = cur.fetchone()[0]
        return stats