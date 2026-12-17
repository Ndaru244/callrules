from support import ROOT, Base

class Doctor(Base):
    def test_doctor_ok(self):
        out = self.cr("doctor", cwd=ROOT).stdout
        self.assertIn("  OK", out)

    def test_update_notice(self):
        import sys
        from unittest import mock
        sys.path.insert(0, str(ROOT / "bin"))
        from callruleslib import doctor
        out = "a\trefs/tags/v0.4.9\nb\trefs/tags/v0.4.10\nc\trefs/tags/v0.4.0\nd\trefs/tags/nightly\n"
        self.assertEqual(doctor.newest_tag(out), (0, 4, 10))
        self.assertIsNone(doctor.newest_tag(""))
        run = mock.Mock(return_value=mock.Mock(returncode=0, stdout=out))
        with mock.patch("callruleslib.ui.interactive", return_value=True), mock.patch.object(doctor.subprocess, "run", run):
            self.assertIn("0.4.10 is available", doctor.update_notice())
            run.return_value = mock.Mock(returncode=128, stdout="")
            self.assertIsNone(doctor.update_notice())
            run.side_effect = OSError
            self.assertIsNone(doctor.update_notice())
        with mock.patch("callruleslib.ui.interactive", return_value=False):
            self.assertIsNone(doctor.update_notice())
