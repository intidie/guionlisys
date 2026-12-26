"""Para no contar dos veces lo mismo: compara cada idea con lo publicado, los guiones escritos y las ideas que ya salieron.

Mira las palabras que comparten y pesa más las raras: «Guatemala» y «sífilis» dicen mucho; «empresa», nada. No gasta IA.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from math import log
from typing import Any, Dict, List

import guionlisys as g
import instagram

PERMITIR, EVITAR, VARIAR = "Permitir", "Evitar", "Variar más"
MODOS = (PERMITIR, EVITAR, VARIAR)
PARECIDO = 0.15      # medido con ideas reales: las repetidas dan 0,16 o más, y las casualidades hasta 0,13
RARO = 4             # en cuántos temas puede salir un nombre propio para que todavía delate al protagonista
LISTA = 40           # títulos que ve la IA: más no caben en el límite por minuto de Groq
MOLDE = 12           # los últimos, para cambiar de tipo de historia
VACIAS = set("para como este esta esto estos estas pero porque cuando donde desde hasta sobre entre todos todas todo toda nadie nada algo alguien usted "
             "ustedes hace hacer hizo puede pueden tiene tienen habia sido solo ellos ellas otro otra otros cada mismo misma quien cual tambien antes "
             "despues mientras contra segun dice dicen decir mas menos mucho muchos personas gente anos vez veces cosa cosas parte manera forma pasa "
             "pasar paso unos unas eran fueron siendo tras ante bajo dentro fuera que con los las del por una sin sus the and for was has been with from "
             "that this its son les fue era hay muy ese esa eso proyecto gratis github estrellas open source".split())
#: Salen en historias que no tienen nada que ver: que se repitan no dice que el protagonista sea el mismo. Con las seis primeras letras, como todo.
DE_PASO = {w[:6] for w in ("colombia mexico argentina chile peru brasil venezuela ecuador bolivia cuba espana francia italia alemania inglaterra reino estados unidos eeuu china rusia "
                           "ucrania india japon corea iran israel gaza africa america latina europa bogota medellin meta facebook instagram whatsapp google youtube tiktok apple "
                           "iphone android chatgpt openai microsoft windows amazon telegram twitter reddit wikipedia internet fbi cia nsa pentagono interpol flipper trump musk").split()}


def mode() -> str:
    chosen = g.load_option("repetidos", EVITAR)
    return chosen if chosen in MODOS else EVITAR


def plain(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def words(text: str) -> set:
    return {w[:6] for w in re.findall(r"[a-z0-9]{3,}", plain(text).lower()) if w not in VACIAS}


def names(text: str) -> set:
    """Los nombres propios: van en mayúscula sin abrir la frase."""
    return {w[:6].lower() for w in re.findall(r"(?<=[a-z0-9,)] )[A-Z][A-Za-z0-9]{2,}", plain(text)) if w.lower() not in VACIAS}


def topic(title: str, text: str, kind: str, day: str, batch: str = "", views: float = 0) -> Dict[str, Any]:
    return {"titulo": title, "que": kind, "fecha": day, "tanda": batch, "vistas": views, "palabras": words(f"{title} {text}"), "cabeza": words(title),
            "nombres": names(f"{title}. {text}")}


def history() -> List[Dict[str, Any]]:
    try:
        return [json.loads(line) for line in g.HISTORIAL.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return []  # solo sirve para no repetir: si se pierde, no pasa nada


def idea_text(idea: Dict[str, str]) -> str:
    return " ".join(idea.get(k) or "" for k in ("gancho", "premisa", "fuente"))


class Memory:
    """Todo lo que ya se contó o se propuso, listo para comparar."""

    def __init__(self) -> None:
        import guionista  # aquí: guionista también acaba leyendo este módulo

        batches = history()
        told = {i["titulo"]: idea_text(i) for b in batches for i in b["ideas"]}
        scripts = {s["gancho"]: guionista.without_clues(s["guion"]) for s in guionista.load()}
        self.topics = []
        for r in g.load_results():
            if not r["oculto"]:
                text = " ".join((r["gancho"], r["tema"], told.get(r["titulo"], ""), scripts.get(r["gancho"], "")[:400]))
                self.topics.append(topic(r["titulo"], text, "publicado" if r["reel"] else "guion", r["fecha"], views=r["datos"].get("vistas", 0)))
        done = {t["titulo"] for t in self.topics}
        self.topics += [topic(i["titulo"], idea_text(i), "idea", b["fecha"][:10], b["fecha"]) for b in reversed(batches) for i in b["ideas"] if i["titulo"] not in done]
        self.count = Counter(w for t in self.topics for w in t["palabras"])

    def weight(self, shared: set) -> float:
        return sum(log((len(self.topics) + 2) / (self.count[w] or 1)) ** 2 for w in shared)

    def alike(self, a: Dict[str, Any], b: Dict[str, Any]) -> float:
        shared = a["palabras"] & b["palabras"]
        if not shared:
            return 0.0
        close = self.weight(shared) / (self.weight(a["palabras"]) * self.weight(b["palabras"])) ** .5
        # El mismo protagonista en los dos títulos, aunque se cuente otra cosa de él.
        same = {w for w in a["cabeza"] & b["cabeza"] & (a["nombres"] | b["nombres"]) if self.count[w] <= RARO and w not in DE_PASO}
        return max(close, PARECIDO) if same else close

    def find(self, idea: Dict[str, str], batch: str = "") -> Dict[str, Any] | None:
        """A qué se parece una idea, o None si es nueva. ``batch``: la fecha de su tanda, para no compararla consigo misma."""
        own = topic(idea["titulo"], idea_text(idea), "idea", "", batch)
        rows = [(1.0 if t["titulo"] == idea["titulo"] else self.alike(own, t), t) for t in self.topics
                if not (t["que"] == "idea" and (t["titulo"] == idea["titulo"] or batch and t["tanda"] >= batch))]
        close, best = max(rows, key=lambda row: (row[0] >= PARECIDO and row[1]["que"] != "idea", row[0]), default=(0, None))
        return best if close >= PARECIDO else None

    def recent(self, count: int) -> List[str]:
        """Los últimos títulos, primero lo publicado y lo escrito."""
        rows = sorted((t for t in self.topics if len(t["cabeza"]) > 1), key=lambda t: t["fecha"], reverse=True)  # «fx» no dice de qué era
        return list(dict.fromkeys(t["titulo"] for t in sorted(rows, key=lambda t: t["que"] == "idea")))[:count]


def explain(found: Dict[str, Any], title: str) -> str:
    """Lo que se le dice al usuario en la tarjeta de la idea."""
    views = f" ({instagram.number(found['vistas'], 'vistas')} vistas)" if found["vistas"] else ""
    if found["titulo"] == title and found["que"] != "idea":
        return "Ya tiene guion" if found["que"] == "guion" else f"Ya la publicaste{views}"
    return {"publicado": "Ya publicaste algo parecido", "guion": "Ya tienes un guion parecido", "idea": "Ya te había salido una parecida"}[found["que"]] + f": «{found['titulo']}»{views}"


def fresh(ideas: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Las ideas que no repiten tema. Si todas lo repiten, se devuelven todas: mejor eso que nada, y la tarjeta lo avisa."""
    if mode() == PERMITIR:
        return ideas
    memory = Memory()
    return [i for i in ideas if not memory.find(i)] or ideas


def unused(pairs: List[tuple], count: int) -> List[tuple]:
    """Los artículos (titular, texto) de historias nuevas. Si no alcanzan para ``count`` ideas, se completan con los otros."""
    if mode() == PERMITIR:
        return pairs
    memory = Memory()
    new = [p for p in pairs if not memory.find({"titulo": p[0]["titulo"], "premisa": p[1][:600]})]
    return new if len(new) >= count else new + [p for p in pairs if p not in new]


def prompt() -> str:
    """Lo que se le pide a la IA al elegir los temas. Vacío si se permite repetir."""
    chosen = mode()
    if chosen == PERMITIR:
        return ""
    memory = Memory()
    if not (titles := memory.recent(LISTA)):
        return ""
    text = ("Esto ya se contó o ya se le propuso. No traigas ninguna de estas historias ni el mismo caso con otra fuente, y cambia de protagonista: "
            + "; ".join(t[:60] for t in titles) + "\n")
    if chosen == VARIAR:
        text += ("Además cambia de molde: que el tipo de culpable, de víctima y de daño no sea el de los últimos: " + "; ".join(t[:60] for t in titles[:MOLDE]) + "\n")
    return text
