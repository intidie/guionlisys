"""La ventana Guiones: los guiones creados, listos para copiar o abrir en deiLafe."""
from __future__ import annotations

import webbrowser
from typing import Any, Callable, Dict

import customtkinter as ctk

import aprendizaje
import guionista
import guionlisys as g
import instagram
from estilo import C, PLAIN, PRIMARY, QUIET, UI, Window

FILAS = 6


class Scripts(Window):
    def __init__(self, app: Any) -> None:
        super().__init__(app, "Guiones", "820x740")
        self.minsize(700, 420)
        self.shown = FILAS
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(16, 6))
        ctk.CTkLabel(row, text="Tus guiones", font=(UI, 15, "bold"), text_color=C["text"]).pack(side="left")
        self.auto = ctk.CTkCheckBox(row, text="Abrir deiLafe al terminar un guion", text_color=C["text"], fg_color=C["text"],
                                    hover_color="#ffffff", checkmark_color=C["accent_text"],
                                    command=lambda: g.save_option("abrir_deilafe", bool(self.auto.get())))
        if g.load_option("abrir_deilafe", True):
            self.auto.select()
        self.auto.pack(side="right")
        ctk.CTkButton(row, text="Lo que ha aprendido", width=150, command=app.open_lessons, **PLAIN).pack(side="right", padx=(0, 16))
        self.message = ctk.CTkLabel(self, text="", text_color=C["muted"], anchor="w", justify="left", wraplength=760, height=18)
        self.message.pack(fill="x", padx=20)
        self.list = ctk.CTkScrollableFrame(self, fg_color=C["bg"], scrollbar_button_color=C["line"])
        self.list.pack(fill="both", expand=True, padx=(12, 8), pady=(0, 12))
        self.refresh()

    def say(self, message: str, kind: str = "muted") -> None:
        self.message.configure(text=message, text_color=C[kind])

    def _try(self, action: Callable[[], Any]) -> Any:
        try:
            return action()
        except (g.GuionlisysError, OSError) as exc:
            self.say(str(exc), "err")
            return None

    def refresh(self) -> None:
        for child in self.list.winfo_children():
            child.destroy()
        scripts = self._try(guionista.load)
        if scripts is None:
            return
        self.scripts = scripts
        self.reels = {r["gancho"]: r for r in self._try(g.load_results) or [] if r["reel"] and r["gancho"]}
        if not scripts:
            ctk.CTkLabel(self.list, text="Aquí quedan tus guiones.\nPulsa «Crear guion» en cualquier idea.", text_color=C["faint"],
                         font=(UI, 14)).pack(pady=100)
        for script in scripts[:self.shown]:
            self._card(script)
        if len(scripts) > self.shown:
            ctk.CTkButton(self.list, text=f"Ver más ({len(scripts) - self.shown})", command=self._more, **QUIET).pack(pady=8)
        self.list._parent_canvas.yview_moveto(0)

    def _more(self) -> None:
        self.shown += FILAS
        self.refresh()

    def _card(self, script: Dict[str, Any]) -> None:
        box = ctk.CTkFrame(self.list, fg_color=C["surface"])
        box.pack(fill="x", pady=(0, 12), padx=(8, 6))
        self.text(box, script["titulo"], size=16, bold=True, pady=(12, 0))
        self.text(box, f"{script['palabras']} palabras · ~{script['segundos']} s · tono {script['tono']} · {script['fecha']}", "faint", 12)
        if reel := self.reels.get(script["gancho"]):
            views = f" · {instagram.number(reel['datos']['vistas'], 'vistas')} vistas" if reel["datos"].get("vistas") else ""
            self.text(box, f"Publicado el {reel['fecha']}{views}", "ok", 12)
        for warning in script["avisos"]:
            self.text(box, f"Revisa: {warning}", "warn", 12, pady=(2, 0))
        if script.get("estrategia", "").startswith("con: "):
            self.text(box, f"Prueba la estrategia «{script['estrategia'][5:]}»", "ok", 12, pady=(2, 0))
        self._box(box, script["guion"], 200, 14)

        foot = ctk.CTkFrame(box, fg_color="transparent")
        foot.pack(fill="x", padx=16, pady=(0, 8))
        ctk.CTkButton(foot, text="Abrir en deiLafe", width=140, command=lambda: self.deilafe(script), **PRIMARY).pack(side="left")
        for name, value in (("Copiar guion", script["guion"]), ("Copiar pie", script["pie"]), ("Copiar título", script["titulo"])):
            button = ctk.CTkButton(foot, text=name, width=100, **PLAIN)
            button.configure(command=lambda b=button, v=value, n=name: self.copy(b, n, v))
            button.pack(side="left", padx=(8, 0))
        ctk.CTkButton(foot, text="Borrar", width=60, command=lambda: self.remove(script), **QUIET).pack(side="right")

        if script["otros_ganchos"]:
            self.text(box, "Otros ganchos para probar", "muted", 12, pady=(4, 0))
            for hook in script["otros_ganchos"]:
                line = ctk.CTkFrame(box, fg_color="transparent")
                line.pack(fill="x", padx=16, pady=1)
                ctk.CTkButton(line, text="Usar", width=50, height=24, command=lambda h=hook: self.use(script, h), **PLAIN).pack(side="left")
                self.text(line, hook, side="left", padx=10, wrap=640)
        line = ctk.CTkFrame(box, fg_color="transparent")
        line.pack(fill="x", padx=16, pady=(10, 2))
        dislike = ctk.CTkEntry(line, placeholder_text="¿Qué no te gustó? Escríbelo y no lo repite", height=30, fg_color=C["field"],
                               border_color=C["line"], border_width=1, text_color=C["text"])
        dislike.pack(side="left", fill="x", expand=True)
        dislike.bind("<Return>", lambda _e: self.teach(dislike, script))
        ctk.CTkButton(line, text="Que aprenda", width=100, height=30, command=lambda: self.teach(dislike, script), **PLAIN).pack(
            side="left", padx=(8, 0))
        self.text(box, "Pie de Instagram", "muted", 12, pady=(8, 0))
        self._box(box, script["pie"], 110, 13)
        if script["respaldo"]:
            self.text(box, "Qué dicen tus números", "muted", 12)
            for line in script["respaldo"]:
                self.text(box, f"•  {line}", pady=1)
        links = ctk.CTkFrame(box, fg_color="transparent")
        links.pack(fill="x", padx=8, pady=(6, 10))
        for url in script["fuentes"]:
            if url.startswith(("https://", "http://")):
                ctk.CTkButton(links, text=url.split("/")[2].removeprefix("www."), width=40, height=24,
                              command=lambda u=url: webbrowser.open(u), **{**QUIET, "text_color": C["ok"]}).pack(side="left")

    def _box(self, parent: Any, content: str, height: int, size: int) -> None:
        box = ctk.CTkTextbox(parent, height=height, wrap="word", fg_color=C["field"], text_color=C["text"], font=(UI, size))
        box.insert("1.0", content)
        box.configure(state="disabled")
        box.pack(fill="x", padx=16, pady=(6, 10))

    def copy(self, button: ctk.CTkButton, name: str, value: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(value)
        self.update_idletasks()
        button.configure(text="Copiado")
        self.after(1600, lambda: button.winfo_exists() and button.configure(text=name))

    def use(self, script: Dict[str, Any], hook: str) -> None:
        self._try(lambda: guionista.use_hook(script, hook))
        self.after(10, self.refresh)  # después: no se puede destruir el botón que se está pulsando
        self.say("Gancho cambiado. Si ya tenías deiLafe abierto, vuelve a pulsar «Abrir en deiLafe».", "ok")

    def teach(self, entry: ctk.CTkEntry, script: Dict[str, Any]) -> None:
        text = entry.get()
        if self._try(lambda: aprendizaje.add_rule(text, script["titulo"]) or True):
            entry.delete(0, "end")
            self.say("Aprendido: lo tendrá en cuenta desde el próximo guion.", "ok")
            self.app.lessons_changed()

    def deilafe(self, script: Dict[str, Any]) -> None:
        self.say("Abriendo deiLafe…")
        self._try(lambda: guionista.open_deilafe(script))

    def remove(self, script: Dict[str, Any]) -> None:
        self._try(lambda: guionista.save([s for s in guionista.load() if s != script]))
        self.refresh()


class Lessons(Window):
    """Las reglas que la IA lee antes de cada guion: se ven, se añaden y se borran."""

    def __init__(self, app: Any) -> None:
        super().__init__(app, "Lo que ha aprendido", "640x560")
        self.minsize(520, 360)
        ctk.CTkLabel(self, text="Lo que ha aprendido de ti", font=(UI, 15, "bold"), text_color=C["text"]).pack(anchor="w", padx=20, pady=(16, 0))
        ctk.CTkLabel(self, text="Lo lee antes de escribir cada guion. Sale de lo que cambias en deiLafe y de lo que le dices que no te gustó.\n"
                                "Si una regla está mal, bórrala.", text_color=C["muted"], justify="left").pack(anchor="w", padx=20)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=10)
        self.new = ctk.CTkEntry(row, placeholder_text="Añade una regla: «no empieces con una pregunta»", height=32, fg_color=C["field"],
                                border_color=C["line"], border_width=1, text_color=C["text"])
        self.new.pack(side="left", fill="x", expand=True)
        self.new.bind("<Return>", lambda _e: self.add())
        ctk.CTkButton(row, text="Añadir", width=80, height=32, command=self.add, **PLAIN).pack(side="left", padx=(8, 0))
        self.message = ctk.CTkLabel(self, text="", text_color=C["muted"], anchor="w", height=18)
        self.message.pack(fill="x", padx=20)
        self.list = ctk.CTkScrollableFrame(self, fg_color=C["bg"], scrollbar_button_color=C["line"])
        self.list.pack(fill="both", expand=True, padx=(12, 8), pady=(0, 12))
        self.refresh()
        if g.has_ai():
            self.message.configure(text="Mirando qué cambiaste en deiLafe…")
            app.background.start(aprendizaje.learn_from_corrections, self._learned)

    def _learned(self, read: int | None, error: Exception | None) -> None:
        if self.winfo_exists():
            self.message.configure(text=str(error) if error else "", text_color=C["err"])
            if read:
                self.app.lessons_changed()

    def refresh(self) -> None:
        for child in self.list.winfo_children():
            child.destroy()
        try:
            rules = aprendizaje.rules()
        except g.GuionlisysError as exc:
            self.message.configure(text=str(exc), text_color=C["err"])
            return
        if not rules:
            ctk.CTkLabel(self.list, text="Todavía nada.\nCorrige un guion en deiLafe o dile qué no te gustó.", text_color=C["faint"],
                         font=(UI, 14)).pack(pady=80)
        for rule in rules:
            box = ctk.CTkFrame(self.list, fg_color=C["surface"])
            box.pack(fill="x", pady=(0, 8), padx=(8, 6))
            ctk.CTkButton(box, text="Borrar", width=60, command=lambda r=rule: self.remove(r), **QUIET).pack(side="right", padx=8)
            self.text(box, rule["regla"], wrap=460, pady=(10, 0))
            source = "Lo dijiste tú" if rule["fija"] else f"Lo corregiste {rule['veces']} {'vez' if rule['veces'] == 1 else 'veces'}"
            self.text(box, source + (f" · {rule['de']}" if rule["de"] else ""), "faint", 12, pady=(0, 10), wrap=460)

    def add(self) -> None:
        self._change(lambda: aprendizaje.add_rule(self.new.get()))
        self.new.delete(0, "end")

    def remove(self, rule: Dict[str, Any]) -> None:
        self._change(lambda: aprendizaje.remove_rule(rule["regla"]))

    def _change(self, action: Callable[[], None]) -> None:
        try:
            action()
            self.message.configure(text="")
        except (g.GuionlisysError, OSError) as exc:
            self.message.configure(text=str(exc), text_color=C["err"])
        self.after(10, self.app.lessons_changed)
