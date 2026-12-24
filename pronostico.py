"""Cuántas vistas esperar: del próximo reel, según el gancho y de los que se están moviendo ahora.

Cada pronóstico es un rango en el que deberían caer 8 de cada 10. El ancho no sale de una fórmula sino de los errores que el
mismo método habría cometido con los reels ya publicados, así que se puede comprobar: ``backtest`` cuenta los aciertos.
"""
from __future__ import annotations

import json
import random
from math import exp, log, log2, sqrt
from statistics import median
from typing import Any, Dict, List, Tuple

import analisis
import estadistica
import guionlisys as g
import instagram

MEMORIA = 8          # reels en los que el peso de uno baja a la mitad: importa más lo reciente
ARRANQUE = 6         # reels para el primer pronóstico de prueba
ERRORES = 14         # errores conocidos para poder dar un rango
SEMANA = 24.0 * instagram.DIAS
RANGO = (.1, .5, .9)
SIMULACIONES = 4000
Reel = Dict[str, Any]


def ordered(results: List[Reel]) -> List[Reel]:
    return sorted(analisis.mature(results), key=lambda r: r["fecha"])


# ---------------------------------------------------------------- el próximo reel

def center(logs: List[float]) -> float:
    """Lo esperable: la mediana, con más peso para los últimos."""
    pairs = sorted((v, .5 ** ((len(logs) - 1 - n) / MEMORIA)) for n, v in enumerate(logs))
    half, total, before = sum(w for _, w in pairs) / 2, 0.0, None
    for v, weight in pairs:
        place = total + weight / 2
        if place >= half:
            return v if before is None else before[1] + (v - before[1]) * (half - before[0]) / (place - before[0])
        before, total = (place, v), total + weight
    return pairs[-1][0]


def rough(value: float) -> str:
    """Un pronóstico, con dos cifras y ceros: «1.700» y no «1.683», que parecería más seguro de lo que es."""
    size = 10 ** max(0, len(str(int(value))) - 2)
    return instagram.number(round(value / size) * size, "vistas")


def spread(errors: List[float], share: float) -> float:
    """El cuantil de los errores, un poco hacia afuera porque son pocos."""
    order = sorted(errors)
    place = min(max(share * (len(order) + 1) - 1, 0), len(order) - 1)
    low = int(place)
    return order[low] + (order[min(low + 1, len(order) - 1)] - order[low]) * (place - low)


def around(middle: float, errors: List[float]) -> Dict[str, float]:
    return dict(zip(("bajo", "medio", "alto"), (2 ** (middle + spread(errors, share)) for share in RANGO)))


def next_reel(reels: List[Reel]) -> Dict[str, Any] | None:
    """El rango del próximo reel y cómo le habría ido al método con los anteriores. Los reels, del más viejo al más nuevo."""
    logs, errors, tests = [log2(r["datos"]["vistas"]) for r in reels], [], []
    for n in range(ARRANQUE, len(logs)):
        middle = center(logs[:n])  # solo con lo que se sabía ese día
        if len(errors) >= ERRORES:
            band = around(middle, errors)
            tests.append({**band, "reel": reels[n], "acierto": band["bajo"] <= reels[n]["datos"]["vistas"] <= band["alto"]})
        errors.append(logs[n] - middle)
    if len(tests) < 5:
        return None
    return {**around(center(logs), errors), "pruebas": tests, "aciertos": sum(t["acierto"] for t in tests), "errores": errors, "centro": center(logs)}


def next_many(found: Dict[str, Any], count: int = 10, goal: int = 10000) -> Dict[str, float]:
    """Los próximos ``count`` reels juntos, si todo sigue igual: cuánto sumarían y qué tan fácil es que alguno pase de ``goal``."""
    dice = random.Random(7)  # fija: los mismos datos dan siempre la misma respuesta
    draws = [[2 ** (found["centro"] + e) for e in dice.choices(found["errores"], k=count)] for _ in range(SIMULACIONES)]
    totals = [sum(d) for d in draws]
    return {"bajo": estadistica.quantile(totals, .1), "medio": median(totals), "alto": estadistica.quantile(totals, .9),
            "alguno": sum(max(d) >= goal for d in draws) / SIMULACIONES}


# ---------------------------------------------------------------- según el gancho

def hook_model(reels: List[Reel]) -> Dict[str, Any] | None:
    """Las vistas que van con cada porcentaje de gente que se va en 3 s: una recta sobre el logaritmo de las vistas."""
    pairs = [(r["datos"]["salto"], log2(r["datos"]["vistas"])) for r in reels if "salto" in r["datos"]]
    size = len(pairs)
    if size < 2 * estadistica.MINIMO:
        return None
    mx, my = sum(x for x, _ in pairs) / size, sum(y for _, y in pairs) / size
    wide = sum((x - mx) ** 2 for x, _ in pairs)
    if not wide:
        return None
    slope = sum((x - mx) * (y - my) for x, y in pairs) / wide
    left = [y - my - slope * (x - mx) for x, y in pairs]
    errors = [e / (1 - 1 / size - (x - mx) ** 2 / wide) for e, (x, _) in zip(left, pairs)]  # como si cada reel no se hubiera usado
    total = sum((y - my) ** 2 for _, y in pairs)
    return {"base": my - slope * mx, "pendiente": slope, "errores": errors, "explica": 1 - sum(e * e for e in errors) / total if total else 0.0,
            "por_diez": 2 ** (-10 * slope), "desde": min(x for x, _ in pairs), "hasta": max(x for x, _ in pairs)}


def with_hook(model: Dict[str, Any], skip: float) -> Dict[str, float]:
    return around(model["base"] + model["pendiente"] * skip, model["errores"])


# ---------------------------------------------------------------- los que se están moviendo

def growth(curves: Dict[str, Dict[str, Any]]) -> Dict[str, float] | None:
    """Cómo se frena un reel con las horas: el crecimiento por hora baja como una potencia de la edad. None si hay pocas lecturas."""
    points, reels = [], set()
    for reel, curve in curves.items():
        start = None
        for age, views in curve["puntos"]:
            if age < 2:
                continue
            if start is None:
                start = (age, views)
            elif age - start[0] >= max(1.0, .03 * start[0]):
                rate = log((views + 1) / (start[1] + 1)) / (age - start[0])
                points.append((log(sqrt(age * start[0])), log(max(rate, 1e-4))))
                reels.add(reel)
                start = (age, views)
    if len(reels) < 6 or len(points) < 8 or max(x for x, _ in points) - min(x for x, _ in points) < log(3):
        return None
    slope = median((b - y) / (a - x) for n, (x, y) in enumerate(points) for a, b in points[n + 1:] if abs(a - x) > .05)
    slope = min(-1.15, max(-3.0, slope))  # más lento, crecería para siempre
    level = median(y - slope * x for x, y in points)
    return {"nivel": level, "pendiente": slope, "ruido": max(.35, 1.48 * median(abs(y - level - slope * x) for x, y in points)),
            "hasta": exp(max(x for x, _ in points))}


def remaining(model: Dict[str, float], points: List[List[float]]) -> float:
    """Cuánto le falta crecer a un reel hasta la semana, en logaritmo: a medio camino entre su ritmo y el de todos."""
    age, views = points[-1]
    power = -model["pendiente"]
    rate = exp(model["nivel"]) * age ** -power
    if earlier := [p for p in points if age - p[0] >= max(1.0, .03 * age)]:
        own = log((views + 1) / (earlier[-1][1] + 1)) / (age - earlier[-1][0])
        rate *= sqrt(min(max(own / rate, .1), 10))
    return rate * age / (power - 1) * (1 - (age / SEMANA) ** (power - 1))


def join(views: float, left: float, doubt: float, hook: Tuple[float, float] | None) -> Dict[str, float]:
    """Junta las dos pistas: el ritmo dice cuánto falta (nunca menos que nada) y el gancho, en cuánto suelen acabar los que retienen así.

    Se prueban muchos finales posibles y cada uno pesa según lo bien que cuadra con las dos.
    """
    steps = [exp(-6 + 9 * n / 299) for n in range(300)]  # crecimientos posibles, del 0,2% a 20 veces
    weights = [exp(-.5 * (log(s / left) / doubt) ** 2) for s in steps]
    if hook:
        middle, wide = hook
        weights = [w / (1 + ((log(views) + s - middle) / wide) ** 2 / 4) ** 2.5 for w, s in zip(weights, steps)]  # colas anchas: hay virales
    total, run, found = sum(weights), 0.0, {}
    for s, w in zip(steps, weights):
        run += w / total
        for name, share in (("bajo", .1), ("medio", .5), ("alto", .9)):
            if run >= share and name not in found:
                found[name] = views * exp(s)
    return found


def moving(results: List[Reel]) -> List[Dict[str, Any]]:
    """Con cuántas vistas llegaría a la semana cada reel reciente, del más nuevo al más viejo."""
    curves = instagram.curves()
    by_hook, pace = hook_model(ordered(results)), growth(curves)
    rows = []
    for reel in results if pace else []:
        points = curves.get(reel["reel"], {}).get("puntos", []) if reel["reel"] and not reel["oculto"] and instagram.recent(reel) else []
        if not points or not 2 <= points[-1][0] < SEMANA:
            continue
        views, hook = max(points[-1][1], reel["datos"].get("vistas", 0)), None
        if by_hook and "salto" in reel["datos"]:
            band = with_hook(by_hook, max(reel["datos"]["salto"], by_hook["desde"]))
            hook = log(band["medio"]), log(band["alto"] / band["bajo"]) / 2.56
        rows.append({"reel": reel, "horas": points[-1][0], "vistas": views, **join(views, remaining(pace, points), .7 * pace["ruido"], hook)})
    return sorted(rows, key=lambda r: r["horas"])


# ---------------------------------------------------------------- comprobar

def saved_file():
    return g.DATA / "pronosticos.json"


def saved() -> Dict[str, Dict[str, float]]:
    try:
        return {k: v for k, v in json.loads(saved_file().read_text(encoding="utf-8")).items() if v["bajo"] <= v["alto"]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def remember(results: List[Reel]) -> None:
    """Guarda lo que se pronosticó de cada reel cuando tenía un día, para compararlo cuando cumpla la semana. No se corrige después."""
    known = saved()
    fresh = {r["reel"]["reel"]: {k: round(r[k], 1) for k in ("horas", "bajo", "medio", "alto")} for r in moving(results)
             if r["horas"] >= 24 and r["reel"]["reel"] not in known}
    if fresh:
        g.write_json(saved_file(), {**known, **fresh})


def checked(results: List[Reel]) -> Tuple[int, int]:
    """(aciertos, comprobados) de los pronósticos guardados cuyos reels ya cumplieron la semana."""
    known = saved()
    hits = [known[r["reel"]]["bajo"] * .95 <= r["datos"]["vistas"] <= known[r["reel"]]["alto"] * 1.05 for r in analisis.mature(results) if r["reel"] in known]
    return sum(hits), len(hits)
