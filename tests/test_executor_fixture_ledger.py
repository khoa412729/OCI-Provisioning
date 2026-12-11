"""Actual SQLite transaction/concurrency tests; all operation data synthetic."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest

from executor_fixture_ledger import FixtureLedger, LedgerError
from executor_replay import LABEL
from test_executor_candidate import fixture, STACK, SHA, NOW

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="executor-fixture-")
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"fixture.sqlite3"
        self.ledger = FixtureLedger.create(self.path)

    def reserve(self, fid="fixture-one", req=None, ledger=None):
        return (ledger or self.ledger).reserve(fid, fixture() if req is None else req,
                      reviewed_stack=STACK, reviewed_sha=SHA, now=NOW)

    @staticmethod
    def event(s, outcome="SUCCESS"):
        return dict(classification=LABEL, fixture_id=s.fixture_id,
                    request_digest=s.request_digest, review_digest=s.review_digest,
                    outcome=outcome)

    def check_no_authority(self,s):
        self.assertFalse(s.live_authority)
        self.assertEqual(s.actual_submits,0)

    def test_exclusive_creation(self):
        with self.assertRaises(FileExistsError):
            FixtureLedger.create(self.path)
        self.assertIsNone(self.ledger.read("fixture-one"))

    def test_path_guard(self):
        with self.assertRaises(LedgerError):
            FixtureLedger.create(self.path.with_name("production.sqlite3"))

    def test_missing_ledger_no_recreate(self):
        with self.assertRaises(LedgerError):
            FixtureLedger(self.path.parent/"missing"/"fixture.sqlite3")

    def test_reopen_reserved_holds(self):
        a,status=self.reserve()
        self.assertEqual(status,"FIXTURE_RESERVED")
        b,status=self.reserve(ledger=FixtureLedger(self.path))
        self.assertEqual(status,"EXISTING_FIXTURE_HOLD")
        self.assertEqual(a,b);self.check_no_authority(b)

    def test_same_request_other_id(self):
        a,_=self.reserve()
        b,status=self.reserve("fixture-other")
        self.assertEqual(status,"DUPLICATE_REQUEST_HOLD")
        self.assertEqual(a,b);self.assertIsNone(self.ledger.read("fixture-other"))

    def test_changed_request_conflict(self):
        a,_=self.reserve();x=fixture();x["limits"]["storage"]=(0,199)
        b,status=self.reserve(req=x)
        self.assertEqual(status,"FIXTURE_ID_CONFLICT")
        self.assertEqual(b.state,"CONFLICT_HOLD")
        self.assertEqual(b.request_digest,a.request_digest)
        self.assertEqual(FixtureLedger(self.path).read("fixture-one"),b)

    def test_concurrent_same_reservation(self):
        barrier=threading.Barrier(8)
        def worker(i):
            barrier.wait(timeout=10)
            return self.reserve(ledger=FixtureLedger(self.path))[1]
        with ThreadPoolExecutor(max_workers=8) as ex:
            results=list(ex.map(worker, range(8)))
        self.assertEqual(results.count("FIXTURE_RESERVED"),1)
        self.assertEqual(results.count("EXISTING_FIXTURE_HOLD"),7)

    def test_concurrent_different_ids_same_request(self):
        barrier=threading.Barrier(8)
        def worker(i):
            barrier.wait(timeout=10)
            return self.reserve("fixture-"+str(i),ledger=FixtureLedger(self.path))[1]
        with ThreadPoolExecutor(max_workers=8) as ex:
            results=list(ex.map(worker, range(8)))
        self.assertEqual(results.count("FIXTURE_RESERVED"),1)
        self.assertEqual(results.count("DUPLICATE_REQUEST_HOLD"),7)

    def test_concurrent_receipt_no_duplicate_event(self):
        a,_=self.reserve();event=self.event(a);barrier=threading.Barrier(8)
        def worker(i):
            barrier.wait(timeout=10)
            return FixtureLedger(self.path).record(a.fixture_id,event)[1]
        with ThreadPoolExecutor(max_workers=8) as ex:
            results=list(ex.map(worker, range(8)))
        self.assertEqual(results.count("RECONCILED_FIXTURE"),1)
        self.assertEqual(results.count("DUPLICATE_FIXTURE_NOOP"),7)
        b=self.ledger.read(a.fixture_id)
        self.assertEqual(b.fixture_events,1);self.check_no_authority(b)

    def test_timeout_persisted_no_retry(self):
        a,_=self.reserve()
        b,status=self.ledger.record(a.fixture_id,self.event(a,"TIMEOUT"))
        self.assertEqual(status,"UNCERTAIN_HOLD")
        c,status=self.reserve(ledger=FixtureLedger(self.path))
        self.assertEqual(status,"EXISTING_FIXTURE_HOLD");self.assertEqual(b,c)
        d,status=self.ledger.record(a.fixture_id,self.event(a))
        self.assertEqual(status,"TERMINAL_CONFLICT")
        self.assertEqual(d.state,"CONFLICT_HOLD");self.check_no_authority(d)

    def test_denied_persisted(self):
        a,_=self.reserve()
        b,status=self.ledger.record(a.fixture_id,self.event(a,"DENIED"))
        self.assertEqual(status,"DENIED_HOLD")
        self.assertEqual(FixtureLedger(self.path).read(a.fixture_id),b)

    def test_receipt_missing_reservation(self):
        self.assertEqual(self.ledger.record("fixture-absent",{}),
                         (None,"NO_FIXTURE_RESERVATION"))

    def test_receipt_conflict_persisted(self):
        a,_=self.reserve()
        b,status=self.ledger.record(a.fixture_id,{**self.event(a),"review_digest":"wrong"})
        self.assertEqual(status,"RECEIPT_CONFLICT")
        self.assertEqual(FixtureLedger(self.path).read(a.fixture_id),b)

    def test_committed_event_survives_process_exit(self):
        a,_=self.reserve()
        script=("import json,os,sys; from executor_fixture_ledger import FixtureLedger;"
                "FixtureLedger(sys.argv[1]).record('fixture-one',json.loads(sys.argv[2]));"
                "os._exit(23)")
        p=subprocess.run([sys.executable,"-B","-c",script,str(self.path),json.dumps(self.event(a))],
                         timeout=15,capture_output=True)
        self.assertEqual(p.returncode,23,p.stderr.decode(errors="replace"))
        b=FixtureLedger(self.path).read(a.fixture_id)
        self.assertEqual(b.state,"RECONCILED_FIXTURE")
        self.assertEqual(self.ledger.record(a.fixture_id,self.event(a))[1],"DUPLICATE_FIXTURE_NOOP")

    def test_uncommitted_crash_rolls_back(self):
        a,_=self.reserve()
        script=("import os,sqlite3,sys; c=sqlite3.connect(sys.argv[1]);"
                "c.execute('BEGIN IMMEDIATE');"
                "c.execute(\"UPDATE fixture_records SET body='broken'\");os._exit(24)")
        p=subprocess.run([sys.executable,"-B","-c",script,str(self.path)],timeout=15,capture_output=True)
        self.assertEqual(p.returncode,24,p.stderr.decode(errors="replace"))
        self.assertEqual(FixtureLedger(self.path).read(a.fixture_id),a)
        self.assertEqual(self.reserve()[1],"EXISTING_FIXTURE_HOLD")

    def test_checksum_corruption_fail_closed(self):
        a,_=self.reserve()
        with sqlite3.connect(self.path) as c:
            c.execute("UPDATE fixture_records SET checksum='bad'")
        with self.assertRaises(LedgerError):
            self.ledger.read(a.fixture_id)

    def test_schema_guard(self):
        with sqlite3.connect(self.path) as c:
            c.execute("PRAGMA application_id=0")
        with self.assertRaises(LedgerError):
            self.ledger.read("fixture-one")

    def test_only_digests_and_fixture_state_stored(self):
        a,_=self.reserve()
        with sqlite3.connect(self.path) as c:
            row=c.execute("SELECT body FROM fixture_records").fetchone()[0]
        self.assertNotIn(STACK,row);self.assertNotIn(SHA,row)
        raw=json.loads(row)
        self.assertNotIn("approval",raw);self.assertNotIn("claims",raw)
        self.assertEqual(set(raw), {"fixture_id","request_digest","review_digest","approval_digest",
                                    "state","event_digest","fixture_events","live_authority","actual_submits"})
        self.assertRegex(raw["approval_digest"], r"^[0-9a-f]{64}$")
        self.check_no_authority(a)
