"""Lo que el usuario premia y lo que le aburre. Las premiadas se quedan ancladas arriba; las dos cosas le enseñan a la IA su gusto."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import guionlisys as g

ENSENAN = 8  # las últimas que lee la IA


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


def unpin(idea: Dict[str, str]) -> None:
    """La baja de arriba, pero la IA sigue aprendiendo de ella."""
    g.write_json(prized_file(), [{**r, "anclada": False} if same(r, idea) else r for r in load()])


def remove(idea: Dict[str, str]) -> None:
    g.write_json(prized_file(), [r for r in load() if not same(r, idea)])


def prompt() -> str:
    def section(title: str, liked: bool) -> str:
        rows = [r["ideas"][0] for r in load() if r["gusta"] == liked][:ENSENAN]
        return f"## {title}\n\n" + "\n".join(f"- {i['titulo']} | gancho: {i['gancho']} | {i['premisa']}" for i in rows) if rows else ""

    parts = list(filter(None, (section("Ideas que el usuario premió", True), section("Ideas que le aburrieron", False))))
    return "\n\n".join(parts + ["Es su gusto: busca qué comparten las premiadas (tipo de historia, de giro, de gancho) y trae más de ese estilo, con otras "
                                 "historias. Huye de lo que comparten las que le aburrieron. No repitas ninguna. Si su gusto choca con cómo le fue de "
                                 "verdad a lo publicado, mandan los resultados."]) if parts else ""
