"""SunSpec integer inverter telemetry. Register addresses are zero based."""
from dataclasses import dataclass
from typing import Callable, Sequence

MODELS = (101, 102, 103)
STATES = ("off", "sleeping", "starting", "mppt", "throttled",
          "shutting_down", "fault", "standby")


@dataclass(frozen=True)
class Reading:
    model: int
    ac_w: float | None
    dc_w: float | None
    frequency_hz: float | None
    current_a: float | None
    lifetime_wh: float | None
    cabinet_c: float | None
    state: str | None


def _signed(x: int) -> int:
    return x - 65536 if x >= 32768 else x


def _words(words, n):
    if len(words) < n or any(type(v) is not int or not 0 <= v <= 65535 for v in words):
        raise ValueError(f"expected at least {n} unsigned 16-bit words")


def decode(model: int, words: Sequence[int]) -> Reading:
    """Decode the first 37 data registers, excluding model ID and length."""
    if type(model) is not int or model not in MODELS:
        raise ValueError("supported integer inverter models: 101, 102, 103")
    _words(words, 37)

    def scaled(idx, sf_idx, *, kind="signed"):
        sf = _signed(words[sf_idx])
        if sf == -32768:
            return None
        raw = words[idx]
        if kind == "counter":
            raw = (raw << 16) | words[idx+1]
            if raw == 0:
                return None
        elif kind == "signed":
            if raw == 0x8000:
                return None
            raw = _signed(raw)
        elif raw == 0xffff:
            return None
        if not -10 <= sf <= 10:
            raise ValueError(f"invalid scale factor at offset {sf_idx}")
        return raw / 10 ** -sf if sf < 0 else float(raw * 10 ** sf)

    status = words[36]
    state = None if status == 65535 else (
        STATES[status-1] if 1 <= status <= 8 else f"unknown({status})")
    return Reading(model, scaled(12, 13), scaled(29, 30),
                   scaled(14, 15, kind="unsigned"), scaled(0, 4, kind="unsigned"),
                   scaled(22, 24, kind="counter"), scaled(31, 35), state)


def read_inverter(read: Callable[[int, int], Sequence[int]], base: int = 40000) -> Reading:
    """Find the first supported model within one device's SunSpec model chain."""
    def fetch(address, count):
        if type(address) is not int or address < 0 or address + count > 65536:
            raise ValueError("model extends outside register space")
        data = read(address, count)
        _words(data, count)
        if len(data) != count:
            raise ValueError("unexpected register count")
        return data

    if list(fetch(base, 2)) != [0x5375, 0x6e53]:
        raise ValueError("SunS marker missing at the supplied base")
    ptr = base + 2
    for _ in range(64):
        model, length = fetch(ptr, 2)
        if model == 0xffff:
            raise LookupError("no supported inverter model")
        if length == 0 or ptr + length + 2 > 65536:
            raise ValueError("invalid model length")
        if model in MODELS:
            if length < 37:
                raise ValueError("truncated inverter model")
            return decode(model, fetch(ptr+2, 37))
        ptr += length + 2
    raise ValueError("model limit exceeded")
