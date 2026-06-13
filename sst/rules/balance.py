from __future__ import annotations

from typing import Optional, Sequence

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _enforce_if


class BalanceRule(Rule):
    name = "Balance"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        count_theta = vars["count_theta"]
        P = data["P"]
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        for p in range(P):
            _enforce_if(
                model.Add(count_theta[p][plus_idx] == count_theta[p][minus_idx]),
                assumption,
            )

    def add_soft(self, model, vars, data):
        count_theta = vars["count_theta"]
        cell_is = vars["cell_is"]
        P = data["P"]
        R_full = data.get("R_full", data["R"])
        row_map = data.get("row_map_full_to_model")
        half_laminate = bool(data.get("half_laminate", False))
        target_counts: Optional[Sequence[Sequence[int]]] = data.get(
            "target_counts"
        ) or data.get("targets")
        plus_idx = ANGLE_INDEX["+45"]
        minus_idx = ANGLE_INDEX["-45"]
        penalties = []

        def map_row(r_full: int) -> int:
            return row_map[r_full] if row_map else r_full

        for p in range(P):
            max_t = data["T"][p]
            diff = model.NewIntVar(0, max_t, f"balance_diff_{p}")
            model.AddAbsEquality(
                diff, count_theta[p][plus_idx] - count_theta[p][minus_idx]
            )
            penalties.append((diff, self.config.weight))

            if target_counts is None:
                continue
            try:
                target_plus = int(target_counts[p][plus_idx])
                target_minus = int(target_counts[p][minus_idx])
            except TypeError, ValueError, IndexError:
                continue
            if target_plus == target_minus:
                continue

            mid = R_full // 2
            if R_full % 2 == 0:
                top_rows = list(range(0, mid))
                bottom_rows = list(range(R_full - 1, mid - 1, -1))
            else:
                top_rows = list(range(0, mid + 1))
                bottom_rows = list(range(R_full - 1, mid, -1))

            def add_side(
                rows: Sequence[int], *, label: str, weight_multiplier_fn
            ) -> None:
                if not rows:
                    return
                max_diff = int(R_full)
                diff_prev = model.NewIntVar(
                    -max_diff, max_diff, f"balance_place_diff_{p}_{label}_0"
                )
                model.Add(diff_prev == 0)
                side_len = len(rows)
                for idx, r_full in enumerate(rows):
                    r_idx = map_row(r_full)
                    s_expr = cell_is[r_idx][p][plus_idx] - cell_is[r_idx][p][minus_idx]
                    diff_curr = model.NewIntVar(
                        -max_diff, max_diff, f"balance_place_diff_{p}_{label}_{idx + 1}"
                    )
                    model.Add(diff_curr == diff_prev + s_expr)
                    abs_curr = model.NewIntVar(
                        0, max_diff, f"balance_place_abs_{p}_{label}_{idx + 1}"
                    )
                    model.AddAbsEquality(abs_curr, diff_curr)
                    w_dist = side_len - idx
                    w_mult = int(weight_multiplier_fn(r_full))
                    if w_mult != 0:
                        penalties.append(
                            (abs_curr, int(self.config.weight) * w_dist * w_mult)
                        )
                    diff_prev = diff_curr

            if half_laminate:

                def top_multiplier(r_full: int) -> int:
                    if R_full % 2 == 1 and r_full == mid:
                        return 1
                    return 2

                add_side(top_rows, label="top", weight_multiplier_fn=top_multiplier)
            else:
                add_side(top_rows, label="top", weight_multiplier_fn=lambda _r: 1)
                add_side(bottom_rows, label="bot", weight_multiplier_fn=lambda _r: 1)

        return penalties


__all__ = ["BalanceRule"]
