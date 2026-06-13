from __future__ import annotations

from sst.model.types import CountsSemantics
from sst.rules.base import Rule


def _parse_bool(value, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "1", "yes", "y", "t"):
            return True
        if text in ("false", "0", "no", "n", "f"):
            return False
    return default


class RegularDistributionRule(Rule):
    name = "RegularDistribution"
    supports_hard = False

    def add_soft(self, model, vars, data):
        params = self.config.params or {}
        impl = params.get("impl", "strided")
        impl_text = str(impl).strip().lower()
        if impl_text == "legacy":
            return self._add_soft_legacy(model, vars, data)
        if impl_text == "strided":
            return self._add_soft_strided(model, vars, data)
        raise ValueError(f"Unknown RegularDistribution impl: {impl}")

    def _auto_stride(self, r_full: int) -> int:
        if r_full <= 24:
            return 1
        if r_full <= 48:
            return 2
        if r_full <= 96:
            return 4
        return 6

    def _resolve_stride(self, r_full: int) -> int:
        params = self.config.params or {}
        stride = params.get("stride")
        if stride is None:
            stride = self._auto_stride(r_full)
        else:
            stride = int(stride)
        if stride < 1:
            stride = 1
        return stride

    def _resolve_cluster_stride(self, stride: int) -> int:
        params = self.config.params or {}
        cluster_stride = params.get("cluster_stride", stride)
        if cluster_stride is None:
            cluster_stride = stride
        cluster_stride = int(cluster_stride)
        if cluster_stride < 1:
            cluster_stride = 1
        return cluster_stride

    def _add_soft_legacy(self, model, vars, data):
        cell_is = vars["cell_is"]
        active = vars["active"]
        count_theta = vars["count_theta"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model", list(range(R)))
        P = data["P"]
        params = self.config.params or {}
        cluster_window = int(params.get("cluster_window", 3))
        cluster_k = int(params.get("cluster_k", 2))
        cluster_weight = int(params.get("cluster_weight", 1))
        disable_zero_skip = _parse_bool(params.get("disable_zero_skip"), False)
        target_counts = data.get("target_counts")
        skip_zero = target_counts is not None and not disable_zero_skip
        counts_semantics = data.get("counts_semantics", CountsSemantics.EXACT)
        is_exact = (
            counts_semantics == CountsSemantics.EXACT
            or str(counts_semantics).upper() == "EXACT"
        )
        penalties = []
        if R_full <= 0:
            return penalties
        for p in range(P):
            t = data["T"][p]
            if t <= 0:
                continue
            cum_active = []
            prev_active = None
            for r_full in range(R_full):
                r = row_map[r_full]
                prefix = model.NewIntVar(0, t, f"reg_active_{p}_{r_full}")
                if r_full == 0:
                    model.Add(prefix == active[r][p])
                else:
                    model.Add(prefix == prev_active + active[r][p])
                prev_active = prefix
                cum_active.append(prefix)
            for a in range(4):
                if skip_zero and target_counts[p][a] == 0:
                    continue
                prev = None
                for r_full in range(R_full):
                    r = row_map[r_full]
                    cum = model.NewIntVar(0, t, f"cum_{p}_{a}_{r_full}")
                    if r_full == 0:
                        model.Add(cum == cell_is[r][p][a])
                    else:
                        model.Add(cum == prev + cell_is[r][p][a])
                    prev = cum
                    max_dev = t * t
                    diff = model.NewIntVar(0, max_dev, f"reg_diff_{p}_{a}_{r_full}")
                    if target_counts is not None and is_exact:
                        target = int(target_counts[p][a])
                        pos_expr = cum_active[r_full] * target
                    else:
                        pos_expr = model.NewIntVar(
                            0, max_dev, f"reg_pos_count_{p}_{a}_{r_full}"
                        )
                        model.AddMultiplicationEquality(
                            pos_expr, [cum_active[r_full], count_theta[p][a]]
                        )
                    model.AddAbsEquality(diff, cum * t - pos_expr)
                    gate = active[r][p]
                    term = model.NewIntVar(
                        0, max_dev, f"reg_diff_kept_{p}_{a}_{r_full}"
                    )
                    model.Add(term == diff).OnlyEnforceIf(gate)
                    model.Add(term == 0).OnlyEnforceIf(gate.Not())
                    penalties.append((term, self.config.weight))
            if cluster_window > 1 and cluster_window <= R_full:
                for a in range(4):
                    if skip_zero and target_counts[p][a] == 0:
                        continue
                    for start in range(R_full - cluster_window + 1):
                        window_cells = []
                        for r_full in range(start, start + cluster_window):
                            r = row_map[r_full]
                            window_cells.append(cell_is[r][p][a])
                        count = model.NewIntVar(
                            0, cluster_window, f"reg_cluster_count_{p}_{a}_{start}"
                        )
                        model.Add(count == sum(window_cells))
                        excess = model.NewIntVar(
                            0, cluster_window, f"reg_cluster_excess_{p}_{a}_{start}"
                        )
                        model.Add(excess >= count - cluster_k)
                        penalties.append((excess, self.config.weight * cluster_weight))
        return penalties

    def _add_soft_strided(self, model, vars, data):
        cell_is = vars["cell_is"]
        active = vars["active"]
        count_theta = vars["count_theta"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model", list(range(R)))
        P = data["P"]
        params = self.config.params or {}

        stride = self._resolve_stride(R_full)
        use_l2 = _parse_bool(params.get("use_l2"), False)
        cluster_window = int(params.get("cluster_window", 3))
        cluster_k = int(params.get("cluster_k", 2))
        cluster_weight = int(params.get("cluster_weight", 1))
        enable_cluster = _parse_bool(params.get("enable_cluster"), True)
        scale_by_stride = _parse_bool(params.get("scale_by_stride"), True)
        scale_by_cluster_stride = _parse_bool(
            params.get("scale_by_cluster_stride"), True
        )
        scale_mode = params.get("scale_mode")
        if scale_mode is not None:
            mode_text = str(scale_mode).strip().lower()
            if mode_text == "none":
                scale_by_stride = False
                scale_by_cluster_stride = False
            elif mode_text != "linear":
                raise ValueError(
                    f"Unknown RegularDistribution scale_mode: {scale_mode}"
                )
        cluster_stride = self._resolve_cluster_stride(stride)
        disable_zero_skip = _parse_bool(params.get("disable_zero_skip"), False)
        target_counts = data.get("target_counts")
        skip_zero = target_counts is not None and not disable_zero_skip
        counts_semantics = data.get("counts_semantics", CountsSemantics.EXACT)
        is_exact = (
            counts_semantics == CountsSemantics.EXACT
            or str(counts_semantics).upper() == "EXACT"
        )

        checkpoints = list(range(stride - 1, R_full, stride))
        if not checkpoints or checkpoints[-1] != R_full - 1:
            checkpoints.append(R_full - 1)

        penalties = []
        if R_full <= 0:
            return penalties
        prefix_weight = (
            self.config.weight * stride if scale_by_stride else self.config.weight
        )
        cluster_weight_effective = self.config.weight * cluster_weight
        if scale_by_cluster_stride:
            cluster_weight_effective *= cluster_stride
        for p in range(P):
            t = data["T"][p]
            if t <= 0:
                continue
            cum_active_at = {}
            seg_has_active_at = {}
            prev_active_cum = None
            prev_full_active = -1
            for cp in checkpoints:
                seg_active_vars = []
                for r_full in range(prev_full_active + 1, cp + 1):
                    r = row_map[r_full]
                    seg_active_vars.append(active[r][p])
                seg_len = cp - prev_full_active
                seg_active = model.NewIntVar(0, seg_len, f"reg_seg_active_{p}_{cp}")
                model.Add(
                    seg_active == (sum(seg_active_vars) if seg_active_vars else 0)
                )
                seg_has_active = model.NewBoolVar(f"reg_seg_has_active_{p}_{cp}")
                model.Add(seg_active >= 1).OnlyEnforceIf(seg_has_active)
                model.Add(seg_active == 0).OnlyEnforceIf(seg_has_active.Not())

                cum_active = model.NewIntVar(0, t, f"reg_cum_active_{p}_{cp}")
                if prev_active_cum is None:
                    model.Add(cum_active == seg_active)
                else:
                    model.Add(cum_active == prev_active_cum + seg_active)
                prev_active_cum = cum_active
                prev_full_active = cp
                cum_active_at[cp] = cum_active
                seg_has_active_at[cp] = seg_has_active
            for a in range(4):
                if skip_zero and target_counts[p][a] == 0:
                    continue
                prev_cum = None
                prev_full = -1
                for cp in checkpoints:
                    seg_cells = []
                    for r_full in range(prev_full + 1, cp + 1):
                        r = row_map[r_full]
                        seg_cells.append(cell_is[r][p][a])
                    seg_expr = sum(seg_cells) if seg_cells else 0
                    cum = model.NewIntVar(0, t, f"reg_cum_{p}_{a}_{cp}")
                    if prev_cum is None:
                        model.Add(cum == seg_expr)
                    else:
                        model.Add(cum == prev_cum + seg_expr)
                    prev_cum = cum
                    prev_full = cp
                    max_dev = t * t
                    abs_dev = model.NewIntVar(0, max_dev, f"reg_diff_{p}_{a}_{cp}")
                    if target_counts is not None and is_exact:
                        target = int(target_counts[p][a])
                        pos_expr = cum_active_at[cp] * target
                    else:
                        pos_expr = model.NewIntVar(
                            0, max_dev, f"reg_pos_count_{p}_{a}_{cp}"
                        )
                        model.AddMultiplicationEquality(
                            pos_expr, [cum_active_at[cp], count_theta[p][a]]
                        )
                    model.AddAbsEquality(abs_dev, cum * t - pos_expr)
                    seg_has_active = seg_has_active_at[cp]
                    if use_l2:
                        sq = model.NewIntVar(
                            0, max_dev * max_dev, f"reg_diff_sq_{p}_{a}_{cp}"
                        )
                        model.AddMultiplicationEquality(sq, [abs_dev, abs_dev])
                        term = model.NewIntVar(
                            0, max_dev * max_dev, f"reg_diff_sq_kept_{p}_{a}_{cp}"
                        )
                        model.Add(term == sq).OnlyEnforceIf(seg_has_active)
                        model.Add(term == 0).OnlyEnforceIf(seg_has_active.Not())
                        penalties.append((term, prefix_weight))
                    else:
                        term = model.NewIntVar(
                            0, max_dev, f"reg_diff_kept_{p}_{a}_{cp}"
                        )
                        model.Add(term == abs_dev).OnlyEnforceIf(seg_has_active)
                        model.Add(term == 0).OnlyEnforceIf(seg_has_active.Not())
                        penalties.append((term, prefix_weight))

        if (
            enable_cluster
            and cluster_window > 1
            and cluster_window <= R_full
            and cluster_k < cluster_window
        ):
            for p in range(P):
                for a in range(4):
                    if skip_zero and target_counts[p][a] == 0:
                        continue
                    for start in range(0, R_full - cluster_window + 1, cluster_stride):
                        window_cells = []
                        for r_full in range(start, start + cluster_window):
                            r = row_map[r_full]
                            window_cells.append(cell_is[r][p][a])
                        window_sum = sum(window_cells) if window_cells else 0
                        excess = model.NewIntVar(
                            0, cluster_window, f"reg_cluster_excess_{p}_{a}_{start}"
                        )
                        model.Add(excess >= window_sum - cluster_k)
                        penalties.append((excess, cluster_weight_effective))
        return penalties

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        raise NotImplementedError("RegularDistribution is SOFT-only.")


__all__ = ["RegularDistributionRule"]
