from __future__ import annotations

from typing import Dict, Iterable, Optional, Tuple

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class LinkFaultPanel(QGroupBox):
    linkToggled = Signal(str, str, bool)

    def __init__(self) -> None:
        super().__init__("链路故障注入")
        self._links: list[Tuple[str, str, bool]] = []
        self._buttons: Dict[Tuple[str, str], QPushButton] = {}
        self._selected: Optional[Tuple[str, str]] = None

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.button_container = QWidget()
        self.button_row = QHBoxLayout(self.button_container)
        self.button_row.setSpacing(8)
        self.button_row.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.button_container)

        action_row = QHBoxLayout()
        action_row.setSpacing(12)
        self.break_button = QPushButton("断开链路")
        self.restore_button = QPushButton("恢复链路")
        self.break_button.setStyleSheet(self._action_style("#DC2626"))
        self.restore_button.setStyleSheet(self._action_style("#16A34A"))
        action_row.addStretch()
        action_row.addWidget(self.break_button)
        action_row.addWidget(self.restore_button)
        action_row.addStretch()
        layout.addLayout(action_row)

        self.break_button.clicked.connect(lambda: self._emit_state(False))
        self.restore_button.clicked.connect(lambda: self._emit_state(True))
        self._update_enabled_state()

    def set_links(self, links: Iterable[Tuple[str, str, bool]]) -> None:
        previous = self._selected
        self._links = list(links)
        self._clear_button_row()
        self._buttons.clear()
        self.button_row.addStretch()
        for u, v, enabled in self._links:
            key = (u, v)
            button = QPushButton(f"{u}-{v}")
            button.setMinimumWidth(80)
            button.clicked.connect(lambda _checked=False, link=key: self._select_link(link))
            self._buttons[key] = button
            self.button_row.addWidget(button)
        self.button_row.addStretch()
        self._selected = self._match_existing(previous)
        self._refresh_button_styles()
        self._update_enabled_state()

    def _select_link(self, link: Tuple[str, str]) -> None:
        self._selected = link
        self._refresh_button_styles()
        self._update_enabled_state()

    def _refresh_button_styles(self) -> None:
        for key, button in self._buttons.items():
            enabled = self._link_enabled(key)
            button.setStyleSheet(self._button_style(active=(key == self._selected), enabled=enabled))

    def _link_enabled(self, key: Tuple[str, str]) -> bool:
        for u, v, state in self._links:
            if (u, v) == key:
                return state
            if (v, u) == key:
                return state
        return False

    def _match_existing(self, link: Optional[Tuple[str, str]]) -> Optional[Tuple[str, str]]:
        if link is None:
            return None
        for u, v, _state in self._links:
            if (u, v) == link:
                return (u, v)
            if (v, u) == link:
                return (u, v)
        return None

    def _clear_button_row(self) -> None:
        while self.button_row.count():
            item = self.button_row.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _update_enabled_state(self) -> None:
        has_selection = self._selected is not None
        has_links = bool(self._links)
        self.break_button.setEnabled(has_selection and has_links)
        self.restore_button.setEnabled(has_selection and has_links)

    def _emit_state(self, enabled: bool) -> None:
        if not self._selected:
            return
        u, v = self._selected
        self.linkToggled.emit(u, v, enabled)

    @staticmethod
    def _button_style(active: bool, enabled: bool) -> str:
        if enabled:
            base_color = "#60A5FA"
            hover = "#93C5FD"
            active_color = "#2563EB"
            text_color = "#0B1220"
        else:
            base_color = "#DC2626"
            hover = "#FCA5A5"
            active_color = "#B91C1C"
            text_color = "#F8FAFC"
        if active:
            base_color = active_color
        return f"""
            QPushButton {{
                background-color: {base_color};
                color: {text_color};
                border-radius: 8px;
                padding: 6px 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {hover};
            }}
        """

    @staticmethod
    def _action_style(color: str) -> str:
        return f"""
            QPushButton {{
                background-color: {color};
                color: white;
                border-radius: 8px;
                padding: 6px 18px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {color}CC;
            }}
        """
