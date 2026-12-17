"""Missing/wrong/root/read-only storage must never become a writable media share."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("media_storage_tests", ROOT / "debian/overlay/usr/local/lib/shield/media_storage.py")
media = importlib.util.module_from_spec(spec)
spec.loader.exec_module(media)


class MediaStorageTests(unittest.TestCase):
    def setUp(self):
        self.root = {"target": "/", "maj:min": "8:1"}
        self.mount = {"target": "/srv/media", "source": "/dev/sdb1", "uuid": "abcd-1234",
                      "fstype": "ext4", "maj:min": "8:17", "options": "rw,noatime"}
        self.devices = [{"path": "/dev/sdb", "type": "disk", "model": "Test USB SSD", "tran": "usb", "size": 1000000,
                         "children": [{"path": "/dev/sdb1", "type": "part", "maj:min": "8:17"}]}]

    def decide(self, uuid="abcd-1234"):
        return media.validate(self.mount, self.root, self.devices, uuid)

    def test_registered_separate_disk_shows_physical_parent(self):
        result = self.decide()
        self.assertTrue(result["available"])
        self.assertEqual(result["drives"][0]["path"], "/dev/sdb")
        self.assertEqual(result["drives"][0]["transport"], "usb")

    def test_missing_mount_is_not_root_storage(self):
        self.assertFalse(media.validate({}, self.root, self.devices, "abcd-1234")["available"])

    def test_root_or_root_bind_is_refused_even_with_matching_uuid(self):
        self.mount["maj:min"] = self.root["maj:min"]
        self.assertFalse(self.decide()["available"])

    def test_unknown_root_identity_fails_closed(self):
        self.root = {}
        self.assertFalse(self.decide()["available"])

    def test_missing_or_wrong_registered_uuid_refused(self):
        self.assertFalse(self.decide("")["available"])
        self.assertFalse(self.decide("another-disk")["available"])
        self.mount["uuid"] = None
        self.assertFalse(self.decide()["available"])

    def test_readonly_media_refused(self):
        self.mount["options"] = "ro,noatime"
        self.assertFalse(self.decide()["available"])

    def test_disappeared_block_device_refused(self):
        self.devices = []
        self.assertFalse(self.decide()["available"])

    def test_inspection_requests_partition_ancestry_without_name_column(self):
        with patch.object(media, "query", side_effect=[{"filesystems": [self.root, self.mount]},
                                                       {"blockdevices": self.devices}]) as query:
            media.inspect(expected="wrong-uuid")
        self.assertIn("--tree", query.call_args_list[1].args)
