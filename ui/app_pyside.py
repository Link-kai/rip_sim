from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QFont, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTableView,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

if __package__ is None or __package__ == "":
    # Allow running via `python rip_sim/ui/app_pyside.py`
    sys.path.append(str(Path(__file__).resolve().parents[2]))

from rip_sim.core import (
    RipEngine,
    Simulator,
    Topology,
    export_all_routes_excel,
    export_event_log,
    load_topology,
    sample_topology,
)
from rip_sim.core.models import EventRecord
from rip_sim.ui.palette import COLOR_BG, FONT_FAMILY
from rip_sim.ui.widgets import (
    ControlPanel,
    EventLogModel,
    LinkFaultPanel,
    RoutingTableModel,
    TimelineCanvas,
    TopologyView,
)


APP_TITLE = "RIP 路由协议模拟器"
APP_ICON_FILE = "assets/logo.png"


def apply_global_font(app: QApplication) -> None:
    font = QFont()
    families = [fam.strip() for fam in FONT_FAMILY.split(",") if fam.strip()]
    if hasattr(font, "setFamilies") and families:
        font.setFamilies(families)
    if families:
        font.setFamily(families[0])
    font.setPointSize(11)
    app.setFont(font)


class SimulationController:
    def __init__(self) -> None:
        self.settings: Dict[str, int | bool] = {
            "split_horizon": True,
            "poison_reverse": True,
            "triggered_updates": True,
            "update_interval": 10,
            "timeout": 50,
            "gc": 50,
        }
        self.topology: Topology = sample_topology()
        self.selected_router: str = self.topology.routers[0]
        self.engine: Optional[RipEngine] = None
        self.simulator: Optional[Simulator] = None
        self.event_history: List[EventRecord] = []
        self._rebuild_engine()

    # ------------------------------------------------------------------ #
    # Life-cycle
    # ------------------------------------------------------------------ #
    def _rebuild_engine(self) -> None:
        self.engine = RipEngine(
            topology=self.topology,
            update_interval=timedelta(seconds=int(self.settings["update_interval"])),
            timeout_interval=timedelta(seconds=int(self.settings["timeout"])),
            gc_interval=timedelta(seconds=int(self.settings["gc"])),
            split_horizon=bool(self.settings["split_horizon"]),
            poison_reverse=bool(self.settings["poison_reverse"]),
            triggered_updates=bool(self.settings["triggered_updates"]),
        )
        self.simulator = Simulator(engine=self.engine, tick_seconds=1)
        self.event_history.clear()

    def apply_settings(self, updated: Dict[str, int | bool]) -> None:
        self.settings.update(updated)
        self._rebuild_engine()

    def load_topology(self, topology: Topology) -> None:
        self.topology = topology
        if topology.routers:
            self.selected_router = topology.routers[0]
        self._rebuild_engine()

    def load_from_file(self, path: Path) -> None:
        topo = load_topology(path)
        self.load_topology(topo)

    def reset(self) -> None:
        self._rebuild_engine()

    # ------------------------------------------------------------------ #
    # Simulation helpers
    # ------------------------------------------------------------------ #
    def step(self) -> tuple[List[EventRecord], Dict[str, int]]:
        assert self.engine and self.simulator
        self.simulator.step(1)
        events = self.engine.consume_events()
        self.event_history.extend(events)
        snapshot = self.simulator.latest_snapshot() or {"tick": 0, **self.engine.statistics()}
        return events, snapshot

    @property
    def router_ids(self) -> List[str]:
        assert self.engine
        return list(self.engine.routers.keys())

    def routing_rows(self) -> List[dict]:
        assert self.engine
        if self.selected_router not in self.engine.routers:
            return []
        return self.engine.table_rows(self.selected_router)

    def set_router(self, router_id: str) -> None:
        if router_id in self.router_ids:
            self.selected_router = router_id

    def statistics_history(self) -> List[dict]:
        assert self.simulator
        return list(self.simulator.history)

    def link_states(self) -> List[tuple[str, str, bool]]:
        return [(link.u, link.v, link.enabled) for link in self.topology.links]

    def set_link_state(self, u: str, v: str, enabled: bool) -> tuple[bool, str, List[EventRecord]]:
        if not self.engine:
            return False, "RIP 引擎尚未初始化", []
        changed = self.engine.set_link_state(u, v, enabled)
        if not changed:
            return False, "链路状态未发生变化", []
        state = "恢复" if enabled else "断开"
        message = f"链路 {u}-{v} 已{state}"
        events = self.engine.consume_events()
        self.event_history.extend(events)
        return True, message, events

    # ------------------------------------------------------------------ #
    # Export helpers
    # ------------------------------------------------------------------ #
    def export_all_routing_tables(self, path: Path) -> None:
        assert self.engine
        export_all_routes_excel(self.engine.routers, path)

    def export_event_log_file(self, path: Path) -> None:
        export_event_log(self.event_history, path)


class RipMainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(1280, 780)
        self.setStyleSheet(f"background-color: {COLOR_BG}; color: white; font-family: {FONT_FAMILY};")
        self.controller = SimulationController()
        self.router_buttons: Dict[str, QPushButton] = {}
        self.timer = QTimer(self)
        self.timer.setInterval(300)
        self.timer.timeout.connect(self._on_tick)
        self.running = False

        self._setup_toolbar()
        self._setup_central_widgets()
        self._setup_status_bar()
        self._reload_from_controller()
        self._apply_initial_geometry()

    # ------------------------------------------------------------------ #
    # UI setup
    # ------------------------------------------------------------------ #
    def _setup_toolbar(self) -> None:
        toolbar = QToolBar("控制面板", self)
        toolbar.setMovable(False)
        toolbar.setStyleSheet(
            """
            QToolBar {
                background-color: #0b1220;
                color: white;
                spacing: 10px;
            }
            QToolButton {
                color: #F8FAFC;
                padding: 6px 18px;
                background-color: #1F2937;
                border-radius: 6px;
                border: 1px solid #334155;
            }
            QToolButton:hover {
                background-color: #374151;
            }
            """
        )
        self.addToolBar(Qt.TopToolBarArea, toolbar)

        sample_action = QAction("载入示例拓扑", self)
        sample_action.triggered.connect(self.load_sample_topology)
        toolbar.addAction(sample_action)

        import_action = QAction("从 JSON 导入拓扑", self)
        import_action.triggered.connect(self.import_topology_dialog)
        toolbar.addAction(import_action)

        toolbar.addSeparator()

        export_route_action = QAction("导出路由表", self)
        export_route_action.triggered.connect(self.export_route_table)
        toolbar.addAction(export_route_action)

        export_log_action = QAction("导出事件日志", self)
        export_log_action.triggered.connect(self.export_log)
        toolbar.addAction(export_log_action)

    def _setup_central_widgets(self) -> None:
        central = QWidget(self)
        central_layout = QHBoxLayout(central)
        central_layout.setContentsMargins(8, 8, 8, 8)
        central_layout.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal, central)
        central_layout.addWidget(splitter)

        # Left side: topology + timeline
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setSpacing(-50)

        self.topology_view = TopologyView()
        left_layout.addWidget(self.topology_view, stretch=3)

        controls_bar = QWidget()
        controls_layout = QHBoxLayout(controls_bar)
        controls_layout.setSpacing(48)
        controls_layout.setContentsMargins(0, -100, 0, 0)
        controls_layout.addStretch()
        self.start_button = self._create_sim_button("开始", "#10B981", self.start_simulation)
        controls_layout.addWidget(self.start_button)
        self.pause_button = self._create_sim_button("暂停", "#F97316", self.pause_simulation)
        controls_layout.addWidget(self.pause_button)
        self.step_button = self._create_sim_button("单步", "#3B82F6", self.single_step)
        controls_layout.addWidget(self.step_button)
        self.reset_button = self._create_sim_button("重置", "#6B7280", self.reset_simulation)
        controls_layout.addWidget(self.reset_button)
        controls_layout.addStretch()
        left_layout.addWidget(controls_bar, 0)

        self.timeline = TimelineCanvas()
        timeline_container = QWidget()
        timeline_layout = QVBoxLayout(timeline_container)
        timeline_layout.setContentsMargins(0, 0, 0, 0)
        timeline_layout.addWidget(self.timeline)
        left_layout.addWidget(timeline_container, stretch=1)

        splitter.addWidget(left_widget)

        # Right side: control panel + tables
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setSpacing(6)

        self.control_panel = ControlPanel()
        self.control_panel.settingsChanged.connect(self._on_settings_changed)
        right_layout.addWidget(self.control_panel, 0)

        self.fault_panel = LinkFaultPanel()
        self.fault_panel.linkToggled.connect(self._on_link_toggled)
        right_layout.addWidget(self.fault_panel, 0)

        router_section = QWidget()
        router_section_layout = QVBoxLayout(router_section)
        router_section_layout.setSpacing(4)
        router_section_layout.setContentsMargins(0, 0, 0, 0)
        router_label = QLabel("查看路由器")
        router_label.setStyleSheet("color: #FDE68A; font-weight: bold;")
        router_section_layout.addWidget(router_label)

        self.router_button_container = QWidget()
        self.router_button_layout = QHBoxLayout(self.router_button_container)
        self.router_button_layout.setSpacing(8)
        self.router_button_layout.setContentsMargins(0, 0, 0, 0)
        router_section_layout.addWidget(self.router_button_container)
        right_layout.addWidget(router_section, 0)

        self.table_model = RoutingTableModel()
        self.table_view = QTableView()
        self.table_view.setModel(self.table_model)
        self.table_view.horizontalHeader().setStretchLastSection(True)
        self.table_view.setMinimumHeight(300)
        header_style = """
            QHeaderView::section {
                background-color: #1f2937;
                color: #F59E0B;
                font-weight: bold;
                border: 0px;
                padding: 4px;
            }
        """
        self.table_view.horizontalHeader().setStyleSheet(header_style)
        self.table_view.verticalHeader().setStyleSheet(header_style)
        right_layout.addWidget(self.table_view, 3)

        event_label = QLabel("事件日志")
        right_layout.addWidget(event_label, 0)

        self.event_model = EventLogModel()
        self.event_view = QTableView()
        self.event_view.setModel(self.event_model)
        self.event_view.horizontalHeader().setStretchLastSection(True)
        self.event_view.horizontalHeader().setStyleSheet(header_style)
        self.event_view.verticalHeader().setStyleSheet(header_style)
        right_layout.addWidget(self.event_view, 2)

        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 2)

        self.setCentralWidget(central)

    def _setup_status_bar(self) -> None:
        status = QStatusBar(self)
        status.showMessage("就绪：请点击开始运行 RIP 模拟")
        self.setStatusBar(status)

    # ------------------------------------------------------------------ #
    # Simulation controls
    # ------------------------------------------------------------------ #
    def start_simulation(self) -> None:
        if not self.running:
            self.timer.start()
            self.running = True
            self.statusBar().showMessage("模拟运行中...")

    def pause_simulation(self) -> None:
        if self.running:
            self.timer.stop()
            self.running = False
            self.statusBar().showMessage("模拟已暂停")

    def single_step(self) -> None:
        if self.running:
            self.pause_simulation()
        self._on_tick()

    def reset_simulation(self) -> None:
        self.pause_simulation()
        self.controller.reset()
        self.event_model.clear()
        self._reload_from_controller()
        self.statusBar().showMessage("模拟已重置")

    def load_sample_topology(self) -> None:
        self.pause_simulation()
        self.controller.load_topology(sample_topology())
        self.event_model.clear()
        self._reload_from_controller()

    def import_topology_dialog(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(self, "选择拓扑 JSON 文件", "", "JSON Files (*.json)")
        if not file_name:
            return
        try:
            self.pause_simulation()
            self.controller.load_from_file(Path(file_name))
            self.event_model.clear()
            self._reload_from_controller()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "导入失败", f"无法读取拓扑：{exc}")

    # ------------------------------------------------------------------ #
    # Export actions
    # ------------------------------------------------------------------ #
    def export_route_table(self) -> None:
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            "导出路由表",
            "all_routes.xlsx",
            "Excel 文件 (*.xlsx)",
        )
        if not file_name:
            return
        try:
            self.controller.export_all_routing_tables(Path(file_name))
            QMessageBox.information(self, "导出成功", "所有路由器的路由表已导出。")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "导出失败", str(exc))

    def export_log(self) -> None:
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            "导出事件日志",
            "rip_events.json",
            "JSON 文件 (*.json)",
        )
        if not file_name:
            return
        try:
            self.controller.export_event_log_file(Path(file_name))
            QMessageBox.information(self, "导出成功", "事件日志已导出。")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "导出失败", str(exc))

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #
    def _reload_from_controller(self) -> None:
        self.control_panel.set_settings(self.controller.settings)
        self._refresh_router_buttons()
        self.topology_view.set_topology(self.controller.topology)
        self._refresh_fault_panel_links()
        self.timeline.update_history(self.controller.statistics_history())
        self.table_model.update_rows(self.controller.routing_rows())
        self.topology_view.refresh_states(self.controller.engine.routers if self.controller.engine else {})
        self.topology_view.refresh_links(self.controller.topology)

    def _refresh_router_buttons(self) -> None:
        if not hasattr(self, "router_button_layout"):
            return
        previous = self.controller.selected_router
        self._clear_router_buttons()
        self.router_buttons = {}
        router_ids = self.controller.router_ids
        if not router_ids:
            return
        self.router_button_layout.addStretch()
        for router_id in router_ids:
            button = QPushButton(router_id)
            button.setMinimumWidth(48)
            button.clicked.connect(lambda _checked=False, rid=router_id: self._on_router_button_clicked(rid))
            self.router_buttons[router_id] = button
            self.router_button_layout.addWidget(button)
        self.router_button_layout.addStretch()
        if previous not in router_ids and router_ids:
            self.controller.set_router(router_ids[0])
        self._update_router_button_styles()

    def _clear_router_buttons(self) -> None:
        if not hasattr(self, "router_button_layout"):
            return
        while self.router_button_layout.count():
            item = self.router_button_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _update_router_button_styles(self) -> None:
        for router_id, button in self.router_buttons.items():
            button.setStyleSheet(self._router_button_style(router_id == self.controller.selected_router))

    @staticmethod
    def _router_button_style(active: bool) -> str:
        base = "#F97316" if active else "#2563EB"
        hover = "#FB923C" if active else "#3B82F6"
        return f"""
            QPushButton {{
                background-color: {base};
                color: white;
                border-radius: 8px;
                padding: 6px 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {hover};
            }}
        """

    def _refresh_fault_panel_links(self) -> None:
        self.fault_panel.set_links(self.controller.link_states())

    def _on_router_button_clicked(self, router_id: str) -> None:
        if not router_id or router_id == self.controller.selected_router:
            return
        self.controller.set_router(router_id)
        self.table_model.update_rows(self.controller.routing_rows())
        self._update_router_button_styles()

    def _on_settings_changed(self, settings: Dict[str, int | bool]) -> None:
        self.pause_simulation()
        self.controller.apply_settings(settings)
        self.event_model.clear()
        self._reload_from_controller()

    def _on_link_toggled(self, u: str, v: str, enabled: bool) -> None:
        success, message, events = self.controller.set_link_state(u, v, enabled)
        if not success:
            QMessageBox.information(self, "提示", message)
            return
        if events:
            self.event_model.append_events(events)
        self.topology_view.refresh_links(self.controller.topology)
        self.table_model.update_rows(self.controller.routing_rows())
        self._refresh_fault_panel_links()
        self.statusBar().showMessage(message)

    def _apply_initial_geometry(self) -> None:
        screen = QApplication.primaryScreen()
        if not screen:
            return
        geometry = screen.availableGeometry()
        width = geometry.width()
        height = geometry.height()
        self.setGeometry(geometry.x(), geometry.y(), width, height)

    def _create_sim_button(self, text: str, color: str, handler) -> QPushButton:
        button = QPushButton(text)
        button.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {color};
                color: white;
                border: none;
                border-radius: 8px;
                padding: 6px 18px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {color}CC;
            }}
            """
        )
        button.clicked.connect(handler)
        return button

    def _on_tick(self) -> None:
        try:
            events, snapshot = self.controller.step()
        except Exception as exc:  # noqa: BLE001
            self.pause_simulation()
            QMessageBox.critical(self, "运行错误", str(exc))
            return
        self.table_model.update_rows(self.controller.routing_rows())
        self.event_model.append_events(events)
        if self.controller.engine:
            self.topology_view.refresh_states(self.controller.engine.routers)
        self.topology_view.refresh_links(self.controller.topology)
        self.timeline.update_history(self.controller.statistics_history())
        self.statusBar().showMessage(
            self.statusBar().showMessage(f"Tick={snapshot.get('tick', 0)}，稳定路由={snapshot.get('stable_routes', 0)}")
        )


def run_app() -> None:
    app = QApplication(sys.argv)
    app.setApplicationDisplayName(APP_TITLE)
    apply_global_font(app)
    icon_path = Path(__file__).resolve().parents[1] / APP_ICON_FILE
    app_icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)
    window = RipMainWindow()
    if not app_icon.isNull():
        window.setWindowIcon(app_icon)
    window.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    run_app()

