from __future__ import annotations

from sst.rules.base import Rule, _bool_and, _bool_eq


class SameAngleAdjacencyRule(Rule):
    name = "SameAngleAdjacency"

    def _run_weights(self):
        params = self.config.params or {}
        w2 = int(params.get("w2", 1))
        w3 = int(params.get("w3", 3))
        w4 = int(params.get("w4", 5))
        return w2, w3, w4

    def _build_linear_penalties(self, model, vars, data):
        angle = vars["angle"]
        active = vars["active"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        w2, w3, w4 = self._run_weights()
        max_run = int(R_full)
        max_formula = 0 if max_run < 2 else 2 * max_run - 3
        max_penalty = max(max_formula, w2, w3, w4, 0)

        def in_band(idx: int) -> bool:
            return idx < band_k or idx >= R_full - band_k

        none_symbol = 4
        penalties = []
        for p in range(P):
            prev_angle = [
                model.NewIntVar(0, none_symbol, f"same_prev_angle_{p}_{i}")
                for i in range(R_full + 1)
            ]
            run_len = [
                model.NewIntVar(0, max_run, f"same_run_len_{p}_{i}")
                for i in range(R_full + 1)
            ]
            model.Add(prev_angle[0] == none_symbol)
            model.Add(run_len[0] == 0)
            if band_k is not None:
                prev_inband = [
                    model.NewBoolVar(f"same_prev_inband_{p}_{i}")
                    for i in range(R_full + 1)
                ]
                model.Add(prev_inband[0] == 0)
            for i in range(R_full):
                r_idx = row_map[i] if row_map else i
                kept = active[r_idx][p]
                angle_i = angle[r_idx]

                prev_has = model.NewBoolVar(f"same_prev_has_{p}_{i}")
                model.Add(prev_angle[i] != none_symbol).OnlyEnforceIf(prev_has)
                model.Add(prev_angle[i] == none_symbol).OnlyEnforceIf(prev_has.Not())

                same = _bool_eq(model, prev_angle[i], angle_i, f"same_eq_{p}_{i}")
                same_run = _bool_and(
                    model,
                    [prev_has, same],
                    f"same_run_{p}_{i}",
                )
                same_kept = _bool_and(
                    model,
                    [kept, same_run],
                    f"same_kept_{p}_{i}",
                )
                diff_kept = _bool_and(
                    model,
                    [kept, same_run.Not()],
                    f"same_diff_{p}_{i}",
                )
                model.Add(run_len[i + 1] == run_len[i] + 1).OnlyEnforceIf(same_kept)
                model.Add(run_len[i + 1] == 1).OnlyEnforceIf(diff_kept)
                model.Add(run_len[i + 1] == run_len[i]).OnlyEnforceIf(kept.Not())

                if band_k is None:
                    should_check = _bool_and(
                        model,
                        [prev_has, kept],
                        f"same_should_{p}_{i}",
                    )
                elif in_band(i):
                    should_check = _bool_and(
                        model,
                        [prev_has, prev_inband[i], kept],
                        f"same_should_{p}_{i}",
                    )
                else:
                    should_check = model.NewBoolVar(f"same_should_{p}_{i}")
                    model.Add(should_check == 0)

                apply_penalty = _bool_and(
                    model,
                    [should_check, same],
                    f"same_apply_{p}_{i}",
                )
                penalty = model.NewIntVar(0, max_penalty, f"same_penalty_{p}_{i}")
                model.Add(penalty == 0).OnlyEnforceIf(apply_penalty.Not())
                if max_penalty > 0:
                    delta2 = w2 - 1
                    delta3 = w3 - 3
                    delta4 = w4 - 5
                    if delta2 == 0 and delta3 == 0 and delta4 == 0:
                        model.Add(
                            penalty == (2 * run_len[i + 1] - 3)
                        ).OnlyEnforceIf(apply_penalty)
                    else:
                        is_len2 = _bool_eq(
                            model, run_len[i + 1], 2, f"same_run_is2_{p}_{i}"
                        )
                        is_len3 = _bool_eq(
                            model, run_len[i + 1], 3, f"same_run_is3_{p}_{i}"
                        )
                        is_len4 = _bool_eq(
                            model, run_len[i + 1], 4, f"same_run_is4_{p}_{i}"
                        )
                        model.Add(
                            penalty
                            == (2 * run_len[i + 1] - 3)
                            + (delta2 * is_len2)
                            + (delta3 * is_len3)
                            + (delta4 * is_len4)
                        ).OnlyEnforceIf(apply_penalty)
                penalties.append(penalty)

                model.Add(prev_angle[i + 1] == angle_i).OnlyEnforceIf(kept)
                if band_k is not None:
                    if in_band(i):
                        model.Add(prev_inband[i + 1] == 1).OnlyEnforceIf(kept)
                    else:
                        model.Add(prev_inband[i + 1] == 0).OnlyEnforceIf(kept)
                model.Add(prev_angle[i + 1] == prev_angle[i]).OnlyEnforceIf(kept.Not())
                if band_k is not None:
                    model.Add(prev_inband[i + 1] == prev_inband[i]).OnlyEnforceIf(
                        kept.Not()
                    )
        return penalties

    def add_soft(self, model, vars, data):
        penalties = []
        penalty_terms = self._build_linear_penalties(model, vars, data)
        for penalty in penalty_terms:
            penalties.append((penalty, self.config.weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        return None


__all__ = ["SameAngleAdjacencyRule"]
