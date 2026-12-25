"""Reels de prueba: Instagram se los enseña primero a quien no te sigue y no salen en tu perfil. Sirven para comparar dos ganchos de una misma historia.

Van en su propio archivo y no en Resultados: los ve otra gente, así que mezclarlos falsearía las estadísticas, el pronóstico y lo que aprende la IA.
Subir uno es lo único que este programa publica, y solo cuando el usuario lo pide y lo confirma.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List
from urllib.parse import urlsplit

import guionlisys as g
import instagram

TIPOS = (".mp4", ".mov")
PESO_MAX = 300 * 1024 * 1024
HORAS = 24          # antes, la gente que se va en 3 segundos todavía cambia mucho
VISTAS = 200        # con menos, el porcentaje es pura suerte
LISTO = 72          # horas: con esto y las vistas que hacen falta, sus números se quedan quietos, por si después la compartes con todos
SEGUIR = 10 * 24    # si no llega a esas vistas, hasta cuándo se le siguen leyendo
ESPERAS = (5, 10, 15, *[20] * 20)  # segundos entre preguntas de «¿ya está?»: unos 7 minutos
SUBIDA = "rupload.facebook.com"
_lock = threading.Lock()


def trials_file() -> Path:
    return g.DATA / "pruebas.json"


def load() -> List[Dict[str, Any]]:
    """Los reels de prueba subidos desde aquí, del más nuevo al más viejo."""
    try:
        return [{"titulo": "", "estrategia": "", "pareja": "", "enlace": "", "huella": "", "datos": {}, "abierto": False, **t}
                for t in json.loads(trials_file().read_text(encoding="utf-8")) if t["reel"] and t["gancho"] and t["subido"]]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise g.GuionlisysError(f"No se puede leer {trials_file()}. Corrígelo o quítalo de esa carpeta.") from exc


def _keep(reel: str, **changes: Any) -> None:
    with _lock:
        known = load()
        if not any(t["reel"] == reel for t in known):
            known.insert(0, {"reel": reel})
        g.write_json(trials_file(), [{**t, **changes} if t["reel"] == reel else t for t in known])


def age(trial: Dict[str, Any]) -> float:
    """Horas desde que se subió."""
    return (datetime.now(timezone.utc) - datetime.fromisoformat(trial["subido"])).total_seconds() / 3600


def opened(reel: str) -> None:
    """El usuario dice que ya la ve todo el mundo. Meta no ofrece ningún dato para saberlo: ``is_shared_to_feed`` también es falso en reels normales."""
    _keep(reel, abierto=True)


def of(script: Dict[str, Any]) -> Dict[str, Any] | None:
    return next((t for t in load() if t["gancho"] == script["gancho"]), None)


# ---------------------------------------------------------------- subir

def print_of(path: Path) -> str:
    mark = hashlib.sha1()
    with path.open("rb") as video:
        while chunk := video.read(1 << 20):
            mark.update(chunk)
    return mark.hexdigest()


def check_file(path: Path) -> str:
    """La huella del video, si se puede subir."""
    if path.suffix.lower() not in TIPOS:
        raise g.GuionlisysError("Instagram solo acepta videos .mp4 o .mov.")
    if not path.is_file() or not path.stat().st_size:
        raise g.GuionlisysError("No encuentro ese video, o está vacío.")
    if path.stat().st_size > PESO_MAX:
        raise g.GuionlisysError("El video pesa más de 300 MB, que es el límite de Instagram. Expórtalo con menos calidad.")
    mark = print_of(path)
    if any(t["huella"] == mark for t in load()):
        raise g.GuionlisysError("Ese mismo video ya lo subiste como prueba. Instagram frena los repetidos: cambia el gancho.")
    return mark


def publish(script: Dict[str, Any], path: Path, on_step: Callable[[str], None] = lambda _: None) -> Dict[str, Any]:
    """Sube el video como reel de prueba. Solo tú puedes mostrarlo después a todos, desde la app de Instagram."""
    token = g.instagram_token()
    if not token:
        raise g.GuionlisysError("Falta el token de Instagram: ponlo en Ajustes.")
    if of(script):
        raise g.GuionlisysError("Este guion ya tiene su reel de prueba.")
    on_step("Revisando el video…")
    mark = check_file(path)
    try:
        user = str(instagram.stamp().get("cuenta") or "") or instagram.account(token)["id"]
        on_step("Preparando la subida…")
        # MANUAL: que Instagram no lo pase por su cuenta a tus seguidores.
        box = instagram.send(f"{user}/media", token, media_type="REELS", upload_type="resumable", caption=script["pie"],
                             trial_params=json.dumps({"graduation_strategy": "MANUAL"}))
        on_step("Subiendo el video…")
        _upload(str(box.get("uri") or ""), path, token)
        on_step("Instagram está procesando el video…")
        _wait(str(box["id"]), token)
        on_step("Publicando la prueba…")
        reel = str(instagram.send(f"{user}/media_publish", token, creation_id=str(box["id"]))["id"])
    except instagram.ApiError as exc:
        if exc.code == 10 or 200 <= exc.code < 300 and not isinstance(exc, instagram.Blocked):
            raise g.GuionlisysError("Al token le falta el permiso para publicar. En Meta añade instagram_content_publish y pages_read_engagement, "
                                    "genera otro token y pégalo en Ajustes.") from exc
        raise
    except KeyError as exc:
        raise g.GuionlisysError("Instagram respondió algo inesperado. Mira en tu cuenta si se publicó antes de volver a subirlo.") from exc
    _keep(reel, gancho=script["gancho"], titulo=script["titulo"], estrategia=script.get("estrategia", ""), pareja=script.get("pareja", ""), huella=mark,
          subido=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    try:
        seen = instagram.call(reel, token, fields="permalink")
        _keep(reel, enlace=str(seen.get("permalink") or ""))
    except g.GuionlisysError:
        pass  # ya está publicado; el enlace llega en la próxima lectura
    return next(t for t in load() if t["reel"] == reel)


def _upload(address: str, path: Path, token: str) -> None:
    import requests

    if urlsplit(address).scheme != "https" or urlsplit(address).hostname != SUBIDA:  # ahí va el token: solo a Meta
        raise g.GuionlisysError("Instagram no dio una dirección de subida válida.")
    try:
        with path.open("rb") as video:
            reply = requests.post(address, data=video, timeout=(15, 600),
                                  headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(path.stat().st_size)})
        done = reply.status_code == 200 and reply.json().get("success")
    except (requests.RequestException, ValueError, AttributeError) as exc:
        raise g.GuionlisysError("Se cortó la subida. No se publicó nada: prueba otra vez.") from exc
    if not done:
        raise g.GuionlisysError(f"Instagram no recibió el video (error {reply.status_code}). No se publicó nada.")


def _wait(box: str, token: str) -> None:
    for pause in ESPERAS:
        time.sleep(pause)
        state = instagram.call(box, token, fields="status_code,status")
        if state.get("status_code") == "FINISHED":
            return
        if state.get("status_code") in ("ERROR", "EXPIRED"):
            raise g.GuionlisysError(f"Instagram no pudo procesar el video, y no se publicó. {str(state.get('status') or '')[:200]}".strip())
    raise g.GuionlisysError("Instagram lleva 7 minutos procesando el video. No se publicó: prueba más tarde.")


# ---------------------------------------------------------------- leer

def refresh(token: str, reels: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Actualiza los números de las pruebas y las saca de ``reels``. Las que ya ven todos se quedan: son un reel más."""
    for trial in load():
        if trial["abierto"] or age(trial) > (LISTO if ready(trial) else SEGUIR):
            continue
        try:
            seen = instagram.call(trial["reel"], token, fields="permalink")
            _keep(trial["reel"], datos=instagram.insights(trial["reel"], token) or trial["datos"], enlace=str(seen.get("permalink") or trial["enlace"]))
        except instagram.Blocked:
            raise
        except instagram.ApiError:
            continue  # borrado, por ejemplo
    hidden = {t["reel"] for t in load() if not t["abierto"]}
    return [r for r in reels if r["reel"] not in hidden]


def ready(trial: Dict[str, Any]) -> bool:
    return "salto" in trial["datos"] and trial["datos"].get("vistas", 0) >= VISTAS and age(trial) >= HORAS


def pairs(name: str) -> List[tuple]:
    """Las parejas de esa estrategia: (la que la lleva, la que no). Dos versiones de la misma historia."""
    found: Dict[str, Dict[str, Any]] = {}
    for trial in load():
        side, _, strategy = trial["estrategia"].partition(": ")
        if trial["pareja"] and strategy == name:
            found.setdefault(trial["pareja"], {})[side] = trial
    return [(p["con"], p["sin"]) for p in found.values() if len(p) == 2]
