from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Sequence


def _render_artifacts(
    artifacts_cfg: Dict[str, Any],
    response: Any,
    panel_names: Sequence[str],
    symmetry_line_default: bool,
) -> Dict[str, Any]:
    if not artifacts_cfg:
        return {}
    if not artifacts_cfg.get("render", False):
        return {}
    output_dir = artifacts_cfg.get("output_dir", "artifacts/basic_mode_images")
    base_name = artifacts_cfg.get("base_name", "basic_mode")
    include_all = bool(artifacts_cfg.get("include_all_solutions", False))
    include_json = bool(artifacts_cfg.get("include_json", False))
    symmetry_line = bool(artifacts_cfg.get("symmetry_line", symmetry_line_default))
    os.makedirs(output_dir, exist_ok=True)

    from sst.visualization import render_sst

    images: List[str] = []
    solutions = response.solutions if include_all else response.solutions[:1]
    for idx, sol in enumerate(solutions):
        suffix = f"_{idx + 1}" if include_all else ""
        filename = f"{base_name}{suffix}.png"
        path = os.path.join(output_dir, filename)
        render_sst(
            panels=panel_names,
            grid=sol["grid"],
            output_path=path,
            symmetry_line=symmetry_line,
            title=artifacts_cfg.get("title"),
        )
        images.append(path)

    artifacts = {"rendered_images": images}
    if include_json:
        summary_path = os.path.join(output_dir, f"{base_name}.json")
        with open(summary_path, "w", encoding="utf-8") as handle:
            json.dump(response.to_dict(), handle, indent=2)
        artifacts["summary_json"] = summary_path
    return artifacts


__all__ = ["_render_artifacts"]
