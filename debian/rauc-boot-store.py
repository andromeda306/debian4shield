#!/usr/bin/python3
"""Durable A/B trial state for the RAUC laboratory. No physical boot integration."""
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile
from uuid import UUID

SLOTS = {"A", "B"}


def boot_token(token):
    if not isinstance(token, str) or str(UUID(token)) != token:
        raise ValueError("Invalid boot identity")


def validate(state):
    if (not isinstance(state, dict) or set(state) != {"version", "committed", "candidate", "trial_boot"}
            or type(state["version"]) is not int or state["version"] != 1
            or state["committed"] not in SLOTS
            or state["candidate"] not in SLOTS | {None}
            or state["candidate"] == state["committed"]
            or (state["candidate"] is None and state["trial_boot"] is not None)):
        raise ValueError("Invalid A/B metadata")
    if state["trial_boot"] is not None:
        boot_token(state["trial_boot"])


def sync_replace(path, state):
    fd, temporary = tempfile.mkstemp(prefix=".boot-state-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(state, stream, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        Path(temporary).unlink(missing_ok=True)


def transition(state, args, running=None, boot_id=None):
    committed, candidate, trial = (state[field] for field in ("committed", "candidate", "trial_boot"))
    match args:
        case ["get-primary"]:
            return candidate if candidate and trial is None else committed
        case ["get-current"]:
            if running not in SLOTS:
                raise ValueError("Running slot is unknown")
            return running
        case ["get-state", slot] if slot in SLOTS:
            return "good" if slot == committed or slot == candidate else "bad"
        case ["set-primary", slot] if slot in SLOTS and running == committed and trial is None:
            if slot == committed:
                state.update(candidate=None, trial_boot=None)
            else:
                state.update(candidate=slot, trial_boot=None)
        case ["set-state", slot, "bad"] if slot in SLOTS and slot != committed:
            if slot == candidate:
                state.update(candidate=None, trial_boot=None)
        case ["set-state", slot, "good"] if slot == committed:
            pass
        case ["set-state", slot, "good"] if slot == candidate == running and trial == boot_id and trial:
            state.update(committed=slot, candidate=None, trial_boot=None)
        case ["select", token]:
            boot_token(token)
            if not candidate:
                return committed
            if trial is None:
                state["trial_boot"] = token
                return candidate
            if trial == token:
                return candidate
            # The attempt was consumed on a different boot. Keep the
            # committed generation and discard the failed candidate.
            state.update(candidate=None, trial_boot=None)
            return committed
        case _:
            raise ValueError("Invalid or unsafe A/B transition")


def access(path, args, running=None, boot_id=None):
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args == ["initialize"]:
            if path.exists():
                raise ValueError("A/B metadata already initialized")
            sync_replace(path, dict(version=1, committed="A", candidate=None, trial_boot=None))
            return None
        with path.open() as source:
            state = json.load(source)
        validate(state)
        old = state.copy()
        result = transition(state, args, running, boot_id)
        if state != old:
            validate(state)
            sync_replace(path, state)
        return result


def main():
    root = Path(__file__).resolve().parent
    if not (root / "LAB-ONLY").is_file():
        raise SystemExit("RAUC laboratory directory required")
    try:
        args = sys.argv[1:]
        runtime = {}
        if args[:1] not in (["initialize"], ["select"]):
            runtime = json.loads((root / "current-boot.json").read_text())
        result = access(root / "boot-state.json", args, **runtime)
        if result is not None:
            print(result)
    except (OSError, ValueError, TypeError) as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
