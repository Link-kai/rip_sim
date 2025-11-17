from __future__ import annotations

from typing import List

from matplotlib import font_manager
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from ..palette import COLOR_ACCENT, COLOR_BG, COLOR_PRIMARY, FONT_FAMILY


class TimelineCanvas(FigureCanvasQTAgg):
    def __init__(self) -> None:
        self._figure = Figure(figsize=(4, 2), facecolor=COLOR_BG)
        super().__init__(self._figure)
        self._ax = self._figure.add_subplot(111)
        self._font = self._build_font()
        self._ax.set_title("路由收敛进度", color="white", fontproperties=self._font)
        self._ax.set_facecolor(COLOR_BG)
        self._ax.grid(color="#1f2933", linestyle="--", linewidth=0.5)
        self._line, = self._ax.plot([], [], color=COLOR_ACCENT, marker="o")
        self._ax.set_xlabel("Tick", color="white", fontproperties=self._font)
        self._ax.set_ylabel("稳定路由器数量", color="white", fontproperties=self._font)
        for spine in self._ax.spines.values():
            spine.set_color(COLOR_PRIMARY)
        self._ax.tick_params(colors="white")

    def update_history(self, history: List[dict]) -> None:
        ticks = [item["tick"] for item in history]
        stable = [item["stable_routes"] for item in history]
        self._line.set_data(ticks, stable)
        if ticks:
            self._ax.set_xlim(min(ticks), max(ticks) + 1)
        if stable:
            ymin = min(stable) - 1
            ymax = max(stable) + 1
            self._ax.set_ylim(max(ymin, 0), max(ymax, 1))
        self._apply_tick_font()
        self.draw_idle()

    def _apply_tick_font(self) -> None:
        for label in list(self._ax.get_xticklabels()) + list(self._ax.get_yticklabels()):
            label.set_fontproperties(self._font)

    @staticmethod
    def _build_font():
        families = [fam.strip() for fam in FONT_FAMILY.split(",") if fam.strip()]
        prop = font_manager.FontProperties()
        if families:
            prop.set_family(families)
        return prop
