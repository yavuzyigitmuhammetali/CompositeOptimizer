from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional


SUPPORTED_MODULUS_UNITS: tuple[str, ...] = ("Pa", "MPa", "GPa")
SUPPORTED_LENGTH_UNITS: tuple[str, ...] = ("m", "mm")
DEFAULT_CARD_ID = "DEFAULT"
DEFAULT_CARD_NAME = "Default UD"

_MODULUS_TO_PA = {
    "Pa": 1.0,
    "MPa": 1_000_000.0,
    "GPa": 1_000_000_000.0,
}
_LENGTH_TO_M = {
    "m": 1.0,
    "mm": 0.001,
}


@dataclass(frozen=True)
class MaterialValidationResult:
    normalized: Dict[str, Any]
    errors: List[str]
    warnings: List[str]
    cards_by_id: Dict[str, Dict[str, Any]]
    canonical_cards_by_id: Dict[str, Dict[str, Any]]


def _deep_copy_json(value: Any) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False))
    except Exception:
        return {}


def default_materials_config() -> Dict[str, Any]:
    return {
        "units": {
            "modulus": "GPa",
            "length": "mm",
        },
        "cards": [
            {
                "id": DEFAULT_CARD_ID,
                "name": DEFAULT_CARD_NAME,
                "E1": 135.0,
                "E2": 10.0,
                "G12": 5.0,
                "nu12": 0.3,
                "ply_thickness": 0.125,
            }
        ],
        "global_card_id": DEFAULT_CARD_ID,
        "panel_overrides": [],
        "ply_overrides": [],
    }


def clone_materials_config(materials: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    if not isinstance(materials, Mapping):
        return _deep_copy_json(default_materials_config())
    cloned = _deep_copy_json(materials)
    if not isinstance(cloned, dict):
        return _deep_copy_json(default_materials_config())
    return cloned


def modulus_unit_scale(unit: str) -> float:
    return float(_MODULUS_TO_PA[str(unit)])


def length_unit_scale(unit: str) -> float:
    return float(_LENGTH_TO_M[str(unit)])


def matrix_unit_labels(units: Mapping[str, Any]) -> Dict[str, str]:
    modulus = str((units or {}).get("modulus") or "GPa")
    length = str((units or {}).get("length") or "mm")
    return {
        "modulus": modulus,
        "length": length,
        "Qbar": modulus,
        "thickness": length,
        "z": length,
        "A": f"{modulus}*{length}",
        "B": f"{modulus}*{length}^2",
        "D": f"{modulus}*{length}^3",
        "ABD": f"{modulus}/{length} block-form",
    }


def resolve_material_card_for_ply(
    normalized_materials: Mapping[str, Any],
    *,
    panel_name: str,
    ply_number: int,
) -> Dict[str, Any]:
    cards_by_id = {
        str(card.get("id") or ""): dict(card)
        for card in normalized_materials.get("cards", [])
        if isinstance(card, dict)
    }
    global_card_id = str(normalized_materials.get("global_card_id") or DEFAULT_CARD_ID)
    panel_card_id = global_card_id
    for entry in normalized_materials.get("panel_overrides", []):
        if not isinstance(entry, dict):
            continue
        if str(entry.get("panel_name") or "") != str(panel_name):
            continue
        panel_card_id = str(entry.get("card_id") or panel_card_id)
    card_id = panel_card_id
    for entry in normalized_materials.get("ply_overrides", []):
        if not isinstance(entry, dict):
            continue
        if str(entry.get("panel_name") or "") != str(panel_name):
            continue
        try:
            override_ply_number = int(entry.get("ply_number") or 0)
        except Exception:
            continue
        if override_ply_number == int(ply_number):
            card_id = str(entry.get("card_id") or card_id)
    return dict(cards_by_id.get(card_id) or cards_by_id.get(global_card_id) or {})


def compute_panel_physical_thickness(
    normalized_materials: Mapping[str, Any],
    *,
    panel_name: str,
    ply_count: int,
) -> float:
    total = 0.0
    for ply_number in range(1, max(0, int(ply_count)) + 1):
        card = resolve_material_card_for_ply(
            normalized_materials,
            panel_name=str(panel_name),
            ply_number=ply_number,
        )
        try:
            total += float(card.get("ply_thickness", 0.0) or 0.0)
        except Exception:
            pass
    return float(total)


def validate_materials_config(
    materials: Optional[Mapping[str, Any]],
    *,
    panel_names: Optional[Iterable[str]] = None,
    panel_ply_counts: Optional[Mapping[str, int]] = None,
) -> MaterialValidationResult:
    raw = clone_materials_config(materials)
    defaults = default_materials_config()
    errors: List[str] = []
    warnings: List[str] = []

    units_raw = raw.get("units") if isinstance(raw.get("units"), dict) else {}
    modulus_unit = str(units_raw.get("modulus") or defaults["units"]["modulus"])
    if modulus_unit not in SUPPORTED_MODULUS_UNITS:
        errors.append(
            f"Unsupported modulus unit '{modulus_unit}'. Use one of {', '.join(SUPPORTED_MODULUS_UNITS)}."
        )
        modulus_unit = defaults["units"]["modulus"]
    length_unit = str(units_raw.get("length") or defaults["units"]["length"])
    if length_unit not in SUPPORTED_LENGTH_UNITS:
        errors.append(
            f"Unsupported length unit '{length_unit}'. Use one of {', '.join(SUPPORTED_LENGTH_UNITS)}."
        )
        length_unit = defaults["units"]["length"]

    normalized: Dict[str, Any] = {
        "units": {"modulus": modulus_unit, "length": length_unit},
        "cards": [],
        "global_card_id": str(raw.get("global_card_id") or defaults["global_card_id"]),
        "panel_overrides": [],
        "ply_overrides": [],
    }

    cards_by_id: Dict[str, Dict[str, Any]] = {}
    canonical_cards_by_id: Dict[str, Dict[str, Any]] = {}
    cards_raw = raw.get("cards")
    if not isinstance(cards_raw, list) or not cards_raw:
        errors.append("materials.cards must be a non-empty list.")
        cards_raw = defaults["cards"]

    for idx, card_raw in enumerate(cards_raw):
        if not isinstance(card_raw, dict):
            errors.append(f"materials.cards[{idx}] must be an object.")
            continue
        card_id = str(card_raw.get("id") or "").strip()
        if not card_id:
            errors.append(f"materials.cards[{idx}].id is required.")
            continue
        if card_id in cards_by_id:
            errors.append(f"Duplicate material card id '{card_id}'.")
            continue
        name = str(card_raw.get("name") or card_id).strip() or card_id

        parsed_card: Dict[str, Any] = {"id": card_id, "name": name}
        for field in ("E1", "E2", "G12", "nu12", "ply_thickness"):
            raw_value = card_raw.get(field)
            try:
                value = float(raw_value)
            except Exception:
                errors.append(f"materials.cards[{idx}].{field} must be numeric.")
                value = 0.0
            parsed_card[field] = value

        if parsed_card["E1"] <= 0.0:
            errors.append(f"Material card '{card_id}' requires E1 > 0.")
        if parsed_card["E2"] <= 0.0:
            errors.append(f"Material card '{card_id}' requires E2 > 0.")
        if parsed_card["G12"] <= 0.0:
            errors.append(f"Material card '{card_id}' requires G12 > 0.")
        if parsed_card["ply_thickness"] <= 0.0:
            errors.append(f"Material card '{card_id}' requires ply_thickness > 0.")
        if parsed_card["nu12"] < 0.0:
            errors.append(f"Material card '{card_id}' requires nu12 >= 0.")

        nu21 = 0.0
        if parsed_card["E1"] > 0.0:
            nu21 = parsed_card["nu12"] * parsed_card["E2"] / parsed_card["E1"]
        if 1.0 - (parsed_card["nu12"] * nu21) <= 0.0:
            errors.append(
                f"Material card '{card_id}' violates reciprocity stability: 1 - nu12*nu21 must be > 0."
            )

        cards_by_id[card_id] = dict(parsed_card)
        canonical_cards_by_id[card_id] = {
            "id": card_id,
            "name": name,
            "E1": parsed_card["E1"] * modulus_unit_scale(modulus_unit),
            "E2": parsed_card["E2"] * modulus_unit_scale(modulus_unit),
            "G12": parsed_card["G12"] * modulus_unit_scale(modulus_unit),
            "nu12": parsed_card["nu12"],
            "nu21": nu21,
            "ply_thickness": parsed_card["ply_thickness"]
            * length_unit_scale(length_unit),
        }
        normalized["cards"].append(dict(parsed_card))

    if not normalized["cards"]:
        fallback = defaults["cards"][0]
        normalized["cards"].append(dict(fallback))
        cards_by_id[str(fallback["id"])] = dict(fallback)
        canonical_cards_by_id[str(fallback["id"])] = {
            "id": str(fallback["id"]),
            "name": str(fallback["name"]),
            "E1": float(fallback["E1"]) * modulus_unit_scale(modulus_unit),
            "E2": float(fallback["E2"]) * modulus_unit_scale(modulus_unit),
            "G12": float(fallback["G12"]) * modulus_unit_scale(modulus_unit),
            "nu12": float(fallback["nu12"]),
            "nu21": float(fallback["nu12"])
            * float(fallback["E2"])
            / float(fallback["E1"]),
            "ply_thickness": float(fallback["ply_thickness"])
            * length_unit_scale(length_unit),
        }

    global_card_id = str(normalized.get("global_card_id") or DEFAULT_CARD_ID)
    if global_card_id not in cards_by_id:
        errors.append(f"Unknown global_card_id '{global_card_id}'.")
        normalized["global_card_id"] = str(normalized["cards"][0]["id"])

    panel_name_set = {str(name) for name in panel_names or []}
    panel_counts = {
        str(name): max(0, int(count))
        for name, count in (panel_ply_counts or {}).items()
    }

    panel_overrides_raw = raw.get("panel_overrides")
    if isinstance(panel_overrides_raw, list):
        seen_panels: set[str] = set()
        for idx, entry_raw in enumerate(panel_overrides_raw):
            if not isinstance(entry_raw, dict):
                errors.append(f"materials.panel_overrides[{idx}] must be an object.")
                continue
            panel_name = str(entry_raw.get("panel_name") or "").strip()
            card_id = str(entry_raw.get("card_id") or "").strip()
            if not panel_name:
                errors.append(
                    f"materials.panel_overrides[{idx}].panel_name is required."
                )
                continue
            if panel_name_set and panel_name not in panel_name_set:
                errors.append(f"Unknown panel override target '{panel_name}'.")
                continue
            if card_id not in cards_by_id:
                errors.append(
                    f"Unknown card_id '{card_id}' in panel override for panel '{panel_name}'."
                )
                continue
            if panel_name in seen_panels:
                warnings.append(
                    f"Multiple panel overrides found for '{panel_name}'; last entry wins."
                )
            seen_panels.add(panel_name)
            normalized["panel_overrides"].append(
                {"panel_name": panel_name, "card_id": card_id}
            )

    ply_overrides_raw = raw.get("ply_overrides")
    if isinstance(ply_overrides_raw, list):
        seen_plies: set[tuple[str, int]] = set()
        for idx, entry_raw in enumerate(ply_overrides_raw):
            if not isinstance(entry_raw, dict):
                errors.append(f"materials.ply_overrides[{idx}] must be an object.")
                continue
            panel_name = str(entry_raw.get("panel_name") or "").strip()
            card_id = str(entry_raw.get("card_id") or "").strip()
            try:
                ply_number = int(entry_raw.get("ply_number") or 0)
            except Exception:
                ply_number = 0
            if not panel_name:
                errors.append(f"materials.ply_overrides[{idx}].panel_name is required.")
                continue
            if panel_name_set and panel_name not in panel_name_set:
                errors.append(f"Unknown ply override target panel '{panel_name}'.")
                continue
            if ply_number <= 0:
                errors.append(
                    f"materials.ply_overrides[{idx}].ply_number must be an integer >= 1."
                )
                continue
            if card_id not in cards_by_id:
                errors.append(
                    f"Unknown card_id '{card_id}' in ply override for {panel_name} ply {ply_number}."
                )
                continue
            if panel_name in panel_counts and ply_number > panel_counts[panel_name]:
                errors.append(
                    f"Ply override {panel_name} ply {ply_number} exceeds panel ply count {panel_counts[panel_name]}."
                )
                continue
            key = (panel_name, ply_number)
            if key in seen_plies:
                warnings.append(
                    f"Multiple ply overrides found for {panel_name} ply {ply_number}; last entry wins."
                )
            seen_plies.add(key)
            normalized["ply_overrides"].append(
                {
                    "panel_name": panel_name,
                    "ply_number": ply_number,
                    "card_id": card_id,
                }
            )

    ordered_panel_names = list(panel_names or [])
    if ordered_panel_names and panel_counts:
        physical_thicknesses: List[float] = []
        for panel_name in ordered_panel_names:
            physical_thicknesses.append(
                compute_panel_physical_thickness(
                    normalized,
                    panel_name=str(panel_name),
                    ply_count=panel_counts.get(str(panel_name), 0),
                )
            )
        for idx in range(len(physical_thicknesses) - 1):
            left = float(physical_thicknesses[idx])
            right = float(physical_thicknesses[idx + 1])
            if left + 1e-15 < right:
                warnings.append(
                    f"Physical thickness order differs from count order: "
                    f"{ordered_panel_names[idx]} ({left:.6g}) is thinner than "
                    f"{ordered_panel_names[idx + 1]} ({right:.6g})."
                )

    return MaterialValidationResult(
        normalized=normalized,
        errors=errors,
        warnings=warnings,
        cards_by_id=cards_by_id,
        canonical_cards_by_id=canonical_cards_by_id,
    )
