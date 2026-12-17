#!/usr/bin/env python3
"""SMB transfer test against an explicitly selected loopback-forwarded test VM."""
import argparse
import hashlib
import json
import os
from pathlib import Path

import smbclient

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--expect-unavailable", action="store_true")
parser.add_argument("--port", type=int, default=1445)
args = parser.parse_args()
cache = {}
options = {"port": args.port, "connection_cache": cache}
user = os.environ.get("SHIELD_SMB_TEST_USER", "shield")
password = os.environ.get("SHIELD_SMB_TEST_PASSWORD", "shield")
root = r"\\127.0.0.1\Media"
try:
    if args.expect_unavailable:
        try:
            smbclient.register_session("127.0.0.1", username=user, password=password,
                                       auth_protocol="ntlm", connection_timeout=3, **options)
            with smbclient.open_file(root + r"\MUST-NOT-REACH-ROOT.bin", mode="wb", **options) as stream:
                stream.write(b"unsafe fallback")
        except Exception as error:
            print(json.dumps({"share_unavailable": True, "failure_type": type(error).__name__}))
        else:
            raise AssertionError("Unconfigured/missing media accepted a write")
    else:
        # Verify a genuinely new bad-password session, never reuse a cached login.
        try:
            smbclient.register_session("127.0.0.1", username=user, password="wrong-test-password",
                                       auth_protocol="ntlm", connection_timeout=3, **options)
        except Exception as error:
            if type(error).__name__ not in {"SMBAuthenticationError", "LogonFailure"}:
                raise
        else:
            raise AssertionError("Wrong Samba password was accepted")
        smbclient.reset_connection_cache(fail_on_error=False, connection_cache=cache)
        smbclient.register_session("127.0.0.1", username=user, password=password,
                                   auth_protocol="ntlm", connection_timeout=3, **options)
        directory = root + r"\Transfer verification"
        if not smbclient.path.exists(directory, **options):
            smbclient.mkdir(directory, **options)
        path = directory + "\\media-Żółć.bin"
        content = (b"shield-media-transfer\x00" * 60000)[:1024 * 1024]
        with smbclient.open_file(path, mode="wb", **options) as stream:
            stream.write(content)
        with smbclient.open_file(path, mode="rb", **options) as stream:
            downloaded = stream.read()
        assert hashlib.sha256(downloaded).digest() == hashlib.sha256(content).digest()
        print(json.dumps({"upload_download_sha256": hashlib.sha256(content).hexdigest(),
                          "bytes": len(content), "wrong_password_refused": True,
                          "unicode_filename": True, "scope": "host to ARM64 VM over TCP/SMB"}))
finally:
    smbclient.reset_connection_cache(fail_on_error=False, connection_cache=cache)
