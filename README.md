# SunFrame

[![Check](https://github.com/JesleenAhd/solar-inverter-monitor/actions/workflows/check.yml/badge.svg)](https://github.com/JesleenAhd/solar-inverter-monitor/actions/workflows/check.yml) · [Latest release](https://github.com/JesleenAhd/solar-inverter-monitor/releases/latest) · [MIT license](LICENSE)

Read SunSpec inverter telemetry over Modbus TCP or decode register snapshots offline with Python.

Get a first reading without a device. SunFrame uses the Python standard library and supports the integer SunSpec inverter models **101, 102 and 103**.

## Try the example

From a checkout with Python 3.10 or newer, run

```sh
python -m sunframe --snapshot examples/noon.json
```

```json
{
  "model": 103,
  "ac_w": 3650.0,
  "dc_w": 3820.0,
  "frequency_hz": 50.02,
  "current_a": 15.7,
  "lifetime_wh": 655460.0,
  "cabinet_c": 31.8,
  "state": "mppt"
}
```

Install into a virtual environment with `python -m pip install .` to use the `sunframe` command from any directory. The example data is synthetic.

## Read a device

For a local simulator listening on port 1502, run

```sh
sunframe --host 127.0.0.1 --port 1502 --unit 1 --base 40000 --timeout 3
```

Use an authorized endpoint on a trusted network. Standard Modbus TCP provides no encryption or peer authentication. Confirm the device's unit ID, SunSpec base and TCP port before connecting. The client issues only read holding registers (03) requests, performs no network discovery and exits after one reading.

```python
from sunframe.tcp import monitor, DeviceError

try:
    reading = monitor("127.0.0.1", port=1502, unit=1)
    if reading.ac_w is not None:
        print(f"{reading.ac_w / 1000:.2f} kW")
except DeviceError as exc:
    print(f"Device returned Modbus exception {exc.code}")
```

The default port is 502. The timeout applies to each socket operation. Invalid frames or data raise ValueError, a missing supported model raises LookupError and network failures raise OSError. Retry outside the library with a delay appropriate to the device.

## Bring your own transport

- `read_inverter(read, base=40000)` takes a callback returning exactly **count** 16-bit unsigned registers for `read(address, count)`. Addresses are zero-based. It checks the SunS signature, skips unrelated model blocks and stops at the first supported model or after 64 headers.
- `decode(model, words)` takes the model ID and at least the first 37 data registers **after** the ID and length words. See [noon.json](examples/noon.json) for the snapshot layout.

| Field | Data offset | Scale offset | Unit |
| --- | ---: | ---: | --- |
| current_a | 0 | 4 | A |
| ac_w | 12 | 13 | W |
| frequency_hz | 14 | 15 | Hz |
| lifetime_wh | 22–23 | 24 | Wh |
| dc_w | 29 | 30 | W |
| cabinet_c | 31 | 35 | °C |
| state | 36 | — | enum |

Values use signed decimal scale factors. The 32-bit energy accumulator is high-word first. Missing values, including the zero accumulator sentinel, become Python `None` and JSON `null`. Measured zero watts remains zero. Unknown status codes are preserved. Floating-point models and vendor-specific maps are outside this version.

Reference maps from the SunSpec Alliance · [101](https://github.com/sunspec/models/blob/master/json/model_101.json) · [102](https://github.com/sunspec/models/blob/master/json/model_102.json) · [103](https://github.com/sunspec/models/blob/master/json/model_103.json)

## Tests

```sh
python -m unittest discover -s tests -v
```

The suite uses synthetic words and a fragmented stream to check unit conversion, discovery, truncation, transaction IDs and Modbus exceptions. It requires no physical inverter.

## Contributing

[Contribution guide](CONTRIBUTING.md) · [Report a bug](https://github.com/JesleenAhd/solar-inverter-monitor/issues/new) · [MIT license](LICENSE)
