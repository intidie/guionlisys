"""Cuánto cupo le queda a cada IA y cuándo se recarga: la barra de la pantalla Guiones.

Mirarlo no gasta nada. Groq dice en cada respuesta los pedidos que le quedan, pero no los tokens, que se acaban antes: esos se
cuentan aquí. Gemini solo avisa cuando se le acaba, y el comando propio lo dice con otro comando (``cuota``, en
respaldo.own_command). Lo que deiLafe gasta con las mismas claves también cuenta.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List

import guionlisys as g
import respaldo

CADA = 5 * 60        # segundos entre una lectura del comando propio y la siguiente
ESPERA = 40
CORTO = 120          # menos que esto es el límite por minuto: se pasa solo y no es el cupo del día
DEILAFE = Path.home() / ".deilafe" / "cupos.json"
PEDIDOS, TOKENS = 100, 200_000  # al día y por modelo, en el plan gratuito de Groq (console.groq.com/docs/rate-limits)
MESES = "jan feb mar apr may jun jul aug sep oct nov dec".split()
NOMBRES = {"current session": "sesión", "current week": "semana", "current week (all models)": "semana"}

_lock = threading.Lock()


def load() -> Dict[str, Any]:
    try:
        saved = json.loads((g.DATA / "cuota.json").read_text(encoding="utf-8"))
        return {"modelos": dict(saved["modelos"]), "comando": dict(saved["comando"])}
    except (OSError, ValueError, KeyError, TypeError):
        return {"modelos": {}, "comando": {}}


def save(**changed: Any) -> None:
    g.write_json(g.DATA / "cuota.json", {**load(), **changed})


# ---------------------------------------------------------------- lo que dicen Groq y Gemini al contestar

def seconds(text: str) -> float:
    """«1h2m3.5s», «825ms», «23s». 0 si no dice nada."""
    unit = {"d": 86400.0, "h": 3600.0, "m": 60.0, "s": 1.0, "ms": 0.001}
    return sum(float(n) * unit[u] for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*(ms|d|h|m|s)", text))


def to_midnight(now: float) -> float:
    """Lo que falta para que Gemini renueve el día: la medianoche del Pacífico, una hora antes en los meses de su horario de verano."""
    return 86400 - (now - (7 if 4 <= time.gmtime(now).tm_mon <= 10 else 8) * 3600) % 86400


def rest(reply: Any, now: float) -> float:
    """Cuánto hay que esperar después de un 429."""
    detail = str(reply.text).lower()
    said = re.search(r"(?:try again in|retry in|retrydelay\W+)\s*((?:[\d.]+\s*(?:ms|h|m|s))+)", detail)
    if re.search(r"per ?day|\((?:tpd|rpd)\)", detail):
        return to_midnight(now) if "freetier" in detail or "generativelanguage" in detail else seconds(said[1]) if said else 3600.0
    wait = str(reply.headers.get("retry-after") or "")
    return float(wait) if wait.isdecimal() else seconds(said[1]) if said else 0.0


def mark(key: str) -> str:
    """La huella de una clave: la clave no se guarda."""
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def used_now(counts: List[Dict[str, Any]], cap: float, now: float) -> float:
    """Los tokens que siguen contando, entre todas las cuentas: Groq los devuelve siempre al mismo ritmo, el tope en 24 horas."""
    start, used = since = max((c["base"] for c in counts if "base" in c), default=[0, 0])
    for when, tokens in sorted(e for c in counts for e in c.get("gastos", ()) if e[0] > since[0]):
        start, used = when, max(0.0, used - (when - start) * cap / 86400) + tokens
    return max(0.0, used - (now - start) * cap / 86400)


def spent(model: str, reply: Any, old: Dict[str, Any], now: float) -> Dict[str, Any]:
    """La cuenta de ese modelo con esta respuesta: tokens en Groq, pedidos del día en Gemini. deiLafe la lee para sumarla a la suya."""
    service, name = next((m[0], m[2]) for m in g.MODELOS if m[3] == model)
    key = g.load_keys().get(name, "")
    if service != "Groq":
        today = int((now - 8 * 3600) // 86400)
        return {"clave": mark(key), "dia": today, "pedidos": (reply.status_code == 200) + (old.get("pedidos", 0) if old.get("dia") == today else 0)}
    count = {"clave": mark(key), "gastos": [e for e in old.get("gastos", ()) if now - e[0] < 2 * 86400], **{k: old[k] for k in ("tope", "base") if k in old}}
    if reply.status_code == 200:
        usage = reply.json().get("usage") or {}
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0  # lo repetido no se cobra
        count["gastos"].append([now, (usage.get("total_tokens") or 0) - cached])
    elif said := re.search(r"\(tpd\): limit (\d+), used (\d+)", str(reply.text).lower()):  # se agotó, y dice la cuenta de verdad
        count.update(tope=int(said[1]), base=[now, int(said[2])])
    return count


def note(model: str, reply: Any) -> None:
    """Apunta lo que la respuesta de una IA dice de su cupo. Nunca estorba: si no se entiende, no se apunta."""
    try:
        now, found = time.time(), {}
        if reply.status_code == 429:
            if (wait := rest(reply, now)) <= CORTO:
                return
            found["hasta"] = now + wait
        elif reply.status_code != 200:
            return
        limit, left = (str(reply.headers.get(f"x-ratelimit-{what}-requests") or "") for what in ("limit", "remaining"))
        if limit.isdecimal() and left.isdecimal() and int(limit):
            found.update(limite=int(limit), quedan=int(left), lleno=now + seconds(str(reply.headers.get("x-ratelimit-reset-requests") or "")))
        with _lock:
            seen = load()["modelos"]
            save(modelos={**seen, model: {"visto": now, **found, **spent(model, reply, seen.get(model, {}), now)}})
    except (OSError, ValueError, TypeError, AttributeError, StopIteration):
        pass


# ---------------------------------------------------------------- lo que dice el comando propio

def moment(text: str, now: float) -> float:
    """«Dec 25, 8pm» o «3:30am», en segundos. 0 si no se entiende."""
    found = re.search(r"(?:([a-z]{3})[a-z]*\.? (\d{1,2})(?:, (\d{4}))?,?(?: at)? )?(\d{1,2})(?::(\d{2}))? ?([ap])m", text.lower())
    if not found or (found[1] and found[1] not in MESES):
        return 0.0
    today = datetime.fromtimestamp(now)
    hour = int(found[4]) % 12 + (12 if found[6] == "p" else 0)
    try:
        when = today.replace(hour=hour, minute=int(found[5] or 0), second=0, microsecond=0)
        if found[1]:
            when = when.replace(year=int(found[3] or today.year), month=MESES.index(found[1]) + 1, day=int(found[2]))
            if when < today - timedelta(days=180):  # leído en diciembre, vuelve en enero
                when = when.replace(year=when.year + 1)
        elif when < today:
            when += timedelta(days=1)
    except ValueError:
        return 0.0
    return when.timestamp()


def read_usage(text: str, now: float) -> List[Dict[str, Any]]:
    """Las líneas del estilo «Current session: 10% used · resets Dec 25, 8pm (America/Bogota)»."""
    rows = []
    for name, used, tail in re.findall(r"^[ \t]*([^:\n]{2,60}):[ \t]*(\d+(?:\.\d+)?)[ \t]*%[ \t]*used\b(.*)$", text, re.M):
        name = name.strip().lower()
        when = re.search(r"resets?\s+(.+)", tail)
        rows.append({"nombre": NOMBRES.get(name, name.removeprefix("current ")), "queda": max(0.0, 1 - float(used) / 100), "lleno": moment(when[1], now) if when else 0.0})
    return [row for n, row in enumerate(rows) if n < 2 or row["queda"] < 1][:3]  # los límites aparte de un modelo, solo si ya se tocaron


def due(every: float = CADA) -> bool:
    """Si toca volver a preguntarle al comando propio."""
    return bool(respaldo.own_command().get("cuota")) and time.time() - load()["comando"].get("visto", 0) > every


def refresh() -> None:
    """Le pregunta al comando propio cuánto le queda. Si no contesta, se queda lo último que dijo."""
    if not (command := respaldo.own_command().get("cuota")):
        return
    try:
        rows = read_usage(respaldo.run_command(command, "", ESPERA), time.time())
    except g.GuionlisysError:
        rows = []
    with _lock:
        save(comando={"visto": time.time(), "filas": rows or load()["comando"].get("filas", [])})


# ---------------------------------------------------------------- lo que se enseña

def lasts(wait: float) -> str:
    """«2 días 3 h», «4 h 12 min», «8 min»."""
    minutes = max(1, round(wait / 60))
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours} h {minutes} min" if minutes else f"{hours} h"
    days, hours = divmod(hours, 24)
    return f"{days} día{'s' if days > 1 else ''}" + (f" {hours} h" if hours else "")


def said(left: float, wait: float) -> str:
    """«89 % · 4 h 14 min»: lo que queda y lo que falta para que se recargue."""
    percent = f"{int(100 * left + 1e-6)} %" if left > 0 else "agotada"  # hacia abajo: que nunca prometa de más
    return percent + (f" · {lasts(wait)}" if wait > 0 and left < 1 else "")


def resting(service: str, key: str) -> Dict[str, float]:
    """Hasta cuándo descansa cada modelo, según deiLafe, que usa las mismas claves."""
    try:
        written = DEILAFE.stat().st_mtime
        mine = f"{service.lower()}|{mark(key)}|"
        seen = load()["modelos"]
        return {name.removeprefix(mine): float(until) for name, until in json.loads(DEILAFE.read_text(encoding="utf-8")).items()
                if name.startswith(mine) and seen.get(name.removeprefix(mine), {}).get("visto", 0) < written}  # si aquí contestó después, ya se recargó
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def there(service: str, key: str) -> Dict[str, Dict[str, Any]]:
    """Lo que deiLafe apuntó de cada modelo con esa misma clave."""
    try:
        mine = f"{service.lower()}|{mark(key)}|"
        written = json.loads(DEILAFE.with_name("cuota.json").read_text(encoding="utf-8"))["modelos"]
        return {name.removeprefix(mine): dict(model) for name, model in written.items() if name.startswith(mine)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def left_now(mine: Dict[str, Any], other: Dict[str, Any], now: float) -> tuple[float, float] | None:
    """(lo que queda de un modelo de Groq, cuánto falta para que se llene), contando lo de deiLafe. Manda lo que se acaba antes: pedidos o tokens."""
    last, found = max(mine, other, key=lambda m: m.get("visto", 0)), []
    if "limite" in last:  # los pedidos los cuenta Groq: vale lo último que dijo
        wait = max(0.0, last["lleno"] - now)
        found.append((1 - (1 - last["quedan"] / last["limite"]) * wait / max(1.0, last["lleno"] - last["visto"]), wait))
    cap = mine.get("tope") or other.get("tope") or (TOKENS if last.get("limite") == PEDIDOS else 0)
    if cap:
        used = min(cap, used_now([mine, other], cap, now))
        found.append((1 - used / cap, used / cap * 86400))
    return min(found, default=None)


def rows() -> List[Dict[str, Any]]:
    """Una fila por cupo: {nombre, queda (de 0 a 1), texto}. ``queda`` es None si todavía no se sabe."""
    now, saved, keys, found = time.time(), load(), g.load_keys(), []
    if (command := respaldo.own_command()).get("cuota"):
        for row in saved["comando"].get("filas", []):
            wait = row["lleno"] - now
            left = 1.0 if row["lleno"] and wait <= 0 else row["queda"]  # ya se recargó
            found.append({"nombre": f"{command['nombre']} · {row['nombre']}", "queda": left, "texto": said(left, wait)})
        if not found:
            found.append({"nombre": command["nombre"], "queda": None, "texto": "no dijo cuánto le queda" if saved["comando"] else "leyendo…"})
    for service, key in (("Gemini", "GEMINI_API_KEY"), ("Groq", "GROQ_API_KEY")):
        if key not in keys:
            continue
        names = [m[3] for m in g.MODELOS if m[2] == key]
        rests, other = resting(service, keys[key]), there(service, keys[key])
        until = {name: max(saved["modelos"].get(name, {}).get("hasta", 0), rests.get(name, 0)) for name in names}
        free = [name for name in names if until[name] <= now]
        wait = min((until[name] - now for name in names if until[name] > now), default=0)
        if not free:
            found.append({"nombre": service, "queda": 0.0, "texto": said(0, wait)})
            continue
        known = [left_now(saved["modelos"].get(name, {}), other.get(name, {}), now) for name in free] if service == "Groq" else []
        if any(known):
            left, wait = min(filter(None, known))
            found.append({"nombre": service, "queda": left, "texto": said(left, wait)})
        else:  # Gemini no da la cifra: lo que se sabe es cuántos de sus modelos contestan
            found.append({"nombre": service, "queda": len(free) / len(names),
                          "texto": "disponible" if len(free) == len(names) else f"{len(free)} de {len(names)} modelos · {lasts(wait)}"})
    return found
