"""Colores, botones y las piezas con las que se arma cada pantalla."""
from __future__ import annotations

import time
import tkinter as tk
from contextlib import contextmanager, nullcontext
from typing import Any, Callable, Dict, Iterator, List

import customtkinter as ctk

import guionlisys as g

#: La misma paleta de deiLafe: grises y un solo acento.
C = {"bg": "#121212", "surface": "#171717", "raised": "#1f1f1f", "field": "#1a1a1a", "line": "#2b2b2b",
     "hover": "#2a2a2a", "text": "#e7e5e1", "muted": "#9a978f", "faint": "#77746e", "accent_text": "#121212",
     "ok": "#8fb996", "warn": "#d4b26a", "err": "#d98478"}
UI = "Segoe UI"
PRIMARY = {"fg_color": C["text"], "hover_color": "#ffffff", "text_color": C["accent_text"],
           "text_color_disabled": C["accent_text"], "font": (UI, 13, "bold")}
PLAIN = {"fg_color": C["raised"], "hover_color": C["hover"], "text_color": C["text"], "text_color_disabled": C["faint"]}
QUIET = {"fg_color": "transparent", "hover_color": C["hover"], "text_color": C["muted"]}
FIELD = {"fg_color": C["field"], "border_color": C["line"], "border_width": 1, "text_color": C["text"]}
CHECK = {"text_color": C["text"], "fg_color": C["text"], "hover_color": "#ffffff", "checkmark_color": C["accent_text"]}
CHOICE = {"fg_color": C["raised"], "unselected_color": C["raised"], "unselected_hover_color": C["hover"], "selected_color": C["text"],
          "selected_hover_color": "#ffffff", "text_color": C["text"], "font": (UI, 12)}
MENU = {"fg_color": C["raised"], "button_color": C["raised"], "button_hover_color": C["hover"], "text_color": C["text"]}


def scale(widget: tk.Misc) -> float:
    """Lo que Windows agranda las cosas en ese monitor. ctk lo aplica solo; a lo que se hace con tk hay que ponérselo."""
    return ctk.ScalingTracker.get_widget_scaling(widget)


SEGUIDOS, RATO = 12, .5   # ajustes al ancho que se hacen al momento, y en cuántos segundos: con más, la cosa da vueltas o se arrastra el borde
CALMA = 200               # milisegundos hasta el siguiente ajuste cuando se pasa de ahí


def on_width(widget: tk.Misc, action: Callable[[int], Any]) -> None:
    """Hace algo cuando cambia el ancho de una pieza. Es la única forma permitida de reaccionar a un cambio de tamaño.

    Si lo que se hace vuelve a cambiar el ancho, Tk repite sin parar y la ventana se congela: pasó con un aviso largo abajo.
    Aquí hay un fusible: tras unos cuantos ajustes seguidos, los demás esperan, y entre uno y otro la ventana sigue viva.
    """
    recent: List[float] = []
    done, job = 0, ""

    def run() -> None:
        nonlocal done, job
        job = ""
        width = widget.winfo_width()
        if width != done:
            done = width
            recent.append(time.monotonic())
            action(width)

    def changed(_event: Any) -> None:
        nonlocal job
        if job or widget.winfo_width() == done:
            return
        while recent and time.monotonic() - recent[0] > RATO:
            recent.pop(0)
        if len(recent) < SEGUIDOS:
            run()
        else:
            job = widget.after(CALMA, lambda: widget.winfo_exists() and run())

    widget.bind("<Configure>", changed, add="+")


def back(widget: Any) -> str:
    """El color de fondo que se ve en un contenedor."""
    color = getattr(widget, "_fg_color", "transparent")
    return color if isinstance(widget, ctk.CTkFrame) and color != "transparent" else widget.tk.call(widget._w, "cget", "-bg")


def pixels(value: Any, by: float) -> Any:
    return tuple(round(v * by) for v in value) if isinstance(value, tuple) else round(value * by)


def mark(buttons: ctk.CTkSegmentedButton, choice: str) -> None:
    """Marca la opción elegida, que va en claro: su letra tiene que ser oscura."""
    buttons.set(choice)
    for name, button in buttons._buttons_dict.items():
        button.configure(text_color=C["accent_text"] if name == choice else C["text"])


def choice(parent: Any, options: List[str], chosen: str, pick: Callable[[str], Any], **look: Any) -> ctk.CTkSegmentedButton:
    """Botones de los que se elige uno."""
    def picked(name: str) -> None:
        mark(buttons, name)
        pick(name)

    buttons = ctk.CTkSegmentedButton(parent, values=options, command=picked, **{**CHOICE, "height": 30, **look})
    mark(buttons, chosen)
    return buttons


@contextmanager
def renew(area: ctk.CTkScrollableFrame, top: bool = False) -> Iterator[None]:
    """Cambia todo lo que hay en una zona con desplazamiento, sin que se vea a medias. ``top``: que quede arriba y no donde estaba."""
    canvas, inside = area._parent_canvas, area._create_window_id
    place = 0 if top else canvas.yview()[0]
    canvas.itemconfigure(inside, state="hidden")  # escondida no se redibuja con cada cosa que se quita o se pone: tarda la mitad
    for child in area.winfo_children():
        child.destroy()
    try:
        yield
    finally:
        canvas.itemconfigure(inside, state="normal")
        area.after(20, lambda: area.winfo_exists() and canvas.yview_moveto(place))


class Cards:
    """Textos, tarjetas y filas. Van con tk y no con ctk: en una pantalla hay cientos y así abre varias veces más rápido."""

    body: Any

    def text(self, parent: Any, message: str, color: str = "text", size: int = 13, bold: bool = False, **pack: Any) -> tk.Label:
        """Un texto que ocupa el ancho y se parte solo. Con ``side``, uno corto en una fila."""
        by = scale(parent)
        label = tk.Label(parent, text=message, fg=C[color], bg=back(parent), font=(UI, -round(size * by), *(["bold"] if bold else [])), justify="left",
                         anchor="w", bd=0, padx=0, pady=0)
        pack = {"padx": 0 if "side" in pack else 16, "pady": 0, **({} if "side" in pack else {"fill": "x"}), **pack}
        label.pack(**{**pack, "padx": pixels(pack["padx"], by), "pady": pixels(pack["pady"], by)})
        if "fill" in pack:
            label.configure(width=1)  # el ancho lo manda dónde está: si lo pidiera el texto, al partirse volvería a mover todo
            on_width(label, lambda width: label.configure(wraplength=width))
        return label

    def link(self, parent: Any, message: str, command: Callable[[], Any], color: str = "muted", size: int = 12, **pack: Any) -> tk.Label:
        """Un botón discreto, solo texto."""
        label = self.text(parent, message, color, size, **{"side": "left", **pack})
        label.configure(cursor="hand2", padx=round(6 * scale(parent)), pady=round(3 * scale(parent)))
        plain = label["bg"]
        label.bind("<Enter>", lambda _e: label.configure(bg=C["hover"]))
        label.bind("<Leave>", lambda _e: label.configure(bg=plain))
        label.bind("<ButtonRelease-1>", lambda _e: command())
        return label

    def row(self, parent: Any, **pack: Any) -> tk.Frame:
        frame, by = tk.Frame(parent, bg=back(parent)), scale(parent)
        pack = {"fill": "x", "padx": 16, "pady": 0, **pack}
        frame.pack(**{**pack, "padx": pixels(pack["padx"], by), "pady": pixels(pack["pady"], by)})
        return frame

    def card(self, title: str = "", note: str = "", parent: Any = None) -> ctk.CTkFrame:
        box = ctk.CTkFrame(parent or self.body, fg_color=C["surface"], corner_radius=8)
        box.pack(fill="x", pady=(0, 12), padx=(0, 8))
        if title:
            self.text(box, title, size=14, bold=True, pady=(12, 2 if note else 8))
        if note:
            self.text(box, note, "muted", 12, pady=(0, 8))
        return box

    def tiles(self, parent: Any, items: List[tuple]) -> None:
        """Cifras grandes en fila: (cifra, qué es, detalle, color del detalle)."""
        row = self.row(parent, pady=(4, 12))
        for n, (value, caption, detail, color) in enumerate(items):
            row.grid_columnconfigure(n, weight=1, uniform="tile")
            tile = tk.Frame(row, bg=back(parent))
            tile.grid(row=0, column=n, sticky="nsew")
            self.text(tile, value, size=24, bold=True, padx=0)
            self.text(tile, caption, "muted", 12, padx=(0, 10))
            if detail:
                self.text(tile, detail, color, 12, padx=(0, 10))

    def table(self, parent: Any, rows: List[List[str]]) -> None:
        """Una tabla de cifras: la primera fila son los títulos y la primera columna, los nombres."""
        grid, by = self.row(parent, pady=(0, 14)), scale(parent)
        for y, cells in enumerate(rows):
            for x, cell in enumerate(cells):
                grid.grid_columnconfigure(x, weight=2 if x == 0 else 1)
                tk.Label(grid, text=cell, bg=back(parent), fg=C["muted" if y == 0 or x == 0 else "text"], font=(UI, -round(13 * by)), anchor="w" if x == 0 else "e",
                         bd=0).grid(row=y, column=x, sticky="ew", pady=round(3 * by), padx=(0, round(10 * by)))

    def button(self, parent: Any, message: str, command: Callable[[], Any], look: Dict[str, Any] = PLAIN, width: int = 100, **pack: Any) -> ctk.CTkButton:
        button = ctk.CTkButton(parent, text=message, width=width, height=pack.pop("height", 30), command=command, **look)
        button.pack(**{"side": "left", **pack})
        return button

    def flash(self, button: ctk.CTkButton, said: str) -> None:
        """Cambia el nombre de un botón un momento: «Copiado»."""
        name = button.cget("text")
        if name != said:
            button.configure(text=said)
            button.after(1600, lambda: button.winfo_exists() and button.configure(text=name))


class Page(ctk.CTkFrame, Cards):
    """Una pantalla. Se construye la primera vez que se abre y solo se rehace si cambió algo mientras no se veía."""

    title = note = ""
    scroll = True

    def __init__(self, app: Any, parent: Any) -> None:
        super().__init__(parent, fg_color=C["bg"], corner_radius=0)
        self.app, self.stale = app, True
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=(4, 12), pady=(2, 12))
        self.actions = ctk.CTkFrame(head, fg_color="transparent", height=1)
        self.actions.pack(side="right", anchor="n")
        self.text(head, self.title, size=20, bold=True, padx=0)
        self.subtitle = self.text(head, self.note, "muted", 12, padx=0, pady=(2, 0))
        if self.scroll:
            self.body = ctk.CTkScrollableFrame(self, fg_color=C["bg"], scrollbar_button_color=C["line"], corner_radius=0)
        else:
            self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.grid(row=1, column=0, sticky="nsew")
        self.build()

    def build(self) -> None:
        """Lo que se pone una sola vez."""

    def fill(self) -> None:
        """Lo que depende de los datos."""

    def refresh(self) -> None:
        self.stale = False
        with renew(self.body) if self.scroll else nullcontext():
            try:
                self.fill()
            except (g.GuionlisysError, OSError) as exc:
                self.text(self.body, str(exc), "err") if self.scroll else self.app.say(str(exc), "err")

    def guard(self, action: Callable[[], Any]) -> Any:
        """Hace algo y, si falla, lo dice abajo. None si falló."""
        try:
            return action()
        except (g.GuionlisysError, OSError) as exc:
            self.app.say(str(exc), "err")
            return None
