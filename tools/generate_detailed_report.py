from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sst.reporting import build_detailed_pdf_report, evaluate_sst_detailed  # noqa: E402


def _extract_entry_payload(
    data: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    if isinstance(data.get("solution"), dict):
        entry = dict(data["solution"])
    elif isinstance(data.get("entry"), dict):
        entry = dict(data["entry"])
    else:
        entry = dict(data)
    payload = entry.get("payload") if isinstance(entry.get("payload"), dict) else {}
    if not payload and isinstance(data.get("payload"), dict):
        payload = dict(data["payload"])
    return entry, payload


def _resolve_grid(entry: Dict[str, Any], payload: Dict[str, Any]) -> Any:
    if isinstance(payload.get("grid"), list):
        return payload.get("grid")
    if isinstance(entry.get("grid"), list):
        return entry.get("grid")
    return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate detailed external SST evaluation PDF report."
    )
    parser.add_argument(
        "input", help="Path to solution JSON (entry/exported solution)."
    )
    parser.add_argument(
        "--output-pdf", required=True, help="Path to output PDF report."
    )
    parser.add_argument(
        "--output-json",
        help="Optional path to write evaluation report JSON.",
    )
    parser.add_argument(
        "--artifacts-dir",
        help="Optional directory for generated preview and annotated PNG artifacts.",
    )
    parser.add_argument(
        "--language",
        choices=["tr", "en"],
        default="tr",
        help="Report language.",
    )
    args = parser.parse_args(argv)

    in_path = Path(args.input)
    if not in_path.exists():
        raise FileNotFoundError(f"Input file not found: {in_path}")

    with in_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("Input JSON must be an object.")

    entry, payload = _extract_entry_payload(data)
    grid = _resolve_grid(entry, payload)
    if not isinstance(grid, list) or not grid:
        raise ValueError("No grid found in input JSON.")

    panel_names = (
        payload.get("panel_names")
        if isinstance(payload.get("panel_names"), list)
        else None
    )
    solver_rule_report = payload.get("rule_report")
    if not isinstance(solver_rule_report, dict) and isinstance(
        entry.get("rule_report"), dict
    ):
        solver_rule_report = entry.get("rule_report")
    if not isinstance(solver_rule_report, dict):
        solver_rule_report = {}

    artifacts_dir: Optional[str] = args.artifacts_dir
    if not artifacts_dir:
        artifacts_dir = str(Path(args.output_pdf).with_suffix(""))

    report = evaluate_sst_detailed(
        grid=grid,
        panel_names=panel_names,
        solver_rule_report=solver_rule_report,
        output_dir=artifacts_dir,
        symmetry_line=bool(payload.get("symmetry_line", True)),
        language=str(args.language),
    )
    out_pdf = build_detailed_pdf_report(
        report=report,
        output_path=args.output_pdf,
        language=str(args.language),
    )

    if args.output_json:
        out_json = Path(args.output_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")

    sys.stdout.write(out_pdf + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
