"""Las pantallas Guiones y Lo aprendido."""
from __future__ import annotations

import tkinter as tk
import webbrowser
from typing import Any, Dict, List

import customtkinter as ctk

import aprendizaje
import guionista
import guionlisys as g
import instagram
from estilo import C, CHECK, FIELD, PRIMARY, QUIET, UI, Page, renew, scale
from tabla import Table


class Scripts(Page):
    """A la izquierda, la lista; a la derecha, el guion elegido."""

    title, note, scroll = "Guiones", "Los guiones creados, listos para deiLafe.", False

    def build(self) -> None:
        self.auto = ctk.CTkCheckBox(self.actions, text="Abrir deiLafe al terminar", **CHECK,
                                    command=lambda: g.save_option("abrir_deilafe", bool(self.auto.get())))
        if g.load_option("abrir_deilafe", True):
            self.auto.select()
        self.auto.pack()
        self.body.grid_columnconfigure(0, weight=4, uniform="col")
        self.body.grid_columnconfigure(1, weight=9, uniform="col")
        self.body.grid_rowconfigure(0, weight=1)
        self.list = Table(self.body, (("titulo", "Guion", 0, "w"), ("estado", "", 84, "e")), self.open)
        self.list.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.detail = ctk.CTkScrollableFrame(self.body, fg_color=C["bg"], scrollbar_button_color=C["line"], corner_radius=0)
        self.detail.grid(row=0, column=1, sticky="nsew")
        self.chosen = ""

    def fill(self) -> None:
        self.scripts = guionista.load()
        self.reels = {r["gancho"]: r for r in g.load_results() if r["reel"] and r["gancho"]}
        self.list.show([{"titulo": s["titulo"], "estado": self._state(s)[0], "color": self._state(s)[1]} for s in self.scripts])
        if not self.scripts:
            with renew(self.detail):
                self.text(self.detail, "Aquí quedan tus guiones.\nPulsa «Crear guion» en cualquier idea.", "faint", 14, pady=80)
            return
        self.list.pick(next((n for n, s in enumerate(self.scripts) if s["fecha"] + s["titulo"] == self.chosen), 0))

    def _state(self, script: Dict[str, Any]) -> tuple:
        reel = self.reels.get(script["gancho"])
        if not reel:
            return "por grabar", "text"
        return (f"{instagram.number(reel['datos']['vistas'], 'vistas')} vistas" if reel["datos"].get("vistas") else "publicado"), "ok"

    def newest(self) -> None:
        """Abre el que se acaba de escribir."""
        self.chosen = ""
        self.refresh()

    def open(self, number: int) -> None:
        script = self.scripts[number]
        self.chosen = script["fecha"] + script["titulo"]
        with renew(self.detail, top=True):
            self._script(script)

    def _script(self, script: Dict[str, Any]) -> None:
        box = ctk.CTkFrame(self.detail, fg_color=C["surface"], corner_radius=8)
        box.pack(fill="x", padx=(0, 8), pady=(0, 12))
        self.text(box, script["titulo"], size=17, bold=True, pady=(12, 0))
        self.text(box, f"{script['palabras']} palabras · ~{script['segundos']} s · tono {script['tono']} · {script['fecha']}", "faint", 12)
        if reel := self.reels.get(script["gancho"]):
            self.text(box, f"Publicado el {reel['fecha']} · {self._state(script)[0]}", "ok", 12)
        for warning in script["avisos"]:
            self.text(box, f"Revisa: {warning}", "warn", 12, pady=(2, 0))
        if script.get("estrategia", "").startswith("con: "):
            self.text(box, f"Prueba la estrategia «{script['estrategia'][5:]}»", "ok", 12, pady=(2, 0))
        foot = self.row(box, pady=(10, 0))
        self.button(foot, "Abrir en deiLafe", lambda: self.deilafe(script), PRIMARY, 140)
        for name, value in (("Copiar guion", script["guion"]), ("Copiar pie", script["pie"]), ("Copiar título", script["titulo"])):
            button = self.button(foot, name, lambda: None, padx=(8, 0))
            button.configure(command=lambda b=button, v=value: self.copy(b, v))
        self.link(foot, "Borrar", lambda: self.remove(script), side="right")
        self._read(box, script["guion"], 15)
        if script["otros_ganchos"]:
            self.text(box, "Otros ganchos para probar", "muted", 12, pady=(4, 2))
            for hook in script["otros_ganchos"]:
                line = self.row(box, pady=1)
                self.link(line, "Usar", lambda h=hook: self.use(script, h), "ok")
                self.text(line, hook, side="left", padx=6, fill="x", expand=True)
        line = self.row(box, pady=(10, 0))
        dislike = ctk.CTkEntry(line, placeholder_text="¿Qué no te gustó? Escríbelo y no lo repite", height=30, **FIELD)
        self.button(line, "Que aprenda", lambda: self.teach(dislike, script), side="right", padx=(8, 0))
        dislike.pack(side="left", fill="x", expand=True)
        dislike.bind("<Return>", lambda _e: self.teach(dislike, script))
        self.text(box, "Pie de Instagram", "muted", 12, pady=(12, 0))
        self._read(box, script["pie"], 13)
        if script["respaldo"]:
            self.text(box, "Qué dicen tus números", "muted", 12)
            for line in script["respaldo"]:
                self.text(box, f"•  {line}", pady=1)
        links = self.row(box, padx=10, pady=(8, 12))
        for url in script["fuentes"]:
            if url.startswith(("https://", "http://")):
                self.link(links, url.split("/")[2].removeprefix("www."), lambda u=url: webbrowser.open(u), "ok")

    def _read(self, parent: Any, content: str, size: int) -> None:
        """Un texto entero a la vista, que se puede seleccionar."""
        by = scale(parent)
        area = tk.Text(parent, wrap="word", bg=C["field"], fg=C["text"], font=(UI, -round(size * by)), bd=0, highlightthickness=0, height=4, padx=round(12 * by),
                       pady=round(10 * by), spacing2=round(3 * by), selectbackground=C["muted"], selectforeground=C["bg"], cursor="arrow")
        area.insert("1.0", content)
        area.configure(state="disabled")
        area.pack(fill="x", padx=round(16 * by), pady=(round(8 * by), round(10 * by)))

        def grow(_event: Any = None) -> None:
            lines = area.count("1.0", "end", "displaylines")
            lines = lines[0] if isinstance(lines, tuple) else lines
            if lines and lines != int(area.cget("height")):
                area.configure(height=lines)

        area.bind("<Configure>", grow)
        # Sin esto, la rueda del mouse se queda en el texto y la página no baja.
        area.bind("<MouseWheel>", lambda e: (self.detail._mouse_wheel_all(e), "break")[1])

    def copy(self, button: ctk.CTkButton, value: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(value)
        self.update_idletasks()
        self.flash(button, "Copiado")

    def use(self, script: Dict[str, Any], hook: str) -> None:
        if self.guard(lambda: guionista.use_hook(script, hook) or True):
            self.app.changed("Guiones", "Reels")
            self.app.say("Gancho cambiado. Si ya tenías deiLafe abierto, vuelve a pulsar «Abrir en deiLafe».", "ok")

    def teach(self, entry: ctk.CTkEntry, script: Dict[str, Any]) -> None:
        text = entry.get()
        if self.guard(lambda: aprendizaje.add_rule(text, script["titulo"]) or True):
            entry.delete(0, "end")
            self.app.say("Aprendido: lo tendrá en cuenta desde el próximo guion.", "ok")
            self.app.changed("Lo aprendido", "Estrategias")

    def deilafe(self, script: Dict[str, Any]) -> None:
        self.app.say("Abriendo deiLafe…")
        self.guard(lambda: guionista.open_deilafe(script))

    def remove(self, script: Dict[str, Any]) -> None:
        self.guard(lambda: guionista.save([s for s in guionista.load() if s != script]))
        self.app.changed("Guiones")


class Lessons(Page):
    """Las reglas que la IA lee antes de cada guion: se ven, se añaden y se borran."""

    title, note = "Lo aprendido", "Lo lee antes de escribir cada guion. Sale de lo que cambias en deiLafe y de lo que le dices que no te gustó. Si una regla está mal, bórrala."

    def fill(self) -> None:
        row = self.row(self.body, padx=(0, 8), pady=(0, 10))
        self.new = ctk.CTkEntry(row, placeholder_text="Añade una regla: «no empieces con una pregunta»", height=32, **FIELD)
        self.button(row, "Añadir", self.add, width=80, height=32, side="right", padx=(8, 0))
        self.new.pack(side="left", fill="x", expand=True)
        self.new.bind("<Return>", lambda _e: self.add())
        rules: List[Dict[str, Any]] = aprendizaje.rules()
        if not rules:
            self.text(self.body, "Todavía nada. Corrige un guion en deiLafe o dile qué no te gustó.", "faint", 14, pady=60)
        for rule in rules:
            box = self.card()
            line = self.row(box, pady=(10, 0))
            self.link(line, "Borrar", lambda r=rule: self.change(lambda: aprendizaje.remove_rule(r["regla"])), side="right")
            self.text(line, rule["regla"], side="left", fill="x", expand=True)
            source = "Lo dijiste tú" if rule["fija"] else f"Lo corregiste {rule['veces']} {'vez' if rule['veces'] == 1 else 'veces'}"
            self.text(box, source + (f" · {rule['de']}" if rule["de"] else ""), "faint", 12, pady=(0, 10))

    def opened(self) -> None:
        """Cada vez que se entra, mira si el usuario corrigió algo en deiLafe."""
        if g.has_ai():
            self.app.background.start(aprendizaje.learn_from_corrections, self._learned)

    def _learned(self, read: int | None, error: Exception | None) -> None:
        if error:
            self.app.say(str(error), "err")
        elif read:
            self.app.changed("Lo aprendido", "Estrategias")

    def add(self) -> None:
        self.change(lambda: aprendizaje.add_rule(self.new.get()))

    def change(self, action: Any) -> None:
        if self.guard(lambda: action() or True):
            self.after(10, lambda: self.app.changed("Lo aprendido", "Estrategias"))  # después: no se puede destruir el botón que se está pulsando
