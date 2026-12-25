"""A qué horas conviene subir: cuándo están conectados tus seguidores, según Instagram, y si en tus reels la hora se ha notado."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Tuple

import analisis
import guionlisys as g
import instagram

DIAS = 14        # de conexiones que se promedian
SEPARAR = 7      # horas entre los dos: seguidos rinden menos
TRAMOS = ((0, 12, "antes de las 12"), (12, 15, "de 12 a 3 pm"), (15, 18, "de 3 a 6 pm"), (18, 21, "de 6 a 9 pm"), (21, 24, "después de las 9 pm"))
POCOS = 8        # reels por tramo para decir algo de él


def hours_file() -> Path:
    return g.DATA / "horas.json"


def load() -> Dict[str, Any]:
    """``conectados``: seguidores en línea a cada hora del reloj de este PC (o nada). ``publicados``: cuándo salió cada reel."""
    try:
        data = json.loads(hours_file().read_text(encoding="utf-8"))
        online, posted = data.get("conectados"), data.get("publicados")
        return {"conectados": online if isinstance(online, list) and len(online) == 24 else [], "publicados": posted if isinstance(posted, dict) else {},
                "leido": str(data.get("leido") or "")}
    except (OSError, ValueError, AttributeError):
        return {"conectados": [], "publicados": {}, "leido": ""}


def online(user: str, token: str) -> List[float]:
    """Seguidores conectados a cada hora local, en promedio. Vacío si Instagram no lo da: pide 100 seguidores."""
    now = datetime.now(timezone.utc)
    rows = instagram.call(f"{user}/insights", token, metric="online_followers", period="lifetime",
                          since=int((now - timedelta(days=DIAS)).timestamp()), until=int(now.timestamp())).get("data") or []
    found: List[List[float]] = [[] for _ in range(24)]
    for day in (rows[0].get("values") or []) if rows else []:
        # Las horas cuentan desde que empieza el día de Meta, que es el del Pacífico; ``end_time`` dice cuándo termina.
        end = datetime.strptime(day["end_time"], "%Y-%m-%dT%H:%M:%S%z")
        for hour, people in (day.get("value") or {}).items():
            found[(end + timedelta(hours=int(hour))).astimezone().hour].append(people)
    return [round(mean(people), 1) for people in found] if all(found) else []


def remember(token: str, reels: List[Dict[str, Any]]) -> None:
    """Guarda la hora de cada reel leído y, una vez al día, los seguidores conectados. Es un extra: si falla, la lectura sigue."""
    data, today = load(), f"{datetime.now():%Y-%m-%d}"
    fresh = {r["reel"]: r["hora"] for r in reels if r.get("hora")}
    if data["leido"] == today and fresh.items() <= data["publicados"].items():
        return
    if data["leido"] != today:
        try:
            data["conectados"] = online(str(instagram.stamp().get("cuenta") or "") or instagram.account(token)["id"], token) or data["conectados"]
            data["leido"] = today
        except (g.GuionlisysError, KeyError, ValueError, TypeError, AttributeError):
            pass  # otra vez será
    g.write_json(hours_file(), {**data, "publicados": {**data["publicados"], **fresh}})


def best(people: List[float]) -> Tuple[int, int]:
    """Las dos horas con más gente, separadas."""
    pairs = [(a, b) for a in range(24) for b in range(a + SEPARAR, 24) if 24 - (b - a) >= SEPARAR]
    return max(pairs, key=lambda p: people[p[0]] + people[p[1]])


def clock(hour: int) -> str:
    return f"{(hour - 1) % 12 + 1} {'am' if hour < 12 else 'pm'}"


def busy(people: List[float]) -> Tuple[int, int]:
    """Desde qué hora y hasta cuál hay casi tanta gente como en la mejor (el 90%)."""
    top = max(people)
    start = end = people.index(top)
    while start > 0 and people[start - 1] >= .9 * top:
        start -= 1
    while end < 23 and people[end + 1] >= .9 * top:
        end += 1
    return start, end


def noticed(reels: List[Dict[str, Any]]) -> Tuple[str, str]:
    """Si la hora se ha notado en los reels ya publicados: (frase, color)."""
    posted, known = load()["publicados"], []
    for reel in reels:
        if when := posted.get(reel["reel"]):
            hour = datetime.strptime(when, "%Y-%m-%dT%H:%M:%S%z").astimezone().hour
            known.append({**reel, "tramo": next(name for low, high, name in TRAMOS if low <= hour < high)})
    rows = [r for r in analisis.groups(known, "tramo") if r["reels"] >= POCOS]
    if len(rows) < 2:
        return "Tus reels todavía no alcanzan para saber si la hora cambia las vistas.", "muted"
    said = [f"los de {r['nombre'].removeprefix('de ')} rinden {instagram.number(r['veces'], 'veces')}× lo normal" for r in rows if r["claro"]]
    if said:
        return "En tus reels, " + " y ".join(said) + ". Puede ser la hora o lo que publicaste a esa hora.", "text"
    return "En tus reels la hora no se ha notado: rinden parecido a cualquiera de las que ya usaste. Pesa mucho más el gancho.", "muted"
