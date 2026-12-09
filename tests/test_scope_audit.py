import unittest
from types import SimpleNamespace as N
from engine import Blocked
from scope_audit import literal, ingress_class

class ScopeAuditTests(unittest.TestCase):
    def test_literal(self):
        self.assertEqual(literal('  subnet_id = "ocid1.subnet.example"\n','subnet_id'),'ocid1.subnet.example')
    def test_literal_ambiguous_or_expression(self):
        for s in ('subnet_id = var.subnet','subnet_id = "a"\nsubnet_id = "b"',''):
            with self.assertRaises(Blocked): literal(s,'subnet_id')
    def test_ingress(self):
        def rule(src, protocol='6', lo=22, hi=22):
            return N(source=src,source_type='CIDR_BLOCK',protocol=protocol,tcp_options=N(destination_port_range=N(min=lo,max=hi)))
        self.assertEqual(ingress_class(rule('192.0.2.1/32')),'SSH_HOST')
        self.assertEqual(ingress_class(rule('0.0.0.0/0')),'SSH_BROAD')
        self.assertEqual(ingress_class(rule('192.0.2.1/32',lo=22,hi=80)),'OTHER_REVIEW')
        self.assertEqual(ingress_class(rule('192.0.2.1/32',protocol='all')),'OTHER_REVIEW')
        self.assertEqual(ingress_class(rule('bad')),'OTHER_REVIEW')
