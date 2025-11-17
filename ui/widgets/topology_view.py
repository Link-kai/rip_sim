from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import networkx as nx
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsLineItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
)

from ...core.models import Router
from ...core.topology import Topology
from ..palette import COLOR_ACCENT, COLOR_DANGER, COLOR_PRIMARY, COLOR_WARN, ROUTER_ICON_PATH


class TopologyView(QGraphicsView):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setRenderHints(self.renderHints() | QPainter.Antialiasing)
        self.setScene(QGraphicsScene(self))
        self.node_items: Dict[str, Tuple[QGraphicsEllipseItem, QGraphicsTextItem]] = {}
        self.link_items: Dict[Tuple[str, str], QGraphicsLineItem] = {}
        self.positions: Dict[str, Tuple[float, float]] = {}

    def set_topology(self, topology: Topology) -> None:
        scene = self.scene()
        scene.clear()
        self.node_items.clear()
        self.link_items.clear()

        graph = nx.Graph()
        for router in topology.routers:
            graph.add_node(router)
        for link in topology.links:
            if link.enabled:
                graph.add_edge(link.u, link.v, weight=link.cost)

        positions = nx.spring_layout(graph, seed=42, weight="weight")
        scale = 240
        self.positions = {node: (x * scale, y * scale) for node, (x, y) in positions.items()}

        for (u, v) in graph.edges():
            x1, y1 = self.positions[u]
            x2, y2 = self.positions[v]
            color = QColor(COLOR_ACCENT)
            line = scene.addLine(x1, y1, x2, y2, QPen(color, 2))
            self.link_items[self._edge_key(u, v)] = line

        for router_id, (x, y) in self.positions.items():
            ellipse = scene.addEllipse(
                x - 25,
                y - 25,
                50,
                50,
                QPen(QColor("#1E293B"), 2),
                QBrush(QColor(COLOR_ACCENT)),
            )
            label = scene.addText(router_id)
            label.setDefaultTextColor(QColor("white"))
            label.setPos(x - 8, y - 10)
            self.node_items[router_id] = (ellipse, label)
        scene.setSceneRect(scene.itemsBoundingRect())
        self.refresh_links(topology)

    def refresh_states(self, routers: Dict[str, Router]) -> None:
        for router_id, items in self.node_items.items():
            ellipse, _label = items
            router = routers.get(router_id)
            if router is None:
                continue
            changed = any(entry.changed for entry in router.table.values() if entry.destination != router_id)
            color = QColor(COLOR_PRIMARY)
            if changed:
                color = QColor(COLOR_WARN)
            ellipse.setBrush(QBrush(color))

    def refresh_links(self, topology: Topology) -> None:
        for link in topology.links:
            key = self._edge_key(link.u, link.v)
            line = self.link_items.get(key)
            if not line:
                continue
            color = QColor(COLOR_ACCENT) if link.enabled else QColor(COLOR_DANGER)
            pen = QPen(color, 2)
            if not link.enabled:
                pen.setStyle(Qt.DashLine)
            line.setPen(pen)

    @staticmethod
    def _edge_key(u: str, v: str) -> Tuple[str, str]:
        return tuple(sorted((u, v)))
