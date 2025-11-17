from __future__ import annotations

from dataclasses import field
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from pydantic.dataclasses import dataclass


MAX_RIP_METRIC = 16  # 16 equals infinity in RIP


@dataclass
class Link:
    """Represents an undirected link between two routers."""

    u: str
    v: str
    cost: int = 1
    enabled: bool = True

    def other(self, router_id: str) -> Optional[str]:
        if router_id == self.u:
            return self.v
        if router_id == self.v:
            return self.u
        return None


@dataclass
class RouteEntry:
    destination: str
    next_hop: str
    metric: int
    learned_from: str
    interface: str
    timeout: timedelta = field(default_factory=lambda: timedelta(seconds=180))
    gc_timer: Optional[timedelta] = None
    changed: bool = False
    last_updated: datetime = field(default_factory=datetime.utcnow)

    def mark_poisoned(self) -> None:
        self.metric = MAX_RIP_METRIC
        self.changed = True
        self.gc_timer = self.gc_timer or timedelta(seconds=120)

    def refresh(self, timeout_value: timedelta) -> None:
        self.timeout = timeout_value
        self.gc_timer = None
        self.last_updated = datetime.utcnow()
        self.changed = True


@dataclass
class RipPacketEntry:
    destination: str
    metric: int


@dataclass
class RipPacket:
    sender: str
    entries: List[RipPacketEntry]
    triggered: bool = False


@dataclass
class Router:
    id: str
    interfaces: List[str]
    table: Dict[str, RouteEntry] = field(default_factory=dict)
    split_horizon: bool = True
    poison_reverse: bool = True
    update_interval: timedelta = field(default_factory=lambda: timedelta(seconds=30))
    hold_down_timer: timedelta = field(default_factory=lambda: timedelta(seconds=180))
    triggered_updates: bool = True

    def ensure_interface(self, interface: str) -> None:
        if interface and interface not in self.interfaces:
            self.interfaces.append(interface)

    def make_entry(
        self,
        destination: str,
        next_hop: str,
        metric: int,
        learned_from: str,
        interface: Optional[str] = None,
    ) -> RouteEntry:
        iface = interface or next_hop
        if iface:
            self.ensure_interface(iface)
        return RouteEntry(
            destination=destination,
            next_hop=next_hop,
            metric=metric,
            learned_from=learned_from,
            interface=iface or "",
        )

    def self_route(self) -> RouteEntry:
        return self.make_entry(destination=self.id, next_hop=self.id, metric=0, learned_from="SELF")

    def install_route(self, entry: RouteEntry) -> None:
        self.table[entry.destination] = entry

    def export_routes(self) -> List[RipPacketEntry]:
        entries: List[RipPacketEntry] = []
        for destination, route in self.table.items():
            metric = min(route.metric, MAX_RIP_METRIC)
            entries.append(RipPacketEntry(destination=destination, metric=metric))
        return entries


@dataclass
class EventRecord:
    timestamp: datetime
    router: str
    message: str
    level: str = "INFO"


__all__ = [
    "Link",
    "RouteEntry",
    "RipPacket",
    "RipPacketEntry",
    "Router",
    "EventRecord",
    "MAX_RIP_METRIC",
]
