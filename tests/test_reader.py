from pathlib import Path
import json
import struct
import unittest
from unittest.mock import patch, MagicMock

from sunframe import decode, read_inverter
from sunframe.tcp import DeviceError, Reader, monitor

SAMPLE = json.loads((Path(__file__).parents[1]/"examples/noon.json").read_text())["registers"]


class Stream:
    def __init__(self, raw):
        self.raw = raw
        self.requests = []

    def sendall(self, msg):
        self.requests.append(msg)

    def recv(self, count):
        n = min(3, count)
        part, self.raw = self.raw[:n], self.raw[n:]
        return part


def response(tx, words):
    n = len(words)
    return struct.pack(f">HHHBBB{n}H", tx, 0, 3+2*n, 1, 3, 2*n, *words)


class InverterTests(unittest.TestCase):
    def test_units(self):
        for model in (101, 102, 103):
            r = decode(model, SAMPLE)
            self.assertEqual((r.ac_w, r.dc_w, r.state), (3650, 3820, "mppt"))
            self.assertEqual(r.lifetime_wh, 655460)
            self.assertAlmostEqual(r.frequency_hz, 50.02)
            self.assertAlmostEqual(r.current_a, 15.7)
            self.assertAlmostEqual(r.cabinet_c, 31.8)

    def test_sentinels(self):
        w = SAMPLE.copy()
        w[0], w[12], w[14], w[15], w[31], w[36] = 65535, 32768, 0, 32768, 65526, 65535
        w[22:24] = [0, 0]
        r = decode(101, w)
        self.assertEqual(r.cabinet_c, -1)
        for field in (r.current_a, r.ac_w, r.frequency_hz, r.lifetime_wh, r.state):
            self.assertIsNone(field)
        w[12] = 0
        self.assertEqual(decode(102, w).ac_w, 0)

    def test_broken_models(self):
        for words in ([], [-1]*37, [True]*37, [0]*13+[12]+[0]*23):
            with self.assertRaises(ValueError):
                decode(103, words)
        with self.assertRaises(ValueError):
            decode(111, SAMPLE)
        for header, error in [([0xffff, 0], LookupError), ([1, 0], ValueError),
                              ([101, 36], ValueError), ([1, 65535], ValueError)]:
            with self.assertRaises(error):
                read_inverter(lambda a, n: [0x5375, 0x6e53] if a == 0 else header, 0)
        with self.assertRaises(ValueError):
            read_inverter(lambda a, n: [0, 0])

    def test_fragmented_tcp_and_model_walk(self):
        frames = [[0x5375, 0x6e53], [1, 66], [103, 50], SAMPLE]
        s = Stream(b"".join(response(i, w) for i, w in enumerate(frames, 1)))
        connection = MagicMock()
        connection.__enter__.return_value = s
        with patch("sunframe.tcp.socket.create_connection", return_value=connection):
            self.assertEqual(monitor("demo.invalid").ac_w, 3650)
        self.assertEqual([struct.unpack(">BHH", req[-5:]) for req in s.requests],
                         [(3,40000,2),(3,40002,2),(3,40070,2),(3,40072,37)])

    def test_protocol_errors(self):
        for raw, error in [(b"", ConnectionError), (response(2,[1]), ValueError),
                           (response(1,[1,2]), ValueError),
                           (bytes.fromhex("000100000003018302"), DeviceError),
                           (bytes.fromhex("0001000000050103040001"), ValueError)]:
            with self.assertRaises(error):
                Reader(Stream(raw), 1)(10, 1)
        with self.assertRaises(ValueError):
            Reader(Stream(b""), 1)(65535, 2)
