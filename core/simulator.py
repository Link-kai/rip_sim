from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from typing import Callable, Dict, List, Optional

from .rip_engine import RipEngine


@dataclass
class ScheduledEvent:
    tick: int
    action: Callable[[], None]


@dataclass
class Simulator:
    engine: RipEngine
    tick_seconds: int = 1
    tick: int = 0
    events: List[ScheduledEvent] = field(default_factory=list)
    tick_listeners: List[Callable[[int, Dict[str, int]], None]] = field(default_factory=list)

    periodic_interval: int = field(init=False)
    router_next_update: Dict[str, int] = field(init=False)
    history: List[Dict[str, int]] = field(default_factory=list)

    def __post_init__(self) -> None:
        interval_seconds = max(int(self.engine.update_interval.total_seconds()), 1)
        self.periodic_interval = max(interval_seconds // self.tick_seconds, 1)
        self.router_next_update = {router_id: self.periodic_interval for router_id in self.engine.routers}

    # ------------------------------------------------------------------ #
    # Simulation control
    # ------------------------------------------------------------------ #
    def reset(self) -> None:
        self.tick = 0
        self.history.clear()
        self.events.clear()
        self.router_next_update = {router_id: self.periodic_interval for router_id in self.engine.routers}

    def step(self, steps: int = 1) -> None:
        for _ in range(steps):
            self._single_tick()

    def _single_tick(self) -> None:
        self.tick += 1
        self.engine.advance(timedelta(seconds=self.tick_seconds))
        self._run_scheduled_events()
        self._handle_periodic_updates()
        self._handle_triggered_updates()
        snapshot = {"tick": self.tick, **self.engine.statistics()}
        self.history.append(snapshot)
        for listener in self.tick_listeners:
            listener(self.tick, snapshot)

    # ------------------------------------------------------------------ #
    # Update handling
    # ------------------------------------------------------------------ #
    def _handle_periodic_updates(self) -> None:
        for router_id in list(self.router_next_update.keys()):
            if self.tick >= self.router_next_update[router_id]:
                self._broadcast(router_id, triggered=False)
                self.router_next_update[router_id] = self.tick + self.periodic_interval

    def _handle_triggered_updates(self) -> None:
        for router_id in self.engine.consume_triggered():
            self._broadcast(router_id, triggered=True)

    def _broadcast(self, router_id: str, triggered: bool) -> None:
        neighbors = self.engine.neighbors(router_id)
        if not neighbors:
            return
        label = "触发" if triggered else "周期"
        for neighbor in neighbors:
            packet = self.engine.build_update(router_id, neighbor, triggered=triggered)
            self.engine.log_event(router_id, f"{label}更新已发送至 {neighbor}（{len(packet.entries)} 项）")
            self.engine.apply_packet(neighbor, packet)

    # ------------------------------------------------------------------ #
    # Scheduled events
    # ------------------------------------------------------------------ #
    def schedule(self, tick_offset: int, action: Callable[[], None]) -> None:
        self.events.append(ScheduledEvent(tick=self.tick + tick_offset, action=action))

    def _run_scheduled_events(self) -> None:
        for event in list(self.events):
            if event.tick <= self.tick:
                event.action()
                self.events.remove(event)

    # ------------------------------------------------------------------ #
    # Reporting helpers
    # ------------------------------------------------------------------ #
    def latest_snapshot(self) -> Optional[Dict[str, int]]:
        if not self.history:
            return None
        return self.history[-1]


__all__ = ["Simulator", "ScheduledEvent"]
