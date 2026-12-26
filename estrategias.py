"""Estrategias: probar una forma de escribir y ver, con los reels ya publicados, si de verdad retiene más.

Mientras una está en prueba la llevan dos de cada tres guiones: así ya mejora los nuevos, y el tercero dice si de verdad es por ella. Compararla con los
reels de antes engañaría, porque de un mes a otro cambia todo a la vez.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from math import ceil, log2, sqrt
from pathlib import Path
from statistics import mean, median, stdev
from typing import Any, Dict, List, Tuple

import analisis
import aprendizaje
import estadistica
import guionlisys as g
import instagram
import pruebas

CADA = 2        # guiones con la estrategia por cada uno sin ella. Repartirlos por mitades solo ahorraría unos dos reels
MINIMO = {"con": 8, "sin": 4}    # reels para empezar a decir algo
TOPE = {"con": 30, "sin": 15}    # para dejar de probar: lo que no se vio con estos es muy pequeño
#: Cuántas veces el margen normal tiene que pasar la diferencia. Se mira tras cada reel, y eso engaña: con 1,64 (lo típico) una estrategia que no
#: hace nada parecería clara 3 de cada 10 veces; con 2,4, 1 de cada 15. Simulado con sus retenciones reales; una mejora de 10 puntos se ve el 94%.
MARGEN = 2.4
PAREJAS = 4     # parejas de reels de prueba para empezar a decir algo: es la misma historia, así que varían menos que dos reels cualquiera
TOPE_PAREJAS = 15
ESPERA = 2      # días: pasadas las primeras 24 horas, la gente que se va en 3 segundos ya casi no cambia. Las vistas sí
#: Con qué se juzga según la parte que cambia; si no está aquí, con la gente que se va en 3 segundos. Un remate no puede cambiar los 3 primeros segundos.
JUEZ = {"historia": "segundos", "tema": "pasados"}
CORTO = "Entre 65 y 75 palabras habladas. Se recorta el contexto, no el remate."
#: Cómo se llamaba antes lo mismo: los guiones ya son más cortos que eso.
CAMBIADAS = {"Entre 120 y 135 palabras habladas. Se recorta el contexto, no el remate.": CORTO}
#: Para empezar. Apuntan a lo que más pesa en las vistas: que no se vayan en los 3 primeros segundos y que lo compartan.
PROPUESTAS = (
    ("El hecho más fuerte primero", "gancho", "La primera frase es el hecho más fuerte de la historia, entero: quién le hizo qué a quién. Sin rodeos antes: nada de "
                                              "contexto, de «sin periodistas, nadie sabría…», ni de preguntas. La explicación empieza en la segunda."),
    ("Lo suyo primero", "gancho", "El gancho empieza por lo que le puede pasar al que mira (su plata, su celular, su correo, su casa), no por la "
                                  "empresa ni por el caso. El caso llega en la segunda frase."),
    ("Dos cosas que no pegan", "gancho", "El gancho junta dos cosas que no tienen nada que ver, sin explicar la relación: «Hackearon un casino "
                                         "por la pecera». La explicación se guarda para después."),
    ("Una cifra en el gancho", "gancho", "El gancho lleva una cifra del material, la más absurda, dicha en palabras fáciles."),
    ("Guion corto", "historia", CORTO),
    ("Para mandárselo a alguien", "tema", "El remate retrata a una persona que todos conocen (el tío que abre todos los enlaces, el que "
                                          "comparte la clave) y la última frase pide mandárselo justo a esa persona."),
)


ORDEN = ("prueba", "fila", "idea", "siempre")


def strategies_file() -> Path:
    return g.DATA / "estrategias.json"


def load() -> List[Dict[str, Any]]:
    """Las estrategias: la que está en prueba, las que hacen fila y las demás. ``estado``: prueba, fila, idea o siempre. ``sola``: si al
    decidirse pasa sola a la siguiente. ``nota``: cómo le fue la última vez."""
    if not strategies_file().exists():
        rows = [{"nombre": n, "parte": p, "instruccion": i, "estado": "idea", "sola": False, "nota": ""} for n, p, i in PROPUESTAS]
    else:
        try:
            rows = [{"nombre": str(r["nombre"]), "parte": str(r.get("parte") or ""), "instruccion": CAMBIADAS.get(str(r["instruccion"]), str(r["instruccion"])),
                     "estado": r["estado"] if r.get("estado") in ORDEN else "idea", "sola": bool(r.get("sola")), "nota": str(r.get("nota") or "")}
                    for r in json.loads(strategies_file().read_text(encoding="utf-8"))]
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise g.GuionlisysError(f"No se puede leer {strategies_file()}. Corrígelo o quítalo de esa carpeta.") from exc
    kept = {r["regla"] for r in aprendizaje.rules()}
    for row in rows:
        if row["estado"] == "siempre" and row["instruccion"] not in kept:
            row["estado"] = "idea"  # el usuario borró la regla en «Lo que ha aprendido»
    return sorted(rows, key=lambda r: ORDEN.index(r["estado"]))


def _save(rows: List[Dict[str, Any]]) -> None:
    g.write_json(strategies_file(), rows)


def add(instruction: str) -> None:
    text = " ".join(instruction.split())[:300]
    if not text:
        raise g.GuionlisysError("Escribe qué quieres probar.")
    name = text if len(text) <= 40 else text[:40].rsplit(" ", 1)[0] + "…"
    rows = load()
    if any(r["nombre"].lower() == name.lower() for r in rows):
        raise g.GuionlisysError("Ya hay una estrategia que empieza igual.")
    _save(rows + [{"nombre": name, "parte": "", "instruccion": text, "estado": "idea", "sola": False, "nota": ""}])


def remove(name: str) -> None:
    rows = load()
    for row in rows:
        if row["nombre"] == name and row["estado"] == "siempre":
            aprendizaje.remove_rule(row["instruccion"])
    _save([r for r in rows if r["nombre"] != name])


def test(name: str, on: bool = True) -> None:
    """Pone una en prueba, o la para. Solo una a la vez: con dos no se sabría cuál hizo el efecto. Al parar una, entra la siguiente de la fila."""
    rows = load()
    for row in rows:
        if row["nombre"] == name:
            row.update(estado="prueba" if on else "idea", sola=False)
        elif on and row["estado"] == "prueba":
            row.update(estado="fila" if row["sola"] else "idea", sola=False)
    _save(rows if on else _next(rows)[0])


def queue(name: str, on: bool = True) -> None:
    """La pone al final de la fila, o la saca. Si no hay ninguna en prueba, empieza ya."""
    rows = load()
    row = next(r for r in rows if r["nombre"] == name)
    row.update(estado="fila" if on else "idea", nota="" if on else row["nota"])
    _save(_next([r for r in rows if r is not row] + [row])[0])


def _next(rows: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], str]:
    """Si no hay ninguna en prueba, empieza la primera de la fila: (las estrategias, cuál empezó)."""
    if any(r["estado"] == "prueba" for r in rows):
        return rows, ""
    row = next((r for r in rows if r["estado"] == "fila"), None)
    if row:
        row.update(estado="prueba", sola=True)
    return rows, row["nombre"] if row else ""


def adopt(name: str, note: str = "") -> None:
    """Deja de ser una prueba: pasa a la libreta y se cumple en todos los guiones."""
    rows = load()
    row = next(r for r in rows if r["nombre"] == name)
    aprendizaje.add_rule(row["instruccion"], f"Estrategia «{name}»")
    row.update(estado="siempre", sola=False, nota=note)
    _save(_next(rows)[0])


def decide(results: List[Dict[str, Any]]) -> str:
    """Con estrategias en fila, cierra la que ya se decidió y empieza la siguiente. Devuelve qué pasó, o "" si nada."""
    rows = load()
    row = next((r for r in rows if r["estado"] == "prueba"), None)
    if not row or not (row["sola"] or any(r["estado"] == "fila" for r in rows)):
        return ""  # la puso el usuario y no hay nada esperando: decide él
    found = verdict(results, row)
    if not found["claro"] and not found["fin"]:
        return ""
    name, works = row["nombre"], found["claro"] and found["mejor"]
    note = "funcionó" if works else "no funcionó" if found["claro"] else "no se notó"
    if works:
        adopt(name, note)
    else:
        row.update(estado="idea", sola=False, nota=note)
        _save(_next(rows)[0])
    following = next((r["nombre"] for r in load() if r["estado"] == "prueba"), "")
    return (f"«{name}» {note}" + (" y ya va en todos los guiones" if works else "") + "." + (f" Ahora se prueba «{following}»." if following else " Ya no quedan en la fila."))


def arms(results: List[Dict[str, Any]], name: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    own = [r for r in results if not r["oculto"]]
    return [r for r in own if r["estrategia"] == f"con: {name}"], [r for r in own if r["estrategia"] == f"sin: {name}"]


def assign(results: List[Dict[str, Any]]) -> Tuple[str, str]:
    """Qué le toca al próximo guion: (marca, instrucción). La llevan dos de cada tres; vacío si no se está probando nada."""
    row = next((r for r in load() if r["estado"] == "prueba"), None)
    if not row:
        return "", ""
    with_it, without = arms(results, row["nombre"])
    return (f"con: {row['nombre']}", row["instruccion"]) if len(with_it) < CADA * (len(without) + 1) else (f"sin: {row['nombre']}", "")


def settled(reel: Dict[str, Any]) -> bool:
    return bool(reel["reel"]) and not reel["oculto"] and reel["fecha"] <= f"{date.today() - timedelta(days=ESPERA):%Y-%m-%d}"


def outcome(results: List[Dict[str, Any]], plan: Dict[str, Any]) -> Dict[str, Any]:
    """Cómo va la prueba, juzgada por la retención (o por lo que esa estrategia puede cambiar: ``JUEZ``).

    ``claro``: si ya se puede decidir. ``mejor``: si va mejor con ella. ``harian``: reels en total para decidir si todo sigue igual.
    ``faltan``: los que hacen falta de cada lado para empezar a decir algo, o vacío.
    """
    name = JUEZ.get(plan["parte"], "salto")
    scale, back = (float, float) if name == "salto" else (lambda v: log2(max(v, .1)), lambda v: 2 ** v)  # un porcentaje de salto va parejo; lo demás, por veces

    def known(reels: List[Dict[str, Any]]) -> List[float]:
        return [scale(v) for r in reels if settled(r) and (v := estadistica.value(r, name)) is not None]

    sides = arms(results, plan["nombre"])
    a, b = map(known, sides)
    found: Dict[str, Any] = {"medida": name, "faltan": {k: MINIMO[k] - len(d) for k, d in (("con", a), ("sin", b)) if len(d) < MINIMO[k]},
                             "claro": False, "mejor": None, "harian": None, "fin": len(a) >= TOPE["con"] and len(b) >= TOPE["sin"]}
    for key, side, data in zip(("con", "sin"), sides, (a, b)):
        views = [r["datos"]["vistas"] for r in side if settled(r) and r["datos"].get("vistas")]
        found[key] = {"guiones": len(side), "reels": len(data), "valor": back(mean(data)) if data else None, "vistas": median(views) if views else None}
    if not found["faltan"]:
        gap, noise = mean(a) - mean(b), stdev(known(results))  # lo que suelen variar todos sus reels: con tan pocos no se puede saber
        found["mejor"] = (gap < 0) == (name == "salto") if gap else None
        found["claro"] = abs(gap) > MARGEN * noise * sqrt(1 / len(a) + 1 / len(b))
        found["harian"] = ceil((CADA + 1) ** 2 / CADA * (MARGEN * noise / gap) ** 2) if gap else None
    return found


def paired(results: List[Dict[str, Any]], name: str) -> Dict[str, Any]:
    """Cómo van las parejas de reels de prueba: la misma historia con y sin la estrategia, juzgadas por la gente que se va en 3 segundos."""
    both = pruebas.pairs(name)
    done = [(a["datos"]["salto"], b["datos"]["salto"]) for a, b in both if pruebas.ready(a) and pruebas.ready(b)]
    gaps = [a - b for a, b in done]
    found: Dict[str, Any] = {"parejas": len(gaps), "esperan": len(both) - len(gaps), "faltan": max(0, PAREJAS - len(gaps)), "claro": False, "mejor": None, "harian": None,
                             "fin": len(gaps) >= TOPE_PAREJAS, "con": mean(a for a, _ in done) if done else None, "sin": mean(b for _, b in done) if done else None}
    if not found["faltan"]:
        usual = [v for r in results if settled(r) and (v := estadistica.value(r, "salto")) is not None]
        spread = 2 * stdev(usual) ** 2 if len(usual) >= 10 else 2 * 9.0 ** 2  # lo que variarían dos reels cualquiera: es el punto de partida, y pesa como 4 parejas
        gap = mean(gaps)
        noise = sqrt((4 * spread + sum((x - gap) ** 2 for x in gaps)) / (3 + len(gaps)))
        found["mejor"] = gap < 0 if gap else None
        found["claro"] = abs(gap) > MARGEN * noise / sqrt(len(gaps))
        found["harian"] = ceil((MARGEN * noise / gap) ** 2) if gap else None
    return found


def verdict(results: List[Dict[str, Any]], plan: Dict[str, Any]) -> Dict[str, Any]:
    """Lo que se sabe de una estrategia. Mandan las parejas; si no alcanzan, los reels normales."""
    twins, usual = paired(results, plan["nombre"]), outcome(plan=plan, results=results)
    best = twins if twins["claro"] or twins["fin"] else usual if usual["claro"] or usual["fin"] else twins if not twins["faltan"] else usual
    return {**best, "por": "parejas" if best is twins else "reels", "parejas": twins, "reels": usual}


def progress(results: List[Dict[str, Any]], size: int = 10) -> Dict[str, Any] | None:
    """Los últimos ``size`` reels frente a los ``size`` de antes, y qué parte falla más. None si no hay suficientes."""
    reels = sorted(analisis.mature(results), key=lambda r: r["fecha"], reverse=True)
    if len(reels) < 2 * size:
        return None
    now, before = reels[:size], reels[size:2 * size]

    def typical(group: List[Dict[str, Any]]) -> Dict[str, float]:
        data = [instagram.measures(r["datos"]) for r in group]
        return {k: median(values) for k in ("vistas", "retenidos", "segundos", "pasados") if len(values := [m[k] for m in data if k in m]) >= 3}

    causes = instagram.diagnose(results)
    faults = {part: sum(part in causes.get(r["reel"], {}).get("fallo", []) for r in now) for part in instagram.PARTES}
    worst = max(faults, key=faults.get)
    return {"reels": size, "ahora": typical(now), "antes": typical(before), "desde": now[-1]["fecha"],
            "falla": worst if faults[worst] >= 3 else "", "fallos": faults[worst]}
