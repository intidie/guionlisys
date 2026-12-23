"""La ventana Guiones: los guiones creados, listos para copiar o abrir en deiLafe."""
from __future__ import annotations

import webbrowser
from typing import Any, Callable, Dict

import customtkinter as ctk

import guionista
import guionlisys as g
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
        for warning in script["avisos"]:
            self.text(box, f"Revisa: {warning}", "warn", 12, pady=(2, 0))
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

    def deilafe(self, script: Dict[str, Any]) -> None:
        self.say("Abriendo deiLafe…")
        self._try(lambda: guionista.open_deilafe(script))

    def remove(self, script: Dict[str, Any]) -> None:
        self._try(lambda: guionista.save([s for s in guionista.load() if s != script]))
        self.refresh()
