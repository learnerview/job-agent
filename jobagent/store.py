import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .company import Company, company_key
from .job import Job
from .profile import normalize_profile

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    key TEXT PRIMARY KEY, source TEXT NOT NULL, external_id TEXT NOT NULL,
    title TEXT NOT NULL, company TEXT NOT NULL, location TEXT NOT NULL,
    url TEXT NOT NULL, posted_at TEXT NOT NULL, description TEXT NOT NULL,
    tags TEXT NOT NULL, salary_min REAL, salary_max REAL, remote INTEGER NOT NULL,
    fetched_at TEXT NOT NULL, first_seen_at TEXT NOT NULL DEFAULT '',
    last_seen_at TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'open',
    repost_count INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_jobs_fetched ON jobs(fetched_at);
CREATE TABLE IF NOT EXISTS applications (
    job_key TEXT PRIMARY KEY, status TEXT NOT NULL, tailored_tex TEXT NOT NULL,
    cover_letter TEXT NOT NULL, autofill_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS candidate_profile (
    id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rag_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, chunk TEXT NOT NULL, vector BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS outreach (
    id INTEGER PRIMARY KEY AUTOINCREMENT, job_key TEXT NOT NULL, company TEXT NOT NULL,
    job_title TEXT NOT NULL, job_url TEXT NOT NULL, contact_email TEXT NOT NULL,
    contact_name TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL, reply_to TEXT NOT NULL,
    contact_source TEXT NOT NULL DEFAULT '', contact_notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL, error TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL, sent_at TEXT, UNIQUE(job_key, contact_email)
);
CREATE INDEX IF NOT EXISTS idx_outreach_status ON outreach(status);
CREATE TABLE IF NOT EXISTS companies (
    key TEXT PRIMARY KEY, name TEXT NOT NULL, website TEXT NOT NULL DEFAULT '',
    careers_url TEXT NOT NULL DEFAULT '', city TEXT NOT NULL DEFAULT '',
    state TEXT NOT NULL DEFAULT '', country TEXT NOT NULL DEFAULT 'India',
    ats TEXT NOT NULL DEFAULT '', ats_token TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_companies_city ON companies(city);
CREATE TABLE IF NOT EXISTS company_sends (
    key TEXT PRIMARY KEY, name TEXT NOT NULL, contact_email TEXT NOT NULL,
    first_sent_at TEXT NOT NULL, last_sent_at TEXT NOT NULL, send_count INTEGER NOT NULL DEFAULT 1
);
"""

JOB_FIELDS = ("source, external_id, title, company, location, url, posted_at, description, "
              "tags, salary_min, salary_max, remote, first_seen_at, last_seen_at, status, repost_count")


class JobStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(SCHEMA)
            self._migrate_jobs(connection)
        self._backfill_company_sends()

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=30)
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _migrate_jobs(connection):
        columns = {row[1] for row in connection.execute("PRAGMA table_info(jobs)")}
        additions = {
            "first_seen_at": "TEXT NOT NULL DEFAULT ''",
            "last_seen_at": "TEXT NOT NULL DEFAULT ''",
            "status": "TEXT NOT NULL DEFAULT 'open'",
            "repost_count": "INTEGER NOT NULL DEFAULT 0",
        }
        for name, definition in additions.items():
            if name not in columns:
                connection.execute(f"ALTER TABLE jobs ADD COLUMN {name} {definition}")
        connection.execute(
            "UPDATE jobs SET first_seen_at = COALESCE(NULLIF(first_seen_at, ''), fetched_at), "
            "last_seen_at = COALESCE(NULLIF(last_seen_at, ''), fetched_at)"
        )
        connection.execute("CREATE INDEX IF NOT EXISTS idx_jobs_last_seen ON jobs(last_seen_at)")

    def save_jobs(self, jobs):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connect() as connection:
            connection.executemany(
                "INSERT INTO jobs (key, source, external_id, title, company, location, url, posted_at, "
                "description, tags, salary_min, salary_max, remote, fetched_at, first_seen_at, "
                "last_seen_at, status, repost_count) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET source=excluded.source, "
                "external_id=excluded.external_id, title=excluded.title, company=excluded.company, "
                "location=excluded.location, url=excluded.url, posted_at=excluded.posted_at, "
                "description=excluded.description, tags=excluded.tags, salary_min=excluded.salary_min, "
                "salary_max=excluded.salary_max, remote=excluded.remote, fetched_at=excluded.fetched_at, "
                "last_seen_at=excluded.last_seen_at, "
                "first_seen_at=CASE WHEN jobs.first_seen_at = '' THEN excluded.first_seen_at "
                "ELSE jobs.first_seen_at END, "
                "status=CASE WHEN jobs.status = 'closed' THEN 'open' ELSE jobs.status END, "
                "repost_count=jobs.repost_count + CASE WHEN jobs.posted_at != '' "
                "AND excluded.posted_at != '' AND jobs.posted_at != excluded.posted_at THEN 1 ELSE 0 END",
                [(job.key, job.source, job.external_id, job.title, job.company, job.location,
                  job.url, job.posted_at, job.description, ",".join(job.tags), job.salary_min,
                  job.salary_max, int(job.remote), now, now, now, "open", 0) for job in jobs],
            )
        return len(jobs)

    def all_jobs(self):
        with self.connect() as connection:
            rows = connection.execute(
                f"SELECT {JOB_FIELDS} FROM jobs ORDER BY last_seen_at DESC, fetched_at DESC"
            ).fetchall()
        return [self._job_row(row) for row in rows]

    def find_job(self, key):
        with self.connect() as connection:
            row = connection.execute(
                f"SELECT {JOB_FIELDS} FROM jobs WHERE key = ?", (key,)
            ).fetchone()
        return self._job_row(row) if row else None

    def count(self):
        with self.connect() as connection:
            return connection.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]

    def sources(self):
        with self.connect() as connection:
            return [row[0] for row in connection.execute("SELECT DISTINCT source FROM jobs ORDER BY source")]

    def save_profile(self, data):
        normalized = normalize_profile(data)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connect() as connection:
            connection.execute("INSERT OR REPLACE INTO candidate_profile VALUES (1, ?, ?)",
                               (json.dumps(normalized), now))
        return normalized

    def load_profile(self):
        with self.connect() as connection:
            row = connection.execute("SELECT data FROM candidate_profile WHERE id = 1").fetchone()
        return normalize_profile(json.loads(row[0])) if row else None

    def save_documents(self, documents):
        with self.connect() as connection:
            connection.executemany("INSERT INTO rag_documents (source, chunk, vector) VALUES (?,?,?)", documents)

    def replace_documents(self, source, documents):
        with self.connect() as connection:
            connection.execute("DELETE FROM rag_documents WHERE source = ?", (source,))
            connection.executemany("INSERT INTO rag_documents (source, chunk, vector) VALUES (?,?,?)",
                                   documents)

    def clear_documents(self):
        with self.connect() as connection:
            connection.execute("DELETE FROM rag_documents")

    def all_documents(self):
        with self.connect() as connection:
            return connection.execute("SELECT source, chunk, vector FROM rag_documents").fetchall()

    def save_application(self, key, tailored_tex, cover_letter, autofill_mapping, status="ready"):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO applications VALUES (?,?,?,?,?,?)",
                (key, status, tailored_tex, cover_letter, json.dumps(autofill_mapping), now),
            )

    def applications(self):
        with self.connect() as connection:
            rows = connection.execute("SELECT * FROM applications ORDER BY created_at DESC").fetchall()
        return [{"job_key": row[0], "status": row[1], "tailored_tex": row[2], "cover_letter": row[3],
                 "autofill": json.loads(row[4]), "created_at": row[5]} for row in rows]

    def update_application_status(self, job_key, status):
        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE applications SET status = ? WHERE job_key = ?", (status, job_key)
            )
            if cursor.rowcount == 0:
                return None
        return {"job_key": job_key, "status": status}

    def save_outreach(self, draft, status="draft"):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        values = (draft["company"], draft["job_title"], draft["job_url"], draft["contact_email"],
                  draft["contact_name"], draft["subject"], draft["body"], draft.get("reply_to", ""),
                  draft.get("contact_source", ""), draft.get("contact_notes", ""), status, now)
        with self.connect() as connection:
            row = connection.execute(
                "SELECT id, status FROM outreach WHERE job_key = ? AND contact_email = ?",
                (draft["job_key"], draft["contact_email"]),
            ).fetchone()
            if row:
                if row[1] == "sent":
                    return row[0], False
                connection.execute(
                    "UPDATE outreach SET company=?, job_title=?, job_url=?, contact_name=?, subject=?, "
                    "body=?, reply_to=?, contact_source=?, contact_notes=?, status=?, error='', "
                    "updated_at=?, sent_at=NULL WHERE id=?",
                    (draft["company"], draft["job_title"], draft["job_url"], draft["contact_name"],
                     draft["subject"], draft["body"], draft.get("reply_to", ""),
                     draft.get("contact_source", ""), draft.get("contact_notes", ""), status, now, row[0]),
                )
                return row[0], False
            cursor = connection.execute(
                "INSERT INTO outreach (company, job_title, job_url, contact_email, contact_name, "
                "subject, body, reply_to, contact_source, contact_notes, status, updated_at, "
                "job_key, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (*values, draft["job_key"], now),
            )
            return cursor.lastrowid, True

    def outreach_entries(self, status=None, limit=100):
        query = "SELECT * FROM outreach"
        params = []
        if status:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC, id DESC LIMIT ?"
        params.append(limit)
        with self.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [self._outreach_row(row) for row in rows]

    def find_outreach(self, outreach_id):
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM outreach WHERE id = ?", (outreach_id,)).fetchone()
        return self._outreach_row(row) if row else None

    def mark_outreach_sent(self, outreach_id):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connect() as connection:
            row = connection.execute(
                "SELECT company, contact_email FROM outreach WHERE id = ?", (outreach_id,)
            ).fetchone()
            connection.execute(
                "UPDATE outreach SET status='sent', error='', updated_at=?, sent_at=? WHERE id=?",
                (now, now, outreach_id),
            )
        if row:
            self.record_company_send(row[0], row[1])

    def mark_outreach_failed(self, outreach_id, error):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connect() as connection:
            connection.execute(
                "UPDATE outreach SET status='failed', error=?, updated_at=? WHERE id=?",
                (str(error)[:1000], now, outreach_id),
            )

    def mark_outreach_skipped(self, outreach_id, reason):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connect() as connection:
            connection.execute(
                "UPDATE outreach SET status='skipped', error=?, updated_at=? WHERE id=?",
                (str(reason)[:1000], now, outreach_id),
            )

    def outreach_count(self, status=None):
        query = "SELECT COUNT(*) FROM outreach"
        params = []
        if status:
            query += " WHERE status = ?"
            params.append(status)
        with self.connect() as connection:
            return connection.execute(query, params).fetchone()[0]

    def save_companies(self, companies):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rows = [(company.key, company.name, company.website, company.careers_url, company.city,
                 company.state, company.country, company.ats, company.ats_token, company.source,
                 company.notes, ",".join(company.tags), now, now) for company in companies if company.name]
        with self.connect() as connection:
            connection.executemany(
                "INSERT INTO companies (key, name, website, careers_url, city, state, country, ats, "
                "ats_token, source, notes, tags, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET name=excluded.name, "
                "website=COALESCE(NULLIF(excluded.website,''), companies.website), "
                "careers_url=COALESCE(NULLIF(excluded.careers_url,''), companies.careers_url), "
                "city=COALESCE(NULLIF(excluded.city,''), companies.city), "
                "state=COALESCE(NULLIF(excluded.state,''), companies.state), "
                "country=COALESCE(NULLIF(excluded.country,''), companies.country), "
                "ats=COALESCE(NULLIF(excluded.ats,''), companies.ats), "
                "ats_token=COALESCE(NULLIF(excluded.ats_token,''), companies.ats_token), "
                "source=COALESCE(NULLIF(excluded.source,''), companies.source), "
                "notes=COALESCE(NULLIF(excluded.notes,''), companies.notes), "
                "tags=COALESCE(NULLIF(excluded.tags,''), companies.tags), "
                "updated_at=excluded.updated_at",
                rows,
            )
        return len(rows)

    def all_companies(self, city="", limit=1000, source="", search="", prioritize_routes=False):
        query = "SELECT * FROM companies"
        clauses, params = [], []
        if city:
            clauses.append("lower(city) LIKE ?")
            params.append(f"%{city.lower()}%")
        if source:
            clauses.append("lower(source) = ?")
            params.append(source.lower())
        if search:
            clauses.append("(lower(name) LIKE ? OR lower(website) LIKE ? OR lower(notes) LIKE ?)")
            needle = f"%{search.lower()}%"
            params.extend([needle, needle, needle])
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        if prioritize_routes:
            query += (" ORDER BY CASE WHEN ats IS NOT NULL AND ats != '' THEN 0"
                      " WHEN careers_url IS NOT NULL AND careers_url != '' THEN 1 ELSE 2 END,"
                      " lower(city), lower(name) LIMIT ?")
        else:
            query += " ORDER BY lower(city), lower(name) LIMIT ?"
        params.append(limit)
        with self.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [self._company_row(row) for row in rows]

    def find_company(self, key):
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM companies WHERE key = ?", (key,)).fetchone()
        return self._company_row(row) if row else None

    def company_count(self):
        with self.connect() as connection:
            return connection.execute("SELECT COUNT(*) FROM companies").fetchone()[0]

    def company_already_contacted(self, company):
        key = company_key(company)
        with self.connect() as connection:
            row = connection.execute("SELECT 1 FROM company_sends WHERE key = ?", (key,)).fetchone()
        return bool(row)

    def record_company_send(self, company, contact_email):
        key = company_key(company)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO company_sends (key, name, contact_email, first_sent_at, last_sent_at, send_count) "
                "VALUES (?,?,?,?,?,1) ON CONFLICT(key) DO UPDATE SET name=excluded.name, "
                "contact_email=excluded.contact_email, last_sent_at=excluded.last_sent_at, "
                "send_count=company_sends.send_count + 1",
                (key, company, contact_email, now, now),
            )

    def company_sends(self, limit=1000):
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT key, name, contact_email, first_sent_at, last_sent_at, send_count "
                "FROM company_sends ORDER BY last_sent_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{"key": row[0], "name": row[1], "contact_email": row[2], "first_sent_at": row[3],
                 "last_sent_at": row[4], "send_count": row[5]} for row in rows]

    def _backfill_company_sends(self):
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT company, contact_email, MIN(sent_at), MAX(sent_at), COUNT(*) FROM outreach "
                "WHERE status='sent' AND sent_at IS NOT NULL GROUP BY lower(company)"
            ).fetchall()
        for company, email, first_sent, last_sent, count in rows:
            key = company_key(company)
            with self.connect() as connection:
                connection.execute(
                    "INSERT INTO company_sends (key, name, contact_email, first_sent_at, last_sent_at, send_count) "
                    "VALUES (?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET name=excluded.name, "
                    "contact_email=excluded.contact_email, "
                    "first_sent_at=CASE WHEN excluded.first_sent_at < company_sends.first_sent_at "
                    "THEN excluded.first_sent_at ELSE company_sends.first_sent_at END, "
                    "last_sent_at=CASE WHEN excluded.last_sent_at > company_sends.last_sent_at "
                    "THEN excluded.last_sent_at ELSE company_sends.last_sent_at END, "
                    "send_count=MAX(company_sends.send_count, excluded.send_count)",
                    (key, company, email, first_sent, last_sent, count),
                )

    @staticmethod
    def _job_row(row):
        return Job(row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7],
                   tuple(filter(None, row[8].split(","))), row[9], row[10], bool(row[11]),
                   row[12], row[13], row[14], int(row[15] or 0))

    @staticmethod
    def _company_row(row):
        if not row:
            return None
        return {"key": row[0], "name": row[1], "website": row[2], "careers_url": row[3],
                "city": row[4], "state": row[5], "country": row[6], "ats": row[7],
                "ats_token": row[8], "source": row[9], "notes": row[10],
                "tags": tuple(filter(None, row[11].split(","))), "created_at": row[12],
                "updated_at": row[13]}

    @staticmethod
    def _outreach_row(row):
        if not row:
            return None
        return {
            "id": row[0], "job_key": row[1], "company": row[2], "job_title": row[3],
            "job_url": row[4], "contact_email": row[5], "contact_name": row[6],
            "subject": row[7], "body": row[8], "reply_to": row[9],
            "contact_source": row[10], "contact_notes": row[11], "status": row[12],
            "error": row[13], "created_at": row[14], "updated_at": row[15],
            "sent_at": row[16],
        }
