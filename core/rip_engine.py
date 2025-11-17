from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Optional, Set

from .models import (
    EventRecord,
    MAX_RIP_METRIC,
    RipPacket,
    RipPacketEntry,
    RouteEntry,
    Router,
)
from .topology import Topology


@dataclass
class RipEngine:
    topology: Topology
    update_interval: timedelta = field(default_factory=lambda: timedelta(seconds=10))
    timeout_interval: timedelta = field(default_factory=lambda: timedelta(seconds=50))
    gc_interval: timedelta = field(default_factory=lambda: timedelta(seconds=50))
    split_horizon: bool = True
    poison_reverse: bool = True
    triggered_updates: bool = True
    routers: Dict[str, Router] = field(init=False)
    current_time: datetime = field(default_factory=datetime.utcnow)
    events: List[EventRecord] = field(default_factory=list)
    pending_triggered: Set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self._build_routers()
        self._install_direct_routes()

    # ------------------------------------------------------------------ #
    # Router / topology preparation
    # ------------------------------------------------------------------ #
    def _build_routers(self) -> None:
        self.routers = {}
        adjacency = self.topology.adjacency
        for router_id in self.topology.routers:
            interfaces = [neighbor for neighbor, _ in adjacency.get(router_id, [])]
            router = Router(
                id=router_id,
                interfaces=interfaces,
                split_horizon=self.split_horizon,
                poison_reverse=self.poison_reverse,
                update_interval=self.update_interval,
                triggered_updates=self.triggered_updates,
            )
            router.install_route(router.self_route())
            self.routers[router_id] = router

    def _install_direct_routes(self) -> None:
        for link in self.topology.links:
            if not link.enabled:
                continue
            self._install_direct_route(link.u, link.v, link.cost)
            self._install_direct_route(link.v, link.u, link.cost)

    def _install_direct_route(self, src: str, dst: str, cost: int) -> None:
        router = self.routers[src]
        metric = min(cost, MAX_RIP_METRIC - 1)
        entry = router.make_entry(destination=dst, next_hop=dst, metric=metric, learned_from=dst)
        entry.refresh(self.timeout_interval)
        router.install_route(entry)

    def _handle_link_failure(self, src: str, dst: str) -> None:
        router = self.routers.get(src)
        if router is None:
            return
        updated = False
        for destination, entry in router.table.items():
            if destination == router.id:
                continue
            if entry.next_hop == dst:
                if entry.metric != MAX_RIP_METRIC:
                    entry.metric = MAX_RIP_METRIC
                    entry.timeout = timedelta(seconds=0)
                    entry.gc_timer = self.gc_interval
                    entry.changed = True
                    updated = True
        if updated:
            self.log_event(src, f"链路 {src}-{dst} 断开，相关路由标记为不可达", "WARN")
            if self.triggered_updates:
                self.pending_triggered.add(src)

    # ------------------------------------------------------------------ #
    # Utilities
    # ------------------------------------------------------------------ #
    def neighbors(self, router_id: str) -> List[str]:
        return [neighbor for neighbor, _ in self.topology.adjacency.get(router_id, [])]

    def link_cost(self, u: str, v: str) -> Optional[int]:
        return self.topology.link_cost(u, v)

    # ------------------------------------------------------------------ #
    # Link management
    # ------------------------------------------------------------------ #
    def set_link_state(self, u: str, v: str, enabled: bool) -> bool:
        link = self.topology.find_link(u, v)
        if link is None:
            return False
        if link.enabled == enabled:
            return False
        link.enabled = enabled
        if enabled:
            self._install_direct_route(u, v, link.cost)
            self._install_direct_route(v, u, link.cost)
            self.pending_triggered.update({u, v})
            self.log_event(u, f"链路 {u}-{v} 已恢复，开销 {link.cost}", "INFO")
            self.log_event(v, f"链路 {v}-{u} 已恢复，开销 {link.cost}", "INFO")
        else:
            self._handle_link_failure(u, v)
            self._handle_link_failure(v, u)
        return True

    # ------------------------------------------------------------------ #
    # Timing / bookkeeping
    # ------------------------------------------------------------------ #
    def advance(self, delta: timedelta) -> None:
        self.current_time += delta
        self._age_routes(delta)

    def _age_routes(self, delta: timedelta) -> None:
        for router in self.routers.values():
            to_delete: List[str] = []
            for destination, entry in list(router.table.items()):
                if destination == router.id:
                    continue
                if entry.timeout > timedelta(0):
                    entry.timeout -= delta
                    if entry.timeout <= timedelta(0):
                        if entry.metric < MAX_RIP_METRIC:
                            entry.metric = MAX_RIP_METRIC
                            entry.gc_timer = self.gc_interval
                            entry.changed = True
                            self.log_event(router.id, f"路由 {destination} 超时，标记为不可达", "WARN")
                            if self.triggered_updates:
                                self.pending_triggered.add(router.id)
                elif entry.gc_timer is not None:
                    entry.gc_timer -= delta
                    if entry.gc_timer <= timedelta(0):
                        to_delete.append(destination)
                        self.log_event(router.id, f"路由 {destination} 已被清除", "INFO")
            for destination in to_delete:
                router.table.pop(destination, None)

    # ------------------------------------------------------------------ #
    # Update construction / application
    # ------------------------------------------------------------------ #
    def build_update(self, router_id: str, target: Optional[str] = None, triggered: bool = False) -> RipPacket:
        router = self.routers[router_id]
        entries: List[RipPacketEntry] = []
        for destination, route in router.table.items():
            metric = min(route.metric, MAX_RIP_METRIC)
            if target and router.split_horizon and route.next_hop == target and destination != target:
                if router.poison_reverse:
                    metric = MAX_RIP_METRIC
                else:
                    continue
            entries.append(RipPacketEntry(destination=destination, metric=metric))
        return RipPacket(sender=router_id, entries=entries, triggered=triggered)

    def apply_packet(self, receiver_id: str, packet: RipPacket) -> None:
        if packet.sender not in self.routers or receiver_id not in self.routers:
            return
        cost = self.link_cost(packet.sender, receiver_id)
        if cost is None:
            return
        receiver = self.routers[receiver_id]
        for entry in packet.entries:
            if entry.destination == receiver_id:
                continue
            if entry.destination not in receiver.table and entry.metric >= MAX_RIP_METRIC:
                continue
            new_metric = min(entry.metric + cost, MAX_RIP_METRIC) if entry.metric < MAX_RIP_METRIC else MAX_RIP_METRIC
            self._update_route(receiver, entry.destination, packet.sender, new_metric)

    def _update_route(self, router: Router, destination: str, next_hop: str, metric: int) -> None:
        existing = router.table.get(destination)
        if existing is None:
            if metric >= MAX_RIP_METRIC:
                return
            entry = router.make_entry(destination=destination, next_hop=next_hop, metric=metric, learned_from=next_hop)
            entry.refresh(self.timeout_interval)
            router.install_route(entry)
            self.log_event(router.id, f"新增路由 {destination}，下一跳 {next_hop}，度量 {metric}", "INFO")
            if self.triggered_updates:
                self.pending_triggered.add(router.id)
            return

        changed = False
        if metric >= MAX_RIP_METRIC and existing.next_hop == next_hop:
            if existing.metric != MAX_RIP_METRIC:
                existing.metric = MAX_RIP_METRIC
                existing.gc_timer = self.gc_interval
                existing.changed = True
                changed = True
                self.log_event(router.id, f"路由 {destination} 来自 {next_hop} 不可达", "WARN")
        elif metric < existing.metric or existing.next_hop == next_hop:
            if existing.metric != metric or existing.next_hop != next_hop:
                existing.metric = metric
                existing.next_hop = next_hop
                existing.learned_from = next_hop
                existing.interface = next_hop
                changed = True
            existing.refresh(self.timeout_interval)
        if changed and self.triggered_updates:
            self.pending_triggered.add(router.id)

    # ------------------------------------------------------------------ #
    # Event helpers
    # ------------------------------------------------------------------ #
    def log_event(self, router_id: str, message: str, level: str = "INFO") -> None:
        self.events.append(EventRecord(timestamp=self.current_time, router=router_id, message=message, level=level))

    def consume_events(self) -> List[EventRecord]:
        events = list(self.events)
        self.events.clear()
        return events

    def consume_triggered(self) -> Set[str]:
        routers = set(self.pending_triggered)
        self.pending_triggered.clear()
        return routers

    # ------------------------------------------------------------------ #
    # UI helpers
    # ------------------------------------------------------------------ #
    def table_rows(self, router_id: str) -> List[Dict[str, str]]:
        router = self.routers[router_id]
        rows: List[Dict[str, str]] = []
        for entry in router.table.values():
            if entry.gc_timer:
                timeout_label = f"GC {max(int(entry.gc_timer.total_seconds()), 0)}s"
            else:
                timeout_label = f"{max(int(entry.timeout.total_seconds()), 0)}s"
                if entry.timeout <= timedelta(0):
                    timeout_label = "0s"
            rows.append(
                {
                    "target": entry.destination,
                    "next_hop": entry.next_hop or "-",
                    "metric": str(entry.metric),
                    "interface": entry.interface or "-",
                    "timeout": timeout_label,
                    "changed": "是" if entry.changed else "否",
                }
            )
            entry.changed = False
        return rows

    def statistics(self) -> Dict[str, int]:
        total_routes = sum(len(router.table) for router in self.routers.values())
        stable_routes = sum(
            1
            for router in self.routers.values()
            if all(entry.metric < MAX_RIP_METRIC for entry in router.table.values())
        )
        return {
            "total_routes": total_routes,
            "stable_routes": stable_routes,
        }


def build_router(router_id: str, neighbors: Iterable[str]) -> Router:
    router = Router(id=router_id, interfaces=list(neighbors))
    router.install_route(router.self_route())
    return router


__all__ = ["RipEngine", "build_router"]
