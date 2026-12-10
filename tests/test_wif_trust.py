import unittest

from wif_trust import (AUDIENCE, ISSUER, JWKS, PROBE_SHA, DIAGNOSTIC_SHA, REPOSITORY,
                       REPOSITORY_ID, WORKFLOW, check_metadata,
                       expected_claims, inactive_candidate)


class WifTrustTests(unittest.TestCase):
    def setUp(self):
        # Synthetic fixture: never an accepted production SHA or client ID.
        self.sha = "1234567890abcdef1234567890abcdef12345678"
        self.client = "synthetic-test-client-0001"
        self.claims = {
            **expected_claims(self.sha), "iss": ISSUER,
            "repository": REPOSITORY, "repository_visibility": "private",
            "job_workflow_sha": self.sha,
        }

    def test_inactive_exact_candidate(self):
        out = inactive_candidate(self.claims, self.sha, self.client)
        self.assertIs(out["active"], False)
        self.assertEqual(out["publicKeyEndpoint"], JWKS)
        self.assertEqual(out["oauthClients"], [self.client])
        self.assertEqual(out["issuer"], ISSUER)
        self.assertEqual(out["subjectType"], "Resource")
        self.assertEqual(out["impersonatingResource"], "githubactions")
        self.assertEqual({r["name"]: r["value"] for r in out["claimValidations"]},
                         expected_claims(self.sha))
        self.assertEqual(len(out["claimValidations"]), 5)
        self.assertEqual(len(out["claimPropagations"]), 3)

    def test_wrong_audience(self):
        with self.assertRaises(ValueError):
            check_metadata(dict(self.claims, aud="wrong"), self.sha)

    def test_wrong_repo_id(self):
        with self.assertRaises(ValueError):
            check_metadata(dict(self.claims, repository_id="1490752591"), self.sha)

    def test_wrong_ref(self):
        with self.assertRaises(ValueError):
            check_metadata(dict(self.claims, ref="refs/heads/other"), self.sha)

    def test_manual_event_rejected(self):
        with self.assertRaises(ValueError):
            check_metadata(dict(self.claims, event_name="workflow_dispatch"), self.sha)

    def test_mutable_workflow_ref(self):
        with self.assertRaises(ValueError):
            check_metadata(dict(self.claims, job_workflow_ref=WORKFLOW+"@refs/heads/main"), self.sha)

    def test_wrong_workflow_sha(self):
        with self.assertRaises(ValueError):
            check_metadata(dict(self.claims, job_workflow_sha="b"*40), self.sha)

    def test_wrong_issuer(self):
        with self.assertRaises(ValueError):
            check_metadata(dict(self.claims, iss="https://example.org"), self.sha)

    def test_public_repo_rejected(self):
        with self.assertRaises(ValueError):
            check_metadata(dict(self.claims, repository_visibility="public"), self.sha)

    def test_wrong_repo_name(self):
        with self.assertRaises(ValueError):
            check_metadata(dict(self.claims, repository="khoa412729/OCI-Provisioning"), self.sha)

    def test_probe_and_placeholders_rejected(self):
        for pin in (PROBE_SHA, DIAGNOSTIC_SHA, "main", "0"*40, "", None):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                expected_claims(pin)

    def test_missing_claim(self):
        for key in self.claims:
            candidate = dict(self.claims)
            del candidate[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_metadata(candidate, self.sha)

    def test_placeholder_client(self):
        for client in ("", "<client-id>", "placeholder-client-id", None):
            with self.subTest(client=client), self.assertRaises(ValueError):
                inactive_candidate(self.claims, self.sha, client)


if __name__ == "__main__":
    unittest.main()
