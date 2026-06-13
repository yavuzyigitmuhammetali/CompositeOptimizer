from __future__ import annotations

from sst.rules.base import Rule, _bool_and, _bool_eq


_MAX_INT64 = (1 << 63) - 1


class SameAngleAdjacencyRule(Rule):
    name = "SameAngleAdjacency"
    supports_hard = False

    def _impl(self) -> str:
        params = self.config.params or {}
        impl = params.get("impl", "legacy")
        return str(impl).strip().lower()

    def _run_weights(self):
        params = self.config.params or {}
        w2 = int(params.get("w2", 1))
        w3 = int(params.get("w3", 3))
        w4 = int(params.get("w4", 5))
        return w2, w3, w4

    def _resolve_max_len_track(self, default: int = 8) -> int:
        params = self.config.params or {}
        max_len_track = params.get("max_len_track", default)
        try:
            max_len_track = int(max_len_track)
        except TypeError, ValueError:
            raise ValueError("max_len_track must be an integer")
        if max_len_track < 2:
            max_len_track = 2
        return max_len_track

    def _safe_cap(self, base: int, cap: int) -> int:
        weight = self.config.weight
        try:
            weight = int(weight)
        except TypeError, ValueError:
            weight = 1
        weight = max(1, abs(weight))
        max_coeff = _MAX_INT64 // weight
        if max_coeff < 1:
            return 1
        value = 1
        safe_cap = 1
        for run_len in range(2, cap + 1):
            if value > max_coeff:
                break
            safe_cap = run_len
            if run_len == cap:
                break
            if value > max_coeff // base:
                break
            value *= base
        return safe_cap

    def _segments_for_band(self, r_full: int, band_k):
        if band_k is None:
            return [(0, r_full)]
        band_k = int(band_k)
        if band_k <= 0 or r_full <= 0:
            return []
        top_end = min(band_k, r_full)
        bottom_start = max(r_full - band_k, 0)
        if bottom_start <= top_end:
            return [(0, r_full)]
        return [(0, top_end), (bottom_start, r_full)]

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
                        model.Add(penalty == (2 * run_len[i + 1] - 3)).OnlyEnforceIf(
                            apply_penalty
                        )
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

    def _build_banded_lexi_penalties(self, model, vars, data):
        angle = vars["angle"]
        active = vars["active"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        band_k = data.get("adjacency_band_k")
        P = data["P"]
        max_len_track = self._resolve_max_len_track()

        none_symbol = 4
        penalties = []
        segments = self._segments_for_band(R_full, band_k)
        if not segments:
            return penalties
        for seg_idx, (start, end) in enumerate(segments):
            seg_len = end - start
            if seg_len < 2:
                continue
            base = seg_len + 1
            cap = min(max_len_track, seg_len)
            cap = self._safe_cap(base, cap)
            # Auto-cap to keep penalty * weight within 64-bit objective limits.
            if cap < 2:
                continue

            run_penalties = [0] * (cap + 1)
            value = 1
            for run_len in range(2, cap + 1):
                run_penalties[run_len] = value
                value *= base
            max_penalty = run_penalties[-1]
            penalty_table = [
                (run_len, run_penalties[run_len]) for run_len in range(cap + 1)
            ]
            advance_table = [
                (run_len, min(run_len + 1, cap)) for run_len in range(cap + 1)
            ]

            for p in range(P):
                prev_angle = [
                    model.NewIntVar(
                        0, none_symbol, f"same_prev_angle_{p}_{seg_idx}_{i}"
                    )
                    for i in range(seg_len + 1)
                ]
                run_len = [
                    model.NewIntVar(0, cap, f"same_run_len_{p}_{seg_idx}_{i}")
                    for i in range(seg_len + 1)
                ]
                model.Add(prev_angle[0] == none_symbol)
                model.Add(run_len[0] == 0)
                for offset, r_full in enumerate(range(start, end)):
                    r_idx = row_map[r_full] if row_map else r_full
                    kept = active[r_idx][p]
                    angle_i = angle[r_idx]

                    same = _bool_eq(
                        model,
                        prev_angle[offset],
                        angle_i,
                        f"same_eq_{p}_{seg_idx}_{offset}",
                    )

                    model.AddAllowedAssignments(
                        [run_len[offset], run_len[offset + 1]], advance_table
                    ).OnlyEnforceIf([kept, same])
                    model.Add(run_len[offset + 1] == 1).OnlyEnforceIf(
                        [kept, same.Not()]
                    )
                    model.Add(run_len[offset + 1] == run_len[offset]).OnlyEnforceIf(
                        kept.Not()
                    )

                    penalty = model.NewIntVar(
                        0, max_penalty, f"same_penalty_{p}_{seg_idx}_{offset}"
                    )
                    model.Add(penalty == 0).OnlyEnforceIf(kept.Not())
                    model.Add(penalty == 0).OnlyEnforceIf(same.Not())
                    model.AddAllowedAssignments(
                        [run_len[offset + 1], penalty], penalty_table
                    ).OnlyEnforceIf([kept, same])
                    penalties.append(penalty)

                    model.Add(prev_angle[offset + 1] == angle_i).OnlyEnforceIf(kept)
                    model.Add(
                        prev_angle[offset + 1] == prev_angle[offset]
                    ).OnlyEnforceIf(kept.Not())
        return penalties

    def add_soft(self, model, vars, data):
        penalties = []
        impl = self._impl()
        if impl == "legacy":
            penalty_terms = self._build_linear_penalties(model, vars, data)
        elif impl == "banded_lexi":
            penalty_terms = self._build_banded_lexi_penalties(model, vars, data)
        else:
            raise ValueError(f"Unknown SameAngleAdjacency impl: {impl}")
        for penalty in penalty_terms:
            penalties.append((penalty, self.config.weight))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        raise NotImplementedError("SameAngleAdjacency is SOFT-only.")


__all__ = ["SameAngleAdjacencyRule"]
