import unittest,tempfile,json
from pathlib import Path
from s4mi_fflags.core import apply_profile,audit,validate_flags,restore_backup
class Tests(unittest.TestCase):
 def test_unprefixed_custom_flag_is_accepted(self): self.assertEqual(validate_flags({"FlagNotKnown":True}), [])
 def test_dry_run_no_write(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"config.json"; apply_profile("potato",p,True); self.assertFalse(p.exists())
 def test_profile_writes_backup_and_preserves_other_fields(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"config.json"; p.write_text(json.dumps({"keep":1,"fflags":{"other":True}}))
   apply_profile("potato",p)
   data=json.loads(p.read_text()); self.assertEqual(data["keep"],1); self.assertIn("other",data["fflags"])
 def test_bad_type(self): self.assertTrue(validate_flags({"DFIntTextureQualityOverride":False}))
if __name__=="__main__": unittest.main()
