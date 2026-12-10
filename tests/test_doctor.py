from support import ROOT, Base

class Doctor(Base):
    def test_doctor_ok(self):
        out = self.cr("doctor", cwd=ROOT).stdout
        self.assertIn("  OK", out)
