from __future__ import annotations

from typing import List

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from ...core.models import EventRecord


class RoutingTableModel(QAbstractTableModel):
    headers = ["目标网络", "下一跳", "度量", "学习接口", "剩余超时", "最近变化"]

    def __init__(self) -> None:
        super().__init__()
        self._rows: List[dict] = []

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.headers)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):  # noqa: N802
        if not index.isValid() or role not in (Qt.DisplayRole, Qt.TextAlignmentRole):
            return None
        row = self._rows[index.row()]
        key = ["target", "next_hop", "metric", "interface", "timeout", "changed"][index.column()]
        if role == Qt.DisplayRole:
            return row.get(key, "-")
        if role == Qt.TextAlignmentRole:
            return Qt.AlignCenter
        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole):  # noqa: N802
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return self.headers[section]
        return str(section + 1)

    def update_rows(self, rows: List[dict]) -> None:
        self.beginResetModel()
        self._rows = rows
        self.endResetModel()


class EventLogModel(QAbstractTableModel):
    headers = ["时间", "路由器", "级别", "事件描述"]

    def __init__(self, max_entries: int = 500) -> None:
        super().__init__()
        self._rows: List[EventRecord] = []
        self.max_entries = max_entries

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.headers)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):  # noqa: N802
        if not index.isValid() or role not in (Qt.DisplayRole, Qt.TextAlignmentRole):
            return None
        record = self._rows[index.row()]
        if role == Qt.DisplayRole:
            if index.column() == 0:
                return record.timestamp.strftime("%H:%M:%S")
            if index.column() == 1:
                return record.router
            if index.column() == 2:
                return record.level
            return record.message
        if role == Qt.TextAlignmentRole and index.column() != 3:
            return Qt.AlignCenter
        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole):  # noqa: N802
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return self.headers[section]
        return str(section + 1)

    def append_events(self, events: List[EventRecord]) -> None:
        if not events:
            return
        self.beginResetModel()
        self._rows.extend(events)
        if len(self._rows) > self.max_entries:
            self._rows = self._rows[-self.max_entries :]
        self.endResetModel()

    def clear(self) -> None:
        self.beginResetModel()
        self._rows.clear()
        self.endResetModel()
