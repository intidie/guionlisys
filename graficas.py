"""Las gráficas. Las formas las pinta Pillow al triple de tamaño, para que los bordes salgan suaves, y las letras y el detalle, tk.

Reglas: un solo color para los datos, los rangos en el mismo color y más suave, las letras siempre en gris, y las vistas en escala de
doble en doble, porque un reel viral aplastaría a los demás.
"""
from __future__ import annotations

import tkinter as tk
import webbrowser
from datetime import date, timedelta
from functools import lru_cache
from math import log
from tkinter import font as tkfont
from typing import Any, Callable, Dict, List, Tuple

from PIL import Image, ImageDraw, ImageTk

import estadistica
import horas
from estadistica import MEDIDAS, days
from estilo import C, UI, back, scale
from pronostico import rough, with_hook

DATO = "#338ced"          # probado: se distingue del fondo y entre personas con daltonismo
FUERA = "#e76624"         # los que el pronóstico no acertó
SUAVE = 3                 # cuánto más grande se pinta antes de reducir
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
FILA = 34                 # alto de cada fila en las gráficas por filas
Reel = Dict[str, Any]


def mix(color: str, other: str, share: float) -> str:
    a, b = ([int(c[n:n + 2], 16) for n in (1, 3, 5)] for c in (color, other))
    return "#" + "".join(f"{round(x * share + y * (1 - share)):02x}" for x, y in zip(a, b))


@lru_cache(None)
def _font(size: int, bold: bool = False) -> tkfont.Font:
    return tkfont.Font(family=UI, size=-size, weight="bold" if bold else "normal")


def short(text: str, size: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= size else text[:size].rsplit(" ", 1)[0] + "…"


def name_of(reel: Reel) -> str:
    return reel["gancho"] or reel["titulo"]


def day_text(day: str) -> str:
    return f"{int(day[8:])} {MESES[int(day[5:7]) - 1]}"


class Axis:
    def __init__(self, low: float, high: float, start: float, end: float, log_scale: bool = False) -> None:
        self.turn = log if log_scale else float
        self.low, self.high, self.start, self.end = self.turn(low), self.turn(high), start, end

    def __call__(self, value: float) -> float:
        return self.start + (self.turn(value) - self.low) / ((self.high - self.low) or 1) * (self.end - self.start)


def ticks(low: float, high: float, log_scale: bool, count: int = 6) -> List[float]:
    if log_scale:
        found = [m * 10 ** p for p in range(1, 9) for m in (1, 2, 5) if low <= m * 10 ** p <= high]
        return found if len(found) <= count + 1 else [v for v in found if str(v)[0] == "1"] or found[::2]
    step = next(s for s in (1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000) if (high - low) / s <= count)
    return [n * step for n in range(int(-(-low // step)), int(high // step) + 1)]


class Plot:
    """El lienzo de una gráfica, en unidades lógicas: 1 es un píxel con la pantalla al 100%."""

    def __init__(self, width: float, height: float, by: float, surface: str) -> None:
        self.width, self.height, self.surface = width, height, surface
        self.zoom = by * SUAVE
        self.image = Image.new("RGB", (round(width * by) * SUAVE, round(height * by) * SUAVE), surface)
        self.pen = ImageDraw.Draw(self.image)
        self.words: List[tuple] = []
        self.hits: List[tuple] = []
        self.left, self.top, self.right, self.bottom = 52.0, 30.0, width - 16.0, height - 26.0
        self.grid = mix(C["text"], surface, .09)

    # ------------------------------------------------ marcas

    def line(self, points: List[Tuple[float, float]], color: str, width: float = 2) -> None:
        if len(points) > 1:
            self.pen.line([(x * self.zoom, y * self.zoom) for x, y in points], fill=color, width=max(1, round(width * self.zoom)), joint="curve")

    def dashes(self, x: float, y: float, x2: float, y2: float, color: str = C["muted"]) -> None:
        length = max(abs(x2 - x), abs(y2 - y))
        for n in range(0, int(length), 10):
            a, b = n / length, min(1, (n + 6) / length)
            self.line([(x + (x2 - x) * a, y + (y2 - y) * a), (x + (x2 - x) * b, y + (y2 - y) * b)], color, 1.5)

    def area(self, points: List[Tuple[float, float]], color: str) -> None:
        if len(points) > 2:
            self.pen.polygon([(x * self.zoom, y * self.zoom) for x, y in points], fill=color)

    def box(self, x: float, y: float, x2: float, y2: float, color: str, radius: float = 4, corners: tuple = (True, True, True, True)) -> None:
        if x2 - x > .5 and y2 - y > .5:
            self.pen.rounded_rectangle([v * self.zoom for v in (x, y, x2, y2)], min(radius, (x2 - x) / 2, (y2 - y) / 2) * self.zoom, color, corners=corners)

    def dot(self, x: float, y: float, color: str = DATO, hollow: bool = False, size: float = 4) -> None:
        for radius, fill in ((size + 1.6, self.surface), (size, color), (size - 1.8, self.surface if hollow else color)):
            self.pen.ellipse([v * self.zoom for v in (x - radius, y - radius, x + radius, y + radius)], fill)

    def text(self, x: float, y: float, message: str, color: str = "muted", anchor: str = "w", size: int = 11, bold: bool = False) -> None:
        self.words.append((x, y, message, C[color], anchor, size, bold))

    def hit(self, x: float, y: float, lines: List[str], link: str = "", size: float = 4) -> None:
        """Lo que se ve al pasar el mouse por ahí."""
        self.hits.append((x, y, lines, link, size))

    # ------------------------------------------------ marco

    def wide(self, message: str, size: int = 11) -> float:
        by = self.zoom / SUAVE
        return _font(round(size * by)).measure(message) / by

    def level(self, axis: Axis, values: List[float], form: Callable[[float], str]) -> None:
        """Las líneas de fondo y sus números, a la izquierda."""
        for value in values:
            y = axis(value)
            self.line([(self.left, y), (self.right, y)], self.grid, 1)
            self.text(self.left - 8, y, form(value), "faint", "e")

    def base(self, axis: Axis, values: List[float], form: Callable[[float], str], lines: bool = False) -> None:
        """Los números de abajo. Se saltan los que no caben."""
        last = -99.0
        for value in values:
            x, label = axis(value), form(value)
            if lines:
                self.line([(x, self.top), (x, self.bottom)], self.grid, 1)
            half = self.wide(label) / 2
            if x - half > last + 10 and x + half < self.width:
                self.text(x, self.bottom + 14, label, "faint", "center")
                last = x + half

    def legend(self, items: List[Tuple[str, str, str]]) -> None:
        x = self.left
        for kind, color, label in items:
            if kind == "line":
                self.line([(x, 12), (x + 16, 12)], color, 2)
            elif kind == "band":
                self.box(x, 7, x + 16, 17, color, 2)
            elif kind == "tick":
                self.line([(x + 8, 6), (x + 8, 18)], color, 2)
            else:
                self.dot(x + 8, 12, color, kind == "ring")
            self.text(x + 22, 12, label, "muted")
            x += 22 + self.wide(label) + 18


class Chart(tk.Canvas):
    """Una gráfica que se ajusta al ancho, cuenta el detalle al pasar el mouse y abre el reel al pulsarlo."""

    def __init__(self, parent: Any, paint: Callable[[Plot], None], height: int = 250) -> None:
        self.by = scale(parent)
        super().__init__(parent, bg=back(parent), height=round(height * self.by), highlightthickness=0, bd=0)
        self.paint, self.hits, self.near, self.job = paint, [], None, ""
        self.bind("<Configure>", self._later)
        self.bind("<Motion>", self._move)
        self.bind("<Leave>", lambda _e: self._clear())
        self.bind("<ButtonRelease-1>", lambda _e: self.near and self.near[3].startswith("https://") and webbrowser.open(self.near[3]))
        self.pack(fill="x", padx=round(10 * self.by), pady=(0, round(10 * self.by)))

    def _later(self, _event: Any = None) -> None:
        """Al arrastrar el borde de la ventana llegan muchos avisos: se pinta cuando para."""
        if self.job:
            self.after_cancel(self.job)
        self.job = self.after(15, self.render)

    def show(self, paint: Callable[[Plot], None]) -> None:
        self.paint = paint
        self.render()

    def render(self) -> None:
        self.job = ""
        width, height = self.winfo_width() / self.by, self.winfo_height() / self.by
        if width < 160:
            return
        plot = Plot(width, height, self.by, self["bg"])
        self.paint(plot)
        self.picture = ImageTk.PhotoImage(plot.image.reduce(SUAVE))
        self._clear()
        self.delete("all")
        self.create_image(0, 0, anchor="nw", image=self.picture)
        for x, y, message, color, anchor, size, bold in plot.words:
            self.create_text(x * self.by, y * self.by, text=message, fill=color, anchor=anchor, font=_font(round(size * self.by), bold))
        self.hits = plot.hits

    def _clear(self) -> None:
        self.near = None
        self.delete("tip")
        self.configure(cursor="")

    def _move(self, event: tk.Event) -> None:
        x, y = event.x / self.by, event.y / self.by
        near = min(self.hits, key=lambda h: (h[0] - x) ** 2 + (h[1] - y) ** 2, default=None)
        if near and (near[0] - x) ** 2 + (near[1] - y) ** 2 > 22 ** 2:
            near = None
        if near is self.near:
            return
        self._clear()
        if not near:
            return
        self.near = near
        x, y, lines, link, size = near
        by, size = self.by, size + 3
        self.configure(cursor="hand2" if link else "")
        self.create_oval((x - size) * by, (y - size) * by, (x + size) * by, (y + size) * by, outline=C["text"], width=round(1.5 * by), tags="tip")
        words = self.create_text(0, 0, text="\n".join(lines), fill=C["text"], anchor="nw", font=_font(round(12 * by)), width=round(300 * by), tags="tip")
        a, b, c, d = self.bbox(words)
        pad, room = 9 * by, 14 * by
        left = x * by + room if x * by + room + c - a + 2 * pad < self.winfo_width() else x * by - room - (c - a) - 2 * pad
        top = min(max(2, y * by - (d - b) / 2 - pad), self.winfo_height() - (d - b) - 2 * pad - 2)
        self.create_rectangle(max(0, left), top, max(0, left) + c - a + 2 * pad, top + d - b + 2 * pad, fill=C["raised"], outline=C["line"], tags="tip")
        self.moveto(words, max(0, left) + pad, top + pad)
        self.tag_raise(words)


# ---------------------------------------------------------------- las gráficas

def told(reel: Reel, *more: str) -> List[str]:
    """El detalle de un reel."""
    data = [f"{MEDIDAS['vistas'].text(reel['datos']['vistas'])} vistas"]
    if (skip := estadistica.value(reel, "salto")) is not None:
        data.append(f"se va el {skip:.0f}%")
    return [short(name_of(reel), 90), f"{day_text(reel['fecha'])} · " + " · ".join(data), *more]


def date_axis(plot: Plot, first: int, last: int) -> Axis:
    axis = Axis(first, last, plot.left + 6, plot.right - 6)
    step = next((s for s in (1, 2, 7, 14) if (last - first) / s <= 9), 30)
    marks = [n for n in range(last, first - 1, -step)][::-1]
    plot.base(axis, marks, lambda n: day_text(str(date.fromordinal(int(n)))))
    return axis


def side_by_side(reels: List[Reel]) -> List[float]:
    """El día de cada reel; los del mismo día, repartidos dentro de ese día para que no se tapen."""
    found = []
    for n, r in enumerate(reels):
        twins = [m for m, other in enumerate(reels) if other["fecha"] == r["fecha"]]
        found.append(days(r["fecha"]) + (twins.index(n) + 1) / (len(twins) + 1) - .5)
    return found


def timeline(reels: List[Reel], fresh: List[Reel], name: str) -> Callable[[Plot], None]:
    """Cada reel en su día y la mediana móvil. ``fresh``: los de esta semana, que todavía suman."""
    form = MEDIDAS[name]

    def paint(plot: Plot) -> None:
        both = [r for r in reels + fresh if estadistica.value(r, name) is not None]
        data = estadistica.values(both, name)
        low, high = (min(data) * .8, max(data) * 1.25) if form.log else (0 if name == "pasados" else min(data) * .9, max(data) * 1.08)
        y = Axis(low, high, plot.bottom, plot.top + 4, form.log)
        plot.level(y, ticks(low, high, form.log), form.text)
        x = date_axis(plot, days(both[0]["fecha"]), days(both[-1]["fecha"]))
        places = side_by_side(both)
        for r, place in zip(both, places):
            soft = r in fresh
            plot.dot(x(place), y(estadistica.value(r, name)), mix(DATO, plot.surface, .8), soft)
            plot.hit(x(place), y(estadistica.value(r, name)), told(r, *([f"{form.nombre}: {form.text(estadistica.value(r, name))}"] if name != "vistas" else []),
                                                                 *(["Todavía suma vistas"] if soft else [])), r["enlace"])
        plot.line([(x(days(day)), y(v)) for day, v in estadistica.moving(reels, name)], C["text"], 2)
        plot.legend([("dot", DATO, "cada reel"), ("line", C["text"], f"mediana de los últimos {estadistica.VENTANA}")] + ([("ring", DATO, "esta semana, todavía suma")] if fresh else []))

    return paint


def histogram(data: List[float], name: str) -> Callable[[Plot], None]:
    """Cuántos reels caen en cada tramo."""
    form = MEDIDAS[name]

    def paint(plot: Plot) -> None:
        rows = estadistica.bins(data, form.log)
        top = max(n for *_, n in rows)
        plot.left = 34
        y = Axis(0, top * 1.1, plot.bottom, plot.top)
        plot.level(y, ticks(0, top * 1.1, False, 4), lambda v: f"{v:.0f}")
        slot = (plot.right - plot.left) / len(rows)
        for n, (low, high, count) in enumerate(rows):
            middle, half = plot.left + slot * (n + .5), min(slot * .5 - 1, 24)
            plot.box(middle - half, y(count), middle + half, plot.bottom, DATO, 4, (True, True, False, False))
            plot.hit(middle, y(count / 2) if count else plot.bottom - 4, [f"{count} {'reel' if count == 1 else 'reels'} ({100 * count / len(data):.0f}%)",
                                                                            f"entre {form.text(low)} y {form.text(high)}"], size=1)
        every = 1 + int(max(plot.wide(form.text(low)) for low, *_ in rows) + 8 > slot)
        for n in range(0, len(rows) + 1, every):
            edge = rows[n][0] if n < len(rows) else rows[-1][1]
            plot.text(plot.left + slot * n, plot.bottom + 14, form.text(edge), "faint", "center" if 0 < n < len(rows) else "w" if not n else "e")
        middle = estadistica.median(data)
        spot = next(n for n, (_, high, _c) in enumerate(rows) if middle < high)
        inside = Axis(max(rows[spot][0], 1 if form.log else rows[spot][0]), rows[spot][1], plot.left + slot * spot, plot.left + slot * (spot + 1), form.log)
        plot.dashes(inside(middle), 20, inside(middle), plot.bottom)
        plot.text(min(max(inside(middle), plot.left + 60), plot.right - 60), 10, f"la mitad pasa de {form.text(middle)}", "muted", "center")

    return paint


def by_hour(people: List[float], chosen: Tuple[int, ...]) -> Callable[[Plot], None]:
    """Seguidores conectados a cada hora, con las recomendadas a todo color."""
    def paint(plot: Plot) -> None:
        plot.left, plot.top = 16, 24
        y, slot = Axis(0, max(people), plot.bottom, plot.top), (plot.right - plot.left) / 24
        soft = mix(DATO, plot.surface, .4)
        for hour, count in enumerate(people):
            middle, half, mine = plot.left + slot * (hour + .5), min(slot * .5 - 1, 24), hour in chosen
            plot.box(middle - half, y(count), middle + half, plot.bottom, DATO if mine else soft, 4, (True, True, False, False))
            plot.hit(middle, y(count / 2), [horas.clock(hour), f"{count:,.0f} seguidores conectados".replace(",", ".")], size=1)
            if mine:
                plot.text(middle, y(count) - 10, horas.clock(hour), "text", "center", 12, True)
            if mine or hour % 3 == 0 and not any(abs(hour - c) < 2 for c in chosen):
                plot.text(middle, plot.bottom + 14, horas.clock(hour), "text" if mine else "faint", "center")

    return paint


def strips_height(rows: List[Any]) -> int:
    return 30 + FILA * len(rows) + 28


def strips(rows: List[Dict[str, Any]], name: str) -> Callable[[Plot], None]:
    """Una fila por grupo: cada reel, dónde cae la mitad del medio y la mediana."""
    form = MEDIDAS[name]

    def paint(plot: Plot) -> None:
        data = [v for r in rows for v, _ in r["pares"]]
        low, high = (min(data) * .85, max(data) * 1.15) if form.log else (max(0, min(data) * .9), max(data) * 1.05)
        plot.left, plot.right = min(plot.width * .36, max(plot.wide(f"{r['nombre']} · {len(r['pares'])}", 12) for r in rows) + 26), plot.width - 70
        x = Axis(low, high, plot.left, plot.right, form.log)
        plot.base(x, ticks(low, high, form.log), form.text, lines=True)
        for n, r in enumerate(rows):
            y = plot.top + FILA * (n + .5)
            plot.text(10, y, short(r["nombre"], 30), "text", size=12)
            plot.text(plot.left - 12, y, str(len(r["pares"])), "faint", "e")
            plot.box(x(r["q1"]), y - 7, x(r["q3"]), y + 7, mix(DATO, plot.surface, .26))
            for k, (v, reel) in enumerate(r["pares"]):
                spot = y + (0, -5, 5, -2.5, 2.5)[k % 5]
                plot.dot(x(v), spot, DATO, size=3.4)
                plot.hit(x(v), spot, told(reel, *([f"{form.nombre}: {form.text(v)}"] if name not in ("vistas", "salto") else [])), reel["enlace"])
            plot.line([(x(r["mediana"]), y - 11), (x(r["mediana"]), y + 11)], C["text"], 2.5)
            plot.text(plot.width - 8, y, form.text(r["mediana"]), "text", "e", 12)
        plot.legend([("dot", DATO, "cada reel"), ("band", mix(DATO, plot.surface, .26), "la mitad del medio"), ("tick", C["text"], "mediana, y a la derecha su cifra")])

    return paint


def scatter(reels: List[Reel], model: Dict[str, Any], skip: float | None = None) -> Callable[[Plot], None]:
    """Gancho contra vistas, con lo que se espera en cada punto. ``skip``: el porcentaje que el usuario está mirando."""
    def paint(plot: Plot) -> None:
        shown = [r for r in reels if "salto" in r["datos"]]
        views = [r["datos"]["vistas"] for r in shown]
        left, right, low, high = model["desde"] - 2, model["hasta"] + 2, min(views) * .7, max(views) * 1.3
        plot.bottom -= 16
        x, y = Axis(left, right, plot.left, plot.right), Axis(low, high, plot.bottom, plot.top, True)
        plot.level(y, ticks(low, high, True), MEDIDAS["vistas"].text)
        clamp = lambda v: min(max(v, low), high)
        steps = [left + (right - left) * n / 40 for n in range(41)]
        bands = [with_hook(model, s) for s in steps]
        plot.area([(x(s), y(clamp(b["alto"]))) for s, b in zip(steps, bands)] + [(x(s), y(clamp(b["bajo"]))) for s, b in zip(steps, bands)][::-1], mix(DATO, plot.surface, .16))
        plot.base(x, ticks(left, right, False, 8), lambda v: f"{v:.0f}%")
        plot.text((plot.left + plot.right) / 2, plot.bottom + 32, "gente que se va en los 3 primeros segundos", "faint", "center")
        for r in shown:
            plot.dot(x(r["datos"]["salto"]), y(r["datos"]["vistas"]), DATO)
            plot.hit(x(r["datos"]["salto"]), y(r["datos"]["vistas"]), told(r), r["enlace"])
        plot.line([(x(s), y(clamp(2 ** (model["base"] + model["pendiente"] * s)))) for s in steps], C["text"], 2)
        if skip is not None:
            band = with_hook(model, skip)
            plot.dashes(x(skip), plot.top, x(skip), plot.bottom)
            plot.line([(x(skip), y(clamp(band["bajo"]))), (x(skip), y(clamp(band["alto"])))], C["text"], 4)
        plot.legend([("dot", DATO, "cada reel"), ("line", C["text"], "lo que suele dar"), ("band", mix(DATO, plot.surface, .26), "8 de cada 10 caen aquí")])

    return paint


def links(rows: List[Dict[str, Any]]) -> Callable[[Plot], None]:
    """Qué tan de la mano va cada cosa con las vistas, de -1 a 1, con su margen."""
    def paint(plot: Plot) -> None:
        plot.left, plot.right = max(plot.wide(r["nombre"], 12) for r in rows) + 30, plot.width - 60
        x = Axis(-1, 1, plot.left, plot.right)
        plot.base(x, [-1, -.5, 0, .5, 1], lambda v: {-1: "siempre al revés", 0: "nada que ver", 1: "siempre juntas"}.get(v, ""), lines=True)
        plot.line([(x(0), plot.top), (x(0), plot.bottom)], C["faint"], 1.5)
        for n, r in enumerate(rows):
            y, color = plot.top + FILA * (n + .5), DATO if r["claro"] else C["faint"]
            plot.text(10, y, r["nombre"], "text", size=12)
            plot.line([(x(r["bajo"]), y), (x(r["alto"]), y)], mix(color, plot.surface, .55), 3)
            plot.dot(x(r["valor"]), y, color, not r["claro"], 5)
            sign = f"{r['valor']:+.2f}".replace(".", ",")
            plot.text(plot.width - 8, y, sign, "text", "e", 12)
            margin = f"margen: de {r['bajo']:+.2f} a {r['alto']:+.2f}".replace(".", ",")
            plot.hit(x(r["valor"]), y, [r["nombre"], f"{sign} con las vistas · {margin}", "Parece real" if r["claro"] else "Podría ser casualidad"], size=5)
        plot.legend([("dot", DATO, "parece real"), ("ring", C["faint"], "podría ser casualidad"), ("line", mix(DATO, plot.surface, .55), "margen del 95%")])

    return paint


def fan(found: Dict[str, Any], fresh: List[Reel], ahead: int = 8) -> Callable[[Plot], None]:
    """El pronóstico hecho reel por reel, comparado con lo que pasó, y el rango del que viene."""
    def paint(plot: Plot) -> None:
        tests, form = found["pruebas"], MEDIDAS["vistas"]
        data = [v for t in tests for v in (t["bajo"], t["alto"], t["reel"]["datos"]["vistas"])] + [r["datos"]["vistas"] for r in fresh] + [found["bajo"], found["alto"]]
        low, high = min(data) * .8, max(data) * 1.2
        total = len(tests) + len(fresh) + ahead
        y, x = Axis(low, high, plot.bottom, plot.top + 4, True), Axis(0, total - 1, plot.left + 10, plot.right - 10)
        plot.level(y, ticks(low, high, True), form.text)
        future, start = range(len(tests), total), x(len(tests) - .5)
        plot.area([(x(n), y(t["alto"])) for n, t in enumerate(tests)] + [(x(n), y(t["bajo"])) for n, t in enumerate(tests)][::-1], mix(DATO, plot.surface, .15))
        plot.box(start, y(found["alto"]), x(total - 1) + 8, y(found["bajo"]), mix(DATO, plot.surface, .26), 3)
        plot.line([(x(n), y(t["medio"])) for n, t in enumerate(tests)], mix(C["text"], plot.surface, .45), 1.5)
        plot.line([(start, y(found["medio"])), (x(total - 1) + 8, y(found["medio"]))], C["text"], 2)
        plot.line([(start, plot.top), (start, plot.bottom)], C["faint"], 1)
        for n, t in enumerate(tests):
            views = t["reel"]["datos"]["vistas"]
            plot.dot(x(n), y(views), DATO if t["acierto"] else FUERA)
            plot.hit(x(n), y(views), told(t["reel"], f"Pronóstico: entre {rough(t['bajo'])} y {rough(t['alto'])}. {'Acertó' if t['acierto'] else 'Falló'}"), t["reel"]["enlace"])
        for n, r in zip(future, fresh):
            plot.dot(x(n), y(r["datos"]["vistas"]), DATO, True)
            plot.hit(x(n), y(r["datos"]["vistas"]), told(r, "Todavía suma vistas"), r["enlace"])
        last, said = -99.0, ""
        for n, r in enumerate([t["reel"] for t in tests] + fresh):
            if x(n) > last + 58 and x(n) < plot.right - 70 and r["fecha"] != said:
                plot.text(x(n), plot.bottom + 14, day_text(r["fecha"]), "faint", "center")
                last, said = x(n), r["fecha"]
        plot.text(x(total - 1) + 8, plot.bottom + 14, "los que vienen", "muted", "e")
        plot.legend([("dot", DATO, "acertó"), ("dot", FUERA, "falló"), ("ring", DATO, "todavía suma"), ("line", C["text"], "lo más probable"),
                     ("band", mix(DATO, plot.surface, .26), "aquí deberían caer 8 de cada 10")])

    return paint


def heading(rows: List[Dict[str, Any]]) -> Callable[[Plot], None]:
    """Los reels de esta semana: dónde van y dónde acabarían."""
    form = MEDIDAS["vistas"]

    def paint(plot: Plot) -> None:
        low, high = min(r["vistas"] for r in rows) * .8, max(r["alto"] for r in rows) * 1.15
        plot.left, plot.right = plot.width * .4, plot.width - 78
        x = Axis(low, high, plot.left, plot.right, True)
        plot.base(x, ticks(low, high, True), form.text, lines=True)
        room = int(plot.left / 6.3)
        for n, r in enumerate(rows):
            y = plot.top + FILA * (n + .5)
            plot.text(10, y - 7, short(name_of(r["reel"]), room), "text", size=12)
            age = f"lleva {r['horas']:.0f} horas" if r["horas"] < 48 else f"lleva {r['horas'] / 24:.0f} días"
            plot.text(10, y + 8, age, "faint", size=11)
            plot.box(x(r["bajo"]), y - 6, x(r["alto"]), y + 6, mix(DATO, plot.surface, .26))
            plot.line([(x(r["medio"]), y - 8), (x(r["medio"]), y + 8)], C["text"], 2.5)
            plot.dot(x(r["vistas"]), y, DATO)
            plot.text(plot.width - 8, y, rough(r["medio"]), "text", "e", 12)
            plot.hit(x(r["vistas"]), y, told(r["reel"], f"A la semana: entre {rough(r['bajo'])} y {rough(r['alto'])}"), r["reel"]["enlace"])
            plot.hit(x(r["medio"]), y, [f"Lo más probable a la semana: {rough(r['medio'])}", f"8 de cada 10 veces, entre {rough(r['bajo'])} y {rough(r['alto'])}"], size=5)
        plot.legend([("dot", DATO, "vistas de ahora"), ("band", mix(DATO, plot.surface, .26), "rango a los 7 días"), ("tick", C["text"], "lo más probable, y a la derecha su cifra")])

    return paint
