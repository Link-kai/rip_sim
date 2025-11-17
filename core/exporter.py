from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Dict, Iterable

from .models import EventRecord, RouteEntry, Router

ROUTE_HEADERS = ["目标网络", "下一跳", "度量", "学习接口", "剩余超时", "是否变化"]


def _format_row(entry: RouteEntry) -> list[str]:
    timeout = f"{max(int(entry.timeout.total_seconds()), 0)}s"
    if entry.gc_timer is not None:
        timeout = f"GC {max(int(entry.gc_timer.total_seconds()), 0)}s"
    return [
        entry.destination,
        entry.next_hop or "-",
        entry.metric,
        entry.interface or "-",
        timeout,
        "是" if entry.changed else "否",
    ]


def export_router_table_csv(router: Router, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(ROUTE_HEADERS)
        for entry in router.table.values():
            writer.writerow(_format_row(entry))


def export_router_table_json(router: Router, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = []
    for entry in router.table.values():
        payload.append(
            {
                "destination": entry.destination,
                "next_hop": entry.next_hop,
                "metric": entry.metric,
                "interface": entry.interface,
                "timeout": max(int(entry.timeout.total_seconds()), 0),
                "gc_timer": int(entry.gc_timer.total_seconds()) if entry.gc_timer else None,
                "changed": entry.changed,
            }
        )
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def export_all_routes_excel(routers: Dict[str, Router], path: Path) -> None:
    try:
        from openpyxl import Workbook
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("缺少 openpyxl，请先运行 `pip install openpyxl`") from exc

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    default_sheet = workbook.active
    workbook.remove(default_sheet)

    for router_id, router in routers.items():
        sheet = workbook.create_sheet(title=str(router_id)[:31])
        sheet.append(ROUTE_HEADERS)
        for entry in router.table.values():
            sheet.append(_format_row(entry))

    workbook.save(path)


def export_event_log(events: Iterable[EventRecord], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [
        {
            "timestamp": record.timestamp.isoformat(),
            "router": record.router,
            "message": record.message,
            "level": record.level,
        }
        for record in events
    ]
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


__all__ = [
    "export_router_table_csv",
    "export_router_table_json",
    "export_all_routes_excel",
    "export_event_log",
]
