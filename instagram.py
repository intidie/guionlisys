"""Lee en Instagram cómo le fue a cada reel y lo pasa a Resultados.

Usa la API oficial de Meta (graph.facebook.com) con el token que el usuario pega en Ajustes. Aquí solo se lee; lo único que publica está en ``pruebas.py``.
"""
from __future__ import annotations

import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from math import log2
from statistics import median
from typing import Any, Dict, List, Set

import guionlisys as g

API = "https://graph.facebook.com/v27.0"
REELS = 60    # los que se releen siempre. Los más viejos ya casi no cambian: se leen una vez y quedan guardados
PAGINAS = 20  # de cien publicaciones: por si la cuenta tiene miles
DIAS = 7      # antes de una semana, un reel todavía está sumando vistas
ARRANQUE = 10  # reels seguidos que se miran para saber desde cuándo la cuenta tiene público
MINIMO = 5    # con menos reels no hay un «como siempre» con el que comparar
CADA = timedelta(hours=12)
RAPIDO = timedelta(minutes=15)  # los de los últimos días: son pocas consultas
CASTIGO = timedelta(hours=3)    # si Meta bloquea la app, insistir lo alarga
FRESCOS = 3                     # días que un reel se sigue de cerca
#: métrica de Instagram -> nombre en Resultados. Las dos últimas son nuevas y Meta podría quitarlas.
METRICAS = {"views": "vistas", "likes": "me_gusta", "comments": "comentarios", "saved": "guardados",
            "shares": "compartidos", "ig_reels_avg_watch_time": "segundos", "reels_skip_rate": "salto"}
#: Cuánto cuenta cada medida en el puntaje. Que lo compartan pesa tanto como las vistas (y también suma en «pasados»): así llega la gente del nicho, que se lo manda a otra igual.
PESOS = {"vistas": 2, "retenidos": 1, "segundos": 1, "pasados": 1, "compartidos": 2}
#: Desde cuántas veces lo normal se sacan 2, 3, 4 y 5 puntos. Igual de lejos hacia abajo que hacia arriba.
ESCALONES = (1 / 1.8, 0.8, 1.25, 1.8)
DEL_REEL = ("reel", "pie", "tema", "enlace", "fecha", "datos")
NUEVAS = ("ig_reels_avg_watch_time", "reels_skip_rate")


class ApiError(g.GuionlisysError):
    def __init__(self, code: int, message: str) -> None:
        self.code = code
        super().__init__(message)


class Blocked(ApiError):
    """Meta cerró el acceso de la app entera: ningún token sirve hasta que el dueño lo arregle en el panel."""


def explain(code: int, status: int, message: str = "") -> str:
    if "access blocked" in message.lower():
        return ("Meta bloqueó tu app: no es el token. Entra a developers.facebook.com con tu Facebook, confirma la cuenta o atiende el aviso que salga, "
                "y vuelve a leer. Tus datos guardados siguen aquí.")
    if code == 190:
        return "Instagram no acepta el token: está mal copiado o ya no vale. Genera otro en Meta y pégalo en Ajustes."
    if code == 10 or 200 <= code < 300:
        return "Al token le falta un permiso. Tiene que llevar instagram_basic e instagram_manage_insights."
    if code in (4, 17, 32, 613, 80002):
        return "Instagram pide esperar: demasiadas consultas. Prueba en una hora."
    return f"Instagram respondió con un error ({code or status}). {message[:160]}".strip()


def call(path: str, token: str, **params: Any) -> Dict[str, Any]:
    """Una consulta. El token va en la cabecera y no en la dirección, para que no salga en ningún error."""
    import requests

    for attempt in (1, 2):
        try:
            reply = requests.get(f"{API}/{path}", params=params, timeout=30, headers={"Authorization": f"Bearer {token}"})
            break
        except (requests.ConnectionError, requests.Timeout) as exc:
            if attempt == 2:
                raise g.GuionlisysError("No hay conexión con Instagram.") from exc
        except (requests.RequestException, ValueError) as exc:  # caracteres que no caben en un token
            raise ApiError(190, explain(190, 0)) from exc
    return answer(reply, token)


def send(path: str, token: str, **data: str) -> Dict[str, Any]:
    """Un envío. No se repite si se corta: puede que sí haya llegado, y se publicaría dos veces."""
    import requests

    try:
        reply = requests.post(f"{API}/{path}", data=data, timeout=60, headers={"Authorization": f"Bearer {token}"})
    except requests.RequestException as exc:
        raise g.GuionlisysError("Se cortó la conexión con Instagram. Mira en tu cuenta si se publicó antes de volver a subirlo.") from exc
    return answer(reply, token)


def answer(reply: Any, token: str) -> Dict[str, Any]:
    try:
        data = reply.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise ApiError(0, explain(0, reply.status_code))
    if reply.status_code != 200 or "error" in data:
        error = data.get("error") or {}
        code = int(error.get("code") or 0)
        message = explain(code, reply.status_code, str(error.get("error_user_msg") or error.get("message") or "").replace(token, "…"))
        raise (Blocked if message.startswith("Meta bloqueó") else ApiError)(code, message)
    return data


def account(token: str) -> Dict[str, str]:
    accounts = call("me/assigned_instagram_accounts", token, fields="id,username").get("data") or []
    if not accounts:
        raise g.GuionlisysError("El token funciona, pero no tiene ninguna cuenta de Instagram. Genera otro y marca la tuya.")
    return accounts[0]


def insights(reel: str, token: str) -> Dict[str, float]:
    """Los números de un reel. Los que Instagram no da se quedan fuera: no son ceros."""
    try:
        rows = call(f"{reel}/insights", token, metric=",".join(METRICAS))
    except ApiError as exc:
        if exc.code != 100:  # 100: alguna métrica no vale para este reel
            raise
        try:
            rows = call(f"{reel}/insights", token, metric=",".join(m for m in METRICAS if m not in NUEVAS))
        except ApiError as again:
            if again.code != 100:
                raise
            return {}  # por ejemplo, publicado antes de que la cuenta fuera profesional
    found = {}
    for row in rows.get("data") or []:
        value = ((row.get("values") or [{}])[0]).get("value")
        if row.get("name") in METRICAS and isinstance(value, (int, float)):
            found[METRICAS[row["name"]]] = value
    if "segundos" in found:
        found["segundos"] = round(found["segundos"] / 1000, 1)  # llega en milisegundos
    return found


def fetch(token: str, count: int = REELS, days: int = 0, known: Set[str] | None = None) -> List[Dict[str, Any]]:
    """Los últimos reels, del más nuevo al más viejo, con sus números. Con ``days``, solo los de esos días: cuesta muy pocas consultas.
    Con ``known`` (los que ya están guardados), también todos los anteriores que falten."""
    user = str(stamp().get("cuenta") or "") if days else ""
    if not user:
        user = account(token)["id"]
        note(cuenta=user)
    reels: List[Dict[str, Any]] = []
    after: Dict[str, str] = {}
    for _ in range(1 if days else PAGINAS):  # las fotos también cuentan en cada página
        page = call(f"{user}/media", token, limit=20 if days else 100, **after,
                    fields="id,caption,media_type,media_product_type,media_url,permalink,timestamp")
        reels += [m for m in page.get("data") or [] if m.get("media_product_type") == "REELS"]
        paging = page.get("paging") or {}
        cursor = (paging.get("cursors") or {}).get("after")
        if (known is None and len(reels) >= count) or not cursor or not paging.get("next"):
            break
        after = {"after": cursor}
    if days:
        since = f"{datetime.now(timezone.utc) - timedelta(days=days):%Y-%m-%dT%H:%M}"
        reels = [m for m in reels if str(m.get("timestamp") or "") >= since]
    older = [] if known is None else [m for m in reels[count:] if str(m["id"]) not in known]
    reels = reels[:count]
    with ThreadPoolExecutor(6) as pool:
        numbers = list(pool.map(lambda m: insights(m["id"], token), reels))
        for reel, found in zip(older, pool.map(lambda m: once(m["id"], token), older)):
            if found is not None:
                reels.append(reel)
                numbers.append(found)
    return [{"reel": str(m["id"]), "pie": title_of(m.get("caption") or ""), "tema": topic_of(m.get("caption") or ""),
             "enlace": str(m.get("permalink") or ""), "video": str(m.get("media_url") or ""),  # la del video caduca: no se guarda
             "hora": str(m.get("timestamp") or ""), "fecha": str(m.get("timestamp") or "")[:10], "datos": n} for m, n in zip(reels, numbers)]


def once(reel: str, token: str) -> Dict[str, float] | None:
    """Los números de un reel viejo. None si Instagram no quiso darlos ahora: se intenta en la próxima lectura, sin perder los nuevos."""
    try:
        return insights(reel, token)
    except Blocked:
        raise
    except g.GuionlisysError:
        return None


def check(token: str) -> str:
    """"" si el token sirve para leer estadísticas, o el motivo."""
    try:
        fetch(token, 1)
    except g.GuionlisysError as exc:
        return str(exc)
    return ""


# ---------------------------------------------------------------- pasar a Resultados

def title_of(caption: str) -> str:
    """La primera línea del pie que diga algo, sin etiquetas."""
    for line in caption.splitlines():
        line = " ".join(re.sub(r"[#@]\w+", "", line).split())
        if re.search(r"\w", line):
            return line if len(line) <= 90 else line[:90].rsplit(" ", 1)[0] + "…"
    return ""


def topic_of(caption: str) -> str:
    """El comienzo del pie completo: el título solo («Coincidencia?») a veces no dice de qué iba."""
    return " ".join(re.sub(r"[#@]\w+", "", caption).split())[:180]


def words(text: str) -> set:
    plain = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return {w[:6] for w in re.findall(r"\w{4,}", plain)}  # 6 letras: «hackearon» y «hackeado» cuentan igual


def same_story(item: Dict[str, Any], reel: Dict[str, Any]) -> bool:
    """Si el reel es claramente el de esa idea. Ante la duda, no: unir mal le enseñaría algo falso a la IA."""
    if reel["fecha"] < item["fecha"]:
        return False
    # Por el título o el gancho y, si el guion se escribió aquí, por el pie que llevaba.
    for own, caption in ((f"{item['titulo']} {item['gancho']}", reel["pie"]), (item["tema"], reel["tema"])):
        own, caption = words(own), words(caption)
        shared = len(own & caption)
        if shared >= 3 and shared >= 0.5 * min(len(own), len(caption)):
            return True
    return False


def link(item: Dict[str, Any], reel: Dict[str, Any]) -> None:
    item.update({k: reel[k] for k in DEL_REEL})


def own_entry(reel: Dict[str, Any]) -> Dict[str, Any]:
    """La entrada de un reel que no salió de ninguna idea de aquí."""
    return g.new_result(reel["pie"] or f"Reel del {reel['fecha']}", **{k: reel[k] for k in DEL_REEL})


def unlink(results: List[Dict[str, Any]], item: Dict[str, Any]) -> None:
    """Separa una idea de un reel que no era el suyo. El reel queda en la lista por su cuenta."""
    results.insert(results.index(item) + 1, own_entry(item))
    item.update(g.new_result(item["titulo"], item["gancho"], nota=item["nota"], estrategia=item["estrategia"]))


def join(results: List[Dict[str, Any]], item: Dict[str, Any], reel: Dict[str, Any]) -> None:
    """Une una idea con la entrada de su reel, que desaparece como entrada aparte."""
    link(item, reel)
    if reel["manual"] and not item["manual"]:
        item.update(puntos=reel["puntos"], manual=True)
    item["nota"] = item["nota"] or reel["nota"]
    results[:] = [r for r in results if r is not reel]


def merge(results: List[Dict[str, Any]], reels: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Actualiza los reels conocidos, une los nuevos con su idea y pone los puntajes."""
    results = [dict(r) for r in results]
    known = {r["reel"]: r for r in results if r["reel"]}
    fresh = []
    for reel in reels:
        if reel["reel"] in known:
            item = known[reel["reel"]]
            if item["titulo"] == own_entry(item)["titulo"]:  # sin idea: el título es el pie, que se puede haber editado
                item["titulo"] = own_entry(reel)["titulo"]
            link(item, reel)
            continue
        ideas = [r for r in results if not r["reel"] and same_story(r, reel)]
        if len(ideas) == 1:
            link(ideas[0], reel)
        else:
            fresh.append(own_entry(reel))
    results = fresh + results
    score(results)
    return results


def measures(datos: Dict[str, float]) -> Dict[str, float]:
    """Lo que se compara entre reels, siempre «más es mejor»."""
    found = {}
    if views := datos.get("vistas"):
        found["vistas"] = views
        if "compartidos" in datos and "guardados" in datos:
            found["pasados"] = (datos["compartidos"] + datos["guardados"]) / views
            found["compartidos"] = datos["compartidos"] / views
        if "segundos" in datos:
            found["segundos"] = datos["segundos"]
        if "salto" in datos:
            found["retenidos"] = 100 - datos["salto"]
    return found


def recent(item: Dict[str, Any], today: str = "") -> bool:
    """Si todavía está sumando vistas: su puntaje es provisional y la IA no aprende de él."""
    limit = (datetime.fromisoformat(today) if today else datetime.now(timezone.utc)) - timedelta(days=DIAS)
    return bool(item["reel"]) and item["fecha"] > f"{limit:%Y-%m-%d}"


def teaches(item: Dict[str, Any], usual: Dict[str, float]) -> bool:
    """Si ya se puede aprender de él. Los de esta semana, solo si ya van mejor que lo normal: las vistas suben, no bajan."""
    if item["oculto"] or item["reel"] and item["fecha"] < usual.get("desde", ""):
        return False
    if not recent(item):
        return True
    return item["datos"].get("vistas", 0) >= 0.35 * usual.get("vistas", float("inf")) and (strength(item, usual) or 0) >= ESCALONES[2]


def began(results: List[Dict[str, Any]]) -> str:
    """La fecha en que la cuenta ya tenía público, o "" si siempre lo tuvo. Los reels de antes no los vio casi nadie: no dicen si gustaban."""
    rows = sorted((r["fecha"], r["datos"]["vistas"]) for r in results if r["reel"] and not r["oculto"] and not recent(r) and r["datos"].get("vistas"))
    if len(rows) < 4 * ARRANQUE:
        return ""
    low = median(views for _day, views in rows) / 3
    first = next((n for n in range(len(rows) - ARRANQUE) if median(views for _day, views in rows[n:n + ARRANQUE]) >= low), 0)
    return rows[first][0] if first else ""


def normal(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Lo habitual del usuario en cada medida: la mediana, que un reel viral no mueve. {} si hay pocos reels.
    «desde», si está, es desde cuándo cuentan."""
    since = began(results)
    data = [m for r in results if r["reel"] and not r["oculto"] and not recent(r) and r["fecha"] >= since and (m := measures(r["datos"]))]
    if len(data) < MINIMO:
        return {}
    return {**{name: median(values) for name in PESOS if (values := [m[name] for m in data if name in m])}, **({"desde": since} if since else {})}


def strength(item: Dict[str, Any], usual: Dict[str, float]) -> float | None:
    """Cuántas veces lo normal rindió un reel (1 = como siempre), o None si no se puede saber.

    Es la media geométrica de sus medidas, así que cuenta la magnitud: 12 veces las vistas pesa mucho más que 2.
    """
    total = weights = 0.0
    for name, value in measures(item["datos"]).items():
        if not usual.get(name):
            continue
        ratio = max(value / usual[name], 0.05)
        if name == "vistas":
            if ratio < 1 and recent(item):  # le faltan días para llegar a sus vistas: no se le castiga por eso
                continue
        else:
            ratio = min(max(ratio, 0.33), 3)  # con pocas vistas, tres guardados disparan el porcentaje
        total += PESOS[name] * log2(ratio)
        weights += PESOS[name]
    return 2 ** (total / weights) if weights else None


def score(results: List[Dict[str, Any]]) -> None:
    """Puntaje de 1 a 5 de cada reel frente a lo normal del usuario. No toca los que puso él a mano."""
    usual = normal(results)
    for item in results:
        if item["reel"] and not item["manual"]:
            power = None if item["oculto"] else strength(item, usual)
            item["puntos"] = power and 1 + sum(power >= step for step in ESCALONES)


def lesson_weight(item: Dict[str, Any], usual: Dict[str, float]) -> float:
    """Lo que pesa para la IA. Si el usuario puso el puntaje, manda el suyo."""
    typical = {1: 0.4, 2: 0.65, 3: 1.0, 4: 1.4, 5: 2.0}[item["puntos"]]
    return typical if item["manual"] else strength(item, usual) or typical


PARTES = {"gancho": "el gancho", "historia": "la historia", "tema": "el tema"}


def parts(item: Dict[str, Any], usual: Dict[str, float]) -> Dict[str, float]:
    """Cada parte del reel en veces lo normal: el gancho (quién pasa de los 3 s), la historia (cuánto ven los que se quedaron)
    y el tema (cuántos lo comparten o guardan)."""
    own = measures(item["datos"])
    ratio = {k: own[k] / usual[k] for k in ("retenidos", "segundos", "pasados") if own.get(k) is not None and usual.get(k)}
    found = {"gancho": ratio["retenidos"]} if "retenidos" in ratio else {}
    if ratio.get("retenidos") and "segundos" in ratio:
        found["historia"] = ratio["segundos"] / ratio["retenidos"]  # sin esto, un mal gancho parecería también mala historia
    if "pasados" in ratio:
        found["tema"] = ratio["pasados"]
    return found


def diagnose(results: List[Dict[str, Any]]) -> Dict[str, Dict[str, List[str]]]:
    """Qué falló y qué funcionó en cada reel: {reel: {"fallo": [partes], "bien": [partes]}}, lo más marcado primero.

    Cada parte se mide contra lo que suele variar en los reels del usuario: 15% menos de gancho es mucho; de compartidos, nada.
    """
    usual = normal(results)
    if not usual:
        return {}
    logs = {r["reel"]: {k: log2(max(v, 0.05)) for k, v in parts(r, usual).items()} for r in results
            if r["reel"] and not r["oculto"] and not recent(r) and r["fecha"] >= usual.get("desde", "")}
    middle = {k: median(v[k] for v in logs.values() if k in v) for k in PARTES if any(k in v for v in logs.values())}
    spread = {k: median(abs(v[k] - middle[k]) for v in logs.values() if k in v) or 1 for k in middle}
    found = {}
    for reel, own in logs.items():
        far = sorted(((own[k] - middle[k]) / spread[k], k) for k in own)
        found[reel] = {"fallo": [k for z, k in far if z <= -1.2], "bien": [k for z, k in reversed(far) if z >= 1.2]}
    return found


def verdict(found: Dict[str, List[str]] | None) -> str:
    """«Falló el gancho. Funcionó el tema.», o "" si todo fue lo normal."""
    if not found:
        return ""
    said = [f"{verb} {' y '.join(PARTES[k] for k in found[key])}" for key, verb in (("fallo", "Falló"), ("bien", "Funcionó")) if found[key]]
    return ". ".join(said) + "." if said else ""


def times(item: Dict[str, Any], usual: Dict[str, float]) -> str:
    """«11,8 veces sus vistas normales», o "" si no se sabe."""
    views = item["datos"].get("vistas")
    return f"{number(views / usual['vistas'], 'veces')}×" if views and usual.get("vistas") else ""


def summary(datos: Dict[str, float]) -> str:
    """«12.400 vistas · 38% se fue en los 3 primeros segundos · 14,2 s vistos de media · 2,1% compartidos y guardados»."""
    own = measures(datos)
    parts = [f"{number(datos['vistas'], 'vistas')} vistas"] if "vistas" in datos else []
    if "retenidos" in own:
        parts.append(f"{number(100 - own['retenidos'], 'salto')}% se fue en los 3 primeros segundos")
    if "segundos" in own:
        parts.append(f"{number(own['segundos'], 'segundos')} s vistos de media")
    if "pasados" in own:
        parts.append(f"{number(100 * own['pasados'], 'pasados')}% compartidos y guardados")
    return " · ".join(parts)


def number(value: float, name: str) -> str:
    digits = {"vistas": 0, "salto": 0}.get(name, 1)
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


# ---------------------------------------------------------------- cuándo tocó la última vez

def stamp_file():
    return g.DATA / "instagram.json"


def stamp() -> Dict[str, Any]:
    try:
        data = json.loads(stamp_file().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def note(**values: Any) -> None:
    g.write_json(stamp_file(), {**stamp(), **values})


def since(name: str) -> timedelta:
    """Cuánto hace de esa marca. Si no existe, una eternidad."""
    try:
        return datetime.now() - datetime.fromisoformat(stamp()[name])
    except (ValueError, KeyError, TypeError):
        return timedelta.max


def last_time() -> datetime | None:
    """Cuándo se leyeron los números por última vez, todos o solo los nuevos."""
    ago = min(since("actualizado"), since("rapido"))
    return None if ago == timedelta.max else datetime.now() - ago


def due() -> str:
    """Qué toca leer: "todo", "nuevos" (los de los últimos días) o ""."""
    if not g.instagram_token() or since("bloqueado") < CASTIGO:
        return ""
    if stamp().get("version") != g.__version__ or since("actualizado") > CADA:  # otra versión pudo puntuar distinto
        return "todo"
    return "nuevos" if min(since("rapido"), since("actualizado")) > RAPIDO else ""


def store(reels: List[Dict[str, Any]], only_new: bool = False) -> None:
    """Guarda lo leído. Va aparte de ``fetch`` porque no debe pisar lo que el usuario edita mientras se descarga."""
    g.save_results(merge(g.load_results(), reels))
    now = datetime.now().isoformat(timespec="seconds")
    note(bloqueado="", **({"rapido": now} if only_new else {"actualizado": now, "version": g.__version__}))
    follow(reels)


# ---------------------------------------------------------------- en vivo

def curves_file():
    return g.DATA / "curvas.json"


def curves() -> Dict[str, Dict[str, Any]]:
    """Cómo fueron subiendo las vistas de cada reel: {reel: {"publicado", "puntos": [[horas desde que salió, vistas]]}}."""
    try:
        data = json.loads(curves_file().read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if v["puntos"]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def follow(reels: List[Dict[str, Any]]) -> None:
    """Apunta las vistas de los reels de esta semana, para saber a qué ritmo van."""
    known = curves()
    for reel in reels:
        try:
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(reel["hora"].replace("+0000", "+00:00"))).total_seconds() / 3600
        except (KeyError, ValueError, TypeError):
            continue
        if 0 <= age <= 24 * DIAS and reel["datos"].get("vistas"):
            known.setdefault(reel["reel"], {"publicado": reel["hora"], "puntos": []})["puntos"].append([round(age, 2), reel["datos"]["vistas"]])
    if known:
        g.write_json(curves_file(), known)


def views_at(points: List[List[float]], age: float) -> float | None:
    """Las vistas a esa edad, entre las dos lecturas más cercanas. None si no se leyó por esas horas."""
    before = [p for p in points if p[0] <= age]
    after = [p for p in points if p[0] >= age]
    if not before or not after or after[0][0] - before[-1][0] > max(3, age / 3):
        return None
    (a, x), (b, y) = before[-1], after[0]
    return x if a == b else x + (y - x) * (age - a) / (b - a)


def live(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Los reels de los últimos días: vistas, cuánto suben por hora, cómo van frente a otros a su misma edad y qué dicen sus números."""
    usual, known = normal(results), curves()
    limit = f"{datetime.now(timezone.utc) - timedelta(days=FRESCOS):%Y-%m-%d}"
    rows = []
    for item in sorted((r for r in results if r["reel"] and not r["oculto"] and r["fecha"] >= limit and r["datos"].get("vistas")),
                       key=lambda r: known.get(r["reel"], {}).get("publicado", r["fecha"]), reverse=True):
        points = known.get(item["reel"], {}).get("puntos", [])
        row = {"reel": item["reel"], "enlace": item["enlace"], "titulo": item["gancho"] or item["titulo"], "vistas": item["datos"]["vistas"], "hora": None, "ritmo": None, "lectura": reading(item, usual)}
        if points:
            age, views = points[-1]
            if earlier := [p for p in points if age - p[0] >= 0.4]:
                row["hora"] = max(0, (views - earlier[-1][1]) / (age - earlier[-1][0]))
            others = [v for reel, c in known.items() if reel != item["reel"] and (v := views_at(c["puntos"], age))]
            if len(others) >= MINIMO:
                row["ritmo"] = views / median(others)
        rows.append(row)
    return rows


def reading(item: Dict[str, Any], usual: Dict[str, float]) -> List[tuple]:
    """Lo que dicen los números de un reel, en palabras: [(frase, "ok" o "err")]. Estas medidas no necesitan una semana para verse."""
    own, found = measures(item["datos"]), []
    if "retenidos" in own and "retenidos" in usual and abs(own["retenidos"] / usual["retenidos"] - 1) >= 0.1:
        good = own["retenidos"] > usual["retenidos"]
        found.append((f"{'Buen' if good else 'Mal'} gancho: se va el {100 - own['retenidos']:.0f}%, y lo normal es {100 - usual['retenidos']:.0f}%", "ok" if good else "err"))
    story = parts(item, usual).get("historia")
    if story and abs(story - 1) >= 0.15:
        found.append((f"La historia {'engancha' if story > 1 else 'se cae'}: descontando el gancho, ven {number(story * usual['segundos'], 'segundos')} s, y lo normal es "
                      f"{number(usual['segundos'], 'segundos')} s", "ok" if story > 1 else "err"))
    if own.get("pasados") is not None and usual.get("pasados") and not 0.6 < (ratio := own["pasados"] / usual["pasados"]) < 1.5:
        found.append((f"{'Lo guardan y comparten mucho' if ratio > 1 else 'Casi nadie lo guarda ni comparte'}: {number(100 * own['pasados'], 'pasados')}%, y lo "
                      f"normal es {number(100 * usual['pasados'], 'pasados')}%", "ok" if ratio > 1 else "err"))
    return found
