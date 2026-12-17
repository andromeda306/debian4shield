"""Fault and transition checks using only temporary regular files."""
import importlib.util
import multiprocessing
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("boot_store", ROOT / "rauc-boot-store.py")
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)


def crash_at_replace(path, replace_first):
    replace = os.replace

    def stop(source, destination):
        if replace_first:
            replace(source, destination)
        os._exit(79)

    with patch.object(store.os, "replace", stop):
        store.access(path, ["set-primary", "B"], running="A")


class RaucBootStoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "boot-state.json"
        self.run_store("initialize")

    def run_store(self, *args, running=None, boot_id=None):
        return store.access(self.path, list(args), running=running, boot_id=boot_id)

    def test_one_trial_and_unconfirmed_rollback(self):
        boot = str(uuid4())
        self.run_store("set-primary", "B", running="A")
        self.assertEqual(self.run_store("get-primary"), "B")
        with self.assertRaises(ValueError):
            self.run_store("set-state", "B", "good", running="B", boot_id=boot)
        self.assertEqual(self.run_store("select", boot), "B")
        self.assertEqual(self.run_store("select", boot), "B")
        with self.assertRaises(ValueError):
            self.run_store("set-primary", "B", running="A")
        self.assertEqual(self.run_store("select", str(uuid4())), "A")
        self.assertEqual(self.run_store("get-state", "B"), "bad")
        with self.assertRaises(ValueError):
            self.run_store("set-state", "B", "good", running="B", boot_id=boot)

    def test_confirmation_requires_the_running_trial_identity(self):
        boot = str(uuid4())
        self.run_store("set-primary", "B", running="A")
        self.assertEqual(self.run_store("select", boot), "B")
        for running, token in (("B", str(uuid4())), ("A", boot)):
            with self.assertRaises(ValueError):
                self.run_store("set-state", "B", "good", running=running, boot_id=token)
        with self.assertRaises(ValueError):
            self.run_store("set-state", "A", "bad", running="B", boot_id=boot)
        self.run_store("set-state", "B", "good", running="B", boot_id=boot)
        self.assertEqual(self.run_store("select", str(uuid4())), "B")
        self.assertEqual(self.run_store("get-state", "A"), "bad")

    def test_invalidating_inactive_slot_disarms_it_before_writes(self):
        self.run_store("set-primary", "B", running="A")
        self.run_store("set-state", "B", "bad", running="A")
        self.assertEqual(self.run_store("select", str(uuid4())), "A")
        self.path.write_text("{broken metadata")
        with self.assertRaises(ValueError):
            self.run_store("select", str(uuid4()))

    def test_process_exit_before_and_after_metadata_replace(self):
        fork = multiprocessing.get_context("fork")
        for replace_first, expected in ((False, "A"), (True, "B")):
            process = fork.Process(target=crash_at_replace, args=(self.path, replace_first))
            process.start()
            process.join(5)
            if process.is_alive():
                process.kill()
                process.join()
                self.fail("Metadata writer did not exit")
            self.assertEqual(process.exitcode, 79)
            self.assertEqual(self.run_store("get-primary"), expected)
        self.assertEqual(self.run_store("select", str(uuid4())), "B")


if __name__ == "__main__":
    unittest.main()
