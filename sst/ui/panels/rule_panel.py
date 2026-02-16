"""
Rule Set configuration panel.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from sst.ui.adaptive import ViewportClass

DEFAULT_RULE_WEIGHT_MAX = 1_000
ABSOLUTE_RULE_WEIGHT_MAX = 99_999


def normalize_rule_weight_max(value: object) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = DEFAULT_RULE_WEIGHT_MAX
    return max(1, min(ABSOLUTE_RULE_WEIGHT_MAX, parsed))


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

# Preset configurations
PRESETS = {
    "Default (TUSAŞ)": {
        "Symmetry": {"enabled": True, "mode": "HARD", "weight": 1, "params": {}},
        "GeneralDisorientation": {"enabled": True, "mode": "SOFT", "weight": 200, "params": {"max_delta_deg": 45, "allow_pm45_adjacency": True}},
        "ExternalPlies": {"enabled": True, "mode": "SOFT", "weight": 40, "params": {"order_plus_minus": True, "order_minus_plus": True}},
        "NoSurfaceDrop": {"enabled": True, "mode": "HARD", "weight": 5, "params": {"n_surface": 2, "profile": "linear"}},
        "MaxGrouping": {"enabled": True, "mode": "HARD", "weight": 1, "params": {"max_group": 3}},
    },
    "Minimal": {
        "Symmetry": {"enabled": True, "mode": "HARD", "weight": 1, "params": {}},
    },
    "Strict": {
        "Symmetry": {"enabled": True, "mode": "HARD", "weight": 1, "params": {}},
        "GeneralDisorientation": {"enabled": True, "mode": "SOFT", "weight": 200, "params": {"max_delta_deg": 45, "allow_pm45_adjacency": True}},
        "ExternalPlies": {"enabled": True, "mode": "SOFT", "weight": 40, "params": {"order_plus_minus": True, "order_minus_plus": True}},
        "NoSurfaceDrop": {"enabled": True, "mode": "HARD", "weight": 5, "params": {"n_surface": 2, "profile": "linear"}},
        "MaxGrouping": {"enabled": True, "mode": "HARD", "weight": 1, "params": {"max_group": 3}},
    },
}


class RuleWidget(QFrame):
    """Widget for configuring a single rule."""

    changed = Signal()

    def __init__(self, rule_def: Dict[str, Any], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._rule_def = rule_def
        self._param_widgets: Dict[str, QWidget] = {}
        self._param_rows: Dict[str, Dict[str, QWidget]] = {}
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
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)

        # Header row: checkbox + name + mode
        header_layout = QHBoxLayout()
        header_layout.setSpacing(8)

        self._enabled_checkbox = QCheckBox(self._rule_def["name"])
        self._enabled_checkbox.setChecked(self._rule_def["default_enabled"])
        self._enabled_checkbox.setToolTip(self._rule_def["description"])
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
            weight_layout.setContentsMargins(20, 0, 0, 0)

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
            params_layout.setContentsMargins(20, 4, 0, 0)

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
                        label = QLabel(param["label"] + ":")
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
        param_type = param["type"]

        if param_type == "int":
            widget = QSpinBox()
            widget.setRange(param.get("min", 0), param.get("max", 100))
            widget.setValue(param.get("default", 0))
            widget.setFixedWidth(60)
            tooltip = param.get("tooltip")
            if tooltip:
                widget.setToolTip(tooltip)
            widget.valueChanged.connect(lambda: self.changed.emit())
            return widget
        elif param_type == "bool":
            widget = QCheckBox()
            checkbox_label = param.get("checkbox_label")
            if checkbox_label:
                widget.setText(checkbox_label)
                widget.setProperty("variant", "muted")
            widget.setChecked(param.get("default", False))
            tooltip = param.get("tooltip")
            if tooltip:
                widget.setToolTip(tooltip)
            widget.stateChanged.connect(lambda: self.changed.emit())
            return widget
        elif param_type == "float":
            widget = QSpinBox()  # Simplified: use int spinbox for now
            widget.setRange(int(param.get("min", 0)), int(param.get("max", 100)))
            widget.setValue(int(param.get("default", 0)))
            widget.setFixedWidth(60)
            tooltip = param.get("tooltip")
            if tooltip:
                widget.setToolTip(tooltip)
            widget.valueChanged.connect(lambda: self.changed.emit())
            return widget
        elif param_type == "choice":
            widget = QComboBox()
            options = param.get("options", [])
            for option in options:
                widget.addItem(option.get("label", str(option.get("value"))), option.get("value"))
            default_value = param.get("default")
            if default_value is not None:
                for idx in range(widget.count()):
                    if widget.itemData(idx) == default_value:
                        widget.setCurrentIndex(idx)
                        break
            tooltip = param.get("tooltip")
            if tooltip:
                widget.setToolTip(tooltip)
            widget.currentIndexChanged.connect(lambda: self.changed.emit())
            return widget
        elif param_type == "angle_set":
            widget = AngleSetWidget(
                options=param.get("options", []),
                default=param.get("default"),
                require_one=param.get("require_one", False),
                tooltip=param.get("tooltip"),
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
        enabled = self._enabled_checkbox.isChecked()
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
        self._enabled_checkbox.setChecked(config.get("enabled", self._rule_def["default_enabled"]))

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
        self._enabled_checkbox.setToolTip(self.tr(self._rule_def["description"]))
        if self._mode_combo is not None:
            self._mode_combo.setItemText(0, self.tr("Hard"))
            self._mode_combo.setItemText(1, self.tr("Soft"))
        elif self._mode_label is not None:
            mode_text = self.tr("Hard") if self._rule_def["supports_hard"] else self.tr("Soft")
            self._mode_label.setText(mode_text)

        if self._weight_label is not None:
            self._weight_label.setText(self.tr("Weight:"))

        for param in self._rule_def["params"]:
            row = self._param_rows.get(param["name"], {})
            label_widget = row.get("label")
            if isinstance(label_widget, QLabel):
                label_widget.setText(self.tr(param["label"] + ":"))
            widget = row.get("widget")
            if isinstance(widget, QCheckBox):
                checkbox_label = param.get("checkbox_label")
                if checkbox_label:
                    widget.setText(self.tr(str(checkbox_label)))


class RuleSetPanel(QGroupBox):
    """Panel for configuring the rule set."""

    changed = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._rule_widgets: Dict[str, RuleWidget] = {}
        self._rule_weight_max = DEFAULT_RULE_WEIGHT_MAX
        self._compact_mode = False
        self._viewport_class = ViewportClass.MEDIUM
        self._drop_enabled_checkbox: Optional[QCheckBox] = None
        self._drop_strategy_combo: Optional[QComboBox] = None
        self._drop_weight_slider: Optional[QSlider] = None
        self._drop_weight_spin: Optional[QSpinBox] = None
        self._drop_valley_count_label: Optional[QLabel] = None
        self._drop_valley_count_spin: Optional[QSpinBox] = None
        self._drop_valley_depth_label: Optional[QLabel] = None
        self._drop_valley_depth_spin: Optional[QSpinBox] = None
        self._preset_combo: Optional[QComboBox] = None
        self._drop_group: Optional[QGroupBox] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Set up the UI."""
        self.setTitle(self.tr("Rule Set"))

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # Drop-Off Strategy controls
        self._drop_group = QGroupBox(self.tr("Drop-Off Strategy"))
        self._drop_layout = QFormLayout(self._drop_group)
        self._drop_layout.setContentsMargins(8, 6, 8, 6)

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
        ]
        for value, label, tooltip in drop_options:
            idx = self._drop_strategy_combo.count()
            self._drop_strategy_combo.addItem(self.tr(label), value)
            self._drop_strategy_combo.setItemData(idx, self.tr(tooltip), Qt.ItemDataRole.ToolTipRole)
        self._drop_strategy_combo.currentIndexChanged.connect(self._on_drop_setting_changed)
        self._drop_layout.addRow(self.tr("Drop-Off Strategy:"), self._drop_strategy_combo)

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
        self._drop_layout.addRow(self._drop_valley_count_label, self._drop_valley_count_spin)

        self._drop_valley_depth_label = QLabel(self.tr("Valley Depth Weight:"))
        self._drop_valley_depth_spin = QSpinBox()
        self._drop_valley_depth_spin.setRange(0, 100)
        self._drop_valley_depth_spin.setValue(1)
        self._drop_valley_depth_spin.setFixedWidth(80)
        self._drop_valley_depth_spin.valueChanged.connect(self._on_drop_setting_changed)
        self._drop_layout.addRow(self._drop_valley_depth_label, self._drop_valley_depth_spin)

        layout.addWidget(self._drop_group)

        # Keep rules in the parent panel so the left-side container remains the only scroller.
        self._rules_container = QWidget()
        self._rules_layout = QVBoxLayout(self._rules_container)
        self._rules_layout.setContentsMargins(0, 0, 0, 0)
        self._rules_layout.setSpacing(4)

        for rule_def in RULE_DEFINITIONS:
            widget = RuleWidget(rule_def)
            widget.changed.connect(self._on_rule_changed)
            self._rules_layout.addWidget(widget)
            self._rule_widgets[rule_def["name"]] = widget

        self._rules_layout.addStretch()
        layout.addWidget(self._rules_container)

        # Apply default preset
        self._apply_preset("Default (TUSAŞ)")
        self.set_rule_weight_max(self._rule_weight_max, emit_changed=False)
        self._update_drop_enabled_state()

    def _on_preset_changed(self, index: int) -> None:
        """Handle preset selection change."""
        if self._preset_combo is None:
            return
        preset_name = self._preset_combo.currentText()
        self._apply_preset(preset_name)

    def _apply_preset(self, preset_name: str) -> None:
        """Apply a preset configuration."""
        preset = PRESETS.get(preset_name, {})

        # Reset all rules to disabled
        for widget in self._rule_widgets.values():
            widget.set_config({"enabled": False})

        # Apply preset settings
        for rule_name, config in preset.items():
            widget = self._rule_widgets.get(rule_name)
            if widget:
                widget.set_config(config)

        self.changed.emit()

    def _on_rule_changed(self) -> None:
        """Handle rule configuration change."""
        self.changed.emit()

    def _on_drop_setting_changed(self) -> None:
        self._update_drop_enabled_state()
        self.changed.emit()

    def _on_drop_weight_changed(self, value: int) -> None:
        if self._drop_weight_spin is None:
            return
        self._drop_weight_spin.blockSignals(True)
        self._drop_weight_spin.setValue(value)
        self._drop_weight_spin.blockSignals(False)
        self.changed.emit()

    def _on_drop_weight_spin_changed(self, value: int) -> None:
        if self._drop_weight_slider is None:
            return
        self._drop_weight_slider.blockSignals(True)
        self._drop_weight_slider.setValue(value)
        self._drop_weight_slider.blockSignals(False)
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
        if str(strategy_id).upper() in {"SAWTOOTH", "SAWTOOTH_ANGLE"}:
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
                    self._drop_enabled_checkbox.setChecked(bool(drop_off.get("enabled", True)))

                strategy_id = str(drop_off.get("strategy_id", "FAST"))
                if self._drop_strategy_combo is not None:
                    idx = self._drop_strategy_combo.findData(strategy_id)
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
                    if self._drop_valley_count_spin is not None:
                        self._drop_valley_count_spin.setValue(
                            max(int(self._drop_valley_count_spin.minimum()), min(int(self._drop_valley_count_spin.maximum()), valley_count))
                        )
                    if self._drop_valley_depth_spin is not None:
                        self._drop_valley_depth_spin.setValue(
                            max(int(self._drop_valley_depth_spin.minimum()), min(int(self._drop_valley_depth_spin.maximum()), valley_depth))
                        )

            self._update_drop_enabled_state()
        finally:
            self.blockSignals(False)

        if emit_changed:
            self.changed.emit()
        return True

    def _update_drop_strategy_visibility(self) -> None:
        strategy = "FAST"
        if self._drop_strategy_combo is not None:
            strategy = str(self._drop_strategy_combo.currentData())
        show = strategy.strip().upper() in {"SAWTOOTH", "SAWTOOTH_ANGLE"}
        if self._drop_valley_count_label is not None:
            self._drop_valley_count_label.setVisible(show)
        if self._drop_valley_count_spin is not None:
            self._drop_valley_count_spin.setVisible(show)
        if self._drop_valley_depth_label is not None:
            self._drop_valley_depth_label.setVisible(show)
        if self._drop_valley_depth_spin is not None:
            self._drop_valley_depth_spin.setVisible(show)

    def _update_drop_enabled_state(self) -> None:
        enabled = True
        if self._drop_enabled_checkbox is not None:
            enabled = self._drop_enabled_checkbox.isChecked()
        if self._drop_strategy_combo is not None:
            self._drop_strategy_combo.setEnabled(enabled)
        if self._drop_weight_slider is not None:
            self._drop_weight_slider.setEnabled(enabled)
        if self._drop_weight_spin is not None:
            self._drop_weight_spin.setEnabled(enabled)
        if self._drop_valley_count_spin is not None:
            self._drop_valley_count_spin.setEnabled(enabled)
        if self._drop_valley_depth_spin is not None:
            self._drop_valley_depth_spin.setEnabled(enabled)
        self._update_drop_strategy_visibility()

    def set_compact_mode(self, compact: bool) -> None:
        self._compact_mode = bool(compact)
        self.setProperty("compactMode", self._compact_mode)
        if hasattr(self, "_rules_layout"):
            self._rules_layout.setSpacing(2 if self._compact_mode else 4)
        for widget in self._rule_widgets.values():
            widget.set_compact_mode(self._compact_mode)

    def set_viewport_class(self, viewport: ViewportClass) -> None:
        self._viewport_class = viewport

    def _drop_strategy_labels(self) -> Dict[str, tuple[str, str]]:
        return {
            "FAST": (
                self.tr("FAST: Prevent packaging (lightweight)"),
                self.tr("Discourage adjacent drops; optional surface guard."),
            ),
            "SAWTOOTH": (
                self.tr("SAWTOOTH: Jagged drop distribution (anti-staircase)"),
                self.tr("Discourage staircase patterns across boundaries; includes anti-packaging and surface guard."),
            ),
            "SAWTOOTH_ANGLE": (
                self.tr("SAWTOOTH_ANGLE: Jagged drops per angle (best)"),
                self.tr("SAWTOOTH + prefers jagged drop-front valleys within each angle (0/90/+45/-45)."),
            ),
        }

    def retranslate_ui(self) -> None:
        self.setTitle(self.tr("Rule Set"))
        if self._drop_group is not None:
            self._drop_group.setTitle(self.tr("Drop-Off Strategy"))
        if self._drop_enabled_checkbox is not None:
            self._drop_enabled_checkbox.setText(self.tr("Enabled"))
        if hasattr(self, "_drop_layout"):
            label = self._drop_layout.labelForField(self._drop_enabled_checkbox)
            if isinstance(label, QLabel):
                label.setText(self.tr("Enable:"))
            label = self._drop_layout.labelForField(self._drop_strategy_combo)
            if isinstance(label, QLabel):
                label.setText(self.tr("Drop-Off Strategy:"))
            if self._drop_weight_spin is not None and self._drop_weight_spin.parentWidget() is not None:
                label = self._drop_layout.labelForField(self._drop_weight_spin.parentWidget())
                if isinstance(label, QLabel):
                    label.setText(self.tr("Weight:"))

        options = self._drop_strategy_labels()
        if self._drop_strategy_combo is not None:
            for idx in range(self._drop_strategy_combo.count()):
                value = str(self._drop_strategy_combo.itemData(idx) or "")
                if value in options:
                    label_text, tooltip_text = options[value]
                    self._drop_strategy_combo.setItemText(idx, label_text)
                    self._drop_strategy_combo.setItemData(idx, tooltip_text, Qt.ItemDataRole.ToolTipRole)

        if self._drop_valley_count_label is not None:
            self._drop_valley_count_label.setText(self.tr("Valley Count Weight:"))
        if self._drop_valley_depth_label is not None:
            self._drop_valley_depth_label.setText(self.tr("Valley Depth Weight:"))

        for widget in self._rule_widgets.values():
            widget.retranslate_ui()
