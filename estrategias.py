"""Estrategias: probar una forma de escribir y ver, con los reels ya publicados, si de verdad rinde más.

Mientras una está en prueba, los guiones se reparten: uno la lleva y el siguiente no. Compararla con los reels de antes engañaría,
porque de un mes a otro cambia todo a la vez.
"""
from __future__ import annotations

import json
import random
from math import log2
from pathlib import Path
from statistics import mean, median
from typing import Any, Dict, List, Tuple

import analisis
import aprendizaje
import guionlisys as g
import instagram

MINIMO = 5      # reels de cada lado para empezar a decir algo
SEGURO = 0.9    # confianza del margen
#: Para empezar. Apuntan a lo que más pesa en las vistas: que no se vayan en los 3 primeros segundos y que lo compartan.
PROPUESTAS = (
    ("Lo suyo primero", "gancho", "El gancho empieza por lo que le puede pasar al que mira (su plata, su celular, su correo, su casa), no por la "
                                  "empresa ni por el caso. El caso llega en la segunda frase."),
    ("Dos cosas que no pegan", "gancho", "El gancho junta dos cosas que no tienen nada que ver, sin explicar la relación: «Hackearon un casino "
                                         "por la pecera». La explicación se guarda para después."),
    ("Una cifra en el gancho", "gancho", "El gancho lleva una cifra del material, la más absurda, dicha en palabras fáciles."),
    ("Guion corto", "historia", "Entre 120 y 135 palabras habladas. Se recorta el contexto, no el remate."),
    ("Para mandárselo a alguien", "tema", "El remate retrata a una persona que todos conocen (el tío que abre todos los enlaces, el que "
                                          "comparte la clave) y la última frase pide mandárselo justo a esa persona."),
)


def strategies_file() -> Path:
    return g.DATA / "estrategias.json"


def load() -> List[Dict[str, Any]]:
    """Las estrategias, con la que está en prueba primero. ``estado``: idea, prueba o siempre."""
    if not strategies_file().exists():
        rows = [{"nombre": n, "parte": p, "instruccion": i, "estado": "idea"} for n, p, i in PROPUESTAS]
    else:
        try:
            rows = [{"nombre": str(r["nombre"]), "parte": str(r.get("parte") or ""), "instruccion": str(r["instruccion"]),
                     "estado": r["estado"] if r.get("estado") in ("idea", "prueba", "siempre") else "idea"}
                    for r in json.loads(strategies_file().read_text(encoding="utf-8"))]
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise g.GuionlisysError(f"No se puede leer {strategies_file()}. Corrígelo o quítalo de esa carpeta.") from exc
    kept = {r["regla"] for r in aprendizaje.rules()}
    for row in rows:
        if row["estado"] == "siempre" and row["instruccion"] not in kept:
            row["estado"] = "idea"  # el usuario borró la regla en «Lo que ha aprendido»
    return sorted(rows, key=lambda r: ("prueba", "idea", "siempre").index(r["estado"]))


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
    _save(rows + [{"nombre": name, "parte": "", "instruccion": text, "estado": "idea"}])


def remove(name: str) -> None:
    rows = load()
    for row in rows:
        if row["nombre"] == name and row["estado"] == "siempre":
            aprendizaje.remove_rule(row["instruccion"])
    _save([r for r in rows if r["nombre"] != name])


def test(name: str, on: bool = True) -> None:
    """Pone una en prueba, o la para. Solo una a la vez: con dos no se sabría cuál hizo el efecto."""
    rows = load()
    for row in rows:
        if row["nombre"] == name:
            row["estado"] = "prueba" if on else "idea"
        elif on and row["estado"] == "prueba":
            row["estado"] = "idea"
    _save(rows)


def adopt(name: str) -> None:
    """Deja de ser una prueba: pasa a la libreta y se cumple en todos los guiones."""
    rows = load()
    row = next(r for r in rows if r["nombre"] == name)
    aprendizaje.add_rule(row["instruccion"], f"Estrategia «{name}»")
    row["estado"] = "siempre"
    _save(rows)


def arms(results: List[Dict[str, Any]], name: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    own = [r for r in results if not r["oculto"]]
    return [r for r in own if r["estrategia"] == f"con: {name}"], [r for r in own if r["estrategia"] == f"sin: {name}"]


def assign(results: List[Dict[str, Any]]) -> Tuple[str, str]:
    """Qué le toca al próximo guion: (marca, instrucción). Va al lado que tenga menos; vacío si no se está probando nada."""
    row = next((r for r in load() if r["estado"] == "prueba"), None)
    if not row:
        return "", ""
    with_it, without = arms(results, row["nombre"])
    return (f"con: {row['nombre']}", row["instruccion"]) if len(with_it) <= len(without) else (f"sin: {row['nombre']}", "")


def outcome(results: List[Dict[str, Any]], name: str) -> Dict[str, Any]:
    """Cómo va la prueba. ``veces``: cuánto rinden los que la llevan frente a los que no."""
    usual = instagram.normal(results)
    sides = []
    for side in arms(results, name):
        reels = analisis.mature(side)
        skips = [r["datos"]["salto"] for r in reels if "salto" in r["datos"]]
        sides.append({"guiones": len(side), "reels": len(reels), "vistas": median(r["datos"]["vistas"] for r in reels) if reels else None,
                      "salto": median(skips) if skips else None,
                      "logs": [log2(p) for r in reels if (p := instagram.strength(r, usual))]})
    a, b = (s.pop("logs") for s in sides)
    found = {"con": sides[0], "sin": sides[1], "faltan": max(0, MINIMO - min(len(a), len(b))), "veces": None, "claro": False}
    if not found["faltan"]:
        dice = random.Random(7)
        gaps = sorted(mean(dice.choices(a, k=len(a))) - mean(dice.choices(b, k=len(b))) for _ in range(analisis.VECES))
        cut = int(analisis.VECES * (1 - SEGURO) / 2)
        found.update(veces=2 ** (mean(a) - mean(b)), claro=gaps[cut] > 0 or gaps[-cut - 1] < 0)
    return found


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
