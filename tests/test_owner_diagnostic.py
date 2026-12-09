import unittest
from unittest.mock import patch
from owner_diagnostic import cli,summary,DiagnosticBlocked
class OwnerDiagnosticTests(unittest.TestCase):
    def test_write_denied(self):
        with patch('owner_diagnostic.subprocess.run') as r:
            with self.assertRaises(DiagnosticBlocked): cli('job','create-apply-job')
            r.assert_not_called()
    def test_bad_count(self):
        with self.assertRaises(DiagnosticBlocked): summary({'resource_changes':[]})
    def test_sanitized(self):
        facts=summary({'resource_changes':[{'address':'oci_core_instance.generated_oci_core_instance','mode':'managed','type':'oci_core_instance','change':{'actions':['create'],'before':None,'after':{'display_name':'ai-runtime-01','shape':'VM.Standard.A1.Flex','source_details':[{'source_id':'DO_NOT_PRINT','boot_volume_size_in_gbs':'50','boot_volume_vpus_per_gb':'10'}]}}}]})
        self.assertEqual(facts['boot_gb'],50)
        self.assertNotIn('DO_NOT_PRINT',str(facts))
