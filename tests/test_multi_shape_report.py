import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock
from multi_shape_report import inspect_rows,check,ALTERNATIVES
from engine import SHAPE

def row(status="AVAILABLE",count=1,shape=SHAPE,cpu=1,ram=6):
    return NS(instance_shape=shape,instance_shape_config=NS(ocpus=cpu,memory_in_gbs=ram) if cpu is not None else None,availability_status=status,available_count=count)

class AlternativeTests(unittest.TestCase):
    def test_available(self):self.assertEqual(inspect_rows([row()],SHAPE,1,6),"AVAILABLE")
    def test_empty(self):self.assertEqual(inspect_rows([],SHAPE,1,6),"UNVERIFIED_EMPTY")
    def test_no_slot(self):self.assertEqual(inspect_rows([row("OUT_OF_HOST_CAPACITY",0)],SHAPE,1,6),"OUT_OF_HOST_CAPACITY")
    def test_wrong_shape(self):self.assertEqual(inspect_rows([row(shape="OTHER")],SHAPE,1,6),"UNVERIFIED_SCOPE")
    def test_wrong_cpu(self):self.assertEqual(inspect_rows([row(cpu=2)],SHAPE,1,6),"UNVERIFIED_SCOPE")
    def test_wrong_ram(self):self.assertEqual(inspect_rows([row(ram=12)],SHAPE,1,6),"UNVERIFIED_SCOPE")
    def test_unknown_status(self):self.assertEqual(inspect_rows([row("UNKNOWN")],SHAPE,1,6),"UNVERIFIED_STATUS")
    def test_invalid_count(self):self.assertEqual(inspect_rows([row(count=True)],SHAPE,1,6),"UNVERIFIED_COUNT")
    def test_conflict(self):self.assertEqual(inspect_rows([row(count=0)],SHAPE,1,6),"UNVERIFIED_CONFLICT")
    def test_conflict_full(self):self.assertEqual(inspect_rows([row("OUT_OF_HOST_CAPACITY",1)],SHAPE,1,6),"UNVERIFIED_CONFLICT")
    def test_fixed_shape(self):self.assertEqual(inspect_rows([row(shape="VM.Standard.E2.1.Micro",cpu=None,ram=None)],"VM.Standard.E2.1.Micro",None,None),"AVAILABLE")
    def test_fixed_shape_config(self):self.assertEqual(inspect_rows([row(shape="VM.Standard.E2.1.Micro",cpu=1,ram=1)],"VM.Standard.E2.1.Micro",None,None),"AVAILABLE")
    def test_wrong_fixed_config(self):self.assertEqual(inspect_rows([row(shape="VM.Standard.E2.1.Micro")],"VM.Standard.E2.1.Micro",None,None),"UNVERIFIED_SCOPE")
    def test_mixed_domains(self):self.assertEqual(inspect_rows([row("OUT_OF_HOST_CAPACITY",0),row()],SHAPE,1,6),"AVAILABLE")
    def test_unknown_domain_blocks(self):self.assertEqual(inspect_rows([row(),row("UNKNOWN")],SHAPE,1,6),"UNVERIFIED_STATUS")
    def test_request_report_only(self):
        c=Mock(); c.ad="AD"; c.root="fixture"; c.compute.create_compute_capacity_report.return_value=NS(status=200,data=NS(availability_domain="AD",shape_availabilities=[row()]))
        self.assertEqual(check(c,SHAPE,1,6),"AVAILABLE")
        c.compute.create_compute_capacity_report.assert_called_once()
        c.compute.launch_instance.assert_not_called()
        c.rm.create_job.assert_not_called()
    def test_fixed_request_omits_flex_config(self):
        c=Mock();c.ad="AD";c.compute.create_compute_capacity_report.return_value=NS(status=200,data=NS(availability_domain="AD",shape_availabilities=[row(shape="VM.Standard.E2.1.Micro",cpu=None,ram=None)]))
        self.assertEqual(check(c,"VM.Standard.E2.1.Micro",None,None),"AVAILABLE")
        c.oci.core.models.CreateCapacityReportShapeAvailabilityDetails.assert_called_once_with(instance_shape="VM.Standard.E2.1.Micro")
    def test_ad_mismatch(self):
        c=Mock();c.ad="AD";c.compute.create_compute_capacity_report.return_value=NS(status=200,data=NS(availability_domain="OTHER"))
        self.assertEqual(check(c,SHAPE,1,6),"UNVERIFIED_RESPONSE")
