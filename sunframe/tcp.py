"""A synchronous, single-device reader for Modbus function 03."""
import socket
import struct
from . import read_inverter


class DeviceError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Modbus exception 0x{code:02x}")


def _exact(sock, n):
    data = bytearray()
    while len(data) < n:
        part = sock.recv(n - len(data))
        if not part:
            raise ConnectionError("incomplete Modbus response")
        data.extend(part)
    return bytes(data)


class Reader:
    """Owns no socket. Discard the stream after any protocol failure."""
    def __init__(self, sock, unit):
        if type(unit) is not int or not 1 <= unit <= 247:
            raise ValueError("unit must be 1 through 247")
        self.sock, self.unit, self.tx = sock, unit, 0

    def __call__(self, address, count):
        if (type(address) is not int or type(count) is not int or
                not 1 <= count <= 125 or not 0 <= address <= 65536-count):
            raise ValueError("invalid register range")
        self.tx = (self.tx + 1) & 0xffff
        self.sock.sendall(struct.pack(">HHHBBHH", self.tx, 0, 6, self.unit, 3, address, count))
        tx, protocol, length, unit = struct.unpack(">HHHB", _exact(self.sock, 7))
        if (tx, protocol, unit) != (self.tx, 0, self.unit) or length not in (3, 3+2*count):
            raise ValueError("mismatched Modbus header")
        pdu = _exact(self.sock, length-1)
        if len(pdu) == 2 and pdu[0] == 0x83:
            raise DeviceError(pdu[1])
        if len(pdu) != 2+count*2 or pdu[:2] != bytes([3, count*2]):
            raise ValueError("unexpected function or register size")
        return struct.unpack(f">{count}H", pdu[2:])


def monitor(host: str, *, port=502, unit=1, base=40000, timeout=3.0):
    """Read a single snapshot from the configured endpoint."""
    if not 1 <= port <= 65535 or not 0 < timeout <= 60:
        raise ValueError("invalid port or socket timeout")
    with socket.create_connection((host, port), timeout=timeout) as sock:
        return read_inverter(Reader(sock, unit), base)
