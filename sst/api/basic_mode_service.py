from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from sst.model.types import CountsSemantics, RuleConfig
from sst.abd import clone_materials_config
from sst.rules import (
    BalanceRule,
    BucklingPlacementRule,
    CouplingRule,
    DropOffPackageRule,
    DropOffPairingRule,
    DropOffStrategyRule,
    DropOffSymmetryRule,
    DropOffUniformRule,
    ExternalPliesRule,
    GeneralDisorientationRule,
    InterlaminarShearRule,
    LateralBendingRule,
    MaxGroupingRule,
    NoNearMidplaneDropRule,
    NoSurfaceDropRule,
    OrientationPercentageRule,
    RegularDistributionRule,
    SameAngleAdjacencyRule,
    SymmetryRule,
)
from sst.rules.dropoff_strategy import (
    DEFAULT_STRATEGY_ID,
    DropOffStrategyId,
    normalize_strategy_id,
)
from sst.solve import SSTProblem, solve_n_best, solve_single_best, solve_timed
from sst.solve.validation import InputValidator
from sst.rules.base import Rule, _normalize_angle_value
from sst.validation.orientation_percentage import (
    evaluate_orientation_percentage_panels,
    format_orientation_percentage_message,
    normalize_orientation_pct_params,
)
from sst.scoring.dropoff import drop_quality_metrics


_ANGLE_KEYS = ("0", "90", "+45", "-45")
_COUNT_FIELDS = ("count0", "count90", "count45", "countm45")
_DROP_OFF_DEFAULT_WEIGHT = 10
_DROP_OFF_DEFAULT_PARAMS = {
    "surface_guard_rows": 2,
    # SAWTOOTH-only (UI exposes when SAWTOOTH is selected).
    "valley_count_weight": 1,
    "valley_depth_weight": 1,
    # SAWTOOTH_ANGLE-only (API param; UI uses defaults).
    "angle_valley_count_weight": 1,
    "angle_valley_depth_weight": 1,
    # PLY_DROP_ALTERNATION-only: same-angle consecutive-boundary penalty weight.
    "cross_boundary_weight": 1,
    # SAME_ANGLE_ORDER_BREAK-only: contiguous same-angle row window size.
    "same_angle_order_window": 3,
    # API-only (not exposed in UI): error on unknown strategy ids.
    "strict_strategy_id": False,
}


def _rule_key(name: str) -> str:
    return "".join(ch for ch in name.lower() if ch.isalnum())


_RULES_REGISTRY = {
    _rule_key(rule.name): rule
    for rule in [
        BalanceRule,
        BucklingPlacementRule,
        CouplingRule,
        DropOffPackageRule,
        DropOffPairingRule,
        DropOffStrategyRule,
        DropOffSymmetryRule,
        DropOffUniformRule,
        ExternalPliesRule,
        GeneralDisorientationRule,
        InterlaminarShearRule,
        LateralBendingRule,
        MaxGroupingRule,
        NoNearMidplaneDropRule,
        NoSurfaceDropRule,
        OrientationPercentageRule,
        RegularDistributionRule,
        SameAngleAdjacencyRule,
        SymmetryRule,
    ]
}


@dataclass
class ValidationIssue:
    code: str
    message: str
    field_path: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    rule_name: Optional[str] = None
    requested_mode: Optional[str] = None
    applied_mode: Optional[str] = None
    reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        payload = {"code": self.code, "message": self.message}
        if self.field_path:
            payload["field_path"] = self.field_path
        if self.details:
            payload["details"] = dict(self.details)
        if self.rule_name:
            payload["rule_name"] = self.rule_name
        if self.requested_mode:
            payload["requested_mode"] = self.requested_mode
        if self.applied_mode:
            payload["applied_mode"] = self.applied_mode
        if self.reason:
            payload["reason"] = self.reason
        return payload


@dataclass
class BasicModeResponse:
    status: str
    api_version: str = "basic_mode_api_v1"
    errors: List[ValidationIssue] = field(default_factory=list)
    warnings: List[ValidationIssue] = field(default_factory=list)
    solutions: List[Dict[str, Any]] = field(default_factory=list)
    solver: Dict[str, Any] = field(default_factory=dict)
    artifacts: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "api_version": self.api_version,
            "errors": [issue.to_dict() for issue in self.errors],
            "warnings": [issue.to_dict() for issue in self.warnings],
            "solutions": list(self.solutions),
            "solver": dict(self.solver),
            "artifacts": dict(self.artifacts),
        }


@dataclass
class _SimpleRecord:
    grid: List[List[str]]
    objective_value: Optional[int]
    status: str
    attempt: int
    seed: int
    time_s: float
    stage: str


def _coerce_int(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("bool is not an int")
    if isinstance(value, float) and not value.is_integer():
        raise ValueError("float is not an int")
    return int(value)


def _coerce_bool(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "yes", "1", "on"):
            return True
        if text in ("false", "no", "0", "off"):
            return False
    return None


def _default_drop_off_config() -> Dict[str, Any]:
    return {
        "enabled": True,
        "strategy_id": DEFAULT_STRATEGY_ID.value,
        "strategy_id_raw": None,
        "weight": _DROP_OFF_DEFAULT_WEIGHT,
        "params": dict(_DROP_OFF_DEFAULT_PARAMS),
        "explicit": False,
    }


def _clamp_drop_off_param(
    name: str,
    value: Any,
    default: int,
    min_value: int,
    max_value: int,
    warnings: List[ValidationIssue],
    field_path: str,
) -> int:
    raw = value
    try:
        parsed = _coerce_int(value)
    except Exception:
        warnings.append(
            ValidationIssue(
                code="DROP_OFF_PARAM_INVALID",
                message=f"{name} must be an integer; using default {default}.",
                field_path=field_path,
                details={"param": name, "value": raw, "default": default},
            )
        )
        return default
    if parsed < min_value or parsed > max_value:
        clamped = max(min_value, min(parsed, max_value))
        warnings.append(
            ValidationIssue(
                code="DROP_OFF_PARAM_CLAMPED",
                message=f"{name} adjusted to {clamped}.",
                field_path=field_path,
                details={"param": name, "value": raw, "applied": clamped},
            )
        )
        return clamped
    return parsed


def _normalize_drop_off_params(
    params: Dict[str, Any],
    warnings: List[ValidationIssue],
    *,
    r_full: Optional[int],
    field_prefix: str,
) -> Dict[str, Any]:
    normalized: Dict[str, Any] = {}
    r_full_val = max(0, int(r_full or 0))
    max_surface = max(0, r_full_val // 4)

    normalized["surface_guard_rows"] = _clamp_drop_off_param(
        "surface_guard_rows",
        (params or {}).get(
            "surface_guard_rows", _DROP_OFF_DEFAULT_PARAMS["surface_guard_rows"]
        ),
        _DROP_OFF_DEFAULT_PARAMS["surface_guard_rows"],
        0,
        max_surface,
        warnings,
        f"{field_prefix}.surface_guard_rows",
    )

    normalized["valley_count_weight"] = _clamp_drop_off_param(
        "valley_count_weight",
        (params or {}).get(
            "valley_count_weight", _DROP_OFF_DEFAULT_PARAMS["valley_count_weight"]
        ),
        _DROP_OFF_DEFAULT_PARAMS["valley_count_weight"],
        0,
        1_000_000,
        warnings,
        f"{field_prefix}.valley_count_weight",
    )

    normalized["valley_depth_weight"] = _clamp_drop_off_param(
        "valley_depth_weight",
        (params or {}).get(
            "valley_depth_weight", _DROP_OFF_DEFAULT_PARAMS["valley_depth_weight"]
        ),
        _DROP_OFF_DEFAULT_PARAMS["valley_depth_weight"],
        0,
        1_000_000,
        warnings,
        f"{field_prefix}.valley_depth_weight",
    )

    normalized["angle_valley_count_weight"] = _clamp_drop_off_param(
        "angle_valley_count_weight",
        (params or {}).get(
            "angle_valley_count_weight",
            _DROP_OFF_DEFAULT_PARAMS["angle_valley_count_weight"],
        ),
        _DROP_OFF_DEFAULT_PARAMS["angle_valley_count_weight"],
        0,
        1_000_000,
        warnings,
        f"{field_prefix}.angle_valley_count_weight",
    )

    normalized["angle_valley_depth_weight"] = _clamp_drop_off_param(
        "angle_valley_depth_weight",
        (params or {}).get(
            "angle_valley_depth_weight",
            _DROP_OFF_DEFAULT_PARAMS["angle_valley_depth_weight"],
        ),
        _DROP_OFF_DEFAULT_PARAMS["angle_valley_depth_weight"],
        0,
        1_000_000,
        warnings,
        f"{field_prefix}.angle_valley_depth_weight",
    )

    normalized["cross_boundary_weight"] = _clamp_drop_off_param(
        "cross_boundary_weight",
        (params or {}).get(
            "cross_boundary_weight", _DROP_OFF_DEFAULT_PARAMS["cross_boundary_weight"]
        ),
        _DROP_OFF_DEFAULT_PARAMS["cross_boundary_weight"],
        0,
        1_000_000,
        warnings,
        f"{field_prefix}.cross_boundary_weight",
    )

    normalized["same_angle_order_window"] = _clamp_drop_off_param(
        "same_angle_order_window",
        (params or {}).get(
            "same_angle_order_window",
            _DROP_OFF_DEFAULT_PARAMS["same_angle_order_window"],
        ),
        _DROP_OFF_DEFAULT_PARAMS["same_angle_order_window"],
        3,
        1_000_000,
        warnings,
        f"{field_prefix}.same_angle_order_window",
    )

    strict_raw = (params or {}).get(
        "strict_strategy_id", _DROP_OFF_DEFAULT_PARAMS["strict_strategy_id"]
    )
    strict_bool = _coerce_bool(strict_raw)
    if strict_bool is None:
        warnings.append(
            ValidationIssue(
                code="DROP_OFF_PARAM_INVALID",
                message="strict_strategy_id must be a boolean; using default False.",
                field_path=f"{field_prefix}.strict_strategy_id",
                details={
                    "param": "strict_strategy_id",
                    "value": strict_raw,
                    "default": False,
                },
            )
        )
        strict_bool = False
    normalized["strict_strategy_id"] = bool(strict_bool)
    return normalized


def _parse_drop_off_config(
    cfg: Any,
    errors: List[ValidationIssue],
    warnings: List[ValidationIssue],
    *,
    r_full: Optional[int],
) -> Dict[str, Any]:
    if cfg is None:
        return _default_drop_off_config()
    if not isinstance(cfg, dict):
        errors.append(
            ValidationIssue(
                code="DROP_OFF_INVALID",
                message="drop_off must be an object.",
                field_path="drop_off",
            )
        )
        return _default_drop_off_config()

    enabled = cfg.get("enabled", True)
    if not isinstance(enabled, bool):
        errors.append(
            ValidationIssue(
                code="DROP_OFF_INVALID",
                message="drop_off.enabled must be a boolean.",
                field_path="drop_off.enabled",
            )
        )
        enabled = True

    params = cfg.get("params", {})
    if params is None:
        params = {}
    if not isinstance(params, dict):
        errors.append(
            ValidationIssue(
                code="DROP_OFF_PARAMS_INVALID",
                message="drop_off.params must be an object.",
                field_path="drop_off.params",
            )
        )
        params = {}

    strategy_top = cfg.get("strategy_id")
    strategy_param = params.get("strategy_id")

    params = _normalize_drop_off_params(
        params, warnings, r_full=r_full, field_prefix="drop_off.params"
    )

    # drop_off.strategy_id is authoritative; fall back to params.strategy_id for legacy clients only.
    strategy_raw = (
        strategy_top
        if strategy_top is not None and str(strategy_top).strip()
        else strategy_param
    )
    strategy_id, strategy_status, _ = normalize_strategy_id(strategy_raw)

    if (
        strategy_status == "unknown"
        and strategy_raw is not None
        and str(strategy_raw).strip()
    ):
        if bool(params.get("strict_strategy_id", False)):
            allowed = [
                DropOffStrategyId.FAST.value,
                DropOffStrategyId.SAWTOOTH.value,
                DropOffStrategyId.SAWTOOTH_ANGLE.value,
                DropOffStrategyId.PLY_DROP_ALTERNATION.value,
                DropOffStrategyId.SAME_ANGLE_ORDER_BREAK.value,
                DropOffStrategyId.SAWTOOTH_CROSS.value,
            ]
            raise ValueError(
                f"Unknown drop_off strategy '{strategy_raw}'. "
                f"Allowed: {', '.join(allowed)}."
            )
        warnings.append(
            ValidationIssue(
                code="DROP_OFF_STRATEGY_UNKNOWN",
                message=f"Unknown drop_off strategy '{strategy_raw}'; using {strategy_id.value}.",
                field_path="drop_off.strategy_id",
                details={
                    "strategy_id": str(strategy_raw),
                    "applied": strategy_id.value,
                },
            )
        )

    weight = cfg.get("weight", _DROP_OFF_DEFAULT_WEIGHT)
    try:
        weight = _coerce_int(weight)
    except TypeError, ValueError:
        errors.append(
            ValidationIssue(
                code="DROP_OFF_WEIGHT_INVALID",
                message="drop_off.weight must be an integer.",
                field_path="drop_off.weight",
            )
        )
        weight = _DROP_OFF_DEFAULT_WEIGHT
    if weight < 0:
        errors.append(
            ValidationIssue(
                code="DROP_OFF_WEIGHT_INVALID",
                message="drop_off.weight must be >= 0.",
                field_path="drop_off.weight",
            )
        )
        weight = max(0, weight)

    return {
        "enabled": enabled,
        "strategy_id": strategy_id.value,
        "weight": weight,
        "params": params,
        "strategy_id_raw": strategy_raw,
        "strategy_id_params_raw": strategy_param,
        "explicit": True,
    }


def _drop_off_config_from_rule(rule: DropOffStrategyRule) -> Dict[str, Any]:
    params = dict(rule.config.params or {})
    strategy_id = getattr(rule.config, "strategy_id", None)
    if strategy_id is None:
        strategy_id = params.get("strategy_id", DEFAULT_STRATEGY_ID.value)
    return {
        "enabled": rule.config.enabled,
        "strategy_id": str(strategy_id),
        "weight": int(rule.config.weight),
        "params": params,
        "explicit": True,
    }


def _drop_off_rule_from_config(cfg: Dict[str, Any]) -> Optional[DropOffStrategyRule]:
    if not cfg or not cfg.get("enabled", True):
        return None
    params = dict(cfg.get("params", {}))
    config = RuleConfig(
        enabled=True,
        mode="SOFT",
        weight=int(cfg.get("weight", _DROP_OFF_DEFAULT_WEIGHT)),
        params=params,
    )
    setattr(config, "strategy_id", cfg.get("strategy_id", DEFAULT_STRATEGY_ID.value))
    if "strategy_id_raw" in cfg:
        setattr(config, "strategy_id_raw", cfg.get("strategy_id_raw"))
    if "strategy_id_params_raw" in cfg:
        setattr(config, "strategy_id_params_raw", cfg.get("strategy_id_params_raw"))
    return DropOffStrategyRule(config)


def _parse_panels(panels: Any, errors: List[ValidationIssue]) -> List[Dict[str, Any]]:
    if panels is None or not isinstance(panels, list) or not panels:
        errors.append(
            ValidationIssue(
                code="PANEL_LIST_MISSING",
                message="Panels list is required for Basic Mode.",
                field_path="panels",
            )
        )
        return []

    parsed: List[Dict[str, Any]] = []
    for idx, panel in enumerate(panels):
        if not isinstance(panel, dict):
            errors.append(
                ValidationIssue(
                    code="PANEL_INVALID",
                    message="Panel entry must be an object.",
                    field_path=f"panels[{idx}]",
                )
            )
            continue
        name = panel.get("name") or f"P{idx + 1}"
        counts: Dict[str, int] = {}
        for field in _COUNT_FIELDS:
            if field not in panel:
                errors.append(
                    ValidationIssue(
                        code="PANEL_COUNT_MISSING",
                        message=f"{field} is required for Basic Mode.",
                        field_path=f"panels[{idx}].{field}",
                    )
                )
                counts[field] = 0
                continue
            try:
                value = _coerce_int(panel.get(field))
            except TypeError, ValueError:
                errors.append(
                    ValidationIssue(
                        code="PANEL_COUNT_INVALID",
                        message=f"{field} must be an integer.",
                        field_path=f"panels[{idx}].{field}",
                    )
                )
                counts[field] = 0
                continue
            if value < 0:
                errors.append(
                    ValidationIssue(
                        code="PANEL_COUNT_NEGATIVE",
                        message=f"{field} must be >= 0.",
                        field_path=f"panels[{idx}].{field}",
                    )
                )
            counts[field] = value
        thickness = sum(counts.values())
        parsed.append(
            {
                "name": str(name),
                "count0": counts["count0"],
                "count90": counts["count90"],
                "count45": counts["count45"],
                "countm45": counts["countm45"],
                "thickness": thickness,
            }
        )
    return parsed


def _parse_locks(
    locks_cfg: Any,
    errors: List[ValidationIssue],
    *,
    row_count: int,
    panel_count: int,
) -> Dict[Tuple[int, int], str]:
    if locks_cfg is None:
        return {}
    if not isinstance(locks_cfg, list):
        errors.append(
            ValidationIssue(
                code="LOCKS_INVALID",
                message="locks must be provided as a list.",
                field_path="locks",
            )
        )
        return {}

    parsed: Dict[Tuple[int, int], str] = {}
    for idx, entry in enumerate(locks_cfg):
        field_path = f"locks[{idx}]"
        if not isinstance(entry, dict):
            errors.append(
                ValidationIssue(
                    code="LOCK_INVALID",
                    message="Lock entry must be an object.",
                    field_path=field_path,
                )
            )
            continue
        row_raw = entry.get("row")
        panel_raw = entry.get("panel")
        value_raw = entry.get("value")
        try:
            if isinstance(row_raw, bool):
                raise ValueError
            row = int(row_raw)
        except Exception:
            errors.append(
                ValidationIssue(
                    code="LOCK_INDEX_INVALID",
                    message="Lock row must be an integer.",
                    field_path=f"{field_path}.row",
                )
            )
            continue
        try:
            if isinstance(panel_raw, bool):
                raise ValueError
            panel = int(panel_raw)
        except Exception:
            errors.append(
                ValidationIssue(
                    code="LOCK_INDEX_INVALID",
                    message="Lock panel must be an integer.",
                    field_path=f"{field_path}.panel",
                )
            )
            continue
        if row < 0 or panel < 0:
            errors.append(
                ValidationIssue(
                    code="LOCK_INDEX_INVALID",
                    message="Lock row and panel must be non-negative.",
                    field_path=field_path,
                )
            )
            continue
        if (
            row_count >= 0
            and panel_count >= 0
            and (row >= row_count or panel >= panel_count)
        ):
            errors.append(
                ValidationIssue(
                    code="LOCK_INDEX_OUT_OF_BOUNDS",
                    message=f"Lock ({row}, {panel}) is out of bounds.",
                    field_path=field_path,
                    details={
                        "row": row,
                        "panel": panel,
                        "row_count": row_count,
                        "panel_count": panel_count,
                    },
                )
            )
            continue
        try:
            idx_value = _normalize_angle_value(value_raw)
        except ValueError as exc:
            errors.append(
                ValidationIssue(
                    code="LOCK_VALUE_INVALID",
                    message=str(exc),
                    field_path=f"{field_path}.value",
                )
            )
            continue
        token = "DROP" if idx_value is None else _ANGLE_KEYS[int(idx_value)]
        key = (row, panel)
        existing = parsed.get(key)
        if existing is not None and existing != token:
            errors.append(
                ValidationIssue(
                    code="LOCK_DUPLICATE_CONFLICT",
                    message=f"Conflicting lock at ({row}, {panel}): {existing} vs {token}.",
                    field_path=field_path,
                )
            )
            continue
        parsed[key] = token
    return parsed


def _parse_rules(
    rules_cfg: Any,
    errors: List[ValidationIssue],
    warnings: List[ValidationIssue],
    *,
    r_full: Optional[int] = None,
) -> List[Any]:
    if rules_cfg is None:
        return []
    if not isinstance(rules_cfg, list):
        errors.append(
            ValidationIssue(
                code="RULES_INVALID",
                message="Rules must be provided as a list.",
                field_path="rules",
            )
        )
        return []
    rules: List[Any] = []
    seen_no_surface_drop = False
    pending_no_surface = 0
    for idx, entry in enumerate(rules_cfg):
        if isinstance(entry, Rule):
            rules.append(entry)
            continue
        if not isinstance(entry, dict):
            errors.append(
                ValidationIssue(
                    code="RULE_INVALID",
                    message="Rule entry must be an object.",
                    field_path=f"rules[{idx}]",
                )
            )
            continue
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(
                ValidationIssue(
                    code="RULE_NAME_MISSING",
                    message="Rule name is required.",
                    field_path=f"rules[{idx}].name",
                )
            )
            continue
        rule_cls = _RULES_REGISTRY.get(_rule_key(name))
        if rule_cls is None:
            errors.append(
                ValidationIssue(
                    code="RULE_NAME_UNKNOWN",
                    message=f"Unknown rule '{name}'.",
                    field_path=f"rules[{idx}].name",
                )
            )
            continue
        if _rule_key(name) == _rule_key("NoSurfaceDrop"):
            seen_no_surface_drop = True
        enabled = bool(entry.get("enabled", True))
        mode = str(entry.get("mode", "SOFT")).upper()
        if mode not in ("HARD", "SOFT"):
            errors.append(
                ValidationIssue(
                    code="RULE_MODE_INVALID",
                    message="Rule mode must be HARD or SOFT.",
                    field_path=f"rules[{idx}].mode",
                    details={"rule": name},
                )
            )
            continue
        weight = entry.get("weight", 1)
        try:
            weight = _coerce_int(weight)
        except TypeError, ValueError:
            errors.append(
                ValidationIssue(
                    code="RULE_WEIGHT_INVALID",
                    message="Rule weight must be an integer.",
                    field_path=f"rules[{idx}].weight",
                    details={"rule": name},
                )
            )
            continue
        if weight < 0:
            errors.append(
                ValidationIssue(
                    code="RULE_WEIGHT_INVALID",
                    message="Rule weight must be >= 0.",
                    field_path=f"rules[{idx}].weight",
                    details={"rule": name},
                )
            )
            continue
        supports_hard = getattr(rule_cls, "supports_hard", True)
        supports_soft = getattr(rule_cls, "supports_soft", True)
        params = entry.get("params", {})
        if params is None:
            params = {}
        if not isinstance(params, dict):
            errors.append(
                ValidationIssue(
                    code="RULE_PARAMS_INVALID",
                    message="Rule params must be an object.",
                    field_path=f"rules[{idx}].params",
                    details={"rule": name},
                )
            )
            continue
        if _rule_key(name) == _rule_key("BucklingPlacement"):
            max_power = 6
            distance_power = params.get("distance_power")
            if distance_power is not None:
                try:
                    distance_power = _coerce_int(distance_power)
                except TypeError, ValueError:
                    errors.append(
                        ValidationIssue(
                            code="RULE_PARAMS_INVALID",
                            message="distance_power must be an integer.",
                            field_path=f"rules[{idx}].params.distance_power",
                            details={"rule": name},
                        )
                    )
                    continue
                if distance_power < 1 or distance_power > max_power:
                    errors.append(
                        ValidationIssue(
                            code="RULE_PARAMS_INVALID",
                            message=f"distance_power must be between 1 and {max_power}.",
                            field_path=f"rules[{idx}].params.distance_power",
                            details={"rule": name},
                        )
                    )
                    continue
                params["distance_power"] = distance_power
            ignore_first = params.get("ignore_first_n_surface")
            if ignore_first is not None:
                try:
                    ignore_first = _coerce_int(ignore_first)
                except TypeError, ValueError:
                    errors.append(
                        ValidationIssue(
                            code="RULE_PARAMS_INVALID",
                            message="ignore_first_n_surface must be an integer.",
                            field_path=f"rules[{idx}].params.ignore_first_n_surface",
                            details={"rule": name},
                        )
                    )
                    continue
                if ignore_first < 0:
                    errors.append(
                        ValidationIssue(
                            code="RULE_PARAMS_INVALID",
                            message="ignore_first_n_surface must be >= 0.",
                            field_path=f"rules[{idx}].params.ignore_first_n_surface",
                            details={"rule": name},
                        )
                    )
                    continue
                if r_full is not None and r_full > 0:
                    max_ignore = max(0, (int(r_full) - 1) // 2)
                    if ignore_first > max_ignore:
                        errors.append(
                            ValidationIssue(
                                code="RULE_PARAMS_INVALID",
                                message=(
                                    "ignore_first_n_surface must be <= "
                                    f"{max_ignore} for the current stack thickness."
                                ),
                                field_path=f"rules[{idx}].params.ignore_first_n_surface",
                                details={"rule": name},
                            )
                        )
                        continue
                params["ignore_first_n_surface"] = ignore_first
        if _rule_key(name) == _rule_key("MaxGrouping"):
            max_group = params.get("max_group")
            if max_group is not None:
                try:
                    max_group = _coerce_int(max_group)
                except TypeError, ValueError:
                    errors.append(
                        ValidationIssue(
                            code="RULE_PARAMS_INVALID",
                            message="max_group must be an integer.",
                            field_path=f"rules[{idx}].params.max_group",
                            details={"rule": name},
                        )
                    )
                    continue
                if max_group <= 0:
                    errors.append(
                        ValidationIssue(
                            code="RULE_PARAMS_INVALID",
                            message="max_group must be > 0.",
                            field_path=f"rules[{idx}].params.max_group",
                            details={"rule": name},
                        )
                    )
                    continue
                params["max_group"] = max_group
        if _rule_key(name) == _rule_key("ExternalPlies"):
            if params.get("require_no_drop") and enabled:
                try:
                    n_surface = _coerce_int(params.get("n_surface_plies", 2))
                except TypeError, ValueError:
                    n_surface = 2
                pending_no_surface = max(pending_no_surface, n_surface)
                warnings.append(
                    ValidationIssue(
                        code="RULE_PARAM_DEPRECATED",
                        message=(
                            "ExternalPlies require_no_drop is deprecated; "
                            "migrated to NoSurfaceDrop HARD."
                        ),
                        field_path=f"rules[{idx}].params.require_no_drop",
                        rule_name="ExternalPlies",
                        reason="migrated_to_no_surface_drop",
                    )
                )
        if _rule_key(name) == _rule_key("OrientationPercentage"):
            try:
                params = normalize_orientation_pct_params(params)
            except ValueError as exc:
                errors.append(
                    ValidationIssue(
                        code="RULE_PARAMS_INVALID",
                        message=str(exc),
                        field_path=f"rules[{idx}].params",
                        details={"rule": name},
                    )
                )
                continue
        config = RuleConfig(enabled=enabled, mode=mode, weight=weight, params=params)
        if enabled and mode == "HARD" and not supports_hard and supports_soft:
            warnings.append(
                ValidationIssue(
                    code="RULE_HARD_UNSUPPORTED",
                    message=f"{rule_cls.name} is SOFT-only; applied as SOFT.",
                    field_path=f"rules[{idx}]",
                    rule_name=rule_cls.name,
                    requested_mode="HARD",
                    applied_mode="SOFT",
                    reason="supports_hard=false",
                )
            )
            config.mode = "SOFT"
        rule = rule_cls(config)
        if (
            rule.config.enabled
            and rule.config.mode.upper() == "SOFT"
            and not rule.supports_soft
        ):
            warnings.append(
                ValidationIssue(
                    code="RULE_SOFT_NOT_SUPPORTED",
                    message=f"{rule.name} does not support SOFT; enforced as HARD.",
                    field_path=f"rules[{idx}]",
                    rule_name=rule.name,
                    requested_mode="SOFT",
                    applied_mode="HARD",
                    reason="supports_soft=false",
                )
            )
        rules.append(rule)
    if pending_no_surface > 0 and not seen_no_surface_drop:
        rules.append(
            NoSurfaceDropRule(
                RuleConfig(
                    enabled=True,
                    mode="HARD",
                    weight=1,
                    params={"n_surface": pending_no_surface, "profile": "linear"},
                )
            )
        )
    return rules


def _parse_solve_config(cfg: Any, errors: List[ValidationIssue]) -> Dict[str, Any]:
    if cfg is None or not isinstance(cfg, dict):
        errors.append(
            ValidationIssue(
                code="SOLVE_CONFIG_MISSING",
                message="Solve configuration is required.",
                field_path="solve",
            )
        )
        return {}
    mode = cfg.get("mode")
    if not isinstance(mode, str):
        errors.append(
            ValidationIssue(
                code="SOLVE_MODE_INVALID",
                message="Solve mode must be provided.",
                field_path="solve.mode",
            )
        )
        return {}
    mode_norm = mode.strip().lower()
    if mode_norm not in ("single_best", "timed", "n_best"):
        errors.append(
            ValidationIssue(
                code="SOLVE_MODE_INVALID",
                message="Solve mode must be one of: single_best, timed, n_best.",
                field_path="solve.mode",
            )
        )
        return {}

    def parse_float(key: str, allow_zero: bool = False) -> Optional[float]:
        value = cfg.get(key)
        if value is None:
            return None
        try:
            if isinstance(value, bool):
                raise ValueError
            value_f = float(value)
        except TypeError, ValueError:
            errors.append(
                ValidationIssue(
                    code="SOLVE_PARAM_INVALID",
                    message=f"{key} must be a number.",
                    field_path=f"solve.{key}",
                )
            )
            return None
        if value_f < 0 or (value_f == 0 and not allow_zero):
            errors.append(
                ValidationIssue(
                    code="SOLVE_PARAM_INVALID",
                    message=f"{key} must be > 0.",
                    field_path=f"solve.{key}",
                )
            )
            return None
        return value_f

    def parse_int(key: str, allow_zero: bool = False) -> Optional[int]:
        value = cfg.get(key)
        if value is None:
            return None
        try:
            value_i = _coerce_int(value)
        except TypeError, ValueError:
            errors.append(
                ValidationIssue(
                    code="SOLVE_PARAM_INVALID",
                    message=f"{key} must be an integer.",
                    field_path=f"solve.{key}",
                )
            )
            return None
        if value_i < 0 or (value_i == 0 and not allow_zero):
            errors.append(
                ValidationIssue(
                    code="SOLVE_PARAM_INVALID",
                    message=f"{key} must be > 0.",
                    field_path=f"solve.{key}",
                )
            )
            return None
        return value_i

    solve = {
        "mode": mode_norm,
        "time_limit_s": parse_float("time_limit_s"),
        "slice_time_s": parse_float("slice_time_s") or 1.0,
        "total_time_budget_s": parse_float("total_time_budget_s"),
        "per_attempt_cut_time_s": parse_float("per_attempt_cut_time_s"),
        "n_best": parse_int("n_best"),
        "max_attempts": parse_int("max_attempts"),
        "stall_patience": parse_int("stall_patience"),
        "max_solutions_stored": parse_int("max_solutions_stored"),
        "deterministic": bool(cfg.get("deterministic", False)),
        "num_search_workers": parse_int("num_search_workers"),
        "random_seed": parse_int("random_seed", allow_zero=True),
    }
    if solve["mode"] == "timed" and solve["total_time_budget_s"] is None:
        errors.append(
            ValidationIssue(
                code="SOLVE_PARAM_MISSING",
                message="total_time_budget_s is required for timed mode.",
                field_path="solve.total_time_budget_s",
            )
        )
    if solve["mode"] == "n_best" and solve["n_best"] is None:
        errors.append(
            ValidationIssue(
                code="SOLVE_PARAM_MISSING",
                message="n_best is required for n_best mode.",
                field_path="solve.n_best",
            )
        )
    return solve


def _panel_targets(panels: Sequence[Dict[str, Any]]) -> List[Dict[str, int]]:
    targets: List[Dict[str, int]] = []
    for panel in panels:
        targets.append(
            {
                "0": panel["count0"],
                "90": panel["count90"],
                "+45": panel["count45"],
                "-45": panel["countm45"],
            }
        )
    return targets


def _validate_panel_order(
    panels: Sequence[Dict[str, Any]], errors: List[ValidationIssue]
) -> None:
    for idx in range(len(panels) - 1):
        left = panels[idx]["thickness"]
        right = panels[idx + 1]["thickness"]
        if left < right:
            errors.append(
                ValidationIssue(
                    code="PANEL_ORDER_INVALID",
                    message="Panels must be ordered from thickest to thinnest.",
                    field_path=f"panels[{idx}]",
                    details={"left_thickness": left, "right_thickness": right},
                )
            )
            break


def _validate_symmetry(
    panels: Sequence[Dict[str, Any]], errors: List[ValidationIssue]
) -> None:
    if not panels:
        return
    R_full = max(panel["thickness"] for panel in panels)
    if R_full % 2 == 0:
        for idx, panel in enumerate(panels):
            if panel["thickness"] % 2 != 0:
                errors.append(
                    ValidationIssue(
                        code="SYMMETRY_ODD_T_WITH_EVEN_R",
                        message=(
                            "Hard symmetry with even max thickness requires all panels to have even T."
                        ),
                        field_path=f"panels[{idx}]",
                        details={"thickness": panel["thickness"], "R_full": R_full},
                    )
                )
            if (
                panel["count0"] % 2 != 0
                or panel["count90"] % 2 != 0
                or panel["count45"] % 2 != 0
                or panel["countm45"] % 2 != 0
            ):
                errors.append(
                    ValidationIssue(
                        code="SYMMETRY_PARITY_INVALID",
                        message="All angle counts must be even under hard symmetry when max thickness is even.",
                        field_path=f"panels[{idx}]",
                    )
                )
        return

    midplane_angles: List[Tuple[int, str]] = []
    for idx, panel in enumerate(panels):
        count0 = panel["count0"]
        count90 = panel["count90"]
        count45 = panel["count45"]
        countm45 = panel["countm45"]
        thickness = panel["thickness"]
        if count45 % 2 != 0 or countm45 % 2 != 0:
            errors.append(
                ValidationIssue(
                    code="SYMMETRY_PARITY_INVALID",
                    message="+45 and -45 counts must be even under hard symmetry.",
                    field_path=f"panels[{idx}]",
                )
            )
        zero_odd = count0 % 2 != 0
        ninety_odd = count90 % 2 != 0
        if zero_odd and ninety_odd:
            errors.append(
                ValidationIssue(
                    code="SYMMETRY_PARITY_INVALID",
                    message="Only one of count0 or count90 may be odd under hard symmetry.",
                    field_path=f"panels[{idx}]",
                )
            )
        if thickness % 2 == 0:
            if zero_odd or ninety_odd:
                errors.append(
                    ValidationIssue(
                        code="SYMMETRY_PARITY_INVALID",
                        message="Even thickness panels must have even count0 and count90 under hard symmetry.",
                        field_path=f"panels[{idx}]",
                    )
                )
        else:
            if not (zero_odd or ninety_odd):
                errors.append(
                    ValidationIssue(
                        code="SYMMETRY_PARITY_INVALID",
                        message="Odd thickness panels must have exactly one odd count among count0/count90.",
                        field_path=f"panels[{idx}]",
                    )
                )
            else:
                midplane_angles.append((idx, "0" if zero_odd else "90"))
    if midplane_angles:
        required = {angle for _, angle in midplane_angles}
        if len(required) > 1:
            detail = ", ".join(
                f"panel {idx}->{angle}" for idx, angle in midplane_angles
            )
            errors.append(
                ValidationIssue(
                    code="SYMMETRY_MIDPLANE_INCONSISTENT",
                    message="Hard symmetry requires a consistent mid-plane angle across odd panels.",
                    details={"panels": detail},
                )
            )


def _validate_balance(
    panels: Sequence[Dict[str, Any]], warnings: List[ValidationIssue]
) -> None:
    for idx, panel in enumerate(panels):
        if panel["count45"] != panel["countm45"]:
            warnings.append(
                ValidationIssue(
                    code="BALANCE_MISMATCH",
                    message=(
                        "+45 and -45 counts are not balanced. Boeing Rule 2 recommends balance "
                        "to minimize spring-back/warping during manufacturing."
                    ),
                    field_path=f"panels[{idx}]",
                    details={
                        "count45": panel["count45"],
                        "countm45": panel["countm45"],
                    },
                    rule_name="Balance",
                )
            )


def _validate_surface_plies(
    panels: Sequence[Dict[str, Any]],
    rules: Sequence[Rule],
    errors: List[ValidationIssue],
) -> None:
    for rule in rules:
        if not isinstance(rule, ExternalPliesRule):
            continue
        if not rule.config.enabled:
            continue
        try:
            n_surface = int(rule.config.params.get("n_surface_plies", 2))
        except TypeError, ValueError:
            errors.append(
                ValidationIssue(
                    code="RULE_PARAMS_INVALID",
                    message="n_surface_plies must be an integer.",
                    rule_name=rule.name,
                )
            )
            continue
        if n_surface != 2:
            errors.append(
                ValidationIssue(
                    code="RULE_PARAMS_INVALID",
                    message="ExternalPlies requires n_surface_plies=2.",
                    rule_name=rule.name,
                )
            )
            continue
        both_surfaces = bool(rule.config.params.get("both_surfaces", False))
        required_min = n_surface * (2 if both_surfaces else 1)
        for idx, panel in enumerate(panels):
            if panel["thickness"] < required_min:
                errors.append(
                    ValidationIssue(
                        code="SURFACE_PLIES_INFEASIBLE",
                        message=(
                            "Panel thickness is below the required minimum for surface plies."
                        ),
                        field_path=f"panels[{idx}]",
                        details={
                            "thickness": panel["thickness"],
                            "required_min": required_min,
                            "n_surface_plies": n_surface,
                            "both_surfaces": both_surfaces,
                        },
                        rule_name=rule.name,
                    )
                )


def _validate_no_surface_drop(
    panels: Sequence[Dict[str, Any]],
    rules: Sequence[Rule],
    errors: List[ValidationIssue],
) -> None:
    for rule in rules:
        if not isinstance(rule, NoSurfaceDropRule):
            continue
        if not rule.config.enabled:
            continue
        if rule.config.mode.upper() != "HARD":
            continue
        try:
            n_surface = int(rule.config.params.get("n_surface", 1))
        except TypeError, ValueError:
            errors.append(
                ValidationIssue(
                    code="RULE_PARAMS_INVALID",
                    message="n_surface must be an integer.",
                    rule_name=rule.name,
                )
            )
            continue
        if n_surface <= 0:
            continue
        for idx, panel in enumerate(panels):
            if panel["thickness"] < n_surface:
                errors.append(
                    ValidationIssue(
                        code="NO_SURFACE_DROP_INFEASIBLE",
                        message="Panel thickness is below the required minimum for NoSurfaceDrop.",
                        field_path=f"panels[{idx}]",
                        details={
                            "thickness": panel["thickness"],
                            "required_min": n_surface,
                        },
                        rule_name=rule.name,
                    )
                )


def _validate_no_near_midplane_drop(
    panels: Sequence[Dict[str, Any]],
    rules: Sequence[Rule],
    errors: List[ValidationIssue],
) -> None:
    for rule in rules:
        if not isinstance(rule, NoNearMidplaneDropRule):
            continue
        if not rule.config.enabled:
            continue
        if rule.config.mode.upper() != "HARD":
            continue
        raw_n = rule.config.params.get("n_core", rule.config.params.get("N", 1))
        try:
            n_core = int(raw_n)
        except TypeError, ValueError:
            errors.append(
                ValidationIssue(
                    code="RULE_PARAMS_INVALID",
                    message="n_core must be an integer.",
                    rule_name=rule.name,
                )
            )
            continue
        if n_core <= 0:
            continue

        R_full = max((int(p.get("thickness", 0) or 0) for p in panels), default=0)
        if R_full <= 0:
            continue
        protected_count = 0
        for r_full in range(R_full):
            dist2 = abs(2 * r_full - (R_full - 1))
            if dist2 < 2 * n_core:
                protected_count += 1

        for idx, panel in enumerate(panels):
            thickness = int(panel.get("thickness", 0) or 0)
            if thickness < protected_count:
                errors.append(
                    ValidationIssue(
                        code="CORE_NO_DROP_MIN_THICKNESS_VIOLATION",
                        message="Panel thickness is below the required minimum for NoNearMidplaneDrop.",
                        field_path=f"panels[{idx}]",
                        details={
                            "panel_index": idx,
                            "thickness": thickness,
                            "required_protected_rows": protected_count,
                            "n_core": n_core,
                            "R_full": R_full,
                        },
                        rule_name=rule.name,
                    )
                )


def _validate_orientation_percentages(
    panels: Sequence[Dict[str, Any]],
    warnings: List[ValidationIssue],
    params: Optional[Dict[str, Any]] = None,
) -> None:
    bounds, results = evaluate_orientation_percentage_panels(panels, params)
    for result in results:
        if result.ok:
            continue
        message = format_orientation_percentage_message(result, bounds)
        warnings.append(
            ValidationIssue(
                code="ORIENTATION_PERCENTAGE_VIOLATION",
                message=message,
                field_path=f"panels[{result.panel_index}]",
                details={
                    "panel_index": result.panel_index,
                    "panel_name": result.panel_name,
                    "total": result.total,
                    "group_counts": result.group_counts,
                    "group_status": result.group_status,
                },
                rule_name="OrientationPercentage",
            )
        )


def _counts_per_panel(grid: List[List[str]]) -> List[Dict[str, int]]:
    if not grid:
        return []
    P = len(grid[0])
    counts = [{angle: 0 for angle in _ANGLE_KEYS} for _ in range(P)]
    for row in grid:
        for p, val in enumerate(row):
            if val in counts[p]:
                counts[p][val] += 1
    return counts


def _drop_monotonic(grid: List[List[str]]) -> bool:
    if not grid:
        return True
    R = len(grid)
    P = len(grid[0])
    for r in range(R):
        dropped = False
        for p in range(P):
            if grid[r][p] == "DROP":
                dropped = True
            elif dropped:
                return False
    return True


def _is_symmetric(grid: List[List[str]]) -> bool:
    if not grid:
        return True
    R = len(grid)
    P = len(grid[0])
    for r in range(R):
        mirror = R - 1 - r
        for p in range(P):
            if grid[r][p] != grid[mirror][p]:
                return False
    return True


def _is_balanced(grid: List[List[str]]) -> bool:
    for counts in _counts_per_panel(grid):
        if counts["+45"] != counts["-45"]:
            return False
    return True


def _max_contiguity(grid: List[List[str]]) -> int:
    if not grid:
        return 0
    R = len(grid)
    P = len(grid[0])
    max_run = 0
    for p in range(P):
        run = 0
        prev = None
        for r in range(R):
            val = grid[r][p]
            if val == "DROP":
                run = 0
                prev = None
                continue
            if val == prev:
                run += 1
            else:
                run = 1
                prev = val
            if run > max_run:
                max_run = run
    return max_run


def _extract_metrics(
    grid: List[List[str]], drop_off_cfg: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    metrics = {
        "panel_counts": _counts_per_panel(grid),
        "drop_monotonic": _drop_monotonic(grid),
        "symmetric": _is_symmetric(grid),
        "balanced": _is_balanced(grid),
        "max_contiguity": _max_contiguity(grid),
    }
    params = dict((drop_off_cfg or {}).get("params", {}))
    surface_guard_rows = params.get(
        "surface_guard_rows", _DROP_OFF_DEFAULT_PARAMS["surface_guard_rows"]
    )
    drop_quality = drop_quality_metrics(
        grid,
        surface_guard_rows=int(surface_guard_rows),
        same_angle_order_window=int(
            params.get(
                "same_angle_order_window",
                _DROP_OFF_DEFAULT_PARAMS["same_angle_order_window"],
            )
        ),
    )
    drop_quality["enabled"] = (drop_off_cfg or {}).get("enabled", True)
    drop_quality["strategy_id"] = (drop_off_cfg or {}).get(
        "strategy_id", DEFAULT_STRATEGY_ID.value
    )
    drop_quality["strategy_id_raw"] = (drop_off_cfg or {}).get("strategy_id_raw")
    drop_quality["params"] = {
        "surface_guard_rows": int(surface_guard_rows),
        "valley_count_weight": int(
            params.get(
                "valley_count_weight", _DROP_OFF_DEFAULT_PARAMS["valley_count_weight"]
            )
        ),
        "valley_depth_weight": int(
            params.get(
                "valley_depth_weight", _DROP_OFF_DEFAULT_PARAMS["valley_depth_weight"]
            )
        ),
        "angle_valley_count_weight": int(
            params.get(
                "angle_valley_count_weight",
                _DROP_OFF_DEFAULT_PARAMS["angle_valley_count_weight"],
            )
        ),
        "angle_valley_depth_weight": int(
            params.get(
                "angle_valley_depth_weight",
                _DROP_OFF_DEFAULT_PARAMS["angle_valley_depth_weight"],
            )
        ),
        "cross_boundary_weight": int(
            params.get(
                "cross_boundary_weight",
                _DROP_OFF_DEFAULT_PARAMS["cross_boundary_weight"],
            )
        ),
        "same_angle_order_window": int(
            params.get(
                "same_angle_order_window",
                _DROP_OFF_DEFAULT_PARAMS["same_angle_order_window"],
            )
        ),
    }
    metrics["drop_quality"] = drop_quality
    totals = drop_quality.get("totals", {})
    metrics["drop_adjacent_pairs"] = totals.get("adjacent_drop_pairs", 0)
    metrics["drop_max_consecutive"] = totals.get("max_consecutive", 0)
    metrics["drop_surface_count"] = totals.get("surface_drop_count", 0)
    metrics["drop_valley_count"] = totals.get("valley_count", 0)
    metrics["drop_valley_depth_total"] = totals.get("valley_depth_total", 0)
    angle_valleys = (totals.get("angle_valleys") or {}).get("totals", {})
    metrics["drop_angle_valley_count"] = angle_valleys.get("valley_count", 0)
    metrics["drop_angle_valley_depth_total"] = angle_valleys.get(
        "valley_depth_total", 0
    )
    return metrics


def _render_artifacts(
    artifacts_cfg: Dict[str, Any],
    response: BasicModeResponse,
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


def solve_basic_mode(request: Dict[str, Any]) -> BasicModeResponse:
    errors: List[ValidationIssue] = []
    warnings: List[ValidationIssue] = []
    if not isinstance(request, dict):
        return BasicModeResponse(
            status="INVALID_INPUT",
            errors=[
                ValidationIssue(
                    code="REQUEST_INVALID",
                    message="Request must be a JSON object.",
                )
            ],
        )

    panels = _parse_panels(request.get("panels"), errors)
    materials_cfg = clone_materials_config(
        request.get("materials") if isinstance(request.get("materials"), dict) else None
    )
    _validate_panel_order(panels, errors)
    r_full = max((panel.get("thickness", 0) for panel in panels), default=0)
    locks = _parse_locks(
        request.get("locks"),
        errors,
        row_count=int(r_full),
        panel_count=len(panels),
    )
    rules = _parse_rules(request.get("rules", []), errors, warnings, r_full=r_full)
    try:
        drop_off_cfg = _parse_drop_off_config(
            request.get("drop_off"), errors, warnings, r_full=r_full
        )
    except ValueError as exc:
        errors.append(
            ValidationIssue(
                code="DROP_OFF_STRATEGY_UNKNOWN",
                message=str(exc),
                field_path="drop_off.strategy_id",
            )
        )
        drop_off_cfg = _default_drop_off_config()
    explicit_drop_off = "drop_off" in request
    existing_drop_rule = next(
        (rule for rule in rules if isinstance(rule, DropOffStrategyRule)), None
    )
    if explicit_drop_off:
        if existing_drop_rule is not None:
            warnings.append(
                ValidationIssue(
                    code="DROP_OFF_RULE_IGNORED",
                    message="drop_off config overrides DropOffStrategy rule in rules list.",
                    field_path="drop_off",
                )
            )
        rules = [rule for rule in rules if not isinstance(rule, DropOffStrategyRule)]
        drop_rule = _drop_off_rule_from_config(drop_off_cfg)
        if drop_rule is not None:
            rules.append(drop_rule)
    else:
        if existing_drop_rule is not None:
            drop_off_cfg = _drop_off_config_from_rule(existing_drop_rule)
        else:
            drop_rule = _drop_off_rule_from_config(drop_off_cfg)
            if drop_rule is not None:
                rules.append(drop_rule)

    solve_cfg = _parse_solve_config(request.get("solve"), errors)

    counts_semantics = request.get("counts_semantics")
    if counts_semantics is not None and str(counts_semantics).upper() != "EXACT":
        errors.append(
            ValidationIssue(
                code="COUNTS_SEMANTICS_UNSUPPORTED",
                message="Basic Mode only supports EXACT counts semantics.",
                field_path="counts_semantics",
            )
        )

    symmetry_hard = any(
        isinstance(rule, SymmetryRule)
        and rule.config.enabled
        and rule.config.mode.upper() == "HARD"
        for rule in rules
    )
    if symmetry_hard:
        _validate_symmetry(panels, errors)
    orientation_params = None
    for rule in rules:
        if isinstance(rule, OrientationPercentageRule) and rule.config.enabled:
            orientation_params = rule.config.params
            break
    _validate_balance(panels, warnings)
    _validate_surface_plies(panels, rules, errors)
    _validate_no_surface_drop(panels, rules, errors)
    _validate_no_near_midplane_drop(panels, rules, errors)
    _validate_orientation_percentages(panels, warnings, orientation_params)

    ignored_rules = []
    for rule in rules:
        if (
            isinstance(rule, (BalanceRule, OrientationPercentageRule))
            and rule.config.enabled
        ):
            ignored_rules.append(rule.name)
    if ignored_rules:
        warnings.append(
            ValidationIssue(
                code="RULE_VALIDATION_ONLY",
                message=(
                    "Some rules are treated as validation-only in Basic Mode and ignored by the solver model: "
                    + ", ".join(sorted(set(ignored_rules)))
                ),
                field_path="rules",
                details={"ignored_rules": sorted(set(ignored_rules))},
            )
        )
    rules = [
        rule
        for rule in rules
        if not isinstance(rule, (BalanceRule, OrientationPercentageRule))
    ]

    targets = _panel_targets(panels)
    T = [panel["thickness"] for panel in panels]
    extra_errors = InputValidator.validate_feasibility(
        T=T,
        locks=locks,
        targets=targets,
        rules=rules,
        counts_semantics=CountsSemantics.EXACT,
    )
    for message in extra_errors:
        errors.append(
            ValidationIssue(
                code="CONSTRAINT_INFEASIBLE",
                message=message,
            )
        )

    if errors:
        return BasicModeResponse(
            status="INVALID_INPUT", errors=errors, warnings=warnings
        )

    seed = solve_cfg.get("random_seed")
    if seed is None:
        seed = 1
    workers = solve_cfg.get("num_search_workers")
    if workers is None:
        workers = 8

    problem = SSTProblem(
        T=T,
        locks=locks,
        targets=targets,
        rules=rules,
        counts_semantics=CountsSemantics.EXACT,
        num_search_workers=workers,
        random_seed=seed,
    )

    mode = solve_cfg["mode"]
    if mode == "single_best":
        result = solve_single_best(
            problem,
            time_limit_s=solve_cfg.get("time_limit_s"),
            slice_time_s=solve_cfg.get("slice_time_s") or 1.0,
            deterministic=solve_cfg.get("deterministic", False),
            num_search_workers=solve_cfg.get("num_search_workers"),
            random_seed=solve_cfg.get("random_seed"),
        )
    elif mode == "timed":
        result = solve_timed(
            problem,
            total_time_budget_s=solve_cfg.get("total_time_budget_s") or 0.0,
            per_attempt_cut_time_s=solve_cfg.get("per_attempt_cut_time_s"),
            slice_time_s=solve_cfg.get("slice_time_s") or 1.0,
            deterministic=solve_cfg.get("deterministic", False),
            num_search_workers=solve_cfg.get("num_search_workers"),
            base_seed=solve_cfg.get("random_seed"),
        )
    else:
        result = solve_n_best(
            problem,
            n_best=solve_cfg.get("n_best") or 1,
            total_time_budget_s=solve_cfg.get("total_time_budget_s"),
            per_attempt_cut_time_s=solve_cfg.get("per_attempt_cut_time_s"),
            slice_time_s=solve_cfg.get("slice_time_s") or 1.0,
            deterministic=solve_cfg.get("deterministic", False),
            num_search_workers=solve_cfg.get("num_search_workers"),
            base_seed=solve_cfg.get("random_seed"),
            stall_patience=solve_cfg.get("stall_patience"),
            max_attempts=solve_cfg.get("max_attempts"),
        )

    solutions: List[Dict[str, Any]] = []
    seen = set()
    pool = list(result.solutions_pool)
    if not pool and result.best_solution is not None and result.best_solution.grid:
        pool = [
            _SimpleRecord(
                grid=result.best_solution.grid,
                objective_value=result.best_solution.objective_value,
                status=result.best_solution.status,
                attempt=0,
                seed=seed,
                time_s=result.elapsed_s,
                stage="final",
            )
        ]
    evaluation_cache: Dict[Tuple[Tuple[str, ...], ...], Dict[str, Any]] = {}
    for record in pool:
        grid = record.grid
        key = tuple(tuple(row) for row in grid)
        if key in seen:
            continue
        seen.add(key)
        if key not in evaluation_cache:
            sol_eval = problem._evaluate_fixed_solution(
                grid, adjacency_band_k=None, collect_stats=True
            )
            evaluation_cache[key] = {
                "rule_report": sol_eval.rule_report,
                "notes": sol_eval.notes,
                "stats": sol_eval.stats,
            }
        evaluated = evaluation_cache[key]
        solutions.append(
            {
                "status": record.status,
                "objective_value": record.objective_value,
                "grid": grid,
                "panel_names": [panel["name"] for panel in panels],
                "materials": clone_materials_config(materials_cfg),
                "rule_report": evaluated["rule_report"],
                "notes": evaluated["notes"],
                "stats": evaluated["stats"],
                "metrics": _extract_metrics(grid, drop_off_cfg),
                "attempt": record.attempt,
                "seed": record.seed,
                "stage": record.stage,
                "time_s": record.time_s,
            }
        )

    drop_off_payload = dict(drop_off_cfg or {})
    drop_off_payload.pop("explicit", None)
    drop_off_payload.setdefault("notes", [])
    drop_off_payload.setdefault("warnings", [])
    if solutions:
        drop_notes = solutions[0].get("notes", {}).get("DropOffStrategy")
        if drop_notes:
            drop_off_payload["notes"] = [drop_notes]
    drop_off_payload["warnings"] = [
        warn.to_dict() if hasattr(warn, "to_dict") else warn
        for warn in warnings
        if isinstance(warn, ValidationIssue) and str(warn.code).startswith("DROP_OFF")
    ]
    solver_payload = {
        "mode": mode,
        "status": result.status,
        "elapsed_s": result.elapsed_s,
        "deterministic": solve_cfg.get("deterministic", False),
        "num_search_workers": workers,
        "random_seed": seed,
        "drop_off": drop_off_payload,
        "materials": clone_materials_config(materials_cfg),
        "attempts": [
            {
                "attempt": attempt.attempt,
                "seed": attempt.seed,
                "status": attempt.status,
                "runtime_s": attempt.runtime_s,
                "objective_value": attempt.objective_value,
                "stage_reports": attempt.stage_reports,
                "notes": attempt.notes,
            }
            for attempt in result.attempts
        ],
    }

    status = "OK" if solutions else result.status
    response = BasicModeResponse(
        status=status,
        errors=[],
        warnings=warnings,
        solutions=solutions,
        solver=solver_payload,
    )

    artifacts_cfg = request.get("artifacts") or {}
    if isinstance(artifacts_cfg, dict):
        response.artifacts = _render_artifacts(
            artifacts_cfg,
            response,
            [panel["name"] for panel in panels],
            symmetry_line_default=symmetry_hard,
        )
    return response


__all__ = ["BasicModeResponse", "ValidationIssue", "solve_basic_mode"]
