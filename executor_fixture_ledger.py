"""Durable SQLite ledger for synthetic Executor v0.2 integration tests only.

No live reservation, credentials, OCI adapter, retry, provisioning or authority.
Use a new temporary directory named executor-fixture-*; never point at an
operational database. A hash detects corruption, not malicious tampering.
"""
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
import json
import os
import re
import sqlite3

from executor_replay import Replay, TERMINAL, fingerprint, start, transition

APP_ID = 0x45584632
VERSION = 2
STATES = TERMINAL | {"FIXTURE_RESERVED"}
HEX = re.compile(r"[0-9a-f]{64}")
FIXTURE_ID = re.compile(r"fixture-[a-z0-9-]{1,48}")

class LedgerError(RuntimeError):
    pass

def need(ok, reason):
    if not ok:
        raise LedgerError(reason)

def path_check(path, exists):
    p = Path(path)
    need(p.name == "fixture.sqlite3" and
         re.fullmatch(r"executor-fixture-[a-zA-Z0-9_-]+", p.parent.name) and
         p.parent.is_dir() and not p.parent.is_symlink() and not p.is_symlink(),
         "FIXTURE_PATH_REQUIRED")
    if exists:
        need(p.is_file(), "FIXTURE_DB_MISSING")
    return p

def valid_replay(x):
    need(type(x) is Replay and isinstance(x.fixture_id, str) and
         FIXTURE_ID.fullmatch(x.fixture_id) and
         isinstance(x.request_digest, str) and HEX.fullmatch(x.request_digest) and
         isinstance(x.review_digest, str) and HEX.fullmatch(x.review_digest) and
         isinstance(x.approval_digest, str) and HEX.fullmatch(x.approval_digest) and
         isinstance(x.state, str) and
         x.state in STATES and x.live_authority is False and
         type(x.actual_submits) is int and x.actual_submits == 0 and
         type(x.fixture_events) is int and x.fixture_events in (0, 1),
         "INVALID_FIXTURE_STATE")
    need((x.fixture_events == 0 and x.event_digest == "") or
         (x.fixture_events == 1 and isinstance(x.event_digest, str) and HEX.fullmatch(x.event_digest)),
         "INVALID_EVENT_DIGEST")
    need(x.state != "FIXTURE_RESERVED" or x.fixture_events == 0, "INVALID_RESERVED_STATE")
    need(x.state in ("FIXTURE_RESERVED", "CONFLICT_HOLD") or x.fixture_events == 1,
         "INVALID_TERMINAL_STATE")
    return x

def encode(state):
    valid_replay(state)
    body = asdict(state)
    return json.dumps(body, sort_keys=True, separators=(",", ":")), fingerprint(body)

def decode(row):
    fid, digest, approval_digest, body, checksum = row
    try:
        raw = json.loads(body)
        need(fingerprint(raw) == checksum, "CORRUPT_FIXTURE_CHECKSUM")
        need(type(raw) is dict and raw.get("live_authority") is False and
             type(raw.get("actual_submits")) is int and raw["actual_submits"] == 0,
             "CORRUPT_FIXTURE_AUTHORITY")
        del raw["live_authority"], raw["actual_submits"]
        x = valid_replay(Replay(**raw))
        need((x.fixture_id, x.request_digest, x.approval_digest) ==
             (fid, digest, approval_digest), "CORRUPT_FIXTURE_BINDING")
        return x
    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        raise LedgerError("CORRUPT_FIXTURE_RECORD") from exc

class FixtureLedger:
    def __init__(self, path):
        self.path = path_check(path, True)

    @classmethod
    def create(cls, path):
        p = path_check(path, False)
        # Exclusive creation; never truncate, replace or reset an existing ledger.
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        c = sqlite3.connect(p, timeout=5, isolation_level=None)
        try:
            c.execute("PRAGMA journal_mode=DELETE")
            c.execute("PRAGMA synchronous=FULL")
            c.execute("BEGIN IMMEDIATE")
            c.execute("PRAGMA application_id=" + str(APP_ID))
            c.execute("PRAGMA user_version=" + str(VERSION))
            c.execute("CREATE TABLE fixture_records (fixture_id TEXT PRIMARY KEY, "
                      "request_digest TEXT NOT NULL UNIQUE, approval_digest TEXT NOT NULL UNIQUE, body TEXT NOT NULL, "
                      "checksum TEXT NOT NULL)")
            c.commit()
        finally:
            c.close()
        return cls(p)

    @contextmanager
    def transaction(self):
        p = path_check(self.path, True)
        # mode=rw forbids silently recreating a missing file.
        c = sqlite3.connect(p.resolve().as_uri()+"?mode=rw", uri=True,
                            timeout=5, isolation_level=None)
        try:
            need(c.execute("PRAGMA application_id").fetchone()[0] == APP_ID and
                 c.execute("PRAGMA user_version").fetchone()[0] == VERSION,
                 "FIXTURE_SCHEMA_REQUIRED")
            c.execute("PRAGMA synchronous=FULL")
            c.execute("BEGIN IMMEDIATE")
            need(c.execute("PRAGMA integrity_check(1)").fetchone()[0] == "ok",
                 "FIXTURE_DB_INTEGRITY")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    @staticmethod
    def lookup(c, fid):
        row = c.execute("SELECT fixture_id,request_digest,approval_digest,body,checksum "
                        "FROM fixture_records WHERE fixture_id=?", (fid,)).fetchone()
        return decode(row) if row else None

    def read(self, fixture_id):
        with self.transaction() as c:
            return self.lookup(c, fixture_id)

    def reserve(self, fixture_id, request, *, reviewed_stack, reviewed_sha, now):
        new, status = start(fixture_id, request, reviewed_stack=reviewed_stack,
                            reviewed_sha=reviewed_sha, now=now)
        if new is None:
            return None, status
        with self.transaction() as c:
            prior = self.lookup(c, new.fixture_id)
            if prior:
                # Neither a retry nor a new lease is granted on reopen.
                if prior.request_digest == new.request_digest and prior.review_digest == new.review_digest:
                    return prior, "EXISTING_FIXTURE_HOLD"
                from dataclasses import replace
                conflict = replace(prior, state="CONFLICT_HOLD")
                body, checksum = encode(conflict)
                c.execute("UPDATE fixture_records SET body=?,checksum=? WHERE fixture_id=?",
                          (body, checksum, prior.fixture_id))
                return conflict, "FIXTURE_ID_CONFLICT"
            row = c.execute("SELECT fixture_id,request_digest,approval_digest,body,checksum "
                            "FROM fixture_records WHERE request_digest=?",
                            (new.request_digest,)).fetchone()
            if row:
                return decode(row), "DUPLICATE_REQUEST_HOLD"
            row = c.execute("SELECT fixture_id,request_digest,approval_digest,body,checksum "
                            "FROM fixture_records WHERE approval_digest=?",
                            (new.approval_digest,)).fetchone()
            if row:
                return decode(row), "APPROVAL_ALREADY_RESERVED_HOLD"
            body, checksum = encode(new)
            c.execute("INSERT INTO fixture_records VALUES (?,?,?,?,?)",
                      (new.fixture_id, new.request_digest, new.approval_digest, body, checksum))
            return new, "FIXTURE_RESERVED"

    def record(self, fixture_id, event):
        with self.transaction() as c:
            prior = self.lookup(c, fixture_id)
            if prior is None:
                return None, "NO_FIXTURE_RESERVATION"
            new, status = transition(prior, event)
            if new != prior:
                body, checksum = encode(new)
                c.execute("UPDATE fixture_records SET body=?,checksum=? WHERE fixture_id=?",
                          (body, checksum, fixture_id))
            return new, status
