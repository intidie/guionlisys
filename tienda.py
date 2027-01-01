"""Cuánta gente pasa de los reels a la tienda: los toques al enlace del perfil y las visitas al perfil de cada día, según Instagram."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List

import guionlisys as g
import instagram

DIAS = 28        # los que se piden la primera vez
ABIERTOS = 2     # los últimos días se releen: todavía suman
METRICAS = {"website_clicks": "toques", "profile_views": "visitas"}


def store_file() -> Path:
    return g.DATA / "tienda.json"


def load() -> Dict[str, Dict[str, int]]:
    """{"2026-12-28": {"toques": 42, "visitas": 320}}"""
    try:
        data = json.loads(store_file().read_text(encoding="utf-8"))
        return {str(day): {k: int(row[k]) for k in METRICAS.values()} for day, row in data["dias"].items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def one_day(user: str, token: str, day: date) -> Dict[str, int]:
    start = datetime(day.year, day.month, day.day)
    rows = instagram.call(f"{user}/insights", token, metric=",".join(METRICAS), period="day", metric_type="total_value",
                          since=int(start.timestamp()), until=int((start + timedelta(days=1)).timestamp())).get("data") or []
    found = {METRICAS[row["name"]]: int(row["total_value"]["value"]) for row in rows if row.get("name") in METRICAS}
    return {name: found[name] for name in METRICAS.values()}


def remember(token: str) -> None:
    """Pide los días que faltan. Es un extra: si Instagram no los da, la lectura de los reels sigue."""
    days, today = load(), date.today()
    todo = [day for n in range(DIAS) if (day := today - timedelta(days=n)) and (n < ABIERTOS or f"{day}" not in days)]
    try:
        user = str(instagram.stamp().get("cuenta") or "") or instagram.account(token)["id"]
        with ThreadPoolExecutor(4) as pool:
            found = dict(zip(map(str, todo), pool.map(lambda day: one_day(user, token, day), todo)))
    except (g.GuionlisysError, KeyError, ValueError, TypeError, AttributeError):
        return
    g.write_json(store_file(), {"dias": {**days, **found}})


def summary(results: List[Dict[str, Any]], today: str = "") -> Dict[str, Any]:
    """Los últimos 7 días completos frente a los 7 de antes, y los días con más toques con lo que se publicó ese día o la víspera. {} si no hay datos."""
    days, now = load(), date.fromisoformat(today) if today else date.today()

    def week(back: int) -> List[Dict[str, int]]:
        return [days[day] for n in range(back, back + 7) if (day := f"{now - timedelta(days=n)}") in days]

    last, before = week(1), week(8)
    if len(last) < 7:
        return {}
    total = {k: sum(row[k] for row in last) for k in METRICAS.values()}
    best = []
    for day in sorted((d for d in days if days[d]["toques"]), key=lambda d: -days[d]["toques"])[:3]:
        eve = f"{date.fromisoformat(day) - timedelta(days=1)}"
        out = sorted((r for r in results if r["reel"] and not r["oculto"] and r["fecha"] in (day, eve) and r["datos"].get("vistas")), key=lambda r: -r["datos"]["vistas"])
        best.append({"dia": day, **days[day], "reels": out[:2]})
    return {**total, "antes": sum(row["toques"] for row in before) if len(before) == 7 else None, "de_cada_100": 100 * total["toques"] / total["visitas"] if total["visitas"] else None, "mejores": best}
