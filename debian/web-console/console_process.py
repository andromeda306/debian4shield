"""Bounded reads and cancellable subprocesses for console diagnostics."""
import asyncio
from contextlib import suppress
from pathlib import Path

OUTPUT_LIMIT = 2 * 1024 * 1024


def read_text(path, default=''):
    try:
        with Path(path).open('rb') as stream:
            return stream.read(OUTPUT_LIMIT).decode(errors='replace').strip()
    except OSError:
        return default


async def command(*args, accept_failure=False):
    try:
        proc = await asyncio.create_subprocess_exec(
            *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    except OSError:
        return ''
    output = bytearray()
    truncated = False
    try:
        async with asyncio.timeout(5):
            while True:
                data = await proc.stdout.read(65536)
                if not data:
                    break
                remaining = OUTPUT_LIMIT - len(output)
                output.extend(data[:remaining])
                if len(data) > remaining:
                    truncated = True
                    with suppress(ProcessLookupError):
                        proc.kill()
                    break
            await proc.wait()
        if truncated:
            return output.decode(errors='replace') + '\n[output truncated at 2 MiB]\n'
        return output.decode(errors='replace') if proc.returncode == 0 or accept_failure else ''
    except TimeoutError:
        return ''
    finally:
        if proc.returncode is None:
            with suppress(ProcessLookupError):
                proc.kill()
            await proc.wait()
