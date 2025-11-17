from __future__ import annotations

from typing import Dict

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


class ControlPanel(QGroupBox):
    settingsChanged = Signal(dict)

    def __init__(self) -> None:
        super().__init__("协议参数调整")
        self._block = False
        self.setStyleSheet("QGroupBox { font-weight: bold; color: white; }")
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.split_checkbox = QCheckBox("开启 Split Horizon")
        self.poison_checkbox = QCheckBox("启用 Poison Reverse")
        self.trigger_checkbox = QCheckBox("允许触发更新")

        self.update_spin = self._spin_box(5, 120, 10, "秒")
        self.timeout_spin = self._spin_box(30, 600, 50, "秒")
        self.gc_spin = self._spin_box(30, 600, 50, "秒")

        checkbox_row = QHBoxLayout()
        checkbox_row.setSpacing(16)
        checkbox_row.addStretch()
        checkbox_row.addWidget(self.split_checkbox)
        checkbox_row.addWidget(self.poison_checkbox)
        checkbox_row.addWidget(self.trigger_checkbox)
        checkbox_row.addStretch()
        layout.addLayout(checkbox_row)

        spin_row = QHBoxLayout()
        spin_row.setSpacing(16)
        spin_row.addStretch()
        spin_row.addWidget(self._field("周期更新", self.update_spin))
        spin_row.addWidget(self._field("路由超时", self.timeout_spin))
        spin_row.addWidget(self._field("GC 倒计时", self.gc_spin))
        spin_row.addStretch()
        layout.addLayout(spin_row)

        self.split_checkbox.stateChanged.connect(self._emit_settings)
        self.poison_checkbox.stateChanged.connect(self._emit_settings)
        self.trigger_checkbox.stateChanged.connect(self._emit_settings)
        self.update_spin.valueChanged.connect(self._emit_settings)
        self.timeout_spin.valueChanged.connect(self._emit_settings)
        self.gc_spin.valueChanged.connect(self._emit_settings)

    def _spin_box(self, minimum: int, maximum: int, value: int, suffix: str) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setValue(value)
        spin.setSuffix(suffix)
        spin.setSingleStep(5)
        return spin

    def _field(self, label_text: str, widget: QWidget) -> QWidget:
        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.setSpacing(4)
        vbox.setContentsMargins(0, 0, 0, 0)
        label = QLabel(label_text)
        label.setStyleSheet("color: #cbd5f5; font-size: 13px;")
        vbox.addWidget(label)
        vbox.addWidget(widget)
        return container

    def set_settings(self, settings: Dict[str, int | bool]) -> None:
        self._block = True
        self.split_checkbox.setChecked(settings.get("split_horizon", True))
        self.poison_checkbox.setChecked(settings.get("poison_reverse", True))
        self.trigger_checkbox.setChecked(settings.get("triggered_updates", True))
        self.update_spin.setValue(int(settings.get("update_interval", 10)))
        self.timeout_spin.setValue(int(settings.get("timeout", 50)))
        self.gc_spin.setValue(int(settings.get("gc", 50)))
        self._block = False

    def _emit_settings(self) -> None:
        if self._block:
            return
        self.settingsChanged.emit(self.current_settings())

    def current_settings(self) -> Dict[str, int | bool]:
        return {
            "split_horizon": self.split_checkbox.isChecked(),
            "poison_reverse": self.poison_checkbox.isChecked(),
            "triggered_updates": self.trigger_checkbox.isChecked(),
            "update_interval": self.update_spin.value(),
            "timeout": self.timeout_spin.value(),
            "gc": self.gc_spin.value(),
        }


__all__ = ["ControlPanel"]
