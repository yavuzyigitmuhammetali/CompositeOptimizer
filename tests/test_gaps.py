import importlib
import importlib.util

import pytest


@pytest.mark.gap
def test_gap_generate_staggered_drop_mask_missing():
    module = importlib.import_module("sst")
    if hasattr(module, "generate_staggered_drop_mask"):
        return
    pytest.fail(
        "GAP: generate_staggered_drop_mask is not implemented; drop masks are implicit in solver constraints only."
    )


@pytest.mark.gap
def test_gap_repair_functions_missing():
    spec = importlib.util.find_spec("solver.repair")
    if spec is None:
        pytest.fail(
            "GAP: repair_contiguity_lamarckian and repair_damtol_lamarckian are not present in this repo."
        )
