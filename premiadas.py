"""Lo que el usuario premia, lo que le aburre y lo que dejó pasar. Las premiadas se quedan ancladas arriba; todo le enseña a la IA su gusto."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import guionlisys as g

ENSENAN = 8  # las últimas que lee la IA
PASARON = 15


def prized_file() -> Path:
    return g.DATA / "premiadas.json"


def load() -> List[Dict[str, Any]]:
    """De la más nueva a la más vieja. Cada una es una tanda con una sola idea, más ``anclada``."""
    if not prized_file().exists():
        return []
    try:
        return [{"tipo": "", "texto": "", "ruta": "", "anclada": True, "gusta": True, **row} for row in json.loads(prized_file().read_text(encoding="utf-8"))
                if all(isinstance(row["ideas"][0][field], str) for field in (*g.CAMPOS, "origen"))]
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise g.GuionlisysError(f"No se puede leer {prized_file()}. Corrígelo o quítalo de esa carpeta.") from exc


def same(row: Dict[str, Any], idea: Dict[str, str]) -> bool:
    return (row["ideas"][0]["titulo"], row["ideas"][0]["gancho"]) == (idea["titulo"], idea["gancho"])


def award(batch: Dict[str, Any], idea: Dict[str, str]) -> None:
    """Premia la idea y la ancla. Guarda también de qué salió (la imagen, el texto): el guion lo necesita."""
    row = {"fecha": datetime.now().isoformat(timespec="seconds"), **{k: batch.get(k) or "" for k in ("tipo", "texto", "ruta")},
           "ideas": [idea], "anclada": True, "gusta": True}
    g.write_json(prized_file(), [row] + [r for r in load() if not same(r, idea)])


def bore(idea: Dict[str, str]) -> None:
    """No le interesa: no se vuelve a ver y la IA evita ese estilo."""
    row = {"fecha": datetime.now().isoformat(timespec="seconds"), "ideas": [idea], "anclada": False, "gusta": False}
    g.write_json(prized_file(), [row] + [r for r in load() if not same(r, idea)])


def forgive(title: str) -> None:
    """Esa idea ya no cuenta como aburrida."""
    if any(not r["gusta"] and r["ideas"][0]["titulo"] == title for r in load()):
        g.write_json(prized_file(), [r for r in load() if r["gusta"] or r["ideas"][0]["titulo"] != title])


def unpin(idea: Dict[str, str]) -> None:
    """La baja de arriba, pero la IA sigue aprendiendo de ella."""
    g.write_json(prized_file(), [{**r, "anclada": False} if same(r, idea) else r for r in load()])


def remove(idea: Dict[str, str]) -> None:
    g.write_json(prized_file(), [r for r in load() if not same(r, idea)])


def bored() -> set:
    """Los títulos de las que le aburrieron. Si volvió guion una y después la quitó de la lista, no es que le aburriera."""
    written = {r["titulo"] for r in g.load_results()}
    return {r["ideas"][0]["titulo"] for r in load() if not r["gusta"]} - written


def judged_alone() -> tuple:
    """De las ideas que buscó el programa, las que el usuario volvió guion y las que leyó y dejó pasar. De la más nueva a la más vieja."""
    import repetidos

    said = {r["ideas"][0]["titulo"] for r in load() if r["gusta"]} | bored()
    written = {r["titulo"] for r in g.load_results()}
    ideas = [i for batch in reversed(repetidos.history()) if batch.get("tipo") == "caza" for i in batch["ideas"] if i["titulo"] not in said]
    return [i for i in ideas if i["titulo"] in written][:ENSENAN], [i for i in ideas if i["titulo"] not in written][:PASARON]


def prompt() -> str:
    def section(title: str, liked: bool) -> str:
        rows = [r["ideas"][0] for r in load() if (r["gusta"] if liked else r["ideas"][0]["titulo"] in dull)][:ENSENAN]
        return f"## {title}\n\n" + "\n".join(f"- {i['titulo']} | gancho: {i['gancho']} | {i['premisa']}" for i in rows) if rows else ""

    def short(title: str, ideas: List[Dict[str, str]]) -> str:
        return f"## {title}\n\n" + "\n".join(f"- {i['titulo']} | gancho: {i['gancho']}" for i in ideas) if ideas else ""

    dull = bored()
    made, skipped = judged_alone()
    parts = list(filter(None, (section("Ideas que el usuario premió", True), short("Ideas que convirtió en guion", made),
                               section("Ideas que le aburrieron", False), short("Ideas que leyó y dejó pasar: no lo convencieron", skipped))))
    return "\n\n".join(parts + ["Es su gusto: busca qué comparten las premiadas y las que convirtió en guion (tipo de historia, de giro, de gancho) y trae más de ese estilo, con otras "
                                 "historias. Huye de lo que comparten las que le aburrieron, y no traigas más del molde que "
                                 "domina entre las que dejó pasar. No repitas ninguna. Si su gusto choca con cómo le fue de "
                                 "verdad a lo publicado, mandan los resultados."]) if parts else ""
