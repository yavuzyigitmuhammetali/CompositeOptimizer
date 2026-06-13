from __future__ import annotations

import argparse
import json
import sys

from sst.api.basic_mode_service import solve_basic_mode


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run Basic Mode API from JSON input.")
    parser.add_argument("input", help="Path to Basic Mode request JSON.")
    parser.add_argument(
        "--output", help="Path to write response JSON (default: stdout)."
    )
    args = parser.parse_args(argv)

    with open(args.input, "r", encoding="utf-8") as handle:
        request = json.load(handle)

    response = solve_basic_mode(request)
    payload = json.dumps(response.to_dict(), indent=2)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(payload)
    else:
        sys.stdout.write(payload + "\n")

    return 0 if response.status == "OK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
