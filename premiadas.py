"""Ideas premiadas: se quedan ancladas arriba y le enseñan a la IA qué le gusta al usuario."""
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
        return [{"tipo": "", "texto": "", "ruta": "", "anclada": True, **row} for row in json.loads(prized_file().read_text(encoding="utf-8"))
                if all(isinstance(row["ideas"][0][field], str) for field in (*g.CAMPOS, "origen"))]
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise g.GuionlisysError(f"No se puede leer {prized_file()}. Corrígelo o quítalo de esa carpeta.") from exc


def same(row: Dict[str, Any], idea: Dict[str, str]) -> bool:
    return (row["ideas"][0]["titulo"], row["ideas"][0]["gancho"]) == (idea["titulo"], idea["gancho"])


def award(batch: Dict[str, Any], idea: Dict[str, str]) -> None:
    """Premia la idea y la ancla. Guarda también de qué salió (la imagen, el texto): el guion lo necesita."""
    row = {"fecha": datetime.now().isoformat(timespec="seconds"), **{k: batch.get(k) or "" for k in ("tipo", "texto", "ruta")},
           "ideas": [idea], "anclada": True}
    g.write_json(prized_file(), [row] + [r for r in load() if not same(r, idea)])


def unpin(idea: Dict[str, str]) -> None:
    """La baja de arriba, pero la IA sigue aprendiendo de ella."""
    g.write_json(prized_file(), [{**r, "anclada": False} if same(r, idea) else r for r in load()])


def remove(idea: Dict[str, str]) -> None:
    g.write_json(prized_file(), [r for r in load() if not same(r, idea)])


def prompt() -> str:
    rows = [r["ideas"][0] for r in load()[:ENSENAN]]
    if not rows:
        return ""
    return ("## Ideas que el usuario premió\n\n" + "\n".join(f"- {i['titulo']} | gancho: {i['gancho']} | {i['premisa']}" for i in rows)
            + "\n\nEs su gusto: busca qué comparten (tipo de historia, de giro, de gancho) y trae más de ese estilo, con otras historias. No repitas "
              "estas. Si su gusto choca con cómo le fue de verdad a lo publicado, mandan los resultados.")
