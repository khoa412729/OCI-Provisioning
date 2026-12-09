import unittest
from types import SimpleNamespace as N
from scope_audit import rule_facts, source_scalar

class SanitizedFactsTests(unittest.TestCase):
    def test_no_raw_cidr(self):
        r=N(source='192.0.2.0/24',source_type='CIDR_BLOCK',protocol='6',tcp_options=N(destination_port_range=N(min=22,max=22)),is_stateless=False)
        facts=rule_facts(r)
        self.assertEqual(facts['cidr_prefix'],{'version':4,'length':24})
        self.assertNotIn(r.source,str(facts))
    def test_scalar(self):
        self.assertEqual(source_scalar(' assign_public_ip = "true"\n','assign_public_ip'),{'literal':'true','quoted':True})
        self.assertIsNone(source_scalar('assign_public_ip = var.x','assign_public_ip'))
