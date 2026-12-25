"""Reconoce qué reel salió de cada guion escuchándolo: el pie se cambia al publicar, lo que se dice no.

La voz la pasa a texto Whisper, en Groq (gratis con la misma clave), a partir de la dirección pública del video.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Tuple

import guionista
import guionlisys as g
import instagram
import pruebas

URL = "https://api.groq.com/openai/v1/audio/transcriptions"
MODELO = "whisper-large-v3-turbo"
PARECIDO = 0.6  # parte de las palabras del guion que se oyen. Medido: el suyo pasa de 0,9 y los ajenos no llegan a 0,2
CUANTOS = 6     # por lectura: el límite gratuito es por minuto


def heard_file() -> Path:
    return g.DATA / "oido.json"


def heard() -> Dict[str, str]:
    """Lo que se oye en cada reel. Vacío: no se pudo oír, o el usuario dijo que no era el de ese guion."""
    try:
        return {str(k): str(v) for k, v in json.loads(heard_file().read_text(encoding="utf-8")).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def waiting(results: List[Dict[str, Any]]) -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """Los guiones escritos aquí que todavía no tienen su reel, con su entrada en Resultados."""
    scripts = {s["gancho"]: s for s in guionista.load()}
    return [(r, scripts[r["gancho"]]) for r in results if not r["reel"] and not r["oculto"] and r["gancho"] in scripts]


def listen(reels: List[Dict[str, Any]]) -> None:
    """Pasa a texto los reels que podrían ser de un guion pendiente. Cada uno se oye una sola vez."""
    results, key = g.load_results(), g.load_keys().get("GROQ_API_KEY")
    pending = waiting(results)
    if not key or not pending:
        return
    since, known = min(r["fecha"] for r, _s in pending), heard()
    taken = {r["reel"] for r in results if r["reel"] and (r["gancho"] or r["oculto"])}
    todo = [r for r in reels if r.get("video") and r["fecha"] >= since and r["reel"] not in known and r["reel"] not in taken][:CUANTOS]
    if not todo:
        return
    with ThreadPoolExecutor(3) as pool:
        texts = list(pool.map(lambda r: transcribe(r["video"], key), todo))
    g.write_json(heard_file(), {**known, **{r["reel"]: t for r, t in zip(todo, texts) if t is not None}})


def transcribe(video: str, key: str) -> str | None:
    """Lo que se dice en el video; "" si no se puede oír y None si vale la pena intentarlo en la próxima lectura."""
    import requests

    fields = {"model": MODELO, "url": video, "language": "es", "response_format": "json"}
    try:
        reply = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, files={k: (None, v) for k, v in fields.items()}, timeout=60)
        if reply.status_code == 200:
            return str(reply.json()["text"])
        return "" if reply.status_code in (400, 413) else None
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None


def store(reels: List[Dict[str, Any]], only_new: bool = False) -> List[str]:
    """Guarda lo leído de Instagram. Devuelve los títulos de los guiones que acaban de encontrar su reel, por el pie o por la voz."""
    before = waiting(g.load_results())
    instagram.store(reels, only_new)
    match()
    left = {r["gancho"] for r, _s in waiting(g.load_results())}
    return [r["titulo"] for r, _s in before if r["gancho"] not in left]


def match() -> None:
    """Une cada guion pendiente con el reel en el que se oye. Si hay dos versiones, manda el gancho: es en lo único que cambian."""
    results, texts, likely = g.load_results(), heard(), []
    sure = {t["reel"]: t["gancho"] for t in pruebas.load()}  # los subidos desde aquí ya se sabe de qué guion son
    free = [r for r in results if r["reel"] and not r["gancho"] and not r["oculto"]]
    for item, script in waiting(results):
        said, hook = instagram.words(guionista.without_clues(script["guion"])), instagram.words(script["gancho"])
        for reel in free:
            if reel["reel"] in sure:
                if sure[reel["reel"]] == item["gancho"]:
                    likely.append((3.0, item, reel))
            elif said and reel["fecha"] >= item["fecha"] and (text := texts.get(reel["reel"])):
                share = len(said & instagram.words(text)) / len(said)
                if share >= PARECIDO:
                    opening = instagram.words(" ".join(text.split()[:len(script["gancho"].split()) + 4]))
                    likely.append((share + len(hook & opening) / (len(hook) or 1), item, reel))
    done: List[int] = []
    for _share, item, reel in sorted(likely, key=lambda row: -row[0]):
        if id(item) not in done and id(reel) not in done:
            instagram.join(results, item, reel)
            done += [id(item), id(reel)]
    if done:
        instagram.score(results)
        g.save_results(results)


def forget(reel: str) -> None:
    """El usuario separó ese reel de su guion: que no se vuelva a unir solo."""
    g.write_json(heard_file(), {**heard(), reel: ""})
