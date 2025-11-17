from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from .models import Link


@dataclass
class Topology:
    routers: List[str]
    links: List[Link]

    @property
    def adjacency(self) -> Dict[str, List[Tuple[str, int]]]:
        graph: Dict[str, List[Tuple[str, int]]] = {router: [] for router in self.routers}
        for link in self.links:
            if not link.enabled:
                continue
            graph[link.u].append((link.v, link.cost))
            graph[link.v].append((link.u, link.cost))
        return graph

    def neighbors(self, router_id: str) -> List[str]:
        return [neighbor for neighbor, _ in self.adjacency.get(router_id, [])]

    def link_cost(self, u: str, v: str) -> Optional[int]:
        for link in self.links:
            if not link.enabled:
                continue
            if (link.u == u and link.v == v) or (link.u == v and link.v == u):
                return link.cost
        return None

    def find_link(self, u: str, v: str) -> Optional[Link]:
        for link in self.links:
            if (link.u == u and link.v == v) or (link.u == v and link.v == u):
                return link
        return None


def load_topology(path: Path) -> Topology:
    data = json.loads(path.read_text(encoding="utf-8"))
    routers: List[str] = data["routers"]
    links: List[Link] = [Link(**link_data) for link_data in data["links"]]
    return Topology(routers=routers, links=links)


def sample_topology() -> Topology:
    routers = ["A", "B", "C", "D", "E", "F"]
    link_data: Iterable[Tuple[str, str, int]] = [
        ("A", "B", 2),
        ("A", "C", 5),
        ("B", "C", 1),
        ("B", "D", 3),
        ("C", "E", 2),
        ("D", "E", 4),
        ("D", "F", 2),
        ("E", "F", 1),
    ]
    links = [Link(u=u, v=v, cost=cost) for u, v, cost in link_data]
    return Topology(routers=routers, links=links)


__all__ = ["Topology", "load_topology", "sample_topology"]
