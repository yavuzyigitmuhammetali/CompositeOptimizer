from __future__ import annotations

from typing import Iterable, Sequence, Tuple

from ortools.sat.python import cp_model

from sst.model.helpers import _bool_neq


def add_no_good_constraint(
    model: cp_model.CpModel,
    assignments: Sequence[Tuple[cp_model.IntVar, int]],
    *,
    name_prefix: str = "no_good",
) -> None:
    """Add a classic CP-SAT no-good constraint for an exact assignment.

    For {v1=a1, ..., vn=an} add:
        OR(v1 != a1, ..., vn != an)

    Since CP-SAT BoolOr expects BoolVars, we build reified literals:
        diff_i == (v_i != a_i)
    then:
        AddBoolOr([diff_1, ..., diff_n])
    """
    if not assignments:
        raise ValueError("assignments must be non-empty")

    diffs = []
    for idx, (var, value) in enumerate(assignments):
        diffs.append(_bool_neq(model, var, int(value), f"{name_prefix}_diff_{idx}"))
    model.AddBoolOr(diffs)


__all__ = ["add_no_good_constraint"]

