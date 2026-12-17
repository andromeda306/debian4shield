"""Local behavioral tests; never use a physical disk or contact the Shield."""
import gzip
import base64
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tarfile
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]


def run(*args, cwd=None, check=True):
    return subprocess.run(args, cwd=cwd, text=True, capture_output=True, check=check)


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory(prefix="shield-tests-")
        self.root = Path(self.work.name)
        for relative in (
            "config.sh", "scripts/lib.sh", "debian/config.sh", "debian/lib.sh",
            "debian/check-kernel.sh", "debian/make-rootfs-image.sh",
            "debian/make-usb-image.sh",
            "debian/artifact-report.py",
            "debian/shield_build/__init__.py", "debian/shield_build/integrity.py",
            "debian/configure-access.sh",
            "debian/terminal-bootargs.py", "debian/diagnostic/shield-log-sync.service",
        ):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / relative, target)

    def tearDown(self):
        self.work.cleanup()

    def profile(self, settings=""):
        (self.root / "debian/config.local.sh").write_text(settings)
        return run("bash", "-c", 'source debian/lib.sh; printf "%s %s %s" "$SYSTEM_ROOT" "$DEBIAN_SUITE" "${#VENDOR_FIRMWARE[@]}"', cwd=self.root, check=False)

    def test_wired_profile_drops_vendor_firmware_dependency(self):
        result = self.profile("DEBIAN_WIFI=no\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "PARTLABEL=darcy-root trixie 0")

    def test_default_profile_includes_wifi_and_explicit_firmware_inputs(self):
        result = self.profile()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "PARTLABEL=darcy-root trixie 3")

    def test_supported_profile_pairs_rootfs_modules_with_candidate_kernel(self):
        result = run("bash", "-c", 'export DEBIAN_BOOT_PROFILE=supported-terminal; source debian/lib.sh; printf "%s\\n" "$DEBIAN_ROOTFS_KERNEL_BUILD" "$DEBIAN_MODULES_STAGE"', cwd=self.root)
        paths = result.stdout.splitlines()
        self.assertIn("linux-candidate-", paths[0])
        self.assertTrue(paths[1].endswith("/build/debian-modules-supported"))

    def test_default_uses_hardware_tested_poweroff_and_unknown_profile_fails(self):
        result = run('bash', '-c', 'source debian/lib.sh; printf "%s\\n" "$DEBIAN_BOOT_PROFILE" "$SYSTEM_DTS_SOURCE" "$SYSTEM_BOOTARGS_APPEND"', cwd=self.root)
        self.assertEqual(result.stdout.splitlines()[0], 'supported-poweroff-test')
        self.assertTrue(result.stdout.splitlines()[1].endswith('darcy-a04-poweroff-test.dts'))
        self.assertNotIn('shield-log-sync', result.stdout)
        self.assertNotEqual(self.profile('DEBIAN_BOOT_PROFILE=invalid\n').returncode, 0)

    def test_shared_build_helpers_load_debian_profile(self):
        result = run('bash', '-c', 'export SHIELD_CONFIG_OVERRIDE="$PWD/debian/config.sh"; source scripts/lib.sh; printf "%s" "$DEBIAN_KERNEL_BUILDER"', cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.endswith('/debian/build-poweroff-kernel.sh'))

    def test_server_root_starts_readonly_for_systemd_fsck(self):
        text = (REPO / 'debian/dts/darcy-a04-poweroff-test.dts').read_text()
        self.assertIn('rootwait=90 ro ', text)
        self.assertNotIn('rootwait=90 rw ', text)

    def test_experimental_profiles_keep_separate_kernel_and_module_paths(self):
        for profile, folder in [('supported-decoder-test','decoder-research'),
                                ('supported-poweroff-test','shutdown-research'),
                                ('supported-vic-test','vic-research'),
                                ('supported-vic-server','vic-research'),
                                ('supported-vic-bootfb-test','vic-research')]:
            result = run('bash','-c',f'export DEBIAN_BOOT_PROFILE={profile}; source debian/lib.sh; printf "%s\\n" "$SYSTEM_KERNEL_SOURCE" "$SYSTEM_KERNEL_BUILD" "$DEBIAN_MODULES_STAGE"',cwd=self.root)
            source, build, modules = result.stdout.splitlines()
            self.assertIn('/'+folder+'/kernel-candidate/',source)
            self.assertIn('/'+folder+'/kernel-candidate/',build)
            self.assertNotIn('modules-supported',modules)

    @unittest.skipUnless(shutil.which("sfdisk"), "needs sfdisk for a regular-file GPT fixture")
    def test_new_usb_wrapper_uses_canonical_gpt_without_moving_root(self):
        output = self.root / "build/debian"
        output.mkdir(parents=True)
        image = output / "rootfs-fixture.img"
        with image.open("wb") as stream:
            stream.truncate(16 * 1024 * 1024)
        run("bash", "debian/make-usb-image.sh", "rootfs-fixture", "usb-fixture", cwd=self.root)
        table = json.loads(run("sfdisk", "--json", str(output / "usb-fixture.img")).stdout)["partitiontable"]
        self.assertEqual(table["firstlba"], 34)
        self.assertEqual(table["partitions"][0]["start"], 2048)
        self.assertEqual(table["partitions"][0]["name"], "darcy-root")

    def test_access_modes_set_password_and_ssh_dependency_consistently(self):
        stage = self.root / "stage"
        (stage / "etc").mkdir(parents=True)
        (stage / "etc/debian_version").write_text("13\n")
        shadow = stage / "etc/shadow"
        shadow.write_text("root:!:20000:0:99999:7:::\nshield:!:20000:0:99999:7:::\n")
        run("bash", "debian/configure-access.sh", str(stage), cwd=self.root)
        password_hash = shadow.read_text().splitlines()[1].split(':')[1]
        salt = password_hash.split('$')[2]
        generated = subprocess.run(['openssl', 'passwd', '-6', '-salt', salt, '-stdin'],
                                   input='shield', text=True, capture_output=True, check=True).stdout.strip()
        self.assertEqual(generated, password_hash)
        policy = stage / "etc/ssh/sshd_config.d/10-shield.conf"
        self.assertIn("PasswordAuthentication yes", policy.read_text())
        dependency = stage / "etc/systemd/system/ssh.service.d/20-key-provision.conf"
        self.assertFalse(dependency.exists())
        (self.root / "debian/config.local.sh").write_text("DEBIAN_ACCESS_MODE=key-only\n")
        run("bash", "debian/configure-access.sh", str(stage), cwd=self.root)
        self.assertEqual(shadow.read_text().splitlines()[1].split(':')[1], '!')
        self.assertIn("PasswordAuthentication no", policy.read_text())
        self.assertIn("Requires=shield-provision-ssh.service", dependency.read_text())

    def test_rejects_internal_userdata(self):
        result = self.profile("SYSTEM_ROOT=PARTLABEL=UDA\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("external USB root only", result.stderr)

    def test_rejects_invalid_account_and_feature_configuration(self):
        for settings in ("DEBIAN_ADMIN=root\n", "DEBIAN_ADMIN='name;command'\n", "DEBIAN_WIFI=maybe\n", "DEBIAN_IMAGE_MIN_MIB=1536\n"):
            with self.subTest(settings=settings):
                self.assertNotEqual(self.profile(settings).returncode, 0)

    def test_rejects_modular_usb_root_driver(self):
        original = REPO / "build/linux/.config"
        if not original.exists():
            self.skipTest("requires generated kernel configuration")
        cfg = self.root / "build/linux/.config"
        cfg.parent.mkdir(parents=True)
        cfg.write_text(original.read_text().replace("CONFIG_USB_STORAGE=y", "CONFIG_USB_STORAGE=m"))
        result = run("bash", "-c", 'SHIELD_KERNEL_CONFIG="$PWD/build/linux/.config" bash debian/check-kernel.sh', cwd=self.root, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CONFIG_USB_STORAGE must be built in", result.stderr)

    def test_ext4_image_preserves_ownership_permissions_links_and_contents(self):
        for command in ("fakeroot", "mke2fs", "e2fsck", "debugfs"):
            if not shutil.which(command):
                self.skipTest(f"requires {command}")
        out = self.root / "build/debian"
        out.mkdir(parents=True)
        payload = out / "authorized_keys"
        payload.write_text("test-public-key\n")
        with tarfile.open(out / "rootfs.tar", "w") as archive:
            directory = tarfile.TarInfo("home/shield/.ssh")
            directory.type = tarfile.DIRTYPE
            directory.mode = 0o700
            directory.uid = directory.gid = 1000
            archive.addfile(directory)
            info = archive.gettarinfo(payload, arcname="home/shield/.ssh/authorized_keys")
            info.mode = 0o600
            info.uid = info.gid = 1000
            with payload.open("rb") as stream:
                archive.addfile(info, stream)
            link = tarfile.TarInfo("lib")
            link.type = tarfile.SYMTYPE
            link.linkname = "usr/lib"
            archive.addfile(link)
        result = run("bash", "debian/make-rootfs-image.sh", cwd=self.root)
        image = out / "rootfs.img"
        self.assertTrue(image.is_file(), result.stdout)
        self.assertGreaterEqual(image.stat().st_size, 4096 * 1024 * 1024)
        details = run("debugfs", "-R", "stat /home/shield/.ssh/authorized_keys", str(image)).stdout
        self.assertRegex(details, r"User:\s+1000\s+Group:\s+1000")
        self.assertIn("0600", details)
        contents = run("debugfs", "-R", "cat /home/shield/.ssh/authorized_keys", str(image)).stdout
        self.assertEqual(contents, "test-public-key\n")
        self.assertIn("usr/lib", run("debugfs", "-R", "stat /lib", str(image)).stdout)
        run("e2fsck", "-fn", str(image))
        # Rebuilding must not overwrite an existing image.
        before = image.stat().st_mtime_ns
        self.assertNotEqual(run("bash", "debian/make-rootfs-image.sh", cwd=self.root, check=False).returncode, 0)
        self.assertEqual(image.stat().st_mtime_ns, before)

    def test_artifact_verification_rejects_missing_and_corrupted_files(self):
        # Verification does not need Git and must never regenerate the report.
        out = self.root / "build/debian"
        out.mkdir(parents=True)
        artifact = out / "rootfs.img"
        artifact.write_bytes(b"original")
        report = {"artifacts": [{"path": "build/debian/rootfs.img", "present": True,
                                  "bytes": 8, "sha256": hashlib.sha256(b"original").hexdigest()}]}
        report_path = out / "artifact-report.json"
        report_path.write_text(json.dumps(report))
        command = ("python3", "debian/artifact-report.py", "--verify")
        self.assertEqual(run(*command, cwd=self.root).returncode, 0)
        artifact.write_bytes(b"tampered")
        self.assertNotEqual(run(*command, cwd=self.root, check=False).returncode, 0)
        artifact.unlink()
        self.assertNotEqual(run(*command, cwd=self.root, check=False).returncode, 0)
        report["artifacts"][0]["path"] = "../../etc/passwd"
        report_path.write_text(json.dumps(report))
        self.assertNotEqual(run(*command, cwd=self.root, check=False).returncode, 0)

    def test_ssh_policy_parses_and_disables_password_and_root_login(self):
        sshd = shutil.which("sshd")
        if not sshd:
            self.skipTest("requires sshd (no daemon is started)")
        key = self.root / "host-key"
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key))
        policy = REPO / "debian/overlay/etc/ssh/sshd_config.d/10-shield.conf"
        output = run(sshd, "-T", "-f", str(policy), "-h", str(key)).stdout
        for setting in ("permitrootlogin no", "passwordauthentication no",
                        "kbdinteractiveauthentication no", "pubkeyauthentication yes"):
            self.assertIn(setting, output.splitlines())

    def test_explicit_qemu_runs_arm64_userspace_without_binfmt(self):
        if not shutil.which("aarch64-linux-gnu-gcc") or not shutil.which("qemu-aarch64"):
            self.skipTest("requires ARM64 cross compiler and QEMU user emulator")
        source = self.root / "smoke.c"
        source.write_text('#include <stdio.h>\n#include <sys/utsname.h>\nint main(void) { struct utsname u; if(uname(&u)) return 1; puts(u.machine); return 0; }\n')
        binary = self.root / "smoke"
        run("aarch64-linux-gnu-gcc", "-static", "-o", str(binary), str(source))
        self.assertEqual(run("qemu-aarch64", str(binary)).stdout.strip(), "aarch64")

    def test_built_probe_wrapper_contains_the_built_uboot(self):
        path = REPO / "build/boot-uboot-probe.img"
        uboot = REPO / "build/u-boot/u-boot-dtb.bin"
        if not path.exists() or not uboot.exists():
            self.skipTest("requires built U-Boot probe image")
        image = path.read_bytes()
        self.assertEqual(image[:8], b"ANDROID!")
        kernel_size = struct.unpack_from("<I", image, 8)[0]
        page_size = struct.unpack_from("<I", image, 36)[0]
        self.assertEqual(page_size, 2048)
        self.assertEqual(struct.unpack_from("<I", image, 40)[0], 1)
        self.assertLessEqual(len(image), 0x1980000)
        self.assertEqual(gzip.decompress(image[page_size:page_size + kernel_size]), uboot.read_bytes())

    def test_first_boot_provisioning_in_isolated_filesystem(self):
        if not shutil.which("proot"):
            self.skipTest("requires PRoot for rootless filesystem isolation")
        guest = self.root / "guest"
        guest.mkdir()
        for name in ("bin", "sbin", "lib", "lib64"):
            (guest / "usr" / name).mkdir(parents=True)
            (guest / name).symlink_to("usr/" + name)

        def copy_file(path):
            target = guest / path.lstrip("/")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)

        for command in ("bash", "cat", "cut", "getent", "ssh-keygen", "install",
                        "blkid", "mount", "umount", "mktemp", "rmdir"):
            path = shutil.which(command)
            self.assertIsNotNone(path, command)
            copy_file(path)
            for library in re.findall(r"(/[^\s]+)", run("ldd", path).stdout):
                if Path(library).is_file():
                    copy_file(library)
        (guest / "etc/shield").mkdir(parents=True)
        (guest / "home/shield").mkdir(parents=True)
        (guest / "dev").mkdir()
        (guest / "run").mkdir()
        (guest / "etc/passwd").write_text("root:x:0:0:root:/root:/bin/bash\nshield:x:1000:1000:Shield:/home/shield:/bin/bash\n")
        (guest / "etc/group").write_text("root:x:0:\nshield:x:1000:\n")
        (guest / "etc/nsswitch.conf").write_text("passwd: files\ngroup: files\n")
        (guest / "etc/shield/admin-user").write_text("shield\n")
        provisioner = REPO / "debian/overlay/usr/local/sbin/shield-provision-ssh"
        target = guest / "usr/local/sbin/shield-provision-ssh"
        target.parent.mkdir(parents=True)
        shutil.copy2(provisioner, target)
        command = ("proot", "-0", "-r", str(guest), "-b", "/dev/null", "-w", "/",
                   "/bin/bash", "-c", "PATH=/usr/local/sbin:/usr/bin:/usr/sbin:/bin:/sbin shield-provision-ssh")
        # No login key in the image: fail closed.
        self.assertNotEqual(run(*command, check=False).returncode, 0)
        supplied = guest / "etc/shield/authorized_keys"
        supplied.write_text("not-an-ssh-key\n")
        self.assertNotEqual(run(*command, check=False).returncode, 0)
        key = self.root / "deployment-key"
        run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key))
        supplied.write_bytes(key.with_suffix(".pub").read_bytes())
        result = run(*command, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        authorized = guest / "home/shield/.ssh/authorized_keys"
        self.assertEqual(authorized.read_bytes(), supplied.read_bytes())
        self.assertEqual(authorized.stat().st_mode & 0o777, 0o600)
        self.assertEqual(authorized.parent.stat().st_mode & 0o777, 0o700)
        supplied.write_text("invalid replacement\n")
        self.assertEqual(run(*command, check=False).returncode, 0)
        self.assertEqual(authorized.read_bytes(), key.with_suffix(".pub").read_bytes())

    def test_system_payload_has_external_root_and_early_usb_firmware(self):
        directory = REPO / "build/system"
        if not (directory / "darcy-system.itb").exists():
            self.skipTest("requires built system payload")
        args = run("fdtget", str(directory / "darcy.dtb"), "/chosen", "bootargs").stdout.split()
        self.assertIn("root=PARTLABEL=darcy-root", args)
        self.assertIn("rootwait=30", args)
        self.assertFalse(any("UDA" in arg for arg in args))
        cpio = gzip.decompress((directory / "initramfs.cpio.gz").read_bytes())
        files = {}
        offset = 0
        while cpio[offset:offset + 6] == b"070701":
            size = int(cpio[offset + 54:offset + 62], 16)
            namesize = int(cpio[offset + 94:offset + 102], 16)
            name = cpio[offset + 110:offset + 110 + namesize - 1].decode().lstrip("/")
            data_start = (offset + 110 + namesize + 3) & ~3
            files[name] = cpio[data_start:data_start + size]
            offset = (data_start + size + 3) & ~3
            if name == "TRAILER!!!":
                break
        self.assertNotIn("init", files)
        firmware = files["lib/firmware/nvidia/tegra210/xusb.bin"]
        self.assertEqual(hashlib.sha256(firmware).hexdigest(),
                         "941873a6a70993b5c40a608cedc4608c281458c11949092d4bce125b96a92025")
        manifest_path = REPO / "device-info/wifi-firmware/manifest.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text())
            destinations = {
                "fw_bcmdhd.bin": "brcm/brcmfmac4354-sdio.bin",
                "nvram_darcy_a00.txt": "brcm/brcmfmac4354-sdio.txt",
                "bcmdhd_clm_darcy.blob": "brcm/brcmfmac4354-sdio.clm_blob",
            }
            for entry in manifest["files"]:
                name = "lib/firmware/" + destinations[entry["name"]]
                self.assertEqual(hashlib.sha256(files[name]).hexdigest(), entry["sha256"])
        wrapper = (REPO / "build/boot-uboot-darcy-system.img").read_bytes()
        kernel_size = struct.unpack_from("<I", wrapper, 8)[0]
        ramdisk_size = struct.unpack_from("<I", wrapper, 16)[0]
        page = struct.unpack_from("<I", wrapper, 36)[0]
        start = page + ((kernel_size + page - 1) // page) * page
        self.assertEqual(wrapper[start:start + ramdisk_size], (directory / "darcy-system.itb").read_bytes())
        self.assertLessEqual(len(wrapper), 0x1980000)

    def test_a04_payload_keeps_soc_cooling_and_adds_stock_sensor(self):
        dtb = REPO / "build/system/darcy.dtb"
        if not dtb.exists():
            self.skipTest("requires built system payload")
        def prop(node, name, kind="s"):
            return run("fdtget", "-t", kind, str(dtb), node, name).stdout.strip()
        self.assertEqual(prop("/", "compatible").split()[0], "nvidia,p2894-0050-a04")
        sensor = "/i2c@7000c000/temperature-sensor@4c"
        self.assertEqual(prop(sensor, "compatible"), "ti,tmp451")
        self.assertEqual(prop(sensor, "reg", "x"), "4c")
        self.assertEqual(prop(sensor, "status"), "disabled")
        self.assertNotIn("ti,extended-range-enable", run("fdtget", "-p", str(dtb), sensor).stdout)
        self.assertEqual(prop(sensor, "#thermal-sensor-cells", "x"), "1")
        self.assertEqual(prop(sensor + "/channel@0", "label"), "board")
        self.assertEqual(prop(sensor + "/channel@1", "label"), "external-diode")
        self.assertEqual(prop("/pwm-fan", "compatible"), "pwm-fan")
        self.assertIn("fan-45", run("fdtget", "-l", str(dtb),
                                    "/thermal-zones/cpu-thermal/cooling-maps").stdout)
        release = (REPO / "build/linux/include/config/kernel.release").read_text().strip()
        with tarfile.open(REPO / "build/debian/rootfs.tar") as archive:
            self.assertTrue(any(m.name.endswith(f"modules/{release}/kernel/drivers/hwmon/lm90.ko")
                                for m in archive))

    def test_console_diagnostic_preserves_protection_and_kernel_pairing(self):
        directory = REPO / "build/system-debug"
        if not (directory / "darcy.dtb").exists():
            self.skipTest("requires console diagnostic build")
        dtb = str(directory / "darcy.dtb")
        args = run("fdtget", dtb, "/chosen", "bootargs").stdout.split()
        for expected in ("root=PARTLABEL=darcy-root", "rootwait=90", "panic=10",
                         "module_blacklist=nouveau,tegra_drm", "ignore_loglevel",
                         "console=tty0", "systemd.show_status=1"):
            self.assertIn(expected, args)
        self.assertFalse(any(x.startswith(("thermal.off=", "nowatchdog", "init=")) for x in args))
        self.assertEqual(run("fdtget", dtb, "/gpu@57000000", "status").stdout.strip(), "disabled")
        self.assertEqual(run("fdtget", dtb, "/pwm-fan", "compatible").stdout.strip(), "pwm-fan")
        self.assertEqual(run("fdtget", dtb, "/i2c@7000c000/temperature-sensor@4c",
                             "compatible").stdout.strip(), "ti,tmp451")
        config = (REPO / "build/linux/.config").read_text().splitlines()
        for setting in ("CONFIG_DRM_SIMPLEDRM=y", "CONFIG_USB_HID=y", "CONFIG_HID_GENERIC=y",
                        "CONFIG_TEGRA_WATCHDOG=y", "CONFIG_DRM_TEGRA=m", "CONFIG_DRM_NOUVEAU=m"):
            self.assertIn(setting, config)
        for name in ("Image.gz", "initramfs.cpio.gz"):
            self.assertEqual((directory / name).read_bytes(), (REPO / "build/system" / name).read_bytes())
        self.assertLessEqual((REPO / "build/boot-uboot-darcy-debug.img").stat().st_size, 0x1980000)

    def test_terminal_profile_defers_alarm_chip_and_adds_early_logs(self):
        dtb = REPO / "build/system-terminal/darcy.dtb"
        if not dtb.exists():
            self.skipTest("requires terminal diagnostic build")
        args = run("fdtget", str(dtb), "/chosen", "bootargs").stdout.strip()
        self.assertLess(len(args.encode()) + 64, 2048)
        words = args.split()
        for expected in ("module_blacklist=nouveau,tegra_drm,lm90",
                         "systemd.debug_shell=tty9", "systemd.mask=jellyfin.service",
                         "systemd.wants=shield-log-sync.service", "panic=10", "rootwait=90"):
            self.assertIn(expected, words)
        sensor = "/i2c@7000c000/temperature-sensor@4c"
        self.assertEqual(run("fdtget", str(dtb), sensor, "status").stdout.strip(), "disabled")
        self.assertEqual(run("fdtget", str(dtb), "/gpio-keys", "status").stdout.strip(), "disabled")
        self.assertNotIn("ti,extended-range-enable", run("fdtget", "-p", str(dtb), sensor).stdout)
        prefix = "systemd.set_credential_binary=systemd.extra-unit.shield-log-sync.service:"
        encoded = next(word[len(prefix):] for word in words if word.startswith(prefix))
        self.assertEqual(base64.b64decode(encoded, validate=True),
                         (REPO / "debian/diagnostic/shield-log-sync.service").read_bytes())
        for name in ("Image.gz", "initramfs.cpio.gz"):
            self.assertEqual((REPO / "build/system-terminal" / name).read_bytes(),
                             (REPO / "build/system" / name).read_bytes())
        self.assertEqual(run("fdtget", str(dtb), "/pwm-fan", "compatible").stdout.strip(), "pwm-fan")

    def test_custom_headers_match_authenticated_924_recovery_layout(self):
        stock = REPO / "build/ota-analysis/stock-9.2.4/recovery.img"
        if not stock.exists():
            self.skipTest("requires authenticated stock recovery")
        def header(path):
            with path.open("rb") as stream:
                data = stream.read(48)
            self.assertEqual(data[:8], b"ANDROID!")
            return struct.unpack_from("<10I", data, 8)
        expected = header(stock)
        for name in ("boot-uboot-probe.img", "boot-uboot-darcy-system.img"):
            actual = header(REPO / "build" / name)
            # Load addresses, zero second stage, page/header versions and OS/date.
            for index in (1, 3, 4, 5, 6, 7, 8, 9):
                self.assertEqual(actual[index], expected[index], (name, index))

    def test_whole_usb_image_has_gpt_and_exact_root_partition(self):
        # Prefer the current retained pairs when obsolete early images were pruned.
        candidates = [
            ("build/debian/usb-disk.img", "build/debian/rootfs.img"),
            ("build/vic-research/boot-optimized-final-20261116/usb-disk-vic-test.img",
             "build/vic-research/boot-optimized-final-20261116/rootfs.img"),
            ("build/vic-research/image/usb-disk-vic-test.img",
             "build/vic-research/image/rootfs.img"),
        ]
        pair = next(((REPO / disk, REPO / root) for disk, root in candidates
                     if all((REPO / name).is_file() and not (REPO / name).is_symlink()
                            for name in (disk, root))), None)
        if pair is None or not shutil.which("sfdisk"):
            self.skipTest("requires a retained regular-file USB/rootfs pair and sfdisk")
        image, source = pair
        table = json.loads(run("sfdisk", "--json", str(image)).stdout)["partitiontable"]
        self.assertEqual(table["label"], "gpt")
        self.assertEqual(table["sectorsize"], 512)
        self.assertEqual(len(table["partitions"]), 1)
        part = table["partitions"][0]
        self.assertEqual(part["name"], "darcy-root")
        self.assertEqual(part["start"], 2048)
        self.assertEqual(part["size"] * 512, source.stat().st_size)
        digest = hashlib.sha256()
        with image.open("rb") as stream:
            stream.seek(part["start"] * 512)
            remaining = part["size"] * 512
            while remaining:
                data = stream.read(min(4 * 1024 * 1024, remaining))
                self.assertTrue(data, "partition truncated")
                digest.update(data)
                remaining -= len(data)
        with source.open("rb") as stream:
            self.assertEqual(digest.hexdigest(), hashlib.file_digest(stream, "sha256").hexdigest())

    def test_built_rootfs_is_debian_with_no_embedded_ssh_credentials(self):
        path = REPO / "build/debian/rootfs.tar"
        if not path.exists():
            self.skipTest("requires completed rootfs archive")
        with tarfile.open(path) as archive:
            members = {entry.name.removeprefix("./").rstrip("/"): entry for entry in archive}

            def contents(name):
                return archive.extractfile(members[name]).read()

            os_release = contents("usr/lib/os-release").decode()
            self.assertIn('VERSION_ID="13"', os_release)
            self.assertIn('ID=debian', os_release)
            self.assertEqual(contents("etc/machine-id"), b"")
            dbus = members.get("var/lib/dbus/machine-id")
            if dbus:
                if dbus.issym():
                    self.assertEqual(dbus.linkname, "/etc/machine-id")
                else:
                    self.assertEqual(contents("var/lib/dbus/machine-id"), b"")
            self.assertNotIn("etc/shield/authorized_keys", members)
            for name in members:
                self.assertFalse(name.startswith("etc/ssh/ssh_host_"), name)
                if name.startswith(("root/", "home/")):
                    self.assertFalse(name.endswith(("authorized_keys", "id_ed25519", "id_rsa")), name)
            for name in ("etc/shield/admin-user", "etc/ssh/sshd_config.d/10-shield.conf",
                         "etc/systemd/system/shield-provision-ssh.service",
                         "usr/local/sbin/shield-provision-ssh"):
                self.assertEqual((members[name].uid, members[name].gid), (0, 0), name)
            self.assertTrue(members["usr/local/sbin/shield-provision-ssh"].mode & 0o111)
            self.assertIn(b"PARTLABEL=darcy-root", contents("etc/fstab"))
            self.assertIn("usr/sbin/init", members)
            self.assertTrue(members["usr/lib/systemd/systemd"].mode & 0o111)
            for service in ("ssh.service", "systemd-networkd.service", "darcy-thermal-guard.service"):
                self.assertIn(f"etc/systemd/system/multi-user.target.wants/{service}", members)
            self.assertEqual(contents("etc/shield/access-mode").strip(), b"bringup")
            self.assertIn(b"PasswordAuthentication yes", contents("etc/ssh/sshd_config.d/10-shield.conf"))
            self.assertNotIn("etc/systemd/system/ssh.service.d/20-key-provision.conf", members)
            manifest = contents("usr/share/shield-build/packages.tsv")
            self.assertIn(b"iwd\t", manifest)
            self.assertIn(b"firmware-brcm80211\t", manifest)
            self.assertIn("etc/systemd/network/30-wifi.network", members)
            self.assertIn("usr/lib/firmware/brcm/brcmfmac4354-sdio.bin", members)
            firmware_manifest = json.loads(contents("usr/share/shield-build/wifi-firmware-manifest.json"))
            mapping = {'fw_bcmdhd.bin': 'brcmfmac4354-sdio.bin',
                       'nvram_darcy_a00.txt': 'brcmfmac4354-sdio.txt',
                       'bcmdhd_clm_darcy.blob': 'brcmfmac4354-sdio.clm_blob'}
            for entry in firmware_manifest['files']:
                base, extension = mapping[entry['name']].rsplit('.', 1)
                for revision in ('a04', 'a08'):
                    name = f'usr/lib/firmware/brcm/{base}.nvidia,p2894-0050-{revision}.{extension}'
                    self.assertEqual(hashlib.sha256(contents(name)).hexdigest(), entry['sha256'])
            self.assertIn(b"jellyfin-server\t", contents("usr/share/shield-build/packages.tsv"))
            release = contents("usr/share/shield-build/kernel-release").decode().strip()
            self.assertIn(f"usr/lib/modules/{release}/modules.dep", members)


if __name__ == "__main__":
    unittest.main()
