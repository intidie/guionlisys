"""Las pantallas de medir: En vivo, Estadísticas y Pronóstico."""
from __future__ import annotations

import webbrowser
from typing import Any, Dict, List

import customtkinter as ctk

import analisis
import estadistica
import estrategias
import graficas
import guionlisys as g
import horas
import instagram
import pronostico
import tienda
from estadistica import MEDIDAS
from estilo import C, Page, choice
from pronostico import rough

VISTAS = MEDIDAS["vistas"].text
FILAS = 6  # reels en vivo de una vez: es lo que cabe en la pantalla, y con todos tarda el triple en abrir


def few(page: Page, reels: List[Any], need: int = estadistica.MINIMO) -> bool:
    """Si todavía no hay con qué: lo dice en la pantalla."""
    if len(reels) >= need:
        return False
    page.text(page.body, f"Hacen falta {need} reels con más de {instagram.DIAS} días leídos de Instagram, y hay {len(reels)}. "
                         + ("" if g.instagram_token() else "Conéctalo en Ajustes."), "muted", 14, pady=60)
    return True


class Live(Page):
    title, note = "En vivo", f"Los reels de los últimos {instagram.FRESCOS} días. Se lee cada 15 minutos con el programa abierto."

    def build(self) -> None:
        self.shown = FILAS
        self.read = self.button(self.actions, "Leer ahora", self.app.sync, width=110)

    def busy(self) -> None:
        self.read.configure(text="Leyendo…" if self.app.syncing else "Leer ahora" if g.instagram_token() else "Conectar", state="disabled" if self.app.syncing else "normal")

    def fill(self) -> None:
        results = g.load_results()
        self.busy()
        if instagram.stamp().get("bloqueado"):
            self.text(self.card("Instagram"), instagram.explain(200, 400, "API access blocked."), "err", pady=(0, 12))
        self._progress(results)
        rows = instagram.live(results)
        if not rows:
            self.text(self.body, "Todavía no hay reels de estos días." if g.instagram_token() else "Conecta Instagram en Ajustes para ver tus reels aquí.", "muted", 14, pady=40)
            return
        ahead = {r["reel"]["reel"]: r for r in pronostico.moving(results)}
        for item in rows[:self.shown]:
            self._reel(item, ahead.get(item["reel"]))
        if len(rows) > self.shown:
            self.link(self.body, f"Ver los otros {len(rows) - self.shown}", self._more, side="top", pady=(0, 12))

    def _more(self) -> None:
        self.shown = 99
        self.after(10, self.refresh)  # después: no se puede destruir el botón que se está pulsando

    def _progress(self, results: List[Dict[str, Any]]) -> None:
        data = estrategias.progress(results)
        if not data:
            return
        size = data["reels"]
        box = self.card(f"Tus últimos {size} reels ya asentados", f"Frente a los {size} anteriores. No cuentan los de menos de {instagram.DIAS} días.")
        tiles = []
        for key, name in (("vistas", "vistas"), ("retenidos", "salto"), ("segundos", "segundos"), ("pasados", "pasados")):
            if key not in data["ahora"]:
                continue
            show = lambda v: MEDIDAS[name].text(100 - v if name == "salto" else 100 * v if name == "pasados" else v)
            now, before = data["ahora"][key], data["antes"].get(key)
            same = before is not None and (show(now) == show(before) or abs(now / before - 1) < .05)
            tiles.append((show(now), MEDIDAS[name].corto if name != "vistas" else "vistas del reel típico", "" if before is None else f"antes {show(before)}",
                          "faint" if before is None or same else "ok" if now > before else "err"))
        self.tiles(box, tiles)
        if data["falla"]:
            self.text(box, f"Lo que más falla: {instagram.PARTES[data['falla']]}, en {data['fallos']} de los {size}.", "warn", pady=(0, 12))

    def _reel(self, item: Dict[str, Any], ahead: Dict[str, Any] | None) -> None:
        box = self.card()
        head = self.row(box, pady=(10, 0))
        self.text(head, VISTAS(item["vistas"]), size=18, bold=True, side="left")
        pace = [f"+{VISTAS(item['hora'])} por hora"] if item["hora"] is not None else []
        if item["ritmo"]:
            pace.append(f"{instagram.number(item['ritmo'], 'veces')}× lo que llevan otros a esta hora")
        self.text(head, "vistas" + "".join(f" · {p}" for p in pace), "muted", 12, side="left", padx=(6, 0))
        if item["enlace"].startswith("https://"):
            self.link(head, "Ver el reel", lambda: webbrowser.open(item["enlace"]), "ok", side="right")
        self.text(box, item["titulo"], pady=(0, 2))
        if ahead:
            self.text(box, f"A los {instagram.DIAS} días llegaría a unas {rough(ahead['medio'])}: entre {rough(ahead['bajo'])} y {rough(ahead['alto'])}.", "muted", 12)
        for line, color in item["lectura"]:
            self.text(box, line, color, 12)
        self.row(box, pady=(0, 10))


class Stats(Page):
    title, note = "Estadísticas", "Cómo se reparten tus números y qué va con qué."

    def build(self) -> None:
        self.name, self.field = "vistas", "enfoque"
        choice(self.actions, [m.nombre for m in MEDIDAS.values()], MEDIDAS[self.name].nombre, self._measure).pack()

    def _measure(self, chosen: str) -> None:
        self.name = next(k for k, m in MEDIDAS.items() if m.nombre == chosen)
        self._paint()

    def fill(self) -> None:
        self.results = g.load_results()
        self.reels = pronostico.ordered(self.results)
        self.fresh = sorted((r for r in self.results if r["reel"] and not r["oculto"] and instagram.recent(r) and r["datos"].get("vistas")), key=lambda r: r["fecha"])
        self._store()
        self._hours()
        if few(self, self.reels):
            return
        self.subtitle.configure(text=f"{len(self.reels)} reels con más de {instagram.DIAS} días. Pasa el mouse por un punto para ver cuál es, y púlsalo para abrirlo.")
        box = self.card("Lo que dicen tus números")
        for line, color in estadistica.findings(self.results, self.reels):
            self.text(box, f"•  {line}", color if color != "muted" else "text", pady=2)
        self.row(box, pady=(0, 10))

        line = self.card("Reel por reel")
        self.line = graficas.Chart(line, lambda p: None, 280)
        spread = self.card("Cómo se reparten")
        self.bars = graficas.Chart(spread, lambda p: None, 220)
        self.group = self.card("Según cómo entras y de qué hablas")
        row = self.row(self.group, pady=(0, 4))
        choice(row, ["Enfoque", "Tema", "Cuántos ese día"], {"enfoque": "Enfoque", "grupo": "Tema", "dia": "Cuántos ese día"}[self.field], self._group, height=28).pack(anchor="w")
        self.strip = None
        links = estadistica.correlations(self.results, self.reels)
        if links:
            box = self.card("Qué va con las vistas", "A la izquierda, cuando sube una bajan las otras. A la derecha, suben juntas. Dice qué va junto, no cuál causa la otra.")
            graficas.Chart(box, graficas.links(links), graficas.strips_height(links))
        self._numbers()
        self._paint()

    def _store(self) -> None:
        """Cuántos pasan de los reels a la tienda."""
        if not (found := tienda.summary(self.results)):
            return
        box = self.card("Camino a la tienda", "Los últimos 7 días completos. Instagram cuenta los toques al enlace del perfil, no las compras, y no dice de qué reel vino cada uno.")
        now, before = found["toques"], found["antes"]
        change = "" if before is None else "igual que la semana anterior" if now == before else f"{before} la semana anterior"
        rate = found["de_cada_100"]
        self.tiles(box, [(instagram.number(found["visitas"], "vistas"), "visitas al perfil", "", "muted"), (instagram.number(now, "vistas"), "toques al enlace", change, "ok" if before is None or now >= before else "warn"),
                         (f"{rate:.0f} de cada 100" if rate is not None else "—", "de los que entran al perfil tocan el enlace", "", "muted")])
        self.text(box, "Los días con más toques, y lo que salió ese día o la víspera:", "muted", 12)
        for day in found["mejores"]:
            names = " y ".join(f"«{(r['gancho'] or r['titulo'])[:70]}»" for r in day["reels"]) or "ningún reel"
            self.text(box, f"•  {day['dia'][8:]}/{day['dia'][5:7]}: {day['toques']} toques. {names}", pady=1)
        self.row(box, pady=(0, 10))

    def _hours(self) -> None:
        people = horas.load()["conectados"]
        if not people:
            return
        first, second = horas.best(people)
        start, end = horas.busy(people)
        box = self.card("Mejores horas para subir")
        self.text(box, f"{horas.clock(first)}  y  {horas.clock(second)}", size=26, bold=True)
        self.text(box, f"Un reel normal a cada una: 2 al día, con {second - first} horas de por medio. Son las horas separadas con más seguidores tuyos conectados.", pady=(2, 6))
        graficas.Chart(box, graficas.by_hour(people, (first, second)), 170)
        self.text(box, f"De {horas.clock(start)} a {horas.clock(end)} hay casi la misma gente, así que una hora más o menos da igual.", "muted", 12)
        self.text(box, *horas.noticed(self.reels), 12, pady=(2, 12))

    def _numbers(self) -> None:
        rows = [["", "Mediana", "La mitad está entre", "Promedio", "Desviación", "El más bajo", "El más alto"]]
        for name, form in MEDIDAS.items():
            if data := estadistica.values(self.reels, name):
                d = estadistica.describe(data)
                rows.append([form.nombre, form.text(d["mediana"]), f"{form.text(d['q1'])} y {form.text(d['q3'])}", *(form.text(d[k]) for k in ("media", "desviacion", "minimo", "maximo"))])
        self.table(self.card("En cifras"), rows)

    def _group(self, chosen: str) -> None:
        self.field = {"Enfoque": "enfoque", "Tema": "grupo"}.get(chosen, "dia")
        self._strips()

    def _strips(self) -> None:
        if self.strip:
            self.strip.destroy()
        rows = estadistica.per_day(self.results, self.reels, self.name) if self.field == "dia" else estadistica.groups(self.reels, self.field, self.name)
        self.strip = graficas.Chart(self.group, graficas.strips(rows, self.name), graficas.strips_height(rows)) if rows else self.text(
            self.group, "Todavía no hay suficientes para comparar.", "muted", pady=(0, 12))

    def _paint(self) -> None:
        """Las tres gráficas que dependen de la medida elegida."""
        if len(self.reels) < estadistica.MINIMO or not (data := estadistica.values(self.reels, self.name)):
            return
        self.line.show(graficas.timeline(self.reels, self.fresh, self.name))
        self.bars.show(graficas.histogram(data, self.name))
        self._strips()


class Forecast(Page):
    title, note = "Pronóstico", "Cuántas vistas esperar, con el margen de error que de verdad ha tenido."

    def fill(self) -> None:
        results = g.load_results()
        reels = pronostico.ordered(results)
        found = pronostico.next_reel(reels)
        if not found:
            few(self, reels, pronostico.ARRANQUE + pronostico.ERRORES + 5)
            return
        fresh = sorted((r for r in results if r["reel"] and not r["oculto"] and instagram.recent(r) and r["datos"].get("vistas")), key=lambda r: r["fecha"])
        self._next(found, fresh)
        if rows := pronostico.moving(results):
            box = self.card("Los de esta semana", self._proof(results))
            graficas.Chart(box, graficas.heading(rows), graficas.strips_height(rows))
        if model := pronostico.hook_model(reels):
            self._hook(reels, model)
        self._trend(estadistica.trend(reels), reels)

    @staticmethod
    def _proof(results: List[Dict[str, Any]]) -> str:
        hits, total = pronostico.checked(results)
        said = "Sale del ritmo al que suben y de cuánta gente se va en 3 segundos. "
        return said + (f"De los {total} que ya cumplieron la semana, acertó {hits}." if total else
                       "Todavía sin comprobar: cuando cumplan los 7 días, aquí se verá cuántos acertó.")

    def _next(self, found: Dict[str, Any], fresh: List[Dict[str, Any]]) -> None:
        total, many = len(found["pruebas"]), pronostico.next_many(found)
        box = self.card("Tu próximo reel", f"Si nada cambia. Hecho hacia atrás con cada reel, solo con lo que se sabía ese día, acertó {found['aciertos']} de {total} "
                                           f"({100 * found['aciertos'] / total:.0f}%; lo esperado es 80%).")
        self.tiles(box, [(rough(found["medio"]), "vistas, lo más probable", "", ""),
                         (f"{rough(found['bajo'])} – {rough(found['alto'])}", "8 de cada 10 veces", "", ""),
                         (rough(many["medio"]), "entre los próximos 10", f"de {rough(many['bajo'])} a {rough(many['alto'])}", "faint"),
                         (f"{100 * many['alguno']:.0f}%", "de que alguno de los 10 pase de 10.000", "", "")])
        graficas.Chart(box, graficas.fan(found, fresh), 300)
        if len(fresh) >= 5:
            above = sum(r["datos"]["vistas"] > found["alto"] for r in fresh)
            if above >= max(3, len(fresh) / 4):  # lo esperable es que pase 1 de cada 10
                self.text(box, f"{above} de los {len(fresh)} reels de esta semana ya pasan de ese rango: vas mejor que tu historia. El pronóstico se corrige solo cuando cumplan "
                               f"{instagram.DIAS} días.", "ok", pady=(0, 12))

    def _hook(self, reels: List[Dict[str, Any]], model: Dict[str, Any]) -> None:
        box = self.card("Si mejoras el gancho", f"Cada 10 puntos menos de gente que se va en 3 segundos van con {instagram.number(model['por_diez'], 'veces')} veces las vistas. "
                                                f"Solo con eso se explica el {100 * model['explica']:.0f}% de la diferencia entre un reel y otro.")
        row = self.row(box, pady=(0, 4))
        middle = round(sum(r["datos"]["salto"] for r in reels[-10:] if "salto" in r["datos"]) / max(1, sum("salto" in r["datos"] for r in reels[-10:])))
        self.said = self.text(row, "", side="right")
        self.text(row, "Si se va el", "muted", side="left", padx=(0, 8))
        low, high = round(model["desde"]), round(model["hasta"])
        slide = ctk.CTkSlider(row, from_=low, to=high, number_of_steps=high - low, width=260, fg_color=C["raised"], progress_color=C["muted"], button_color=C["text"],
                              button_hover_color="#ffffff", command=lambda v: self._slide(reels, model, round(v)))
        slide.pack(side="left")
        self.chart = graficas.Chart(box, lambda p: None, 300)
        slide.set(min(max(middle, low), high))
        self._slide(reels, model, min(max(middle, low), high))

    def _slide(self, reels: List[Dict[str, Any]], model: Dict[str, Any], skip: int) -> None:
        band = pronostico.with_hook(model, skip)
        self.said.configure(text=f"{skip}%:  {rough(band['medio'])} vistas, entre {rough(band['bajo'])} y {rough(band['alto'])}")
        self.chart.show(graficas.scatter(reels, model, skip))

    def _trend(self, found: Dict[str, Any], reels: List[Dict[str, Any]]) -> None:
        if not found:
            return
        box = self.card("Hacia dónde vas")
        margin = f"margen del 95%: de {found['bajo']:+.0f}% a {found['alto']:+.0f}% por mes"
        if found["claro"]:
            up = found["mes"] > 0
            self.text(box, f"El reel típico viene {'subiendo' if up else 'bajando'} un {abs(found['mes']):.0f}% por mes, y no parece casualidad ({margin}).", "ok" if up else "err")
        else:
            self.text(box, f"No hay una tendencia clara: podría estar subiendo o bajando ({margin}).", "muted")
        self.text(box, f"Mira los {len(reels)} reels asentados, del {graficas.day_text(reels[0]['fecha'])} al {graficas.day_text(reels[-1]['fecha'])}. Los de esta semana no cuentan todavía.",
                  "faint", 12, pady=(2, 12))
