from __future__ import annotations

from sst.model.types import ANGLE_INDEX
from sst.rules.base import Rule, _bool_neq, _enforce_if
from sst.rules.dropoff_helpers import ensure_drop_event_angles


class DropOffPairingRule(Rule):
    name = "DropOffPairing"

    def apply_hard(self, model, vars, data, assumption=None) -> None:
        R_full = data.get("R_full", data["R"])
        P = data["P"]
        drop_event_angle = ensure_drop_event_angles(model, vars, data)
        pair_0_90 = bool(self.config.params.get("pair_0_90", True))
        pair_pm45 = bool(self.config.params.get("pair_pm45", True))
        idx0 = ANGLE_INDEX["0"]
        idx90 = ANGLE_INDEX["90"]
        idx_plus = ANGLE_INDEX["+45"]
        idx_minus = ANGLE_INDEX["-45"]
        for r in range(R_full):
            mirror = R_full - 1 - r
            if r >= mirror:
                continue
            for p in range(P - 1):
                if pair_0_90:
                    _enforce_if(
                        model.Add(
                            drop_event_angle[r][p][idx0]
                            == drop_event_angle[mirror][p][idx0]
                        ),
                        assumption,
                    )
                    _enforce_if(
                        model.Add(
                            drop_event_angle[r][p][idx90]
                            == drop_event_angle[mirror][p][idx90]
                        ),
                        assumption,
                    )
                if pair_pm45:
                    _enforce_if(
                        model.Add(
                            drop_event_angle[r][p][idx_plus]
                            == drop_event_angle[mirror][p][idx_minus]
                        ),
                        assumption,
                    )
                    _enforce_if(
                        model.Add(
                            drop_event_angle[r][p][idx_minus]
                            == drop_event_angle[mirror][p][idx_plus]
                        ),
                        assumption,
                    )

    def add_soft(self, model, vars, data):
        R_full = data.get("R_full", data["R"])
        P = data["P"]
        drop_event_angle = ensure_drop_event_angles(model, vars, data)
        pair_0_90 = bool(self.config.params.get("pair_0_90", True))
        pair_pm45 = bool(self.config.params.get("pair_pm45", True))
        idx0 = ANGLE_INDEX["0"]
        idx90 = ANGLE_INDEX["90"]
        idx_plus = ANGLE_INDEX["+45"]
        idx_minus = ANGLE_INDEX["-45"]
        penalties = []
        for r in range(R_full):
            mirror = R_full - 1 - r
            if r >= mirror:
                continue
            for p in range(P - 1):
                if pair_0_90:
                    mismatch0 = _bool_neq(
                        model,
                        drop_event_angle[r][p][idx0],
                        drop_event_angle[mirror][p][idx0],
                        f"drop_pair_0_{r}_{p}",
                    )
                    mismatch90 = _bool_neq(
                        model,
                        drop_event_angle[r][p][idx90],
                        drop_event_angle[mirror][p][idx90],
                        f"drop_pair_90_{r}_{p}",
                    )
                    penalties.append((mismatch0, self.config.weight))
                    penalties.append((mismatch90, self.config.weight))
                if pair_pm45:
                    mismatch_plus = _bool_neq(
                        model,
                        drop_event_angle[r][p][idx_plus],
                        drop_event_angle[mirror][p][idx_minus],
                        f"drop_pair_plus_{r}_{p}",
                    )
                    mismatch_minus = _bool_neq(
                        model,
                        drop_event_angle[r][p][idx_minus],
                        drop_event_angle[mirror][p][idx_plus],
                        f"drop_pair_minus_{r}_{p}",
                    )
                    penalties.append((mismatch_plus, self.config.weight))
                    penalties.append((mismatch_minus, self.config.weight))
        return penalties


__all__ = ["DropOffPairingRule"]
