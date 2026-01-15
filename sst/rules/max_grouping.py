from __future__ import annotations

from typing import List, Tuple

from ortools.sat.python import cp_model

from sst.rules.base import Rule, _bool_and, _bool_eq, _enforce_if


def _build_group_automaton(
    max_group: int, drop_symbol: int
) -> Tuple[int, List[int], List[Tuple[int, int, int]]]:
    start_state = 0

    def state(angle: int, run_len: int) -> int:
        return 1 + angle * max_group + (run_len - 1)

    num_states = 1 + 4 * max_group
    accept_states = list(range(num_states))
    transitions = []
    transitions.append((start_state, drop_symbol, start_state))
    for a in range(4):
        transitions.append((start_state, a, state(a, 1)))
    for a in range(4):
        for run in range(1, max_group + 1):
            s = state(a, run)
            transitions.append((s, drop_symbol, s))
            for b in range(4):
                if b == a:
                    if run < max_group:
                        transitions.append((s, b, state(a, run + 1)))
                else:
                    transitions.append((s, b, state(b, 1)))
    return start_state, accept_states, transitions


class MaxGroupingRule(Rule):
    name = "MaxGrouping"
    supports_soft = False

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        angle = vars["angle"]
        active = vars["active"]
        R = data["R"]
        R_full = data.get("R_full", R)
        row_map = data.get("row_map_full_to_model")
        P = data["P"]
        max_group = int(self.config.params.get("max_group", 3))
        use_linear = bool(self.config.params.get("assumption_friendly", False))
        if use_linear:
            self._apply_grouping_linear(
                model,
                vars,
                data,
                max_group,
                assumption,
            )
            return
        drop_symbol = 4
        start_state, accept_states, transitions = _build_group_automaton(max_group, drop_symbol)
        for p in range(P):
            symbols = []
            for r in range(R_full):
                r_idx = row_map[r] if row_map else r
                sym = model.NewIntVar(0, drop_symbol, f"sym_{r}_{p}")
                model.Add(sym == drop_symbol).OnlyEnforceIf(active[r_idx][p].Not())
                model.Add(sym == angle[r_idx]).OnlyEnforceIf(active[r_idx][p])
                symbols.append(sym)
            _enforce_if(
                model.AddAutomaton(symbols, start_state, accept_states, transitions),
                assumption,
            )

    def add_soft(self, model, vars, data):
        return []

    def _apply_grouping_linear(
        self,
        model: cp_model.CpModel,
        vars,
        data,
        max_group: int,
        assumption=None,
    ) -> None:
        next_is_k = vars.get("next_is_k")
        if next_is_k is None:
            raise ValueError("Grouping linearization requires adjacency variables.")
        angle = vars["angle"]
        active = vars["active"]
        R_full = data["R_full"]
        row_map = data.get("row_map_full_to_model", list(range(R_full)))
        P = data["P"]
        for p in range(P):
            run = [
                model.NewIntVar(0, max_group, f"group_run_{p}_{r}")
                for r in range(R_full)
            ]
            for r in range(R_full):
                r_idx = row_map[r]
                run_nexts = []
                for k in range(r + 1, R_full):
                    adj = next_is_k[r][k][p]
                    if adj is None:
                        continue
                    k_idx = row_map[k]
                    same_angle = _bool_eq(
                        model,
                        angle[r_idx],
                        angle[k_idx],
                        f"group_same_{p}_{r}_{k}",
                    )
                    same_adj = _bool_and(
                        model, [adj, same_angle], f"group_same_adj_{p}_{r}_{k}"
                    )
                    run_next = model.NewIntVar(
                        0, max_group, f"group_run_next_{p}_{r}_{k}"
                    )
                    _enforce_if(model.Add(run_next <= run[k]), assumption)
                    _enforce_if(
                        model.Add(run_next <= max_group * same_adj), assumption
                    )
                    _enforce_if(
                        model.Add(run_next >= run[k] - max_group * (1 - same_adj)),
                        assumption,
                    )
                    run_nexts.append(run_next)
                _enforce_if(
                    model.Add(run[r] == active[r_idx][p] + sum(run_nexts)),
                    assumption,
                )
                _enforce_if(model.Add(run[r] <= max_group), assumption)


__all__ = ["MaxGroupingRule"]
