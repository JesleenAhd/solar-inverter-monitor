import argparse
from dataclasses import asdict
import json
from pathlib import Path

from . import decode
from .tcp import DeviceError, monitor


def main():
    parser = argparse.ArgumentParser(description="Read one SunSpec inverter sample as JSON.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--snapshot", type=Path)
    mode.add_argument("--host")
    parser.add_argument("--port", type=int, default=502)
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--base", type=int, default=40000)
    parser.add_argument("--timeout", type=float, default=3)
    args = parser.parse_args()
    try:
        if args.snapshot:
            data = json.loads(args.snapshot.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("registers"), list):
                raise ValueError("expected an object containing a registers array")
            reading = decode(data["model"], data["registers"])
        else:
            reading = monitor(args.host, port=args.port, unit=args.unit,
                              base=args.base, timeout=args.timeout)
    except (DeviceError, ValueError, OSError, LookupError, OverflowError) as ex:
        parser.error(str(ex))
    print(json.dumps(asdict(reading), indent=2))


if __name__ == "__main__":
    main()
