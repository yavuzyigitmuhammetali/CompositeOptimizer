"""
Rule Set configuration panel.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from PySide6.QtCore import QCoreApplication, QPoint, QRect, QSize, Signal, QTimer, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QLayout,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QSpinBox,
    QStackedWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from sst.ui.adaptive import ViewportClass
from sst.ui.rule_weight_limits import (
    ABSOLUTE_RULE_WEIGHT_MAX,
    DEFAULT_RULE_WEIGHT_MAX,
    normalize_rule_weight_max,
)
from sst.ui.widgets import ContextHelpButton, ContextHelpContent

RULE_CARD_WIDTH = 260
RULE_CARD_HEIGHT = 112


class FlowLayout(QLayout):
    """Simple wrapping layout that mimics CSS flex-wrap behavior."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        margin: int = 0,
        horizontal_spacing: int = 6,
        vertical_spacing: int = 6,
    ) -> None:
        super().__init__(parent)
        self._items: List[Any] = []
        self._horizontal_spacing = max(0, int(horizontal_spacing))
        self._vertical_spacing = max(0, int(vertical_spacing))
        self.setContentsMargins(margin, margin, margin, margin)

    def __del__(self) -> None:
        while self.count():
            self.takeAt(0)

    def addItem(self, item) -> None:  # type: ignore[override]
        self._items.append(item)

    def count(self) -> int:  # type: ignore[override]
        return len(self._items)

    def itemAt(self, index: int):  # type: ignore[override]
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):  # type: ignore[override]
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientations:  # type: ignore[override]
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # type: ignore[override]
        return True

    def heightForWidth(self, width: int) -> int:  # type: ignore[override]
        return self._do_layout(QRect(0, 0, int(width), 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:  # type: ignore[override]
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:  # type: ignore[override]
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # type: ignore[override]
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        left, top, right, bottom = self.getContentsMargins()
        size += QSize(left + right, top + bottom)
        return size

    def set_spacing(self, spacing: int) -> None:
        normalized = max(0, int(spacing))
        self._horizontal_spacing = normalized
        self._vertical_spacing = normalized
        self.invalidate()

    def _do_layout(self, rect: QRect, *, test_only: bool) -> int:
        left, top, right, bottom = self.getContentsMargins()
        usable_rect = rect.adjusted(+left, +top, -right, -bottom)
        x = usable_rect.x()
        y = usable_rect.y()
        line_height = 0
        max_x = usable_rect.right()

        for item in self._items:
            widget = item.widget()
            if widget is not None and not widget.isVisible():
                continue

            hint = item.sizeHint()
            next_x = x + hint.width() + self._horizontal_spacing
            if line_height > 0 and (next_x - self._horizontal_spacing - 1) > max_x:
                x = usable_rect.x()
                y = y + line_height + self._vertical_spacing
                next_x = x + hint.width() + self._horizontal_spacing
                line_height = 0

            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))

            x = next_x
            line_height = max(line_height, hint.height())

        total_height = (y + line_height) - usable_rect.y() + top + bottom
        return max(total_height, 0)


class AngleSetWidget(QWidget):
    changed = Signal()

    def __init__(
        self,
        *,
        options: List[Dict[str, str]],
        default: Optional[List[str]] = None,
        require_one: bool = False,
        tooltip: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._require_one = bool(require_one)
        self._boxes: Dict[str, QCheckBox] = {}
        default_set = set(str(value) for value in (default or []))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        for opt in options:
            value = str(opt.get("value", "")).strip()
            if not value:
                continue
            label = opt.get("label", value)
            box = QCheckBox(label)
            box.setChecked(value in default_set)
            if tooltip:
                box.setToolTip(tooltip)
            box.stateChanged.connect(self._on_box_changed)
            layout.addWidget(box)
            self._boxes[value] = box

        layout.addStretch()

        if tooltip:
            self.setToolTip(tooltip)

        self._ensure_one_selected()

    def values(self) -> List[str]:
        return [value for value, box in self._boxes.items() if box.isChecked()]

    def set_values(self, values: object) -> None:
        if values is None:
            selected: List[str] = []
        elif isinstance(values, str):
            selected = [values]
        elif isinstance(values, (list, tuple, set)):
            selected = [str(v) for v in values]
        else:
            selected = []
        selected_set = set(selected)

        self.blockSignals(True)
        for value, box in self._boxes.items():
            box.blockSignals(True)
            box.setChecked(value in selected_set)
            box.blockSignals(False)
        self.blockSignals(False)
        self._ensure_one_selected()
        self.changed.emit()

    def _ensure_one_selected(self) -> None:
        if not self._require_one:
            return
        if self.values():
            return
        for _, box in self._boxes.items():
            box.blockSignals(True)
            box.setChecked(True)
            box.blockSignals(False)
            break

    def _on_box_changed(self, _state: int) -> None:
        if self._require_one and not self.values():
            sender = self.sender()
            if isinstance(sender, QCheckBox):
                sender.blockSignals(True)
                sender.setChecked(True)
                sender.blockSignals(False)
        self.changed.emit()


# Rule definitions with their properties
# This maps to the backend's _RULES_REGISTRY
RULE_DEFINITIONS = [
    {
        "name": "Symmetry",
        "description": "Enforce laminate symmetry about mid-plane",
        "supports_soft": True,
        "supports_hard": True,
        "default_mode": "HARD",
        "default_weight": 1,
        "default_enabled": True,
        "params": [
            {
                "name": "gate_angle_on_joint_activity",
                "label": "Gate angle penalty on joint activity",
                "checkbox_label": "Gate",
                "layout": "inline_checkbox",
                "type": "bool",
                "default": False,
                "show_on_soft_only": True,
                "tooltip": "Only penalize mirrored angle mismatch when both rows are active in at least one panel.",
            },
        ],
    },
    {
        "name": "GeneralDisorientation",
        "description": "Limit angle change between adjacent plies",
        "supports_soft": True,
        "supports_hard": True,
        "default_mode": "SOFT",
        "default_weight": 200,
        "default_enabled": True,
        "params": [
            {
                "name": "max_delta_deg",
                "label": "Max Delta (deg)",
                "type": "int",
                "default": 45,
                "min": 0,
                "max": 90,
            },
            {
                "name": "allow_pm45_adjacency",
                "label": "Allow +45/-45 adjacency",
                "checkbox_label": "Allow +45 / -45",
                "layout": "inline_checkbox",
                "type": "bool",
                "default": True,
                "tooltip": "max_delta=45 normally forbids +45/-45 adjacency (90° disorientation). Enable to keep Coupling-compatible behavior.",
            },
        ],
    },
    {
        "name": "ExternalPlies",
        "description": "First two external plies must be +/-45 in an allowed order",
        "supports_soft": True,
        "supports_hard": True,
        "default_mode": "SOFT",
        "default_weight": 40,
        "default_enabled": True,
        "params": [
            {
                "name": "order_plus_minus",
                "label": "Allow +45/-45",
                "checkbox_label": "+45 / -45",
                "type": "bool",
                "default": True,
                "layout": "inline_checkbox",
                "tooltip": "First external ply +45, second -45. At least one order must be selected.",
            },
            {
                "name": "order_minus_plus",
                "label": "Allow -45/+45",
                "checkbox_label": "-45 / +45",
                "type": "bool",
                "default": True,
                "layout": "inline_checkbox",
                "tooltip": "First external ply -45, second +45. At least one order must be selected.",
            },
        ],
    },
    {
        "name": "NoSurfaceDrop",
        "description": "Prefer or enforce no drops in the first N surface rows",
        "supports_soft": True,
        "supports_hard": True,
        "default_mode": "HARD",
        "default_weight": 5,
        "default_enabled": True,
        "params": [
            {
                "name": "n_surface",
                "label": "Surface Rows",
                "type": "int",
                "default": 2,
                "min": 1,
                "max": 10,
            },
            {
                "name": "profile",
                "label": "Profile",
                "type": "choice",
                "default": "linear",
                "options": [
                    {"label": "Linear", "value": "linear"},
                    {"label": "Flat", "value": "flat"},
                ],
            },
        ],
    },
    {
        "name": "NoNearMidplaneDrop",
        "description": "Prefer or enforce no drops in the N rows closest to the symmetry line",
        "supports_soft": True,
        "supports_hard": True,
        "default_mode": "HARD",
        "default_weight": 5,
        "default_enabled": False,
        "params": [
            {
                "name": "n_core",
                "label": "Core Rows (near mid-plane)",
                "type": "int",
                "default": 1,
                "min": 0,
                "max": 20,
                "tooltip": "Protect N rows closest to the mid-plane from DROP (per-side; odd laminates include the mid-plane row).",
            },
            {
                "name": "profile",
                "label": "Profile",
                "type": "choice",
                "default": "linear",
                "options": [
                    {"label": "Linear", "value": "linear"},
                    {"label": "Flat", "value": "flat"},
                ],
                "tooltip": "Linear penalizes rows closer to the mid-plane more strongly.",
            },
        ],
    },
    {
        "name": "MaxGrouping",
        "description": "Limit consecutive same-angle plies",
        "supports_soft": False,
        "supports_hard": True,
        "default_mode": "HARD",
        "default_weight": 1,
        "default_enabled": True,
        "params": [
            {
                "name": "max_group",
                "label": "Max Group Size",
                "type": "int",
                "default": 3,
                "min": 1,
                "max": 10,
            },
        ],
    },
    {
        "name": "SameAngleAdjacency",
        "description": "Penalize adjacent same-angle plies",
        "supports_soft": True,
        "supports_hard": False,
        "default_mode": "SOFT",
        "default_weight": 10,
        "default_enabled": False,
        "params": [
            {
                "name": "impl",
                "label": "Impl",
                "type": "choice",
                "default": "legacy",
                "options": [
                    {"label": "legacy", "value": "legacy"},
                    {"label": "banded_lexi", "value": "banded_lexi"},
                ],
            },
            {
                "name": "max_len_track",
                "label": "Max Run Track",
                "type": "int",
                "default": 8,
                "min": 2,
                "max": 32,
                "tooltip": (
                    "Higher values increase objective magnitude and may slow down "
                    "or overflow; solver will auto-cap for safety."
                ),
            },
        ],
    },
    {
        "name": "InterlaminarShear",
        "description": "Minimize interlaminar shear stress",
        "supports_soft": True,
        "supports_hard": True,
        "default_mode": "SOFT",
        "default_weight": 5,
        "default_enabled": False,
        "params": [],
    },
    {
        "name": "Coupling",
        "description": "Prefer adjacent +/-45 twin pairing (minimize coupling)",
        "supports_soft": True,
        "supports_hard": True,
        "default_mode": "SOFT",
        "default_weight": 5,
        "default_enabled": False,
        "params": [],
    },
    {
        "name": "RegularDistribution",
        "description": "Promote uniform angle distribution",
        "supports_soft": True,
        "supports_hard": False,
        "default_mode": "SOFT",
        "default_weight": 5,
        "default_enabled": False,
        "params": [],
    },
    {
        "name": "BucklingPlacement",
        "description": "Buckling-aware ply placement",
        "supports_soft": True,
        "supports_hard": False,
        "default_mode": "SOFT",
        "default_weight": 10,
        "default_enabled": False,
        "params": [
            {
                "name": "distance_power",
                "label": "Distance Power",
                "type": "int",
                "default": 2,
                "min": 1,
                "max": 6,
                "tooltip": "Penalty grows with distance from surface (power law).",
            },
            {
                "name": "ignore_first_n_surface",
                "label": "Ignore N Surface Layers",
                "type": "int",
                "default": 0,
                "min": 0,
                "max": 10,
                "tooltip": "Skip penalizing the first N surface layers to avoid double-counting.",
            },
        ],
    },
    {
        "name": "LateralBending",
        "description": "Lateral bending penalty (prefers 90 plies near surfaces)",
        "supports_soft": True,
        "supports_hard": False,
        "default_mode": "SOFT",
        "default_weight": 1,
        "default_enabled": False,
        "params": [
            {
                "name": "surface_angles",
                "label": "Surface angles",
                "type": "angle_set",
                "default": ["90"],
                "require_one": True,
                "options": [
                    {"label": "0", "value": "0"},
                    {"label": "90", "value": "90"},
                    {"label": "+45", "value": "+45"},
                    {"label": "-45", "value": "-45"},
                ],
                "tooltip": "Penalizes selected angles away from surfaces.",
            },
        ],
    },
]
RULE_DEFINITION_BY_NAME: Dict[str, Dict[str, Any]] = {
    str(rule_def.get("name", "")): rule_def for rule_def in RULE_DEFINITIONS
}

# Preset configurations
PRESETS = {
    "Default (TUSAŞ)": {
        "Symmetry": {"enabled": True, "mode": "HARD", "weight": 1, "params": {}},
        "GeneralDisorientation": {
            "enabled": True,
            "mode": "SOFT",
            "weight": 200,
            "params": {"max_delta_deg": 45, "allow_pm45_adjacency": True},
        },
        "ExternalPlies": {
            "enabled": True,
            "mode": "SOFT",
            "weight": 40,
            "params": {"order_plus_minus": True, "order_minus_plus": True},
        },
        "NoSurfaceDrop": {
            "enabled": True,
            "mode": "HARD",
            "weight": 5,
            "params": {"n_surface": 2, "profile": "linear"},
        },
        "MaxGrouping": {
            "enabled": True,
            "mode": "HARD",
            "weight": 1,
            "params": {"max_group": 3},
        },
    },
    "Minimal": {
        "Symmetry": {"enabled": True, "mode": "HARD", "weight": 1, "params": {}},
    },
    "Strict": {
        "Symmetry": {"enabled": True, "mode": "HARD", "weight": 1, "params": {}},
        "GeneralDisorientation": {
            "enabled": True,
            "mode": "SOFT",
            "weight": 200,
            "params": {"max_delta_deg": 45, "allow_pm45_adjacency": True},
        },
        "ExternalPlies": {
            "enabled": True,
            "mode": "SOFT",
            "weight": 40,
            "params": {"order_plus_minus": True, "order_minus_plus": True},
        },
        "NoSurfaceDrop": {
            "enabled": True,
            "mode": "HARD",
            "weight": 5,
            "params": {"n_surface": 2, "profile": "linear"},
        },
        "MaxGrouping": {
            "enabled": True,
            "mode": "HARD",
            "weight": 1,
            "params": {"max_group": 3},
        },
    },
}


DROP_OFF_CARD_KEY = "__drop_off__"
DROP_OFF_CARD_DEFINITION: Dict[str, Any] = {
    "name": "Drop-Off Strategy",
    "description": "Enable and weight drop-off strategy scoring.",
    "supports_soft": True,
    "supports_hard": False,
    "default_mode": "SOFT",
    "default_weight": 10,
    "min_weight": 0,
    "default_enabled": True,
    "params": [],
}

_RULE_TRANSLATION_SOURCES = (
    QCoreApplication.translate("RuleLocalization", "Mid-Plane Symmetry"),
    QCoreApplication.translate("RuleLocalization", "Adjacent Angle Change"),
    QCoreApplication.translate("RuleLocalization", "Outer Ply Orientation"),
    QCoreApplication.translate("RuleLocalization", "Surface Drop Protection"),
    QCoreApplication.translate("RuleLocalization", "Mid-Plane Drop Protection"),
    QCoreApplication.translate("RuleLocalization", "Same-Angle Run Limit"),
    QCoreApplication.translate("RuleLocalization", "Same-Angle Adjacency"),
    QCoreApplication.translate("RuleLocalization", "Interlaminar Shear"),
    QCoreApplication.translate("RuleLocalization", "+45/-45 Pairing"),
    QCoreApplication.translate("RuleLocalization", "Angle Distribution"),
    QCoreApplication.translate("RuleLocalization", "Buckling Placement"),
    QCoreApplication.translate("RuleLocalization", "Surface Angle Preference"),
    QCoreApplication.translate("RuleLocalization", "Drop-Off Strategy"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Keeps the laminate mirrored about the mid-plane so the stacking sequence stays symmetric above and below the center.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Limits orientation jumps between neighboring plies so adjacent layers do not change angle too abruptly.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Controls the allowed order of the first two outer plies on each laminate face.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Keeps ply drops away from the first N rows beneath each surface.",
    ),
    QCoreApplication.translate(
        "RuleLocalization", "Keeps ply drops away from rows closest to the mid-plane."
    ),
    QCoreApplication.translate(
        "RuleLocalization", "Caps how many consecutive plies may use the same angle."
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Adds penalty when the same angle appears in adjacent plies.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Steers the stacking sequence toward lower interlaminar shear stress.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Prefers neighboring +45/-45 twin pairs to reduce coupling effects.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Encourages a more even distribution of orientations through the laminate.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Places buckling-sensitive plies where surface support is stronger.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Keeps selected angles closer to the surfaces to steer lateral bending behavior.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Scores ply-drop patterns so the laminate avoids undesirable drop-front shapes.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Use HARD when manufacturing or certification requires exact mirror symmetry around the laminate center.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Use SOFT only for exploratory runs where a near-symmetric result is acceptable.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Lower limits reduce abrupt angle jumps; 45 degrees is a conservative default for many stacks.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Enable +45/-45 adjacency only if you intentionally want to preserve the common twin-pair behavior.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "This rule checks only the first two plies on each outer face, not the whole laminate.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Keep at least one surface order enabled, or the rule becomes impossible to satisfy.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Use this when outer-skin continuity, appearance, or damage tolerance matters near the surface.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Increase the protected row count to push drops deeper into the laminate.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Use this when the core zone around the symmetry line should remain uninterrupted.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Linear profile makes drops closest to the mid-plane more expensive than drops farther away.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Smaller limits force more orientation mixing; larger limits allow longer same-angle blocks.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Use this when repeated neighbors are undesirable but do not need to be forbidden outright.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Useful when through-thickness shear transfer matters and smoother angle transitions are preferred.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "This rule rewards nearby +45/-45 twins because that pairing usually reduces extension-bending coupling.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Use this to stop one orientation from dominating too much of the laminate.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Higher distance power penalizes buckling-sensitive plies more strongly as they move away from the surface.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Select only the orientations that truly need to stay near the surface for the intended bending response.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Choose the strategy that most directly penalizes the drop-front shape you want to avoid.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Overall weight sets importance; sub-weights tune which geometric pattern matters more.",
    ),
    QCoreApplication.translate(
        "RuleLocalization", "Only when mirrored rows are active"
    ),
    QCoreApplication.translate("RuleLocalization", "Gate by row activity"),
    QCoreApplication.translate(
        "RuleLocalization",
        "If enabled, the symmetry penalty is applied only when the mirrored rows are active in at least one panel.",
    ),
    QCoreApplication.translate("RuleLocalization", "Maximum orientation jump (deg)"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Largest allowed angle change between neighboring plies. Example: 45 blocks a 0 to 90 jump and is stricter than 90.",
    ),
    QCoreApplication.translate("RuleLocalization", "Allow +45/-45 twin pair"),
    QCoreApplication.translate("RuleLocalization", "Allow +45 / -45 pair"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Allows adjacent +45 and -45 plies even when the maximum angle change is 45 degrees.",
    ),
    QCoreApplication.translate("RuleLocalization", "Allow +45 then -45"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Allows the first outer ply to be +45 and the second outer ply to be -45.",
    ),
    QCoreApplication.translate("RuleLocalization", "Allow -45 then +45"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Allows the first outer ply to be -45 and the second outer ply to be +45.",
    ),
    QCoreApplication.translate("RuleLocalization", "Protected surface rows"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Number of rows counted inward from each surface where ply drops should be avoided.",
    ),
    QCoreApplication.translate("RuleLocalization", "Penalty profile"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Linear penalizes rows near the surface more strongly. Flat gives the same penalty to every protected row.",
    ),
    QCoreApplication.translate("RuleLocalization", "Protected mid-plane rows"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Number of rows nearest the mid-plane where ply drops should be avoided.",
    ),
    QCoreApplication.translate(
        "RuleLocalization",
        "Linear penalizes rows closest to the mid-plane more strongly. Flat keeps the penalty uniform.",
    ),
    QCoreApplication.translate("RuleLocalization", "Maximum same-angle run length"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Largest number of consecutive plies allowed to use the same orientation.",
    ),
    QCoreApplication.translate("RuleLocalization", "Penalty method"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Selects which internal scoring method is used for the same-angle adjacency penalty.",
    ),
    QCoreApplication.translate("RuleLocalization", "Maximum tracked run length"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Higher values track longer same-angle runs but can increase objective size and solve cost.",
    ),
    QCoreApplication.translate("RuleLocalization", "Distance power"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Controls how quickly the penalty grows as a targeted ply moves away from the surface.",
    ),
    QCoreApplication.translate("RuleLocalization", "Ignore first surface layers"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Skips the first N surface layers when applying the buckling placement penalty.",
    ),
    QCoreApplication.translate("RuleLocalization", "Preferred surface orientations"),
    QCoreApplication.translate(
        "RuleLocalization",
        "Orientations selected here are preferred near the surfaces; the rule penalizes them when they move inward.",
    ),
    QCoreApplication.translate("RuleLocalization", "Linear"),
    QCoreApplication.translate("RuleLocalization", "Flat"),
    QCoreApplication.translate("RuleLocalization", "Legacy"),
    QCoreApplication.translate("RuleLocalization", "Banded Lexi"),
)


def _rule_tr(source: str) -> str:
    return QCoreApplication.translate("RuleLocalization", source)


def _localized_rule_name(rule_name: str) -> str:
    labels = {
        "Symmetry": _rule_tr("Mid-Plane Symmetry"),
        "GeneralDisorientation": _rule_tr("Adjacent Angle Change"),
        "ExternalPlies": _rule_tr("Outer Ply Orientation"),
        "NoSurfaceDrop": _rule_tr("Surface Drop Protection"),
        "NoNearMidplaneDrop": _rule_tr("Mid-Plane Drop Protection"),
        "MaxGrouping": _rule_tr("Same-Angle Run Limit"),
        "SameAngleAdjacency": _rule_tr("Same-Angle Adjacency"),
        "InterlaminarShear": _rule_tr("Interlaminar Shear"),
        "Coupling": _rule_tr("+45/-45 Pairing"),
        "RegularDistribution": _rule_tr("Angle Distribution"),
        "BucklingPlacement": _rule_tr("Buckling Placement"),
        "LateralBending": _rule_tr("Surface Angle Preference"),
        "Drop-Off Strategy": _rule_tr("Drop-Off Strategy"),
    }
    return labels.get(str(rule_name), str(rule_name))


def _localized_rule_description(rule_name: str) -> str:
    descriptions = {
        "Symmetry": _rule_tr(
            "Keeps the laminate mirrored about the mid-plane so the stacking sequence stays symmetric above and below the center."
        ),
        "GeneralDisorientation": _rule_tr(
            "Limits orientation jumps between neighboring plies so adjacent layers do not change angle too abruptly."
        ),
        "ExternalPlies": _rule_tr(
            "Controls the allowed order of the first two outer plies on each laminate face."
        ),
        "NoSurfaceDrop": _rule_tr(
            "Keeps ply drops away from the first N rows beneath each surface."
        ),
        "NoNearMidplaneDrop": _rule_tr(
            "Keeps ply drops away from rows closest to the mid-plane."
        ),
        "MaxGrouping": _rule_tr(
            "Caps how many consecutive plies may use the same angle."
        ),
        "SameAngleAdjacency": _rule_tr(
            "Adds penalty when the same angle appears in adjacent plies."
        ),
        "InterlaminarShear": _rule_tr(
            "Steers the stacking sequence toward lower interlaminar shear stress."
        ),
        "Coupling": _rule_tr(
            "Prefers neighboring +45/-45 twin pairs to reduce coupling effects."
        ),
        "RegularDistribution": _rule_tr(
            "Encourages a more even distribution of orientations through the laminate."
        ),
        "BucklingPlacement": _rule_tr(
            "Places buckling-sensitive plies where surface support is stronger."
        ),
        "LateralBending": _rule_tr(
            "Keeps selected angles closer to the surfaces to steer lateral bending behavior."
        ),
        "Drop-Off Strategy": _rule_tr(
            "Scores ply-drop patterns so the laminate avoids undesirable drop-front shapes."
        ),
    }
    return descriptions.get(str(rule_name), "")


def _localized_rule_help_lines(rule_name: str) -> tuple[str, ...]:
    lines = {
        "Symmetry": (
            _rule_tr(
                "Use HARD when manufacturing or certification requires exact mirror symmetry around the laminate center."
            ),
            _rule_tr(
                "Use SOFT only for exploratory runs where a near-symmetric result is acceptable."
            ),
        ),
        "GeneralDisorientation": (
            _rule_tr(
                "Lower limits reduce abrupt angle jumps; 45 degrees is a conservative default for many stacks."
            ),
            _rule_tr(
                "Enable +45/-45 adjacency only if you intentionally want to preserve the common twin-pair behavior."
            ),
        ),
        "ExternalPlies": (
            _rule_tr(
                "This rule checks only the first two plies on each outer face, not the whole laminate."
            ),
            _rule_tr(
                "Keep at least one surface order enabled, or the rule becomes impossible to satisfy."
            ),
        ),
        "NoSurfaceDrop": (
            _rule_tr(
                "Use this when outer-skin continuity, appearance, or damage tolerance matters near the surface."
            ),
            _rule_tr(
                "Increase the protected row count to push drops deeper into the laminate."
            ),
        ),
        "NoNearMidplaneDrop": (
            _rule_tr(
                "Use this when the core zone around the symmetry line should remain uninterrupted."
            ),
            _rule_tr(
                "Linear profile makes drops closest to the mid-plane more expensive than drops farther away."
            ),
        ),
        "MaxGrouping": (
            _rule_tr(
                "Smaller limits force more orientation mixing; larger limits allow longer same-angle blocks."
            ),
        ),
        "SameAngleAdjacency": (
            _rule_tr(
                "Use this when repeated neighbors are undesirable but do not need to be forbidden outright."
            ),
        ),
        "InterlaminarShear": (
            _rule_tr(
                "Useful when through-thickness shear transfer matters and smoother angle transitions are preferred."
            ),
        ),
        "Coupling": (
            _rule_tr(
                "This rule rewards nearby +45/-45 twins because that pairing usually reduces extension-bending coupling."
            ),
        ),
        "RegularDistribution": (
            _rule_tr(
                "Use this to stop one orientation from dominating too much of the laminate."
            ),
        ),
        "BucklingPlacement": (
            _rule_tr(
                "Higher distance power penalizes buckling-sensitive plies more strongly as they move away from the surface."
            ),
        ),
        "LateralBending": (
            _rule_tr(
                "Select only the orientations that truly need to stay near the surface for the intended bending response."
            ),
        ),
        "Drop-Off Strategy": (
            _rule_tr(
                "Choose the strategy that most directly penalizes the drop-front shape you want to avoid."
            ),
            _rule_tr(
                "Overall weight sets importance; sub-weights tune which geometric pattern matters more."
            ),
        ),
    }
    return lines.get(str(rule_name), ())


def _localized_param_metadata(
    rule_name: str,
    param_name: str,
    *,
    fallback_label: str = "",
    fallback_checkbox_label: str = "",
    fallback_tooltip: str = "",
) -> Dict[str, str]:
    metadata: Dict[tuple[str, str], Dict[str, str]] = {
        ("Symmetry", "gate_angle_on_joint_activity"): {
            "label": _rule_tr("Only when mirrored rows are active"),
            "checkbox_label": _rule_tr("Gate by row activity"),
            "tooltip": _rule_tr(
                "If enabled, the symmetry penalty is applied only when the mirrored rows are active in at least one panel."
            ),
        },
        ("GeneralDisorientation", "max_delta_deg"): {
            "label": _rule_tr("Maximum orientation jump (deg)"),
            "tooltip": _rule_tr(
                "Largest allowed angle change between neighboring plies. Example: 45 blocks a 0 to 90 jump and is stricter than 90."
            ),
        },
        ("GeneralDisorientation", "allow_pm45_adjacency"): {
            "label": _rule_tr("Allow +45/-45 twin pair"),
            "checkbox_label": _rule_tr("Allow +45 / -45 pair"),
            "tooltip": _rule_tr(
                "Allows adjacent +45 and -45 plies even when the maximum angle change is 45 degrees."
            ),
        },
        ("ExternalPlies", "order_plus_minus"): {
            "label": _rule_tr("Allow +45 then -45"),
            "checkbox_label": _rule_tr("+45 / -45"),
            "tooltip": _rule_tr(
                "Allows the first outer ply to be +45 and the second outer ply to be -45."
            ),
        },
        ("ExternalPlies", "order_minus_plus"): {
            "label": _rule_tr("Allow -45 then +45"),
            "checkbox_label": _rule_tr("-45 / +45"),
            "tooltip": _rule_tr(
                "Allows the first outer ply to be -45 and the second outer ply to be +45."
            ),
        },
        ("NoSurfaceDrop", "n_surface"): {
            "label": _rule_tr("Protected surface rows"),
            "tooltip": _rule_tr(
                "Number of rows counted inward from each surface where ply drops should be avoided."
            ),
        },
        ("NoSurfaceDrop", "profile"): {
            "label": _rule_tr("Penalty profile"),
            "tooltip": _rule_tr(
                "Linear penalizes rows near the surface more strongly. Flat gives the same penalty to every protected row."
            ),
        },
        ("NoNearMidplaneDrop", "n_core"): {
            "label": _rule_tr("Protected mid-plane rows"),
            "tooltip": _rule_tr(
                "Number of rows nearest the mid-plane where ply drops should be avoided."
            ),
        },
        ("NoNearMidplaneDrop", "profile"): {
            "label": _rule_tr("Penalty profile"),
            "tooltip": _rule_tr(
                "Linear penalizes rows closest to the mid-plane more strongly. Flat keeps the penalty uniform."
            ),
        },
        ("MaxGrouping", "max_group"): {
            "label": _rule_tr("Maximum same-angle run length"),
            "tooltip": _rule_tr(
                "Largest number of consecutive plies allowed to use the same orientation."
            ),
        },
        ("SameAngleAdjacency", "impl"): {
            "label": _rule_tr("Penalty method"),
            "tooltip": _rule_tr(
                "Selects which internal scoring method is used for the same-angle adjacency penalty."
            ),
        },
        ("SameAngleAdjacency", "max_len_track"): {
            "label": _rule_tr("Maximum tracked run length"),
            "tooltip": _rule_tr(
                "Higher values track longer same-angle runs but can increase objective size and solve cost."
            ),
        },
        ("BucklingPlacement", "distance_power"): {
            "label": _rule_tr("Distance power"),
            "tooltip": _rule_tr(
                "Controls how quickly the penalty grows as a targeted ply moves away from the surface."
            ),
        },
        ("BucklingPlacement", "ignore_first_n_surface"): {
            "label": _rule_tr("Ignore first surface layers"),
            "tooltip": _rule_tr(
                "Skips the first N surface layers when applying the buckling placement penalty."
            ),
        },
        ("LateralBending", "surface_angles"): {
            "label": _rule_tr("Preferred surface orientations"),
            "tooltip": _rule_tr(
                "Orientations selected here are preferred near the surfaces; the rule penalizes them when they move inward."
            ),
        },
    }
    entry = metadata.get((str(rule_name), str(param_name)), {})
    return {
        "label": str(entry.get("label") or fallback_label),
        "checkbox_label": str(entry.get("checkbox_label") or fallback_checkbox_label),
        "tooltip": str(entry.get("tooltip") or fallback_tooltip),
    }


def _localized_param_option_label(
    rule_name: str,
    param_name: str,
    value: str,
    fallback_label: str,
) -> str:
    labels = {
        ("NoSurfaceDrop", "profile", "linear"): _rule_tr("Linear"),
        ("NoSurfaceDrop", "profile", "flat"): _rule_tr("Flat"),
        ("NoNearMidplaneDrop", "profile", "linear"): _rule_tr("Linear"),
        ("NoNearMidplaneDrop", "profile", "flat"): _rule_tr("Flat"),
        ("SameAngleAdjacency", "impl", "legacy"): _rule_tr("Legacy"),
        ("SameAngleAdjacency", "impl", "banded_lexi"): _rule_tr("Banded Lexi"),
    }
    return labels.get(
        (str(rule_name), str(param_name), str(value)), str(fallback_label)
    )


class RuleWidget(QFrame):
    """Widget for configuring a single rule."""

    changed = Signal()

    def __init__(
        self, rule_def: Dict[str, Any], parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)
        self._rule_def = rule_def
        self._param_widgets: Dict[str, QWidget] = {}
        self._param_rows: Dict[str, Dict[str, QWidget]] = {}
        self._params_layout: Optional[QFormLayout] = None
        self._weight_max = DEFAULT_RULE_WEIGHT_MAX
        self._compact_mode = False
        self._mode_label: Optional[QLabel] = None
        self._weight_label: Optional[QLabel] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the UI."""
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setProperty("role", "rule-card")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(2)

        # Header row: checkbox + name + mode
        header_layout = QHBoxLayout()
        header_layout.setSpacing(8)

        rule_name = str(self._rule_def.get("name", ""))
        self._enabled_checkbox = QCheckBox(_localized_rule_name(rule_name))
        self._enabled_checkbox.setChecked(self._rule_def["default_enabled"])
        self._enabled_checkbox.setToolTip(_localized_rule_description(rule_name))
        self._enabled_checkbox.stateChanged.connect(self._on_enabled_changed)
        header_layout.addWidget(self._enabled_checkbox)

        header_layout.addStretch()

        # Mode selector
        if self._rule_def["supports_hard"] and self._rule_def["supports_soft"]:
            self._mode_combo = QComboBox()
            self._mode_combo.addItem(self.tr("Hard"), "HARD")
            self._mode_combo.addItem(self.tr("Soft"), "SOFT")
            if self._rule_def["default_mode"] == "SOFT":
                self._mode_combo.setCurrentIndex(1)
            self._mode_combo.setFixedWidth(70)
            self._mode_combo.currentIndexChanged.connect(self._on_mode_changed)
            header_layout.addWidget(self._mode_combo)
        elif self._rule_def["supports_hard"]:
            self._mode_combo = None
            self._mode_label = QLabel(self.tr("Hard"))
            self._mode_label.setProperty("variant", "muted")
            header_layout.addWidget(self._mode_label)
        else:
            self._mode_combo = None
            self._mode_label = QLabel(self.tr("Soft"))
            self._mode_label.setProperty("variant", "muted")
            header_layout.addWidget(self._mode_label)

        layout.addLayout(header_layout)

        # Weight row (for soft rules)
        if self._rule_def["supports_soft"]:
            weight_layout = QHBoxLayout()
            weight_layout.setContentsMargins(0, 0, 0, 0)
            weight_layout.setSpacing(6)

            self._weight_label = QLabel(self.tr("Weight:"))
            self._weight_label.setProperty("variant", "muted")
            weight_layout.addWidget(self._weight_label)

            self._weight_slider = QSlider(Qt.Orientation.Horizontal)
            self._weight_slider.setRange(1, self._weight_max)
            self._weight_slider.setValue(self._rule_def["default_weight"])
            self._weight_slider.setFixedWidth(100)
            self._weight_slider.valueChanged.connect(self._on_weight_changed)
            weight_layout.addWidget(self._weight_slider)

            self._weight_spin = QSpinBox()
            self._weight_spin.setRange(1, self._weight_max)
            self._weight_spin.setValue(self._rule_def["default_weight"])
            self._weight_spin.setFixedWidth(84)
            self._weight_spin.valueChanged.connect(self._on_weight_spin_changed)
            weight_layout.addWidget(self._weight_spin)

            weight_layout.addStretch()

            self._weight_widget = QWidget()
            self._weight_widget.setLayout(weight_layout)
            layout.addWidget(self._weight_widget)
            self._update_weight_visibility()
        else:
            self._weight_slider = None
            self._weight_spin = None
            self._weight_widget = None

        # Parameters
        if self._rule_def["params"]:
            params_layout = QFormLayout()
            params_layout.setContentsMargins(0, 2, 0, 0)
            params_layout.setSpacing(4)
            params_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows)
            params_layout.setFieldGrowthPolicy(
                QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
            )
            params_layout.setFormAlignment(
                Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
            )
            params_layout.setLabelAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            self._params_layout = params_layout

            for param in self._rule_def["params"]:
                widget = self._create_param_widget(param)
                if widget:
                    if param.get("layout") == "inline_checkbox":
                        row_widget = QWidget()
                        row_layout = QHBoxLayout(row_widget)
                        row_layout.setContentsMargins(0, 0, 0, 0)
                        row_layout.setSpacing(6)
                        row_layout.addWidget(widget)
                        row_layout.addStretch()
                        params_layout.addRow(row_widget)
                        self._param_rows[param["name"]] = {
                            "container": row_widget,
                            "widget": widget,
                        }
                    else:
                        meta = _localized_param_metadata(
                            rule_name,
                            str(param.get("name", "")),
                            fallback_label=str(param.get("label", "")),
                            fallback_checkbox_label=str(
                                param.get("checkbox_label", "")
                            ),
                            fallback_tooltip=str(param.get("tooltip", "")),
                        )
                        label = QLabel(meta["label"] + ":")
                        label.setProperty("variant", "muted")
                        params_layout.addRow(label, widget)
                        self._param_rows[param["name"]] = {
                            "label": label,
                            "widget": widget,
                        }
                    self._param_widgets[param["name"]] = widget

            layout.addLayout(params_layout)

        self._setup_param_constraints()
        self._update_enabled_state()
        self._update_param_visibility()

    def _setup_param_constraints(self) -> None:
        if self._rule_def["name"] != "ExternalPlies":
            return
        plus = self._param_widgets.get("order_plus_minus")
        minus = self._param_widgets.get("order_minus_plus")
        if not isinstance(plus, QCheckBox) or not isinstance(minus, QCheckBox):
            return

        def _ensure_one_selected() -> None:
            if not plus.isChecked() and not minus.isChecked():
                plus.blockSignals(True)
                plus.setChecked(True)
                plus.blockSignals(False)

        plus.stateChanged.connect(lambda _=None: _ensure_one_selected())
        minus.stateChanged.connect(lambda _=None: _ensure_one_selected())
        _ensure_one_selected()

    def _create_param_widget(self, param: Dict[str, Any]) -> Optional[QWidget]:
        """Create widget for a parameter."""
        rule_name = str(self._rule_def.get("name", ""))
        param_name = str(param.get("name", ""))
        meta = _localized_param_metadata(
            rule_name,
            param_name,
            fallback_label=str(param.get("label", "")),
            fallback_checkbox_label=str(param.get("checkbox_label", "")),
            fallback_tooltip=str(param.get("tooltip", "")),
        )
        param_type = param["type"]

        if param_type == "int":
            widget = QSpinBox()
            widget.setRange(param.get("min", 0), param.get("max", 100))
            widget.setValue(param.get("default", 0))
            widget.setFixedWidth(60)
            tooltip = meta["tooltip"]
            if tooltip:
                widget.setToolTip(tooltip)
            widget.valueChanged.connect(lambda: self.changed.emit())
            return widget
        elif param_type == "bool":
            widget = QCheckBox()
            checkbox_label = meta["checkbox_label"]
            if checkbox_label:
                widget.setText(checkbox_label)
                widget.setProperty("variant", "muted")
            widget.setChecked(param.get("default", False))
            tooltip = meta["tooltip"]
            if tooltip:
                widget.setToolTip(tooltip)
            widget.stateChanged.connect(lambda: self.changed.emit())
            return widget
        elif param_type == "float":
            widget = QSpinBox()  # Simplified: use int spinbox for now
            widget.setRange(int(param.get("min", 0)), int(param.get("max", 100)))
            widget.setValue(int(param.get("default", 0)))
            widget.setFixedWidth(60)
            tooltip = meta["tooltip"]
            if tooltip:
                widget.setToolTip(tooltip)
            widget.valueChanged.connect(lambda: self.changed.emit())
            return widget
        elif param_type == "choice":
            widget = QComboBox()
            options = param.get("options", [])
            for option in options:
                value = str(option.get("value", ""))
                fallback_label = str(option.get("label", value))
                widget.addItem(
                    _localized_param_option_label(
                        rule_name, param_name, value, fallback_label
                    ),
                    option.get("value"),
                )
            default_value = param.get("default")
            if default_value is not None:
                for idx in range(widget.count()):
                    if widget.itemData(idx) == default_value:
                        widget.setCurrentIndex(idx)
                        break
            tooltip = meta["tooltip"]
            if tooltip:
                widget.setToolTip(tooltip)
            widget.currentIndexChanged.connect(lambda: self.changed.emit())
            return widget
        elif param_type == "angle_set":
            widget = AngleSetWidget(
                options=param.get("options", []),
                default=param.get("default"),
                require_one=param.get("require_one", False),
                tooltip=meta["tooltip"],
            )
            widget.changed.connect(lambda: self.changed.emit())
            return widget

        return None

    def _on_enabled_changed(self, state: int) -> None:
        """Handle enabled checkbox change."""
        self._update_enabled_state()
        self.changed.emit()

    def _on_mode_changed(self, index: int) -> None:
        """Handle mode change."""
        self._update_weight_visibility()
        self._update_param_visibility()
        self.changed.emit()

    def _on_weight_changed(self, value: int) -> None:
        """Handle weight slider change."""
        self._weight_spin.blockSignals(True)
        self._weight_spin.setValue(value)
        self._weight_spin.blockSignals(False)
        self.changed.emit()

    def _on_weight_spin_changed(self, value: int) -> None:
        """Handle weight spin box change."""
        self._weight_slider.blockSignals(True)
        self._weight_slider.setValue(value)
        self._weight_slider.blockSignals(False)
        self.changed.emit()

    def _update_enabled_state(self) -> None:
        """Update widget enabled states based on enabled checkbox."""
        # Keep detail controls editable even when the rule is disabled so users can
        # prepare mode/weight/params before enabling the rule again.
        enabled = True
        if self._mode_combo:
            self._mode_combo.setEnabled(enabled)
        if self._weight_widget:
            self._weight_widget.setEnabled(enabled)
        for widget in self._param_widgets.values():
            widget.setEnabled(enabled)

    def _update_weight_visibility(self) -> None:
        """Update weight widget visibility based on mode."""
        if self._weight_widget is None:
            return

        if self._mode_combo:
            mode = self._mode_combo.currentData()
            self._weight_widget.setVisible(mode == "SOFT")
        else:
            # For soft-only rules, always show weight
            self._weight_widget.setVisible(self._rule_def["supports_soft"])

    def _update_param_visibility(self) -> None:
        """Update parameter visibility based on mode."""
        if not self._param_rows:
            return
        if self._mode_combo:
            mode = self._mode_combo.currentData()
        elif self._rule_def["supports_hard"]:
            mode = "HARD"
        else:
            mode = "SOFT"
        for param in self._rule_def["params"]:
            if not param.get("show_on_soft_only"):
                continue
            visible = mode == "SOFT"
            row = self._param_rows.get(param["name"], {})
            row_handled = False
            if self._params_layout is not None:
                container = row.get("container")
                if isinstance(container, QWidget):
                    try:
                        self._params_layout.setRowVisible(container, visible)
                        row_handled = True
                    except Exception:
                        row_handled = False
                if not row_handled:
                    label_widget = row.get("label")
                    if isinstance(label_widget, QWidget):
                        try:
                            self._params_layout.setRowVisible(label_widget, visible)
                            row_handled = True
                        except Exception:
                            row_handled = False
                if not row_handled:
                    field_widget = row.get("widget")
                    if isinstance(field_widget, QWidget):
                        try:
                            self._params_layout.setRowVisible(field_widget, visible)
                            row_handled = True
                        except Exception:
                            row_handled = False
            if not row_handled:
                for key in ("container", "label", "widget"):
                    widget = row.get(key)
                    if widget:
                        widget.setVisible(visible)

    def get_config(self) -> Dict[str, Any]:
        """Get the rule configuration."""
        config = {
            "name": self._rule_def["name"],
            "enabled": self._enabled_checkbox.isChecked(),
            "mode": "HARD",
            "weight": 1,
            "params": {},
        }

        # Mode
        if self._mode_combo:
            config["mode"] = self._mode_combo.currentData()
        elif self._rule_def["supports_hard"]:
            config["mode"] = "HARD"
        else:
            config["mode"] = "SOFT"

        # Weight
        if self._weight_spin:
            config["weight"] = self._weight_spin.value()

        # Parameters
        for param in self._rule_def["params"]:
            widget = self._param_widgets.get(param["name"])
            if widget:
                if isinstance(widget, QSpinBox):
                    config["params"][param["name"]] = widget.value()
                elif isinstance(widget, QCheckBox):
                    config["params"][param["name"]] = widget.isChecked()
                elif isinstance(widget, QComboBox):
                    config["params"][param["name"]] = widget.currentData()
                elif isinstance(widget, AngleSetWidget):
                    config["params"][param["name"]] = widget.values()

        if self._rule_def["name"] == "ExternalPlies":
            if not (
                config["params"].get("order_plus_minus")
                or config["params"].get("order_minus_plus")
            ):
                config["params"]["order_plus_minus"] = True

        return config

    def set_config(self, config: Dict[str, Any]) -> None:
        """Set the rule configuration."""
        self._enabled_checkbox.setChecked(
            config.get("enabled", self._rule_def["default_enabled"])
        )

        if self._mode_combo:
            mode = config.get("mode", self._rule_def["default_mode"])
            index = 0 if mode == "HARD" else 1
            self._mode_combo.setCurrentIndex(index)

        if self._weight_spin:
            weight = config.get("weight", self._rule_def["default_weight"])
            self._weight_spin.setValue(weight)
            self._weight_slider.setValue(weight)

        params = config.get("params", {})
        for param in self._rule_def["params"]:
            widget = self._param_widgets.get(param["name"])
            if widget and param["name"] in params:
                if isinstance(widget, QSpinBox):
                    widget.setValue(params[param["name"]])
                elif isinstance(widget, QCheckBox):
                    widget.setChecked(params[param["name"]])
                elif isinstance(widget, QComboBox):
                    value = params[param["name"]]
                    for idx in range(widget.count()):
                        if widget.itemData(idx) == value:
                            widget.setCurrentIndex(idx)
                            break
                elif isinstance(widget, AngleSetWidget):
                    widget.set_values(params[param["name"]])

        self._update_enabled_state()
        self._update_weight_visibility()

    def set_weight_max(self, maximum: int) -> bool:
        normalized = normalize_rule_weight_max(maximum)
        self._weight_max = normalized
        if self._weight_slider is None or self._weight_spin is None:
            return False
        current = int(self._weight_spin.value())
        clamped = max(1, min(normalized, current))

        self._weight_slider.blockSignals(True)
        self._weight_spin.blockSignals(True)
        self._weight_slider.setRange(1, normalized)
        self._weight_spin.setRange(1, normalized)
        self._weight_slider.setValue(clamped)
        self._weight_spin.setValue(clamped)
        self._weight_spin.blockSignals(False)
        self._weight_slider.blockSignals(False)
        return clamped != current

    def set_compact_mode(self, compact: bool) -> None:
        self._compact_mode = bool(compact)
        self.setProperty("compactMode", self._compact_mode)
        layout = self.layout()
        if isinstance(layout, QVBoxLayout):
            layout.setSpacing(2 if self._compact_mode else 4)

    def retranslate_ui(self) -> None:
        rule_name = str(self._rule_def.get("name", ""))
        self._enabled_checkbox.setText(_localized_rule_name(rule_name))
        self._enabled_checkbox.setToolTip(_localized_rule_description(rule_name))
        if self._mode_combo is not None:
            self._mode_combo.setItemText(0, self.tr("Hard"))
            self._mode_combo.setItemText(1, self.tr("Soft"))
        elif self._mode_label is not None:
            mode_text = (
                self.tr("Hard") if self._rule_def["supports_hard"] else self.tr("Soft")
            )
            self._mode_label.setText(mode_text)

        if self._weight_label is not None:
            self._weight_label.setText(self.tr("Weight:"))

        for param in self._rule_def["params"]:
            param_name = str(param.get("name", ""))
            meta = _localized_param_metadata(
                rule_name,
                param_name,
                fallback_label=str(param.get("label", "")),
                fallback_checkbox_label=str(param.get("checkbox_label", "")),
                fallback_tooltip=str(param.get("tooltip", "")),
            )
            row = self._param_rows.get(param["name"], {})
            label_widget = row.get("label")
            if isinstance(label_widget, QLabel):
                label_widget.setText(meta["label"] + ":")
            widget = row.get("widget")
            if isinstance(widget, QCheckBox):
                checkbox_label = meta["checkbox_label"]
                if checkbox_label:
                    widget.setText(checkbox_label)
            if isinstance(widget, (QCheckBox, QSpinBox, QComboBox, AngleSetWidget)):
                widget.setToolTip(meta["tooltip"])
            if isinstance(widget, QComboBox):
                options = param.get("options", [])
                for idx, option in enumerate(options):
                    value = str(option.get("value", ""))
                    fallback_label = str(option.get("label", value))
                    widget.setItemText(
                        idx,
                        _localized_param_option_label(
                            rule_name, param_name, value, fallback_label
                        ),
                    )


class RuleCardWidget(QFrame):
    """Compact quick-edit card for a rule."""

    changed = Signal(str)
    selected = Signal(str)

    def __init__(
        self,
        rule_def: Dict[str, Any],
        *,
        rule_key: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._rule_def = rule_def
        self._rule_name = str(rule_def["name"])
        self._rule_key = str(rule_key or self._rule_name)
        self._weight_min = max(0, int(rule_def.get("min_weight", 1) or 0))
        self._compact_mode = False
        self._is_selected = False
        self._is_enabled = bool(rule_def.get("default_enabled", False))
        self._enabled_toggle: Optional[QCheckBox] = None
        self._mode_label: Optional[QLabel] = None
        self._weight_label: Optional[QLabel] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setProperty("role", "rule-card")
        self.setProperty("selectedRuleCard", False)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setFixedWidth(RULE_CARD_WIDTH)
        self.setFixedHeight(RULE_CARD_HEIGHT)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(4)
        self._title_label = QLabel(_localized_rule_name(self._rule_name))
        self._title_label.setProperty("variant", "value")
        self._title_label.setToolTip(_localized_rule_description(self._rule_name))
        title_row.addWidget(self._title_label, 1)
        self._enabled_toggle = QCheckBox(self.tr("Enabled"))
        self._enabled_toggle.setChecked(self._is_enabled)
        self._enabled_toggle.stateChanged.connect(self._on_enabled_toggled)
        title_row.addWidget(self._enabled_toggle, 0, Qt.AlignmentFlag.AlignRight)
        layout.addLayout(title_row)
        layout.addSpacing(4)

        mode_row = QHBoxLayout()
        mode_row.setContentsMargins(0, 0, 0, 0)
        mode_row.setSpacing(4)
        self._mode_caption_label = QLabel(self.tr("Mode:"))
        self._mode_caption_label.setProperty("variant", "muted")
        mode_row.addWidget(self._mode_caption_label)
        if self._rule_def["supports_hard"] and self._rule_def["supports_soft"]:
            self._mode_combo = QComboBox()
            self._mode_combo.addItem(self.tr("Hard"), "HARD")
            self._mode_combo.addItem(self.tr("Soft"), "SOFT")
            default_mode = (
                str(self._rule_def.get("default_mode", "HARD")).strip().upper()
            )
            self._mode_combo.setCurrentIndex(1 if default_mode == "SOFT" else 0)
            self._mode_combo.currentIndexChanged.connect(self._on_mode_changed)
            mode_row.addWidget(self._mode_combo, 1)
        elif self._rule_def["supports_hard"]:
            self._mode_combo = None
            self._mode_label = QLabel(self.tr("Hard"))
            self._mode_label.setProperty("variant", "muted")
            mode_row.addWidget(self._mode_label, 1)
        else:
            self._mode_combo = None
            self._mode_label = QLabel(self.tr("Soft"))
            self._mode_label.setProperty("variant", "muted")
            mode_row.addWidget(self._mode_label, 1)
        layout.addLayout(mode_row)

        if self._rule_def["supports_soft"]:
            weight_row = QHBoxLayout()
            weight_row.setContentsMargins(0, 0, 0, 0)
            weight_row.setSpacing(4)
            self._weight_label = QLabel(self.tr("Weight:"))
            self._weight_label.setProperty("variant", "muted")
            weight_row.addWidget(self._weight_label)
            self._weight_spin = QSpinBox()
            self._weight_spin.setRange(self._weight_min, DEFAULT_RULE_WEIGHT_MAX)
            self._weight_spin.setValue(
                int(self._rule_def.get("default_weight", 1) or 1)
            )
            self._weight_spin.setFixedWidth(90)
            self._weight_spin.valueChanged.connect(self._on_weight_changed)
            weight_row.addWidget(self._weight_spin)
            weight_row.addStretch()

            self._weight_widget = QWidget()
            self._weight_widget.setLayout(weight_row)
            layout.addWidget(self._weight_widget)
            self._update_weight_visibility()
        else:
            self._weight_spin = None
            self._weight_widget = None

        self._refresh_title()

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        self.selected.emit(self._rule_key)
        super().mousePressEvent(event)

    def _current_mode(self) -> str:
        if self._mode_combo is not None:
            return str(self._mode_combo.currentData() or "HARD")
        if self._rule_def["supports_hard"]:
            return "HARD"
        return "SOFT"

    def _on_mode_changed(self, _index: int) -> None:
        self._update_weight_visibility()
        self.selected.emit(self._rule_key)
        self.changed.emit(self._rule_key)

    def _on_weight_changed(self, _value: int) -> None:
        self.selected.emit(self._rule_key)
        self.changed.emit(self._rule_key)

    def _on_enabled_toggled(self, state: int) -> None:
        try:
            check_state = Qt.CheckState(state)
        except Exception:
            check_state = Qt.CheckState.Unchecked
        self._is_enabled = check_state == Qt.CheckState.Checked
        self._refresh_title()
        self.selected.emit(self._rule_key)
        self.changed.emit(self._rule_key)

    def _refresh_title(self) -> None:
        base = _localized_rule_name(self._rule_name)
        if not self._is_enabled:
            base = f"{base} {self.tr('(Disabled)')}"
            self._title_label.setProperty("variant", "muted")
        else:
            self._title_label.setProperty("variant", "value")
        self._title_label.setText(base)
        if self._enabled_toggle is not None:
            self._enabled_toggle.blockSignals(True)
            self._enabled_toggle.setChecked(self._is_enabled)
            self._enabled_toggle.blockSignals(False)
        style = self._title_label.style()
        if style is not None:
            style.unpolish(self._title_label)
            style.polish(self._title_label)
        self._title_label.update()

    def _update_weight_visibility(self) -> None:
        if self._weight_widget is None:
            return
        self._weight_widget.setVisible(self._current_mode() == "SOFT")

    def set_selected(self, selected: bool) -> None:
        self._is_selected = bool(selected)
        self.setProperty("selectedRuleCard", self._is_selected)
        style = self.style()
        if style is not None:
            style.unpolish(self)
            style.polish(self)
        self.update()

    def set_enabled_state(self, enabled: bool) -> None:
        self._is_enabled = bool(enabled)
        self._refresh_title()

    def set_weight_max(self, maximum: int) -> None:
        if self._weight_spin is None:
            return
        normalized = normalize_rule_weight_max(maximum)
        current = int(self._weight_spin.value())
        clamped = max(self._weight_min, min(normalized, current))
        self._weight_spin.blockSignals(True)
        self._weight_spin.setRange(self._weight_min, normalized)
        self._weight_spin.setValue(clamped)
        self._weight_spin.blockSignals(False)

    def quick_config(self) -> Dict[str, Any]:
        config = {"mode": self._current_mode(), "enabled": self._is_enabled}
        if self._weight_spin is not None:
            config["weight"] = int(self._weight_spin.value())
        return config

    def set_quick_config(self, config: Dict[str, Any]) -> None:
        if not isinstance(config, dict):
            return
        if "enabled" in config:
            self._is_enabled = bool(config.get("enabled", False))
        mode = str(config.get("mode", self._current_mode()) or self._current_mode())
        if self._mode_combo is not None:
            idx = 0 if mode == "HARD" else 1
            self._mode_combo.blockSignals(True)
            self._mode_combo.setCurrentIndex(idx)
            self._mode_combo.blockSignals(False)
        if self._weight_spin is not None and config.get("weight") is not None:
            try:
                weight = int(config.get("weight"))
            except Exception:
                weight = int(self._weight_spin.value())
            weight = max(
                int(self._weight_spin.minimum()),
                min(int(self._weight_spin.maximum()), weight),
            )
            self._weight_spin.blockSignals(True)
            self._weight_spin.setValue(weight)
            self._weight_spin.blockSignals(False)
        self._update_weight_visibility()

    def set_compact_mode(self, compact: bool) -> None:
        self._compact_mode = bool(compact)
        self.setProperty("compactMode", self._compact_mode)
        layout = self.layout()
        if isinstance(layout, QVBoxLayout):
            layout.setSpacing(2 if self._compact_mode else 4)

    def retranslate_ui(self) -> None:
        self._title_label.setToolTip(_localized_rule_description(self._rule_name))
        self._mode_caption_label.setText(self.tr("Mode:"))
        if self._mode_combo is not None:
            self._mode_combo.setItemText(0, self.tr("Hard"))
            self._mode_combo.setItemText(1, self.tr("Soft"))
        elif self._mode_label is not None:
            mode_text = (
                self.tr("Hard") if self._rule_def["supports_hard"] else self.tr("Soft")
            )
            self._mode_label.setText(mode_text)
        if self._enabled_toggle is not None:
            self._enabled_toggle.setText(self.tr("Enabled"))
        if self._weight_label is not None:
            self._weight_label.setText(self.tr("Weight:"))
        self._refresh_title()


class RuleSetPanel(QGroupBox):
    """Panel for configuring the rule set."""

    changed = Signal()
    test_lab_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._rule_widgets: Dict[str, RuleWidget] = {}
        self._rule_cards: Dict[str, RuleCardWidget] = {}
        self._rule_name_by_widget: Dict[RuleWidget, str] = {}
        self._rule_detail_indices: Dict[str, int] = {}
        self._rule_weight_max = DEFAULT_RULE_WEIGHT_MAX
        self._compact_mode = False
        self._viewport_class = ViewportClass.MEDIUM
        self._selected_rule_name: Optional[str] = None
        self._syncing_rule_controls: bool = False
        self._drop_enabled_checkbox: Optional[QCheckBox] = None
        self._drop_strategy_combo: Optional[QComboBox] = None
        self._drop_weight_slider: Optional[QSlider] = None
        self._drop_weight_spin: Optional[QSpinBox] = None
        self._drop_valley_count_label: Optional[QLabel] = None
        self._drop_valley_count_spin: Optional[QSpinBox] = None
        self._drop_valley_depth_label: Optional[QLabel] = None
        self._drop_valley_depth_spin: Optional[QSpinBox] = None
        self._drop_angle_valley_count_label: Optional[QLabel] = None
        self._drop_angle_valley_count_spin: Optional[QSpinBox] = None
        self._drop_angle_valley_depth_label: Optional[QLabel] = None
        self._drop_angle_valley_depth_spin: Optional[QSpinBox] = None
        self._drop_same_angle_order_window_label: Optional[QLabel] = None
        self._drop_same_angle_order_window_spin: Optional[QSpinBox] = None
        self._preset_combo: Optional[QComboBox] = None
        self._drop_group: Optional[QGroupBox] = None
        self._rules_splitter: Optional[QSplitter] = None
        self._cards_scroll_area: Optional[QScrollArea] = None
        self._cards_container: Optional[QWidget] = None
        self._rules_layout: Optional[FlowLayout] = None
        self._rule_detail_group: Optional[QGroupBox] = None
        self._rule_detail_title: Optional[QLabel] = None
        self._rule_detail_help_button: Optional[ContextHelpButton] = None
        self._rule_detail_stack: Optional[QStackedWidget] = None
        self._test_lab_button: Optional[QPushButton] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the UI."""
        self.setTitle(self.tr("Rule Set"))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # Drop-Off Strategy controls
        self._drop_group = QGroupBox(self.tr("Drop-Off Strategy"))
        self._drop_layout = QFormLayout(self._drop_group)
        self._drop_layout.setContentsMargins(8, 6, 8, 6)
        self._drop_layout.setSpacing(4)
        self._drop_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.DontWrapRows)
        self._drop_layout.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
        )
        self._drop_layout.setFormAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        self._drop_layout.setLabelAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )

        self._drop_enabled_checkbox = QCheckBox(self.tr("Enabled"))
        self._drop_enabled_checkbox.setChecked(True)
        self._drop_enabled_checkbox.stateChanged.connect(self._on_drop_setting_changed)
        self._drop_layout.addRow(self.tr("Enable:"), self._drop_enabled_checkbox)

        self._drop_strategy_combo = QComboBox()
        drop_options = [
            (
                "FAST",
                "FAST: Prevent packaging (lightweight)",
                "Discourage adjacent drops; optional surface guard.",
            ),
            (
                "SAWTOOTH",
                "SAWTOOTH: Jagged drop distribution (anti-staircase)",
                "Discourage staircase patterns across boundaries; includes anti-packaging and surface guard.",
            ),
            (
                "SAWTOOTH_ANGLE",
                "SAWTOOTH_ANGLE: Jagged drops per angle (best)",
                "SAWTOOTH + prefers jagged drop-front valleys within each angle (0/90/+45/-45).",
            ),
            (
                "PLY_DROP_ALTERNATION",
                "PLY_DROP_ALTERNATION: Alternating same-angle drops",
                "Prioritizes alternating same-angle drops across consecutive boundaries; retains anti-packaging and surface guard.",
            ),
            (
                "SAME_ANGLE_ORDER_BREAK",
                "SAME_ANGLE_ORDER_BREAK: Break same-angle order",
                "Prioritizes breaking monotonic row order within the same angle over a configurable row window, then applies same-angle alternation, anti-packaging, and surface guard.",
            ),
        ]
        for value, label, tooltip in drop_options:
            idx = self._drop_strategy_combo.count()
            self._drop_strategy_combo.addItem(self.tr(label), value)
            self._drop_strategy_combo.setItemData(
                idx, self.tr(tooltip), Qt.ItemDataRole.ToolTipRole
            )
        self._drop_strategy_combo.currentIndexChanged.connect(
            self._on_drop_setting_changed
        )
        self._drop_layout.addRow(
            self.tr("Drop-Off Strategy:"), self._drop_strategy_combo
        )

        weight_widget = QWidget()
        weight_layout = QHBoxLayout(weight_widget)
        weight_layout.setContentsMargins(0, 0, 0, 0)
        weight_layout.setSpacing(6)

        self._drop_weight_slider = QSlider(Qt.Orientation.Horizontal)
        self._drop_weight_slider.setRange(0, self._rule_weight_max)
        self._drop_weight_slider.setValue(10)
        self._drop_weight_slider.setFixedWidth(100)
        self._drop_weight_slider.valueChanged.connect(self._on_drop_weight_changed)
        weight_layout.addWidget(self._drop_weight_slider)

        self._drop_weight_spin = QSpinBox()
        self._drop_weight_spin.setRange(0, self._rule_weight_max)
        self._drop_weight_spin.setValue(10)
        self._drop_weight_spin.setFixedWidth(84)
        self._drop_weight_spin.valueChanged.connect(self._on_drop_weight_spin_changed)
        weight_layout.addWidget(self._drop_weight_spin)

        weight_layout.addStretch()
        self._drop_layout.addRow(self.tr("Weight:"), weight_widget)

        # SAWTOOTH-only weights (keep the Drop-Off UI simple: no advanced panel).
        self._drop_valley_count_label = QLabel(self.tr("Valley Count Weight:"))
        self._drop_valley_count_spin = QSpinBox()
        self._drop_valley_count_spin.setRange(0, 100)
        self._drop_valley_count_spin.setValue(1)
        self._drop_valley_count_spin.setFixedWidth(80)
        self._drop_valley_count_spin.valueChanged.connect(self._on_drop_setting_changed)
        self._drop_layout.addRow(
            self._drop_valley_count_label, self._drop_valley_count_spin
        )

        self._drop_valley_depth_label = QLabel(self.tr("Valley Depth Weight:"))
        self._drop_valley_depth_spin = QSpinBox()
        self._drop_valley_depth_spin.setRange(0, 100)
        self._drop_valley_depth_spin.setValue(1)
        self._drop_valley_depth_spin.setFixedWidth(80)
        self._drop_valley_depth_spin.valueChanged.connect(self._on_drop_setting_changed)
        self._drop_layout.addRow(
            self._drop_valley_depth_label, self._drop_valley_depth_spin
        )

        # SAWTOOTH_ANGLE-only weights (shown only for angle-aware strategy).
        self._drop_angle_valley_count_label = QLabel(
            self.tr("Angle Valley Count Weight:")
        )
        self._drop_angle_valley_count_spin = QSpinBox()
        self._drop_angle_valley_count_spin.setRange(0, 100)
        self._drop_angle_valley_count_spin.setValue(1)
        self._drop_angle_valley_count_spin.setFixedWidth(80)
        self._drop_angle_valley_count_spin.valueChanged.connect(
            self._on_drop_setting_changed
        )
        self._drop_layout.addRow(
            self._drop_angle_valley_count_label, self._drop_angle_valley_count_spin
        )

        self._drop_angle_valley_depth_label = QLabel(
            self.tr("Angle Valley Depth Weight:")
        )
        self._drop_angle_valley_depth_spin = QSpinBox()
        self._drop_angle_valley_depth_spin.setRange(0, 100)
        self._drop_angle_valley_depth_spin.setValue(1)
        self._drop_angle_valley_depth_spin.setFixedWidth(80)
        self._drop_angle_valley_depth_spin.valueChanged.connect(
            self._on_drop_setting_changed
        )
        self._drop_layout.addRow(
            self._drop_angle_valley_depth_label, self._drop_angle_valley_depth_spin
        )

        # SAWTOOTH_CROSS-only weight (shown only for cross-boundary strategy).
        self._drop_cross_boundary_label = QLabel(self.tr("Cross Boundary Weight:"))
        self._drop_cross_boundary_spin = QSpinBox()
        self._drop_cross_boundary_spin.setRange(0, 100)
        self._drop_cross_boundary_spin.setValue(1)
        self._drop_cross_boundary_spin.setFixedWidth(80)
        self._drop_cross_boundary_spin.valueChanged.connect(
            self._on_drop_setting_changed
        )
        self._drop_layout.addRow(
            self._drop_cross_boundary_label, self._drop_cross_boundary_spin
        )

        self._drop_same_angle_order_window_label = QLabel(self.tr("Order Window Size:"))
        self._drop_same_angle_order_window_spin = QSpinBox()
        self._drop_same_angle_order_window_spin.setRange(3, 100)
        self._drop_same_angle_order_window_spin.setValue(3)
        self._drop_same_angle_order_window_spin.setFixedWidth(80)
        self._drop_same_angle_order_window_spin.valueChanged.connect(
            self._on_drop_setting_changed
        )
        self._drop_layout.addRow(
            self._drop_same_angle_order_window_label,
            self._drop_same_angle_order_window_spin,
        )

        # Rules workspace: compact cards on left, detailed editor on right.
        self._rules_splitter = QSplitter(Qt.Orientation.Horizontal)
        self._rules_splitter.setChildrenCollapsible(False)

        self._cards_container = QWidget()
        self._cards_container.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._rules_layout = FlowLayout(
            self._cards_container,
            horizontal_spacing=6,
            vertical_spacing=6,
        )
        self._rules_layout.setContentsMargins(0, 0, 0, 0)
        self._cards_scroll_area = QScrollArea()
        self._cards_scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._cards_scroll_area.setWidgetResizable(True)
        self._cards_scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._cards_scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._cards_scroll_area.setWidget(self._cards_container)

        self._rule_detail_group = QGroupBox(self.tr("Rule Details"))
        self._rule_detail_group.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding
        )
        self._rule_detail_group.setMinimumWidth(320)
        self._rule_detail_group.setMaximumWidth(520)
        detail_layout = QVBoxLayout(self._rule_detail_group)
        detail_layout.setContentsMargins(8, 6, 8, 6)
        detail_layout.setSpacing(6)
        detail_header_widget = QWidget()
        detail_header_layout = QHBoxLayout(detail_header_widget)
        detail_header_layout.setContentsMargins(0, 0, 0, 0)
        detail_header_layout.setSpacing(6)
        self._rule_detail_title = QLabel("")
        self._rule_detail_title.setProperty("variant", "value")
        detail_header_layout.addWidget(self._rule_detail_title, 1)
        self._rule_detail_help_button = ContextHelpButton()
        self._rule_detail_help_button.setVisible(False)
        detail_header_layout.addWidget(
            self._rule_detail_help_button, 0, Qt.AlignmentFlag.AlignRight
        )
        detail_layout.addWidget(detail_header_widget)
        self._rule_detail_stack = QStackedWidget()
        detail_layout.addWidget(self._rule_detail_stack, 1)

        drop_card = RuleCardWidget(DROP_OFF_CARD_DEFINITION, rule_key=DROP_OFF_CARD_KEY)
        drop_card.selected.connect(self._on_rule_card_selected)
        drop_card.changed.connect(self._on_rule_card_changed)
        self._rule_cards[DROP_OFF_CARD_KEY] = drop_card
        self._rules_layout.addWidget(drop_card)
        if self._rule_detail_stack is not None and self._drop_group is not None:
            self._rule_detail_indices[DROP_OFF_CARD_KEY] = (
                self._rule_detail_stack.addWidget(self._drop_group)
            )

        for rule_def in RULE_DEFINITIONS:
            rule_name = str(rule_def["name"])

            card = RuleCardWidget(rule_def, rule_key=rule_name)
            card.selected.connect(self._on_rule_card_selected)
            card.changed.connect(self._on_rule_card_changed)
            self._rule_cards[rule_name] = card
            self._rules_layout.addWidget(card)

            widget = RuleWidget(rule_def)
            widget.changed.connect(self._on_rule_changed)
            self._rule_name_by_widget[widget] = rule_name
            self._rule_widgets[rule_name] = widget
            if self._rule_detail_stack is not None:
                self._rule_detail_indices[rule_name] = (
                    self._rule_detail_stack.addWidget(widget)
                )

        if self._cards_scroll_area is not None:
            self._rules_splitter.addWidget(self._cards_scroll_area)
        else:
            self._rules_splitter.addWidget(self._cards_container)
        self._rules_splitter.addWidget(self._rule_detail_group)
        self._rules_splitter.setStretchFactor(0, 1)
        self._rules_splitter.setStretchFactor(1, 0)
        self._rules_splitter.setSizes([760, 420])
        layout.addWidget(self._rules_splitter, 1)

        actions_row = QHBoxLayout()
        actions_row.setContentsMargins(0, 2, 0, 0)
        actions_row.setSpacing(8)
        actions_row.addStretch()
        self._test_lab_button = QPushButton(self.tr("TEST LAB"))
        self._test_lab_button.setProperty("role", "info")
        self._test_lab_button.clicked.connect(self._on_test_lab_clicked)
        actions_row.addWidget(self._test_lab_button)
        layout.addLayout(actions_row)

        # Apply default preset
        self._apply_preset("Default (TUSAŞ)")
        self.set_rule_weight_max(self._rule_weight_max, emit_changed=False)
        self._update_drop_enabled_state()
        self._sync_all_rule_cards()
        self._update_cards_container_min_height()
        if self._rule_cards:
            self._on_rule_card_selected(next(iter(self._rule_cards.keys())))

    def _update_cards_container_min_height(self) -> None:
        if self._cards_container is None or self._rules_layout is None:
            return
        width = int(self._cards_container.width())
        if self._cards_scroll_area is not None:
            viewport = self._cards_scroll_area.viewport()
            if viewport is not None:
                width = max(width, int(viewport.width()))
        width = max(width, RULE_CARD_WIDTH)
        target = int(self._rules_layout.heightForWidth(width))
        self._cards_container.setMinimumHeight(max(target, RULE_CARD_HEIGHT))
        self._cards_container.updateGeometry()

    def refresh_cards_layout(self) -> None:
        if self._rules_layout is not None:
            self._rules_layout.invalidate()
        self._update_cards_container_min_height()
        if self._cards_container is not None:
            self._cards_container.updateGeometry()
            self._cards_container.adjustSize()
        self.updateGeometry()

    def _sync_card_from_rule(self, rule_name: str) -> None:
        name = str(rule_name)
        card = self._rule_cards.get(name)
        if card is None:
            return
        if name == DROP_OFF_CARD_KEY:
            config = self.get_drop_off_config()
            card.set_quick_config(
                {"mode": "SOFT", "weight": int(config.get("weight", 10) or 0)}
            )
            card.set_enabled_state(bool(config.get("enabled", True)))
            card.set_weight_max(self._rule_weight_max)
            return
        widget = self._rule_widgets.get(name)
        if widget is None:
            return
        config = widget.get_config()
        card.set_quick_config(config)
        card.set_enabled_state(bool(config.get("enabled", False)))
        card.set_weight_max(self._rule_weight_max)

    def _sync_all_rule_cards(self) -> None:
        for rule_name in self._rule_cards.keys():
            self._sync_card_from_rule(rule_name)

    def _update_rule_detail_title(self, rule_name: str) -> None:
        if self._rule_detail_title is None:
            return
        if rule_name == DROP_OFF_CARD_KEY:
            drop_cfg = self.get_drop_off_config()
            state = (
                self.tr("Enabled")
                if bool(drop_cfg.get("enabled", True))
                else self.tr("Disabled")
            )
            strategy = str(drop_cfg.get("strategy_id", "FAST") or "FAST")
            weight = int(drop_cfg.get("weight", 10) or 0)
            detail = (
                f"{self.tr('Strategy')}: {strategy}  •  {self.tr('Weight')}: {weight}"
            )
            self._rule_detail_title.setText(
                f"{self.tr('Drop-Off Strategy')}  •  {state}  •  {detail}"
            )
            self._update_rule_detail_help(rule_name)
            return
        widget = self._rule_widgets.get(rule_name)
        if widget is None:
            self._rule_detail_title.setText("")
            self._update_rule_detail_help(None)
            return
        config = widget.get_config()
        mode = str(config.get("mode", "HARD"))
        if bool(config.get("enabled", False)):
            state = self.tr("Enabled")
        else:
            state = self.tr("Disabled")
        display_name = _localized_rule_name(rule_name)
        detail = f"{self.tr('Mode')}: {self._localized_mode_text(mode)}"
        if str(mode).upper() == "SOFT":
            detail = (
                f"{detail}  •  {self.tr('Weight')}: {int(config.get('weight', 1) or 1)}"
            )
        self._rule_detail_title.setText(f"{display_name}  •  {state}  •  {detail}")
        self._update_rule_detail_help(rule_name)

    @staticmethod
    def _format_help_value(value: Any) -> str:
        if isinstance(value, bool):
            return "true" if value else "false"
        if value is None:
            return "None"
        if isinstance(value, dict):
            if not value:
                return "{}"
            return (
                "{"
                + ", ".join(
                    f"{str(k)}={RuleSetPanel._format_help_value(v)}"
                    for k, v in value.items()
                )
                + "}"
            )
        if isinstance(value, (list, tuple)):
            if not value:
                return "[]"
            return (
                "[" + ", ".join(RuleSetPanel._format_help_value(v) for v in value) + "]"
            )
        return str(value)

    def _localized_mode_text(self, mode: Any) -> str:
        if str(mode or "").strip().upper() == "SOFT":
            return self.tr("Soft")
        return self.tr("Hard")

    def _localized_yes_no(self, value: Any) -> str:
        return self.tr("Yes") if bool(value) else self.tr("No")

    def _format_current_param_value(
        self, rule_name: str, param: Dict[str, Any], value: Any
    ) -> str:
        param_name = str(param.get("name", ""))
        param_type = str(param.get("type", ""))
        if param_type == "bool":
            return self._localized_yes_no(value)
        if param_type == "choice":
            option_value = str(value)
            for option in param.get("options", []):
                if str(option.get("value", "")) == option_value:
                    return _localized_param_option_label(
                        rule_name,
                        param_name,
                        option_value,
                        str(option.get("label", option_value)),
                    )
        if param_type == "angle_set" and isinstance(value, (list, tuple)):
            return ", ".join(str(item) for item in value) if value else self.tr("None")
        if value is None:
            return self.tr("None")
        return str(value)

    def _build_mode_behavior_lines(self, rule_def: Dict[str, Any]) -> List[str]:
        supports_hard = bool(rule_def.get("supports_hard"))
        supports_soft = bool(rule_def.get("supports_soft"))
        if supports_hard and supports_soft:
            return [
                self.tr("Hard: the solver rejects any solution that breaks this rule."),
                self.tr(
                    "Soft: the solver may keep a violation, but it adds penalty using the selected weight."
                ),
            ]
        if supports_hard:
            return [
                self.tr(
                    "This rule is available only in Hard mode; any violation makes the solution infeasible."
                )
            ]
        if supports_soft:
            return [
                self.tr(
                    "This rule is available only in Soft mode; increasing weight makes the preference stronger."
                )
            ]
        return []

    def _build_parameter_help_lines(
        self, rule_name: str, rule_def: Dict[str, Any]
    ) -> List[str]:
        params = rule_def.get("params")
        if not isinstance(params, list) or not params:
            return [self.tr("This rule has no user parameters.")]

        lines: List[str] = []
        for param in params:
            if not isinstance(param, dict):
                continue
            param_name = str(param.get("name", ""))
            meta = _localized_param_metadata(
                rule_name,
                param_name,
                fallback_label=str(param.get("label", "")),
                fallback_checkbox_label=str(param.get("checkbox_label", "")),
                fallback_tooltip=str(param.get("tooltip", "")),
            )
            label = meta["label"] or param_name
            tooltip = meta["tooltip"]
            if tooltip:
                lines.append(
                    self.tr("{label} ({key}): {detail}").format(
                        label=label,
                        key=param_name,
                        detail=tooltip,
                    )
                )
            else:
                lines.append(
                    self.tr(
                        "{label} ({key}): This parameter changes how aggressively the rule is applied."
                    ).format(
                        label=label,
                        key=param_name,
                    )
                )
            if str(param.get("type", "")) == "choice":
                option_labels = [
                    _localized_param_option_label(
                        rule_name,
                        param_name,
                        str(option.get("value", "")),
                        str(option.get("label", option.get("value", ""))),
                    )
                    for option in param.get("options", [])
                    if isinstance(option, dict)
                ]
                if option_labels:
                    lines.append(
                        self.tr("Available choices: {options}").format(
                            options=", ".join(option_labels)
                        )
                    )
        return lines

    def _build_current_setting_lines(
        self, rule_name: str, rule_def: Dict[str, Any], current_cfg: Dict[str, Any]
    ) -> List[str]:
        lines = [
            self.tr("Enabled: {value}").format(
                value=self._localized_yes_no(current_cfg.get("enabled", False))
            ),
            self.tr("Mode: {value}").format(
                value=self._localized_mode_text(current_cfg.get("mode", "HARD"))
            ),
        ]
        if bool(rule_def.get("supports_soft")):
            lines.append(
                self.tr("Weight: {value}").format(
                    value=int(
                        current_cfg.get("weight", rule_def.get("default_weight", 1))
                        or 0
                    )
                )
            )

        params_cfg = current_cfg.get("params", {})
        if isinstance(params_cfg, dict) and params_cfg:
            for param in rule_def.get("params", []):
                if not isinstance(param, dict):
                    continue
                param_name = str(param.get("name", ""))
                if param_name not in params_cfg:
                    continue
                meta = _localized_param_metadata(
                    rule_name,
                    param_name,
                    fallback_label=str(param.get("label", "")),
                    fallback_checkbox_label=str(param.get("checkbox_label", "")),
                    fallback_tooltip=str(param.get("tooltip", "")),
                )
                lines.append(
                    self.tr("{label}: {value}").format(
                        label=(meta["label"] or param_name),
                        value=self._format_current_param_value(
                            rule_name, param, params_cfg.get(param_name)
                        ),
                    )
                )
        return lines

    def _rule_props_line(self, rule_def: Dict[str, Any]) -> str:
        rule_name = str(rule_def.get("name", ""))
        keys = (
            "name",
            "description",
            "supports_hard",
            "supports_soft",
            "default_mode",
            "default_weight",
            "default_enabled",
            "min_weight",
        )
        parts: List[str] = []
        for key in keys:
            if key in rule_def:
                value = rule_def.get(key)
                if key == "description":
                    value = _localized_rule_description(rule_name) or value
                parts.append(f"{key}={self._format_help_value(value)}")
        return "; ".join(parts)

    def _param_props_line(self, param: Dict[str, Any]) -> str:
        rule_name = ""
        for candidate_name, rule_def in RULE_DEFINITION_BY_NAME.items():
            params = rule_def.get("params")
            if isinstance(params, list) and param in params:
                rule_name = str(candidate_name)
                break
        param_name = str(param.get("name", ""))
        meta = _localized_param_metadata(
            rule_name,
            param_name,
            fallback_label=str(param.get("label", "")),
            fallback_checkbox_label=str(param.get("checkbox_label", "")),
            fallback_tooltip=str(param.get("tooltip", "")),
        )
        keys = (
            "name",
            "label",
            "type",
            "default",
            "min",
            "max",
            "layout",
            "checkbox_label",
            "show_on_soft_only",
            "require_one",
            "tooltip",
        )
        parts: List[str] = []
        for key in keys:
            if key in param:
                value = param.get(key)
                if key == "label":
                    value = meta["label"] or value
                elif key == "checkbox_label":
                    value = meta["checkbox_label"] or value
                elif key == "tooltip":
                    value = meta["tooltip"] or value
                parts.append(f"{key}={self._format_help_value(value)}")
        if "options" in param:
            options = param.get("options")
            if isinstance(options, list):
                option_parts: List[str] = []
                for option in options:
                    if isinstance(option, dict):
                        option_value = str(option.get("value", ""))
                        option_parts.append(
                            f"{self._format_help_value(_localized_param_option_label(rule_name, param_name, option_value, str(option.get('label', option_value))))}:{self._format_help_value(option.get('value'))}"
                        )
                    else:
                        option_parts.append(self._format_help_value(option))
                parts.append(f"options=[{', '.join(option_parts)}]")
        return "; ".join(parts)

    def _build_rule_help_content(self, rule_name: str) -> Optional[ContextHelpContent]:
        name = str(rule_name or "")
        if not name:
            return None
        if name == DROP_OFF_CARD_KEY:
            return self._build_drop_off_help_content()
        rule_def = RULE_DEFINITION_BY_NAME.get(name)
        if not isinstance(rule_def, dict):
            return None

        display_name = _localized_rule_name(name)
        description = (
            _localized_rule_description(name)
            or str(rule_def.get("description", "")).strip()
        )
        short_hint = self.tr(
            "{desc} Click for a plain-language explanation, parameter meanings, and the active setting."
        ).format(desc=(description or self.tr("Open the full rule explanation.")))
        title = self.tr("{name} - Rule Details").format(name=display_name)
        intro = self.tr(
            "This help explains the intent of the selected rule, how Hard and Soft modes behave, what each parameter changes, and which values are active right now."
        )

        detail_lines: List[str] = [
            self.tr("Purpose:"),
            description,
            self.tr("Hard / Soft behavior:"),
        ]
        detail_lines.extend(self._build_mode_behavior_lines(rule_def))
        detail_lines.extend(
            [
                self.tr("Practical notes:"),
            ]
        )
        detail_lines.extend(_localized_rule_help_lines(name))
        detail_lines.append(self.tr("Parameters:"))
        detail_lines.extend(self._build_parameter_help_lines(name, rule_def))

        current_cfg: Dict[str, Any] = {}
        widget = self._rule_widgets.get(name)
        if widget is not None:
            current_cfg = widget.get_config()
        if current_cfg:
            detail_lines.append(self.tr("Current selection:"))
            detail_lines.extend(
                self._build_current_setting_lines(name, rule_def, current_cfg)
            )

        detail_lines.append(self.tr("Technical keys:"))
        detail_lines.append(self.tr("Rule ID: {rule_id}").format(rule_id=name))
        detail_lines.append(self._rule_props_line(rule_def))
        params = rule_def.get("params")
        if isinstance(params, list) and params:
            detail_lines.append(self.tr("Technical parameter schema:"))
            for idx, param in enumerate(params, start=1):
                if isinstance(param, dict):
                    detail_lines.append(f"{idx}) {self._param_props_line(param)}")
        else:
            detail_lines.append(self.tr("Technical parameter schema: none"))

        visual_lines = (
            description or display_name,
            self.tr(
                "Turn the rule on or off, choose Hard or Soft behavior, then tune its parameters if needed."
            ),
        )
        note = self.tr(
            "Hover shows a short summary. Click opens the full explanation together with the technical keys used by the configuration."
        )
        return ContextHelpContent(
            short_hint=short_hint,
            title=title,
            intro_text=intro,
            detail_lines=tuple(detail_lines),
            visual_title=self.tr("At a glance"),
            visual_lines=visual_lines,
            closing_note=note,
        )

    def _build_drop_off_help_content(self) -> ContextHelpContent:
        cfg = self.get_drop_off_config()
        description = _localized_rule_description("Drop-Off Strategy")
        short_hint = self.tr(
            "{desc} Click for strategy meanings, parameter effects, and the active setting."
        ).format(
            desc=(description or self.tr("Open the Drop-Off strategy explanation."))
        )
        title = self.tr("Drop-Off Strategy - Rule Details")
        intro = self.tr(
            "This help explains what each Drop-Off strategy tries to improve, how the weights affect scoring, and which strategy is selected right now."
        )

        detail_lines: List[str] = [
            self.tr("Purpose:"),
            description,
            self.tr("How to read it:"),
        ]
        detail_lines.extend(_localized_rule_help_lines("Drop-Off Strategy"))
        detail_lines.append(self.tr("Strategies:"))
        detail_lines.append(
            self.tr(
                "Available strategy IDs: FAST, SAWTOOTH, SAWTOOTH_ANGLE, PLY_DROP_ALTERNATION, SAME_ANGLE_ORDER_BREAK."
            )
        )
        strategy_labels = self._drop_strategy_labels()
        for strategy_id in (
            "FAST",
            "SAWTOOTH",
            "SAWTOOTH_ANGLE",
            "PLY_DROP_ALTERNATION",
            "SAME_ANGLE_ORDER_BREAK",
        ):
            label_text, tooltip_text = strategy_labels.get(strategy_id, ("", ""))
            detail_lines.append(
                self.tr("{strategy}: {label}").format(
                    strategy=strategy_id,
                    label=self._format_help_value(label_text),
                )
            )
            detail_lines.append(
                self.tr("Meaning: {detail}").format(
                    detail=self._format_help_value(tooltip_text),
                )
            )
        detail_lines.append(
            self.tr(
                "Parameter schema: valley_count_weight[int 0..100], valley_depth_weight[int 0..100], angle_valley_count_weight[int 0..100], angle_valley_depth_weight[int 0..100], cross_boundary_weight[int 0..100], same_angle_order_window[int 3..100]."
            )
        )
        detail_lines.append(self.tr("Current selection:"))
        detail_lines.extend(
            [
                self.tr("Enabled: {value}").format(
                    value=self._localized_yes_no(cfg.get("enabled"))
                ),
                self.tr("Strategy: {value}").format(
                    value=(
                        self._drop_strategy_combo.currentText()
                        if self._drop_strategy_combo is not None
                        else str(cfg.get("strategy_id", "FAST"))
                    )
                ),
                self.tr("Weight: {value}").format(value=int(cfg.get("weight", 0) or 0)),
            ]
        )
        detail_lines.append(
            self.tr("Sub-weights: {params}").format(
                params=self._format_help_value(cfg.get("params", {}))
            )
        )
        detail_lines.extend(
            [
                self.tr("Technical keys:"),
                self.tr("Rule ID: Drop-Off Strategy"),
                self.tr("Current technical strategy_id={value}").format(
                    value=self._format_help_value(cfg.get("strategy_id"))
                ),
                self._rule_props_line(DROP_OFF_CARD_DEFINITION),
                self.tr("Raw strategy params={params}").format(
                    params=self._format_help_value(cfg.get("params", {}))
                ),
            ]
        )

        visual_lines = (
            description,
            self.tr(
                "Choose the strategy that best matches the drop-front pattern you want to avoid, then tune the overall weight and sub-weights."
            ),
        )
        note = self.tr(
            "Hover shows a short summary. Click opens the full strategy explanation with the technical keys used by the configuration."
        )
        return ContextHelpContent(
            short_hint=short_hint,
            title=title,
            intro_text=intro,
            detail_lines=tuple(detail_lines),
            visual_title=self.tr("At a glance"),
            visual_lines=visual_lines,
            closing_note=note,
        )

    def _update_rule_detail_help(self, rule_name: Optional[str]) -> None:
        if self._rule_detail_help_button is None:
            return
        if not rule_name:
            self._rule_detail_help_button.setVisible(False)
            return
        content = self._build_rule_help_content(str(rule_name))
        if content is None:
            self._rule_detail_help_button.setVisible(False)
            return
        self._rule_detail_help_button.set_content_factory(
            lambda current=str(rule_name): (
                self._build_rule_help_content(current) or content
            )
        )
        self._rule_detail_help_button.set_content(content)
        self._rule_detail_help_button.setVisible(True)

    def _on_rule_card_selected(self, rule_name: str) -> None:
        if str(rule_name) not in self._rule_cards:
            return
        self._selected_rule_name = str(rule_name)
        for name, card in self._rule_cards.items():
            card.set_selected(name == self._selected_rule_name)
        if self._rule_detail_stack is not None:
            idx = self._rule_detail_indices.get(self._selected_rule_name)
            if idx is not None:
                self._rule_detail_stack.setCurrentIndex(int(idx))
        self._update_rule_detail_title(self._selected_rule_name)

    def _on_rule_card_changed(self, rule_name: str) -> None:
        if self._syncing_rule_controls:
            return
        name = str(rule_name)
        card = self._rule_cards.get(name)
        if card is None:
            return

        if name == DROP_OFF_CARD_KEY:
            quick = card.quick_config()
            drop_enabled = bool(quick.get("enabled", True))
            try:
                drop_weight = int(quick.get("weight", 10))
            except Exception:
                drop_weight = 10
            drop_weight = max(0, min(int(self._rule_weight_max), drop_weight))
            if self._drop_enabled_checkbox is not None:
                self._drop_enabled_checkbox.blockSignals(True)
                self._drop_enabled_checkbox.setChecked(drop_enabled)
                self._drop_enabled_checkbox.blockSignals(False)
            if (
                self._drop_weight_slider is not None
                and self._drop_weight_spin is not None
            ):
                self._drop_weight_slider.blockSignals(True)
                self._drop_weight_spin.blockSignals(True)
                self._drop_weight_slider.setValue(drop_weight)
                self._drop_weight_spin.setValue(drop_weight)
                self._drop_weight_spin.blockSignals(False)
                self._drop_weight_slider.blockSignals(False)
            self._update_drop_enabled_state()
            self._sync_card_from_rule(name)
            self._on_rule_card_selected(name)
            self.changed.emit()
            return

        widget = self._rule_widgets.get(name)
        if widget is None:
            return

        current = widget.get_config()
        quick = card.quick_config()
        current["enabled"] = bool(quick.get("enabled", current.get("enabled", False)))
        current["mode"] = str(quick.get("mode", current.get("mode", "HARD")))
        if "weight" in quick:
            try:
                current["weight"] = int(quick.get("weight"))
            except Exception:
                current["weight"] = int(current.get("weight", 1))

        self._syncing_rule_controls = True
        try:
            widget.set_config(current)
        finally:
            self._syncing_rule_controls = False
        self._sync_card_from_rule(name)
        self._on_rule_card_selected(name)
        self.changed.emit()

    def _on_preset_changed(self, index: int) -> None:
        """Handle preset selection change."""
        if self._preset_combo is None:
            return
        preset_name = self._preset_combo.currentText()
        self._apply_preset(preset_name)

    def _apply_preset(self, preset_name: str) -> None:
        """Apply a preset configuration."""
        preset = PRESETS.get(preset_name, {})

        self._syncing_rule_controls = True
        try:
            # Reset all rules to disabled
            for widget in self._rule_widgets.values():
                widget.set_config({"enabled": False})

            # Apply preset settings
            for rule_name, config in preset.items():
                widget = self._rule_widgets.get(rule_name)
                if widget:
                    widget.set_config(config)
        finally:
            self._syncing_rule_controls = False
        self._sync_all_rule_cards()
        if self._selected_rule_name:
            self._update_rule_detail_title(self._selected_rule_name)
        self.changed.emit()

    def _on_rule_changed(self) -> None:
        """Handle rule configuration change."""
        if self._syncing_rule_controls:
            return
        sender = self.sender()
        if isinstance(sender, RuleWidget):
            rule_name = self._rule_name_by_widget.get(sender)
            if rule_name:
                self._sync_card_from_rule(rule_name)
                if self._selected_rule_name == rule_name:
                    self._update_rule_detail_title(rule_name)
        self.changed.emit()

    def _sync_drop_card_state(self) -> None:
        self._sync_card_from_rule(DROP_OFF_CARD_KEY)
        if self._selected_rule_name == DROP_OFF_CARD_KEY:
            self._update_rule_detail_title(DROP_OFF_CARD_KEY)

    def _on_test_lab_clicked(self) -> None:
        self.test_lab_requested.emit()

    def _on_drop_setting_changed(self) -> None:
        self._update_drop_enabled_state()
        self._sync_drop_card_state()
        self.changed.emit()

    def _on_drop_weight_changed(self, value: int) -> None:
        if self._drop_weight_spin is None:
            return
        self._drop_weight_spin.blockSignals(True)
        self._drop_weight_spin.setValue(value)
        self._drop_weight_spin.blockSignals(False)
        self._sync_drop_card_state()
        self.changed.emit()

    def _on_drop_weight_spin_changed(self, value: int) -> None:
        if self._drop_weight_slider is None:
            return
        self._drop_weight_slider.blockSignals(True)
        self._drop_weight_slider.setValue(value)
        self._drop_weight_slider.blockSignals(False)
        self._sync_drop_card_state()
        self.changed.emit()

    def rule_weight_max(self) -> int:
        return int(self._rule_weight_max)

    def set_rule_weight_max(self, maximum: int, *, emit_changed: bool = True) -> None:
        normalized = normalize_rule_weight_max(maximum)
        self._rule_weight_max = normalized
        clamped_any = False

        for widget in self._rule_widgets.values():
            if widget.set_weight_max(normalized):
                clamped_any = True

        if self._drop_weight_slider is not None and self._drop_weight_spin is not None:
            current_drop = int(self._drop_weight_spin.value())
            clamped_drop = max(0, min(normalized, current_drop))

            self._drop_weight_slider.blockSignals(True)
            self._drop_weight_spin.blockSignals(True)
            self._drop_weight_slider.setRange(0, normalized)
            self._drop_weight_spin.setRange(0, normalized)
            self._drop_weight_slider.setValue(clamped_drop)
            self._drop_weight_spin.setValue(clamped_drop)
            self._drop_weight_spin.blockSignals(False)
            self._drop_weight_slider.blockSignals(False)

            if clamped_drop != current_drop:
                clamped_any = True

        self._sync_all_rule_cards()
        if self._selected_rule_name:
            self._update_rule_detail_title(self._selected_rule_name)
        if emit_changed and clamped_any:
            self.changed.emit()

    def get_rules_config(self) -> List[Dict[str, Any]]:
        """Get the rules configuration."""
        rules = []
        for widget in self._rule_widgets.values():
            config = widget.get_config()
            if config["enabled"]:
                rules.append(config)
        return rules

    def get_drop_off_config(self) -> Dict[str, Any]:
        """Get the drop-off strategy configuration."""
        enabled = True
        strategy_id = "FAST"
        weight = 10
        if self._drop_enabled_checkbox is not None:
            enabled = self._drop_enabled_checkbox.isChecked()
        if self._drop_strategy_combo is not None:
            strategy_id = self._drop_strategy_combo.currentData()
        if self._drop_weight_spin is not None:
            weight = self._drop_weight_spin.value()
        params: Dict[str, Any] = {}
        strategy_norm = str(strategy_id).strip().upper()
        if strategy_norm in {"SAWTOOTH", "SAWTOOTH_ANGLE"}:
            valley_count_weight = 1
            if self._drop_valley_count_spin is not None:
                valley_count_weight = self._drop_valley_count_spin.value()
            valley_depth_weight = 1
            if self._drop_valley_depth_spin is not None:
                valley_depth_weight = self._drop_valley_depth_spin.value()
            params = {
                "valley_count_weight": int(valley_count_weight),
                "valley_depth_weight": int(valley_depth_weight),
            }
            if strategy_norm == "SAWTOOTH_ANGLE":
                angle_valley_count_weight = 1
                if self._drop_angle_valley_count_spin is not None:
                    angle_valley_count_weight = (
                        self._drop_angle_valley_count_spin.value()
                    )
                angle_valley_depth_weight = 1
                if self._drop_angle_valley_depth_spin is not None:
                    angle_valley_depth_weight = (
                        self._drop_angle_valley_depth_spin.value()
                    )
                params.update(
                    {
                        "angle_valley_count_weight": int(angle_valley_count_weight),
                        "angle_valley_depth_weight": int(angle_valley_depth_weight),
                    }
                )
        if strategy_norm in {"PLY_DROP_ALTERNATION", "SAME_ANGLE_ORDER_BREAK"}:
            cross_boundary_weight = 1
            if getattr(self, "_drop_cross_boundary_spin", None) is not None:
                cross_boundary_weight = self._drop_cross_boundary_spin.value()
            params["cross_boundary_weight"] = int(cross_boundary_weight)
        if strategy_norm == "SAME_ANGLE_ORDER_BREAK":
            same_angle_order_window = 3
            if getattr(self, "_drop_same_angle_order_window_spin", None) is not None:
                same_angle_order_window = (
                    self._drop_same_angle_order_window_spin.value()
                )
            params["same_angle_order_window"] = int(same_angle_order_window)
        return {
            "enabled": enabled,
            "strategy_id": strategy_id,
            "weight": weight,
            "params": params,
        }

    def set_profile_config(
        self,
        *,
        rules: Optional[List[Dict[str, Any]]],
        drop_off: Optional[Dict[str, Any]],
        emit_changed: bool = True,
    ) -> bool:
        """Apply profile payload for rules + drop-off settings."""
        if rules is None:
            rules = []
        if not isinstance(rules, list):
            return False

        self.blockSignals(True)
        self._syncing_rule_controls = True
        try:
            for widget in self._rule_widgets.values():
                widget.set_config({"enabled": False})

            for config in rules:
                if not isinstance(config, dict):
                    continue
                rule_name = str(config.get("name") or "")
                widget = self._rule_widgets.get(rule_name)
                if widget is None:
                    continue
                widget.set_config(config)

            if isinstance(drop_off, dict):
                if self._drop_enabled_checkbox is not None:
                    self._drop_enabled_checkbox.setChecked(
                        bool(drop_off.get("enabled", True))
                    )

                strategy_id = str(drop_off.get("strategy_id", "FAST"))
                if self._drop_strategy_combo is not None:
                    idx = self._drop_strategy_combo.findData(strategy_id)
                    if idx < 0 and strategy_id.strip().upper() == "SAWTOOTH_CROSS":
                        idx = self._drop_strategy_combo.findData("PLY_DROP_ALTERNATION")
                    if idx < 0:
                        idx = 0
                    self._drop_strategy_combo.setCurrentIndex(idx)

                try:
                    drop_weight = int(drop_off.get("weight", 10) or 0)
                except Exception:
                    drop_weight = 10
                drop_weight = max(0, min(int(self._rule_weight_max), drop_weight))
                if self._drop_weight_slider is not None:
                    self._drop_weight_slider.setValue(drop_weight)
                if self._drop_weight_spin is not None:
                    self._drop_weight_spin.setValue(drop_weight)

                params = drop_off.get("params")
                if isinstance(params, dict):
                    try:
                        valley_count = int(params.get("valley_count_weight", 1) or 0)
                    except Exception:
                        valley_count = 1
                    try:
                        valley_depth = int(params.get("valley_depth_weight", 1) or 0)
                    except Exception:
                        valley_depth = 1
                    try:
                        angle_valley_count = int(
                            params.get("angle_valley_count_weight", 1) or 0
                        )
                    except Exception:
                        angle_valley_count = 1
                    try:
                        angle_valley_depth = int(
                            params.get("angle_valley_depth_weight", 1) or 0
                        )
                    except Exception:
                        angle_valley_depth = 1
                    if self._drop_valley_count_spin is not None:
                        self._drop_valley_count_spin.setValue(
                            max(
                                int(self._drop_valley_count_spin.minimum()),
                                min(
                                    int(self._drop_valley_count_spin.maximum()),
                                    valley_count,
                                ),
                            )
                        )
                    if self._drop_valley_depth_spin is not None:
                        self._drop_valley_depth_spin.setValue(
                            max(
                                int(self._drop_valley_depth_spin.minimum()),
                                min(
                                    int(self._drop_valley_depth_spin.maximum()),
                                    valley_depth,
                                ),
                            )
                        )
                    if self._drop_angle_valley_count_spin is not None:
                        self._drop_angle_valley_count_spin.setValue(
                            max(
                                int(self._drop_angle_valley_count_spin.minimum()),
                                min(
                                    int(self._drop_angle_valley_count_spin.maximum()),
                                    angle_valley_count,
                                ),
                            )
                        )
                    if self._drop_angle_valley_depth_spin is not None:
                        self._drop_angle_valley_depth_spin.setValue(
                            max(
                                int(self._drop_angle_valley_depth_spin.minimum()),
                                min(
                                    int(self._drop_angle_valley_depth_spin.maximum()),
                                    angle_valley_depth,
                                ),
                            )
                        )
                    try:
                        cross_bw = int(params.get("cross_boundary_weight", 1) or 0)
                    except Exception:
                        cross_bw = 1
                    if getattr(self, "_drop_cross_boundary_spin", None) is not None:
                        self._drop_cross_boundary_spin.setValue(
                            max(
                                int(self._drop_cross_boundary_spin.minimum()),
                                min(
                                    int(self._drop_cross_boundary_spin.maximum()),
                                    cross_bw,
                                ),
                            )
                        )
                    try:
                        order_window = int(
                            params.get("same_angle_order_window", 3) or 0
                        )
                    except Exception:
                        order_window = 3
                    if (
                        getattr(self, "_drop_same_angle_order_window_spin", None)
                        is not None
                    ):
                        self._drop_same_angle_order_window_spin.setValue(
                            max(
                                int(self._drop_same_angle_order_window_spin.minimum()),
                                min(
                                    int(
                                        self._drop_same_angle_order_window_spin.maximum()
                                    ),
                                    order_window,
                                ),
                            )
                        )

            self._update_drop_enabled_state()
        finally:
            self._syncing_rule_controls = False
            self.blockSignals(False)

        self._sync_all_rule_cards()
        if self._selected_rule_name:
            self._update_rule_detail_title(self._selected_rule_name)
        if emit_changed:
            self.changed.emit()
        return True

    def _update_drop_strategy_visibility(self) -> None:
        strategy = "FAST"
        if self._drop_strategy_combo is not None:
            strategy = str(self._drop_strategy_combo.currentData())
        strategy_norm = strategy.strip().upper()
        show_saw = strategy_norm in {"SAWTOOTH", "SAWTOOTH_ANGLE"}
        show_angle = strategy_norm == "SAWTOOTH_ANGLE"
        show_cross = strategy_norm in {"PLY_DROP_ALTERNATION", "SAME_ANGLE_ORDER_BREAK"}
        show_order_window = strategy_norm == "SAME_ANGLE_ORDER_BREAK"
        if (
            hasattr(self, "_drop_layout")
            and self._drop_layout is not None
            and self._drop_valley_count_label is not None
        ):
            try:
                self._drop_layout.setRowVisible(self._drop_valley_count_label, show_saw)
            except Exception:
                if self._drop_valley_count_label is not None:
                    self._drop_valley_count_label.setVisible(show_saw)
                if self._drop_valley_count_spin is not None:
                    self._drop_valley_count_spin.setVisible(show_saw)
        if (
            hasattr(self, "_drop_layout")
            and self._drop_layout is not None
            and self._drop_valley_depth_label is not None
        ):
            try:
                self._drop_layout.setRowVisible(self._drop_valley_depth_label, show_saw)
            except Exception:
                if self._drop_valley_depth_label is not None:
                    self._drop_valley_depth_label.setVisible(show_saw)
                if self._drop_valley_depth_spin is not None:
                    self._drop_valley_depth_spin.setVisible(show_saw)
        if (
            hasattr(self, "_drop_layout")
            and self._drop_layout is not None
            and self._drop_angle_valley_count_label is not None
        ):
            try:
                self._drop_layout.setRowVisible(
                    self._drop_angle_valley_count_label, show_angle
                )
            except Exception:
                if self._drop_angle_valley_count_label is not None:
                    self._drop_angle_valley_count_label.setVisible(show_angle)
                if self._drop_angle_valley_count_spin is not None:
                    self._drop_angle_valley_count_spin.setVisible(show_angle)
        if (
            hasattr(self, "_drop_layout")
            and self._drop_layout is not None
            and self._drop_angle_valley_depth_label is not None
        ):
            try:
                self._drop_layout.setRowVisible(
                    self._drop_angle_valley_depth_label, show_angle
                )
            except Exception:
                if self._drop_angle_valley_depth_label is not None:
                    self._drop_angle_valley_depth_label.setVisible(show_angle)
                if self._drop_angle_valley_depth_spin is not None:
                    self._drop_angle_valley_depth_spin.setVisible(show_angle)
        if (
            hasattr(self, "_drop_layout")
            and self._drop_layout is not None
            and getattr(self, "_drop_cross_boundary_label", None) is not None
        ):
            try:
                self._drop_layout.setRowVisible(
                    self._drop_cross_boundary_label, show_cross
                )
            except Exception:
                if self._drop_cross_boundary_label is not None:
                    self._drop_cross_boundary_label.setVisible(show_cross)
                if self._drop_cross_boundary_spin is not None:
                    self._drop_cross_boundary_spin.setVisible(show_cross)
        if (
            hasattr(self, "_drop_layout")
            and self._drop_layout is not None
            and getattr(self, "_drop_same_angle_order_window_label", None) is not None
        ):
            try:
                self._drop_layout.setRowVisible(
                    self._drop_same_angle_order_window_label, show_order_window
                )
            except Exception:
                if self._drop_same_angle_order_window_label is not None:
                    self._drop_same_angle_order_window_label.setVisible(
                        show_order_window
                    )
                if self._drop_same_angle_order_window_spin is not None:
                    self._drop_same_angle_order_window_spin.setVisible(
                        show_order_window
                    )

    def _update_drop_enabled_state(self) -> None:
        enabled = True
        if self._drop_enabled_checkbox is not None:
            enabled = self._drop_enabled_checkbox.isChecked()
        strategy_norm = "FAST"
        if self._drop_strategy_combo is not None:
            strategy_norm = str(self._drop_strategy_combo.currentData()).strip().upper()
        show_saw = strategy_norm in {"SAWTOOTH", "SAWTOOTH_ANGLE"}
        show_angle = strategy_norm == "SAWTOOTH_ANGLE"
        show_cross = strategy_norm in {"PLY_DROP_ALTERNATION", "SAME_ANGLE_ORDER_BREAK"}
        show_order_window = strategy_norm == "SAME_ANGLE_ORDER_BREAK"
        if self._drop_strategy_combo is not None:
            self._drop_strategy_combo.setEnabled(enabled)
        if self._drop_weight_slider is not None:
            self._drop_weight_slider.setEnabled(enabled)
        if self._drop_weight_spin is not None:
            self._drop_weight_spin.setEnabled(enabled)
        if self._drop_valley_count_spin is not None:
            self._drop_valley_count_spin.setEnabled(enabled and show_saw)
        if self._drop_valley_depth_spin is not None:
            self._drop_valley_depth_spin.setEnabled(enabled and show_saw)
        if self._drop_angle_valley_count_spin is not None:
            self._drop_angle_valley_count_spin.setEnabled(enabled and show_angle)
        if self._drop_angle_valley_depth_spin is not None:
            self._drop_angle_valley_depth_spin.setEnabled(enabled and show_angle)
        if getattr(self, "_drop_cross_boundary_spin", None) is not None:
            self._drop_cross_boundary_spin.setEnabled(enabled and show_cross)
        if getattr(self, "_drop_same_angle_order_window_spin", None) is not None:
            self._drop_same_angle_order_window_spin.setEnabled(
                enabled and show_order_window
            )
        self._update_drop_strategy_visibility()

    def set_compact_mode(self, compact: bool) -> None:
        self._compact_mode = bool(compact)
        self.setProperty("compactMode", self._compact_mode)
        if self._rules_layout is not None:
            self._rules_layout.set_spacing(4 if self._compact_mode else 6)
        for card in self._rule_cards.values():
            card.set_compact_mode(self._compact_mode)
        for widget in self._rule_widgets.values():
            widget.set_compact_mode(self._compact_mode)
        self._update_cards_container_min_height()

    def set_viewport_class(self, viewport: ViewportClass) -> None:
        self._viewport_class = viewport
        self._update_cards_container_min_height()

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._update_cards_container_min_height()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        QTimer.singleShot(0, self.refresh_cards_layout)

    def _drop_strategy_labels(self) -> Dict[str, tuple[str, str]]:
        return {
            "FAST": (
                self.tr("FAST: Basic anti-packaging guard"),
                self.tr(
                    "Lightweight option that mainly discourages adjacent drops, with optional surface protection."
                ),
            ),
            "SAWTOOTH": (
                self.tr("SAWTOOTH: Anti-staircase distribution"),
                self.tr(
                    "Discourages staircase-shaped drop fronts across boundaries while also checking packaging and surface protection."
                ),
            ),
            "SAWTOOTH_ANGLE": (
                self.tr("SAWTOOTH_ANGLE: Per-angle anti-staircase (recommended)"),
                self.tr(
                    "Builds on SAWTOOTH and also prefers jagged valleys inside each angle family (0/90/+45/-45)."
                ),
            ),
            "PLY_DROP_ALTERNATION": (
                self.tr("PLY_DROP_ALTERNATION: Alternate same-angle drops"),
                self.tr(
                    "Prioritizes alternating drop positions for the same angle across neighboring boundaries."
                ),
            ),
            "SAME_ANGLE_ORDER_BREAK": (
                self.tr("SAME_ANGLE_ORDER_BREAK: Break monotonic same-angle order"),
                self.tr(
                    "Breaks repeated row ordering for the same angle inside a configurable window, then applies same-angle alternation and surface protection."
                ),
            ),
        }

    def retranslate_ui(self) -> None:
        self.setTitle(self.tr("Rule Set"))
        if self._test_lab_button is not None:
            self._test_lab_button.setText(self.tr("TEST LAB"))
        if self._drop_group is not None:
            self._drop_group.setTitle(self.tr("Drop-Off Strategy"))
        if self._rule_detail_group is not None:
            self._rule_detail_group.setTitle(self.tr("Rule Details"))
        if self._drop_enabled_checkbox is not None:
            self._drop_enabled_checkbox.setText(self.tr("Enabled"))
        if hasattr(self, "_drop_layout"):
            label = self._drop_layout.labelForField(self._drop_enabled_checkbox)
            if isinstance(label, QLabel):
                label.setText(self.tr("Enable:"))
            label = self._drop_layout.labelForField(self._drop_strategy_combo)
            if isinstance(label, QLabel):
                label.setText(self.tr("Drop-Off Strategy:"))
            if (
                self._drop_weight_spin is not None
                and self._drop_weight_spin.parentWidget() is not None
            ):
                label = self._drop_layout.labelForField(
                    self._drop_weight_spin.parentWidget()
                )
                if isinstance(label, QLabel):
                    label.setText(self.tr("Weight:"))

        options = self._drop_strategy_labels()
        if self._drop_strategy_combo is not None:
            for idx in range(self._drop_strategy_combo.count()):
                value = str(self._drop_strategy_combo.itemData(idx) or "")
                if value in options:
                    label_text, tooltip_text = options[value]
                    self._drop_strategy_combo.setItemText(idx, label_text)
                    self._drop_strategy_combo.setItemData(
                        idx, tooltip_text, Qt.ItemDataRole.ToolTipRole
                    )

        if self._drop_valley_count_label is not None:
            self._drop_valley_count_label.setText(self.tr("Valley Count Weight:"))
        if self._drop_valley_depth_label is not None:
            self._drop_valley_depth_label.setText(self.tr("Valley Depth Weight:"))
        if self._drop_angle_valley_count_label is not None:
            self._drop_angle_valley_count_label.setText(
                self.tr("Angle Valley Count Weight:")
            )
        if self._drop_angle_valley_depth_label is not None:
            self._drop_angle_valley_depth_label.setText(
                self.tr("Angle Valley Depth Weight:")
            )
        if self._drop_cross_boundary_label is not None:
            self._drop_cross_boundary_label.setText(self.tr("Cross Boundary Weight:"))
        if self._drop_same_angle_order_window_label is not None:
            self._drop_same_angle_order_window_label.setText(
                self.tr("Order Window Size:")
            )

        for card in self._rule_cards.values():
            card.retranslate_ui()
        for widget in self._rule_widgets.values():
            widget.retranslate_ui()
        if self._selected_rule_name:
            self._update_rule_detail_title(self._selected_rule_name)
