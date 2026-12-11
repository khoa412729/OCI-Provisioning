"""Security review regressions; offline fixture records only."""
from dataclasses import replace
from datetime import timedelta, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json
import sqlite3
import tempfile
import unittest

from executor_candidate import Review, recovery_review
from executor_replay import Replay, start, fingerprint
from executor_fixture_ledger import FixtureLedger, LedgerError
from test_executor_candidate import fixture, STACK, SHA, NOW

class SecurityReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="executor-fixture-")
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"fixture.sqlite3"
        self.ledger=FixtureLedger.create(self.path)

    def reserve(self, fid="fixture-one", req=None):
        return self.ledger.reserve(fid, fixture() if req is None else req,
                          reviewed_stack=STACK, reviewed_sha=SHA, now=NOW)

    def test_review_authority_not_constructor_input(self):
        with self.assertRaises(TypeError):
            Review("a","b","c","d","e",live_authority=True)

    def test_replay_authority_not_constructor_input(self):
        with self.assertRaises(TypeError):
            Replay("fixture-one","a","b",actual_submits=1)

    def test_review_authority_not_replace_input(self):
        with self.assertRaises((ValueError, TypeError)):
            replace(Review("a","b","c","d","e"),live_authority=True)

    def test_strict_recovery_evidence(self):
        e=fixture()["recovery"]
        for name,value in (("target_matches","true"),("live_readback_verified",1),
                           ("audit_read_succeeded","false"),("audit_coverage_verified",1),
                           ("matching_write_count",-1),("matching_write_count",False)):
            with self.subTest(name=name):
                x=replace(e,**{"audit_coverage_verified":True, name:value})
                self.assertEqual(recovery_review(x),"UNKNOWN_HOLD")

    def test_wrong_recovery_shape(self):
        x=fixture();x["recovery"]={"receipt_status":"RESERVED"}
        s,status=start("fixture-one",x,reviewed_stack=STACK,reviewed_sha=SHA,now=NOW)
        self.assertIsNone(s)
        self.assertEqual(status,"BLOCKED_FIXTURE_SCOPE")

    def test_same_approval_changed_quota_holds(self):
        a,_=self.reserve();x=fixture();x["limits"]["storage"]=(0,199)
        b,status=self.reserve("fixture-other",x)
        self.assertEqual(status,"APPROVAL_ALREADY_RESERVED_HOLD")
        self.assertEqual(a,b)
        self.assertIsNone(self.ledger.read("fixture-other"))

    def test_approval_timezone_equivalence(self):
        a,_=self.reserve();x=fixture()
        from datetime import datetime
        x["approval"]["issued_at"]=datetime.fromisoformat(x["approval"]["issued_at"]).astimezone(timezone(timedelta(hours=7))).isoformat()
        b,status=self.reserve("fixture-other",x)
        self.assertEqual(status,"APPROVAL_ALREADY_RESERVED_HOLD")
        self.assertEqual(a,b)

    def test_simultaneous_approval_variants(self):
        def worker(i):
            x=fixture();x["limits"]["storage"]=(0,200-i)
            return self.reserve("fixture-"+str(i),x)[1]
        with ThreadPoolExecutor(max_workers=8) as ex:
            outcomes=list(ex.map(worker,range(8)))
        self.assertEqual(outcomes.count("FIXTURE_RESERVED"),1)
        self.assertEqual(outcomes.count("APPROVAL_ALREADY_RESERVED_HOLD"),7)

    def test_forged_authority_rejected_even_with_checksum(self):
        self.reserve()
        with sqlite3.connect(self.path) as c:
            raw=json.loads(c.execute("SELECT body FROM fixture_records").fetchone()[0])
            raw["live_authority"]=True
            c.execute("UPDATE fixture_records SET body=?,checksum=?",(json.dumps(raw),fingerprint(raw)))
        with self.assertRaises(LedgerError):
            self.ledger.read("fixture-one")

    def test_old_schema_not_migrated_or_reset(self):
        a,_=self.reserve()
        with sqlite3.connect(self.path) as c:
            c.execute("PRAGMA user_version=1")
        with self.assertRaises(LedgerError):
            self.ledger.read("fixture-one")
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT count(*) FROM fixture_records").fetchone()[0],1)
