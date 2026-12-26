"""Tier lists: la IA y la web proponen casos de un tema, se lee la fuente de cada uno y el guion los ordena de D a S."""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest
from pathlib import Path
from typing import Any, Callable, Dict, List

import cazador
import guionlisys as g

NIVELES = "SABCD"
PUESTOS = 5          # con más, ninguno alcanza a contarse en 30 segundos
CASOS = 7            # los que se le dan a la IA para que escoja
CASO = 800           # caracteres de cada uno: todos juntos caben en el límite por minuto de Groq
MINIMO, MAXIMO = 85, 130  # palabras habladas
RECUERDA, EVITA = 20, 120  # temas que lee la IA: los de cada gusto y los que no puede repetir
#: Para empezar. El botón «Generar más temas» trae otros.
TEMAS = (
    "Las cosas más locas del looksmaxxing",
    "Los peores horrorcows de la historia de internet",
    "Tragedias de la política colombiana",
    "Aparatos «de hacker» de TikTok, del menos al más inútil",
    "Consejos de ciberseguridad que son pura mierda",
    "Cosas que su celular sabe de usted",
    "Empresas que eran fachada de espías",
    "Programas secretos que un gobierno negó",
    "Las estafas más descaradas de Colombia",
    "Submundos de internet que no deberían existir",
    "Experimentos de gobiernos con su propia gente",
    "Misterios de internet sin resolver",
    "Hackeos hechos con la mayor estupidez posible",
)
REGLAS = """Es una tier list: varios casos de un mismo tema, ordenados por niveles D, C, B, A y S. S es lo más fuerte del tema: lo más loco, lo peor o lo más
absurdo, según lo que pida. Por encima de la guía:

- Son 5 casos del material, de niveles distintos casi siempre, y uno solo en S. Se cuentan de menor a mayor, y el S va de último.
- Entre 90 y 120 palabras habladas, contando la firma. A cada caso, una o dos frases: el nivel, el nombre y el dato que lo pone ahí. «En C, el tal…».
- El gancho dice el tema y suelta que el de S es una locura, sin decir cuál es. Que nadie se vaya sin saberlo.
- Un puesto tiene que ser discutible: uno que la gente pondría más arriba o más abajo. La pregunta del final va sobre ese puesto.
- Un caso solo entra si el material trae un hecho comprobado. Lo que no se ha condenado va como «lo acusan de».
- Con burla y malicia: el tono es Humor o Grosero, salvo que haya muertos. Cada caso trae su pulla.
- De las personas se critica lo que hicieron, nunca su cuerpo, su salud mental ni su familia. Nada de direcciones, menores de edad ni víctimas en el chiste.
- Si es de política, como mucho un caso por partido o por gobierno, y las tragedias se cuentan con respeto. Si es una práctica peligrosa, se dice
  siempre el daño que hace, y nunca cómo se hace.

En el JSON añade "tier": [{"nivel": "D", "nombre": "el caso, en 1 a 4 palabras, como se dice en el guion"}], en el mismo orden en que salen."""


# ---------------------------------------------------------------- los temas

def themes_file() -> Path:
    return g.DATA / "temas_tier.json"


def load_themes() -> List[Dict[str, Any]]:
    """Todos los temas, del más nuevo al más viejo: {tema, gusta}. ``gusta``: True si lo premió, False si lo eliminó, None si no ha dicho nada.
    Los eliminados se guardan para aprender de ellos y no volver a traerlos."""
    if not themes_file().exists():
        before = g.load_option("temas_tier", [])  # hasta la 2.5 iban en los ajustes
        return [{"tema": t, "gusta": None} for t in dict.fromkeys([str(t) for t in before if t] if isinstance(before, list) else []) or TEMAS]
    try:
        return [{"tema": str(row["tema"]), "gusta": row.get("gusta")} for row in json.loads(themes_file().read_text(encoding="utf-8"))]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise g.GuionlisysError(f"No se puede leer {themes_file()}. Corrígelo o quítalo de esa carpeta.") from exc


def judge(theme: str, likes: bool | None) -> None:
    """Lo premia (True), lo elimina (False) o le quita la marca (None)."""
    g.write_json(themes_file(), [{**row, "gusta": likes} if row["tema"] == theme else row for row in load_themes()])


def add_themes(found: List[str]) -> List[str]:
    """Suma los nuevos arriba, sin quitar ninguno. Devuelve los que de verdad no estaban."""
    rows = load_themes()
    have = {cazador.plain(row["tema"]) for row in rows}
    new = [t for t in found if cazador.plain(t) not in have]
    g.write_json(themes_file(), [{"tema": t, "gusta": None} for t in new] + rows)
    return new


def taste() -> str:
    """Lo que ha premiado, usado y eliminado, para que la IA proponga más de lo suyo."""
    import guionista

    rows, scripts = load_themes(), [s for s in guionista.load() if s.get("tema")]
    made = list(dict.fromkeys(s["tema"] for s in scripts))
    liked = list(dict.fromkeys([row["tema"] for row in rows if row["gusta"]] + [s["tema"] for s in scripts if s.get("gusta")]))
    groups = (("PREMIADOS por él, el estilo que quiere", liked), ("Con los que ya hizo un guion", [t for t in made if t not in liked]),
              # Uno que ya volvió guion y después quitó de la lista no es que le pareciera malo.
              ("ELIMINADOS por malos", [row["tema"] for row in rows if row["gusta"] is False and row["tema"] not in made]))
    parts = [f"{name}: " + "; ".join(some[:RECUERDA]) + "." for name, some in groups if some]
    return "\n".join(parts + ["Es su gusto. Mira qué comparten los premiados y los que usó (de qué van, qué tan fuertes son, cómo están dichos) y trae más de ese estilo con otros "
                              "asuntos. Mira qué comparten los eliminados y no propongas nada de ese molde."]) if parts else ""


def themes() -> List[str]:
    """Temas nuevos para una tier list, según lo que premió y eliminó."""
    known_ones = [row["tema"] for row in load_themes()]
    ask = ("Propón 8 temas para una tier list de un reel de 30 segundos. Que den ganas de discutir el orden en los comentarios y que haya al menos 5 casos reales y "
           "documentados de cada uno. Que sean de nicho y turbios, no los de cualquier canal de curiosidades. Mezcla: conspiraciones con documentos, espionaje, vigilancia y hackeo, "
           "submundos de internet, misterios de internet, humo de la tecnología y secretos de Colombia y América Latina. Menos de "
           "9 palabras cada uno, como lo diría un parcero.\n\n" + (f"{said}\n\n" if (said := taste()) else "")
           + "Ya están en la lista, no los repitas ni los digas con otras palabras: " + "; ".join(known_ones[:EVITA]) + '.\nResponde solo con JSON: {"temas": ["..."]}')
    have = {cazador.plain(t) for t in known_ones}

    def parse(raw: str) -> List[str]:
        found = [" ".join(str(t).split()) for t in json.loads(raw[raw.find("{"):raw.rfind("}") + 1])["temas"]]
        found = [t for t in dict.fromkeys(found) if t and cazador.plain(t) not in have]
        if len(found) < 4:
            raise ValueError("faltan temas")
        return found[:8]

    return g.ask_ai([{"role": "system", "content": g.criterion()}, {"role": "user", "content": ask}], parse, lambda _m: None, temperature=1.0, timeout=40)


# ---------------------------------------------------------------- los casos

def known(theme: str) -> List[Dict[str, str]]:
    """Los casos que la IA conoce y que tienen artículo en Wikipedia."""
    ask = (f"Tema de una tier list: «{theme}». Di 8 casos reales que tengan artículo propio en Wikipedia: dos conocidos como mucho y los demás de los que casi nadie menciona, de gravedades o "
           "rarezas distintas. Que sean de ese tema tal como lo entiende la gente en internet, no parientes lejanos. Si es de Colombia o América Latina, usa la Wikipedia en español.\n"
           'Responde solo con JSON: {"casos": [{"nombre": "...", "articulo": "título exacto del artículo", "idioma": "es o en", "busca": "4 a 8 palabras, en ese idioma, '
           'de la parte que importa"}]}')

    def parse(raw: str) -> List[Dict[str, str]]:
        rows = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])["casos"]
        found = [{**cazador.wiki_item(str(r["articulo"]), "en" if r.get("idioma") == "en" else "es"), "nombre": str(r["nombre"]), "busca": str(r.get("busca") or "")}
                 for r in rows if r.get("articulo") and r.get("nombre")]
        if len(found) < 4:
            raise ValueError("faltan casos")
        return found

    try:
        return g.ask_ai([{"role": "user", "content": ask}], parse, lambda _m: None, temperature=0.7, timeout=30, best=True)
    except g.GuionlisysError:
        return []


def seen_online(theme: str) -> List[Dict[str, str]]:
    """Los que aparecen en la web al buscar el tema: los de moda no están en Wikipedia."""
    about = (f"casos reales, concretos y con nombre propio para una tier list sobre «{theme}», tal como se entiende hoy en internet: unos suaves, otros salvajes y uno que "
             "nadie se crea, mejor si no son los de siempre. Cada uno, con una página que lo cuente a fondo (prensa, no redes sociales)")
    return [{**item, "nombre": item["titulo"]} for item in cazador.from_web(about, CASOS + 1, best=True, fresh=False) if cazador.public_link(item["enlace"])]


def read(case: Dict[str, str]) -> str:
    try:
        text = cazador.read_wiki(case, CASO) if case.get("wiki") else cazador.article(case["enlace"], CASO)
        return "" if re.search(r"may (?:also )?refer to|puede referirse a", text[:200]) else text  # una lista de significados, no un caso
    except Exception:  # noqa: BLE001 - muros de pago, bloqueos, páginas caídas
        return ""


def gather(theme: str, on_step: Callable[[str], None] = lambda _: None) -> Dict[str, Any]:
    """El material: varios casos, cada uno con lo que dice su fuente. Mismo formato que guionista.gather."""
    on_step("Buscando casos para la tier list…")
    with ThreadPoolExecutor(8) as pool:
        wiki, web = pool.submit(known, theme), pool.submit(seen_online, theme)
        cases = [case for pair in zip_longest(web.result(), wiki.result()) for case in pair if case]
        on_step(f"Leyendo {len(cases)} casos…")
        texts = list(pool.map(read, cases))
    found = {case["enlace"]: (case, text) for case, text in zip(cases, texts) if len(text) >= 300}  # por enlace: dos nombres pueden llevar al mismo artículo
    if len(found) < PUESTOS:
        raise g.GuionlisysError(f"Solo encontré {len(found)} casos con fuente, y hacen falta {PUESTOS}. Prueba otra vez o cuenta el tema con otras palabras.")
    rows = list(found.values())[:CASOS]
    parts = [f"Caso: {case['nombre']} ({case['titulo'] if case.get('wiki') else case['enlace'].split('/')[2]})\n{text}" for case, text in rows]
    return {"texto": f"Tema de la tier list: {theme}\n\n" + "\n\n".join(parts), "todo": theme + "\n".join(parts), "investigado": True, "fuentes": [case["enlace"] for case, _text in rows]}


def parse(data: Dict[str, Any]) -> List[Dict[str, str]]:
    """Los puestos de la respuesta de la IA."""
    rows = [{"nivel": str(r["nivel"]).strip().upper()[:1], "nombre": " ".join(str(r["nombre"]).split())} for r in data["tier"]]
    if len(rows) < 4 or any(r["nivel"] not in NIVELES or not r["nombre"] for r in rows):
        raise ValueError("tier list incompleta")
    return rows


def marked(script: Dict[str, Any]) -> str:
    """El guion con ``[tier: D nombre]`` al terminar cada caso: ahí deiLafe saca el tablero y pone la imagen en su puesto."""
    text, tier = script["guion"], script.get("tier") or []
    if not tier or re.search(r"\[\s*tier\b", text, re.I):
        return text
    parts: List[str] = []
    for part in re.findall(r"(?:\[[^\]]*\]|[^.!?…\[])+[.!?…]*\s*|\S\s*", text):
        clue = re.match(r"(?:\[[^\]]*\][\s.]*)+", part) if parts else None  # «Lo borró. [foto de…]»: la pista es de la frase de antes
        if clue:
            parts[-1] += clue[0]
        if rest := part[clue.end():] if clue else part:
            parts.append(rest)
    talk = [re.sub(r"\[[^\]]*\]", "", part) for part in parts]
    flat = [cazador.plain(part) for part in talk]

    def names(n: int, name: str) -> bool:
        words = [cazador.plain(w) for w in name.split() if len(w) > 3 or w.isupper()] or [cazador.plain(name)]
        return n < len(flat) and any(w in flat[n] for w in words)

    starts, after = [], 0
    for row in tier:
        level = re.compile(rf"\b(?i:en|a|al|la|el|nivel)\s+(?:la\s+|el\s+)?«?{row['nivel']}\b")
        later = range(after, len(parts))
        start = next((n for n in later if level.search(talk[n]) and (names(n, row["nombre"]) or names(n + 1, row["nombre"]))),
                     next((n for n in later if n and names(n, row["nombre"])), None))
        if start is not None:
            starts.append((start, row))
            after = start + 1
    if not starts:
        return text
    last = starts[-1][0]
    end = next((n for n in range(last + 1, len(parts)) if "intinet" in flat[n]), len(parts))
    end = next((n for n in range(end - 1, last + 1, -1) if "¿" in talk[n]), end)  # la pregunta para los comentarios ya no es del caso
    for (_start, row), stop in zip(starts, [start for start, _row in starts[1:]] + [end]):
        name = re.sub(r"[\[\]]", "", row["nombre"])[:60].strip()
        parts[stop - 1] = f"{parts[stop - 1].rstrip()} [tier: {row['nivel']} {name}]" + (" " if stop < len(parts) else "")
    return "".join(parts)


def problems(rows: List[Dict[str, str]], talk: str) -> List[str]:
    """Lo que está mal en el orden, dicho como corrección para la IA."""
    levels = [r["nivel"] for r in rows]
    said = cazador.plain(talk)
    lost = [r["nombre"] for r in rows if not any(cazador.plain(w) in said for w in r["nombre"].split() if len(w) > 3 or w.isupper()) and cazador.plain(r["nombre"]) not in said]
    checks = ((not PUESTOS <= len(rows) <= PUESTOS + 1, f"La tier list tiene {len(rows)} casos: deja {PUESTOS}"),
              (levels.count("S") != 1, "En S va un solo caso"),
              (levels != sorted(levels, key=NIVELES.index, reverse=True), "Cuenta los casos de menor a mayor nivel, con el S de último"),
              (len(set(levels)) < 4, "Reparte los casos: usa al menos 4 niveles distintos"),
              (bool(lost), f"Estos casos están en «tier» y no se nombran en el guion: {', '.join(lost)}"))
    return [problem for wrong, problem in checks if wrong]
