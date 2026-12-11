import unittest
from types import SimpleNamespace as NS
from engine import Blocked
from usage_cost_guard import assess

def u(n=.0001, service='Telemetry', sku='B90926', unit='Million Datapoints'):
    return NS(computed_quantity=n, service=service, sku_part_number=sku, unit=unit)
def c(n=.0001, cost=0, service='Telemetry', sku='B90926', currency='SGD'):
    return NS(computed_quantity=n, computed_amount=cost, service=service, sku_part_number=sku, currency=currency)

class TestUsageCostGuard(unittest.TestCase):
    def test_empty(self): self.assertTrue(assess([],[])['reported_zero_cost'])
    def test_known_free(self): self.assertFalse(assess([u()],[c()])['apply_authorized'])
    def test_reporting_lag(self): self.assertTrue(assess([u()],[c()])['reporting_latency_unresolved'])
    def test_unknown_zero(self): self.assertTrue(assess([u(0,sku='other')],[c(0,sku='other')])['reported_zero_cost'])
    def test_split_totals(self): self.assertEqual(assess([u(.1),u(.2)],[c(.3)])['telemetry_million_datapoints'],'0.3')
    def test_local_cap(self): self.assertTrue(assess([u(1)],[c(1)])['reported_zero_cost'])
    def test_cap_exceeded(self):
        with self.assertRaises(Blocked): assess([u(1.00001)],[c(1.00001)])
    def test_positive_charge(self):
        with self.assertRaises(Blocked): assess([u()],[c(cost=.001)])
    def test_credit_not_net_zero(self):
        with self.assertRaises(Blocked): assess([u()],[c(cost=-1),c(cost=1)])
    def test_unknown_sku(self):
        with self.assertRaises(Blocked): assess([u(sku='other')],[c(sku='other')])
    def test_wrong_service(self):
        with self.assertRaises(Blocked): assess([u(service='Compute')],[c(service='Compute')])
    def test_wrong_unit(self):
        with self.assertRaises(Blocked): assess([u(unit='Datapoints')],[c()])
    def test_wrong_currency(self):
        with self.assertRaises(Blocked): assess([u()],[c(currency='USD')])
    def test_missing_cost_row(self):
        with self.assertRaises(Blocked): assess([u()],[])
    def test_cost_only(self):
        with self.assertRaises(Blocked): assess([],[c()])
    def test_quantity_mismatch(self):
        with self.assertRaises(Blocked): assess([u(.1)],[c(.2)])
    def test_negative_quantity(self):
        with self.assertRaises(Blocked): assess([u(-1)],[c(-1)])
    def test_nan(self):
        with self.assertRaises(Blocked): assess([u(float('nan'))],[c()])
    def test_null_cost(self):
        with self.assertRaises(Blocked): assess([u()],[c(cost=None)])
    def test_boolean_quantity(self):
        with self.assertRaises(Blocked): assess([u(True)],[c(1)])
    def test_unreviewed_cost_usage(self):
        with self.assertRaises(Blocked): assess([u()],[c(),c(.1,sku='other')])
    def test_no_billing_attestation(self):
        self.assertFalse(assess([u()],[c()])['billing_verified'])

if __name__ == '__main__': unittest.main()
