import asyncio
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'web-console'))
from console_process import command, OUTPUT_LIMIT
from network_info import connections


class ConsoleProcessTests(unittest.IsolatedAsyncioTestCase):
    async def test_large_diagnostic_output_is_bounded(self):
        value = await command(sys.executable, '-c', 'import os; os.write(1, b"x" * 4000000)')
        self.assertLess(len(value), OUTPUT_LIMIT + 100)
        self.assertIn('output truncated', value)

    async def test_cancellation_reaps_diagnostic_process(self):
        task = asyncio.create_task(command(sys.executable, '-c', 'import time; time.sleep(30)'))
        await asyncio.sleep(0.05)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError): await task

    def test_connections_handle_ipv6_and_ignore_outbound_loopback(self):
        output = ('0 0 192.0.2.2:22 192.0.2.8:50123\n'
                  '0 0 [2001:db8::2]:8080 [2001:db8::8]:51111\n'
                  '0 0 127.0.0.1:8080 127.0.0.1:50000\n'
                  '0 0 192.0.2.2:50000 192.0.2.8:443\n')
        value = connections(output)
        self.assertEqual([c['service'] for c in value], ['SSH', 'Web console'])
        self.assertEqual(value[1]['remote_address'], '2001:db8::8')
