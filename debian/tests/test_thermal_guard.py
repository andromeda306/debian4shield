"""Test sensor failure reporting and existing cap/reboot thresholds in fake sysfs."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class ThermalGuardTests(unittest.TestCase):
    def exercise(self, temperature=None):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            policy = work / "sys/devices/system/cpu/cpufreq/policy0"
            policy.mkdir(parents=True)
            (policy / "cpuinfo_min_freq").write_text("102000\n")
            (policy / "scaling_max_freq").write_text("2014500\n")
            if temperature is not None:
                zone = work / "sys/class/thermal/thermal_zone0"
                zone.mkdir(parents=True)
                (zone / "type").write_text("cpu-thermal\n")
                (zone / "temp").write_text(str(temperature) + "\n")
            script = (ROOT / "rootfs/usr/local/sbin/darcy-thermal-guard").read_text()
            script = script.replace("/sys/", str(work / "sys") + "/")
            (work / "guard").write_text(script)
            # Dry-run prevents reboot; all possible CPU writes point to fake sysfs.
            env = dict(os.environ, GUARD_DRY_RUN="1", GUARD_CAP="86000", GUARD_REBOOT="92000")
            process = subprocess.Popen(["bash", str(work / "guard")], env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                stdout, stderr = process.communicate(timeout=0.7)
            except subprocess.TimeoutExpired:
                process.terminate()
                stdout, stderr = process.communicate(timeout=4)
            return stdout, stderr, (policy / "scaling_max_freq").read_text()

    def test_absent_sensor_is_reported_without_false_cold_reading(self):
        output, errors, cap = self.exercise()
        self.assertIn("no temperature coverage", output)
        self.assertEqual(errors, "")
        self.assertEqual(cap, "2014500\n")

    def test_invalid_sensor_is_reported(self):
        output, errors, _ = self.exercise("invalid")
        self.assertIn("no temperature coverage", output)
        self.assertEqual(errors, "")

    def test_existing_critical_threshold_caps_and_requests_dry_reboot(self):
        output, errors, cap = self.exercise(93000)
        self.assertIn("holding the CPUs at their lowest rate", output)
        self.assertIn("rebooting before the board powers itself off", output)
        self.assertEqual(cap, "102000\n")
        self.assertEqual(errors, "")
