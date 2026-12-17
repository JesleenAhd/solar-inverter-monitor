"""Exercise the real TCP transport using a transient loopback-only peer."""
import json
from pathlib import Path
import socketserver
import struct
from threading import Thread
import unittest

from sunframe.tcp import monitor


class Peer(socketserver.StreamRequestHandler):
    timeout = 3

    def handle(self):
        sample = Path(__file__).parents[1] / "examples/noon.json"
        registers = [0x5375, 0x6e53, 103, 50] + json.loads(sample.read_text())["registers"]
        for _ in range(3):
            tx, proto, size, unit, fn, address, count = struct.unpack(">HHHBBHH", self.rfile.read(12))
            if (proto, size, unit, fn) != (0, 6, 7, 3):
                return
            data = registers[address:address+count]
            self.wfile.write(struct.pack(f">HHHBBB{count}H", tx, 0, 3+2*count, unit, fn, 2*count, *data))


class TransportTest(unittest.TestCase):
    def test_modbus_tcp(self):
        with socketserver.TCPServer(("127.0.0.1", 0), Peer) as server:
            server.timeout = 3
            worker = Thread(target=server.handle_request, daemon=True)
            worker.start()
            sample = monitor(server.server_address[0], port=server.server_address[1], unit=7, base=0)
            worker.join(timeout=4)
            self.assertFalse(worker.is_alive())
            self.assertEqual(sample.current_a, 15.7)
            self.assertEqual(sample.ac_w, 3650)
