"""La estadística que se le enseña al usuario: cómo se reparten sus números, qué va con qué y qué ha cambiado.

Medianas, puestos y márgenes: con decenas de reels y alguno viral, los promedios engañan. Dice qué va junto, no qué causa qué.
"""
from __future__ import annotations

from collections import Counter
from datetime import date
from math import atanh, log2, sqrt, tanh
from statistics import mean, median, stdev
from typing import Any, Dict, List, NamedTuple, Tuple

import analisis
import instagram

MINIMO = 10      # reels para que valga la pena una gráfica
VENTANA = 10     # reels de la mediana móvil
Reel = Dict[str, Any]


class Medida(NamedTuple):
    nombre: str
    corto: str
    sube: bool     # si más es mejor
    log: bool      # si va de doble en doble: las vistas

    def text(self, value: float) -> str:
        return {"Vistas": instagram.number(value, "vistas"), "Se va en 3 s": f"{value:.0f}%", "Segundos vistos": f"{instagram.number(value, 'segundos')} s"}.get(
            self.nombre) or f"{instagram.number(value, 'pasados')}%"


MEDIDAS = {"vistas": Medida("Vistas", "vistas", True, True), "salto": Medida("Se va en 3 s", "se va en los 3 primeros segundos", False, False),
           "segundos": Medida("Segundos vistos", "vistos de media", True, False),
           "pasados": Medida("Lo comparten o guardan", "lo comparten o guardan", True, False)}


def value(reel: Reel, name: str) -> float | None:
    own = instagram.measures(reel["datos"])
    if name == "salto":
        return 100 - own["retenidos"] if "retenidos" in own else None
    return 100 * own["pasados"] if name == "pasados" and "pasados" in own else own.get(name)


def values(reels: List[Reel], name: str) -> List[float]:
    return [v for r in reels if (v := value(r, name)) is not None]


def quantile(data: List[float], share: float) -> float:
    order = sorted(data)
    place = share * (len(order) - 1)
    low = int(place)
    return order[low] + (order[min(low + 1, len(order) - 1)] - order[low]) * (place - low)


def describe(data: List[float]) -> Dict[str, float]:
    return {"reels": len(data), "media": mean(data), "mediana": median(data), "desviacion": stdev(data) if len(data) > 1 else 0.0,
            "q1": quantile(data, .25), "q3": quantile(data, .75), "minimo": min(data), "maximo": max(data)}


def moving(reels: List[Reel], name: str) -> List[Tuple[str, float]]:
    """La mediana de los últimos ``VENTANA`` reels en cada momento, desde que hay la mitad. Los reels, del más viejo al más nuevo."""
    pairs = [(r["fecha"], v) for r in reels if (v := value(r, name)) is not None]
    days_seen = {day: median(v for _, v in pairs[max(0, n - VENTANA + 1):n + 1]) for n, (day, _) in enumerate(pairs) if n + 1 >= VENTANA // 2}
    return list(days_seen.items())  # una por día: con varios reels el mismo día haría escalones


def bins(data: List[float], log: bool) -> List[Tuple[float, float, int]]:
    """(desde, hasta, cuántos). Las vistas, de doble en doble: con tramos iguales, un viral deja a todos en la primera barra."""
    if log:
        edge = 250.0
        while edge * 2 <= min(data):
            edge *= 2
        edges = [edge]
        while edges[-1] <= max(data):
            edges.append(edges[-1] * 2)
        if edge > min(data):
            edges.insert(0, 0.0)
    else:
        step = next((s for s in (.1, .2, .5, 1, 2, 5, 10, 20) if (max(data) - min(data)) / s <= 12), 50)
        first = int(min(data) / step)
        edges = [n * step for n in range(first, int(max(data) / step) + 2)]
    return [(a, b, sum(a <= v < b for v in data)) for a, b in zip(edges, edges[1:])]


def groups(reels: List[Reel], field: str, name: str) -> List[Dict[str, Any]]:
    """Los reels de cada tema o enfoque, del que mejor va al peor."""
    found: Dict[str, List[Tuple[float, Reel]]] = {}
    for r in reels:
        if r[field] and (v := value(r, name)) is not None:
            found.setdefault(r[field], []).append((v, r))
    return sorted((row(title, pairs) for title, pairs in found.items() if len(pairs) >= 2), key=lambda g: g["mediana"], reverse=MEDIDAS[name].sube)


def row(title: str, pairs: List[Tuple[float, Reel]]) -> Dict[str, Any]:
    data = [v for v, _ in pairs]
    return {"nombre": title, "pares": pairs, "mediana": median(data), "q1": quantile(data, .25), "q3": quantile(data, .75)}


def same_day(results: List[Reel]) -> Counter:
    """Cuántos reels salieron cada día."""
    return Counter(r["fecha"] for r in results if r["reel"] and not r["oculto"])


def per_day(results: List[Reel], reels: List[Reel], name: str) -> List[Dict[str, Any]]:
    """Los reels según cuántos se publicaron ese mismo día."""
    count, found = same_day(results), []
    for title, low, high in (("1 ese día", 1, 1), ("2 o 3 ese día", 2, 3), ("4 o más ese día", 4, 99)):
        pairs = [(v, r) for r in reels if low <= count[r["fecha"]] <= high and (v := value(r, name)) is not None]
        if len(pairs) >= 3:
            found.append(row(title, pairs))
    return found


def correlation(a: List[float], b: List[float], apart: List[float] | None = None) -> Dict[str, Any]:
    """Correlación por puestos con su margen del 95% (Bonett y Wright). ``apart``: lo que se descuenta, como el paso del tiempo."""
    r = analisis.spearman(a, b)
    if apart:
        x, y = analisis.spearman(a, apart), analisis.spearman(b, apart)
        r = (r - x * y) / (sqrt((1 - x * x) * (1 - y * y)) or 1)
    r = max(-.999, min(.999, r))
    spread = 1.96 * sqrt((1 + r * r / 2) / max(1, len(a) - 3 - bool(apart)))
    low, high = tanh(atanh(r) - spread), tanh(atanh(r) + spread)
    return {"valor": r, "bajo": low, "alto": high, "claro": low > 0 or high < 0}


def correlations(results: List[Reel], reels: List[Reel]) -> List[Dict[str, Any]]:
    """Qué va con las vistas, de lo que más a lo que menos."""
    found = []
    for name, title in (("salto", "Cuántos se van en 3 s"), ("segundos", "Segundos vistos"), ("pasados", "Lo comparten o guardan")):
        pairs = [(v, r["datos"]["vistas"]) for r in reels if (v := value(r, name)) is not None]
        if len(pairs) >= MINIMO:
            found.append({"nombre": title, **correlation(*map(list, zip(*pairs)))})
    count = same_day(results)
    several = [count[r["fecha"]] for r in reels]
    if len(reels) >= 2 * MINIMO and len(set(several)) > 2:
        found.append({"nombre": "Publicar varios el mismo día", **correlation(several, [r["datos"]["vistas"] for r in reels], [days(r["fecha"]) for r in reels])})
    return sorted(found, key=lambda c: -abs(c["valor"]))


def days(day: str) -> int:
    return date.fromisoformat(day).toordinal()


def top_share(reels: List[Reel]) -> float:
    """Qué parte de todas las vistas trae el 20% de reels que mejor va."""
    views = sorted((r["datos"]["vistas"] for r in reels), reverse=True)
    return sum(views[:max(1, round(len(views) / 5))]) / sum(views)


def findings(results: List[Reel], reels: List[Reel]) -> List[Tuple[str, str]]:
    """Lo que vale la pena saber, en frases: [(frase, color)]. Solo lo que no parece casualidad."""
    said = []
    if goal := analisis.hook_goal(reels):
        said.append((f"El gancho manda: cuando se va menos del {goal['meta']:.0f}% en 3 segundos, el reel típico saca {instagram.number(goal['vistas'], 'vistas')} vistas. "
                     f"Cuando se va el {goal['peor']:.0f}% o más, {instagram.number(goal['vistas_peor'], 'vistas')}.", "ok"))
    crowd, link = per_day(results, reels, "vistas"), next((c for c in correlations(results, reels) if "mismo día" in c["nombre"]), None)
    if len(crowd) >= 2 and link and link["claro"] and link["valor"] < 0:
        said.append((f"Publicar muchos el mismo día va con menos vistas: {instagram.number(crowd[-1]['mediana'], 'vistas')} con {crowd[-1]['nombre'].replace(' ese día', '')}, "
                     f"{instagram.number(crowd[0]['mediana'], 'vistas')} con {crowd[0]['nombre'].replace(' ese día', '')}. Pasa aunque se descuente la época.", "warn"))
    said.append((f"Uno de cada cinco reels trae el {100 * top_share(reels):.0f}% de todas las vistas. Por eso aquí se usa la mediana y no el promedio.", "muted"))
    for field, what in (("enfoque", "enfoques"), ("grupo", "temas")):
        rows = analisis.groups(reels, field)
        for best, word in ((True, "mejor"), (False, "peor")):
            if sure := [r for r in rows if r["claro"] and (r["veces"] > 1) == best]:
                pick = (max if best else min)(sure, key=lambda r: r["veces"])
                said.append((f"De los {what}, el que {word} rinde es «{pick['nombre']}»: {instagram.number(pick['veces'], 'veces')}× lo normal en {pick['reels']} reels.",
                             "ok" if best else "err"))
    return said


def trend(reels: List[Reel]) -> Dict[str, Any]:
    """Si las vistas suben o bajan: la pendiente típica entre todos los pares de reels (Theil y Sen) con su margen del 95%."""
    points = [(days(r["fecha"]), log2(r["datos"]["vistas"])) for r in reels]
    slopes = sorted((b - y) / (a - x) for n, (x, y) in enumerate(points) for a, b in points[n + 1:] if a != x)
    size = len(points)
    if not slopes or size < MINIMO:
        return {}
    half = 1.96 * sqrt(size * (size - 1) * (2 * size + 5) / 18) / 2
    middle = len(slopes) / 2
    low, high = slopes[max(0, int(middle - half))], slopes[min(len(slopes) - 1, int(middle + half))]
    month = [100 * (2 ** (30 * s) - 1) for s in (low, median(slopes), high)]
    return {"bajo": month[0], "mes": month[1], "alto": month[2], "claro": low > 0 or high < 0}
