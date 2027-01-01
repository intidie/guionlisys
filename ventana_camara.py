"""La pantalla En persona: ideas y guiones para los videos que graba el usuario."""
from __future__ import annotations

import webbrowser
from typing import Any, Dict, List

import customtkinter as ctk

import camara
from estilo import C, FIELD, MENU, PRIMARY, QUIET, UI, Page, renew

PISTA = "Opcional: qué tienes a mano, qué te pasó o qué quieres contar"


class Camera(Page):
    title, note, scroll = "En persona", "Videos que grabas tú, hablando a la cámara: qué decir, dónde pararte y qué prueba mostrar.", False

    def build(self) -> None:
        self.body.grid_columnconfigure(0, weight=1)
        self.body.grid_rowconfigure(1, weight=1)
        box = ctk.CTkFrame(self.body, fg_color=C["surface"], corner_radius=8)
        box.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=(0, 12))
        row = self.row(box, pady=(14, 14))
        self.go = ctk.CTkButton(row, text="Dame ideas", height=38, width=130, command=self.ask, **PRIMARY)
        self.go.pack(side="right", padx=(8, 0))
        self.kind = ctk.CTkOptionMenu(row, values=[camara.TODOS, *camara.TIPOS], width=180, height=38, **MENU)
        self.kind.set(camara.TODOS)
        self.kind.pack(side="right", padx=(8, 0))
        self.about = ctk.CTkEntry(row, placeholder_text=PISTA, height=38, font=(UI, 14), **FIELD)
        self.about.pack(side="left", fill="x", expand=True)
        self.about.bind("<Return>", lambda _e: self.ask())
        self.list = ctk.CTkScrollableFrame(self.body, fg_color=C["bg"], scrollbar_button_color=C["line"], corner_radius=0)
        self.list.grid(row=1, column=0, sticky="nsew")
        self.open_one = self.writing = ""

    def fill(self) -> None:
        rows = self.guard(camara.load) or []
        rows.sort(key=lambda r: r["grabado"])
        with renew(self.list):
            if not rows:
                self.text(self.list, "Aquí salen las ideas para grabarte.\n\nEscribe qué tienes a mano, o pulsa «Dame ideas».", "faint", 14, pady=100)
            for idea in rows:
                self._card(idea)

    def _card(self, idea: Dict[str, Any]) -> None:
        box, script, key = self.card(parent=self.list), idea["guion"], idea["titulo"] + idea["gancho"]
        head = self.row(box, pady=(8, 0))
        self.link(head, "Quitar", lambda: self._do(lambda: camara.remove(idea)), side="right")
        if script:
            self.link(head, "✓ Grabado" if idea["grabado"] else "Ya lo grabé", lambda: self._do(lambda: camara.change(idea, grabado=not idea["grabado"])), "ok" if idea["grabado"] else "muted", side="right")
        self.text(head, " · ".join(filter(None, (idea["tipo"], idea["titulo"]))), "muted", 12, side="left", fill="x", expand=True)
        self.text(box, f"«{idea['gancho']}»", size=17, bold=True, pady=(2, 4))
        if idea["grabado"] and self.open_one != key:
            self.row(box, pady=(0, 8))
            return
        self.text(box, idea["historia"], pady=(0, 4))
        for label, field in (("Dónde", "lugar"), ("Se ve", "mostrar"), ("Por qué lo mandarían", "porque")):
            if idea[field]:
                self.text(box, f"{label}: {idea[field]}", "muted", pady=(0, 2))
        if not script and idea["tipo"] != camara.MARCA:
            self.text(box, "Todavía sin comprobar: al escribir el guion se busca si es cierto.", "warn", 12, pady=(2, 0))
        foot = self.row(box, padx=(10, 16), pady=(6, 12))
        if not script:
            busy = self.writing == key
            make = self.button(foot, "Escribiendo…" if busy else "Escribir el guion", lambda: self.write(idea), PRIMARY, 140, side="right")
            make.configure(state="disabled" if self.writing else "normal")
            return
        copy = self.button(foot, "Copiar hoja de grabación", lambda: None, PRIMARY, 180, side="right")
        copy.configure(command=lambda: self.copy(copy, camara.sheet(script)))
        caption = self.button(foot, "Copiar pie", lambda: None, QUIET, 90, side="right", padx=6)
        caption.configure(command=lambda: self.copy(caption, script["pie"]))
        self.link(foot, "Cerrar el guion" if self.open_one == key else "Ver el guion", lambda: self._open("" if self.open_one == key else key), "ok")
        if self.open_one == key:
            self._script(box, script)

    def _script(self, box: Any, script: Dict[str, Any]) -> None:
        for warning in script["avisos"]:
            self.text(box, f"Revisa: {warning}", "warn", 12, pady=(0, 2))
        if script["preparar"]:
            self.text(box, "Antes de grabar: " + " · ".join(script["preparar"]), "muted", pady=(4, 8))
        for n, part in enumerate(script["partes"], 1):
            self.text(box, f"{n}. {part['momento']}", "ok", 12, pady=(6, 0))
            self.text(box, part["decir"], size=15)
            if seen := " · ".join(filter(None, (part["plano"], part["mostrar"] and f"se ve: {part['mostrar']}"))):
                self.text(box, seen, "faint", 12)
        self.text(box, "Cuando lo grabes, súbelo en deiLafe → Reportajes: corta silencios y errores, y pone los subtítulos.", "muted", 12, pady=(10, 4))
        links = self.row(box, padx=10, pady=(0, 12))
        for url in script["fuentes"]:
            if url.startswith(("https://", "http://")):
                self.link(links, url.split("/")[2].removeprefix("www."), lambda u=url: webbrowser.open(u), "ok")

    # -------------------------------------------------------------- acciones

    def _open(self, key: str) -> None:
        self.open_one = key
        self.after(10, self.refresh)  # después: no se puede destruir el enlace que se está pulsando

    def _do(self, action: Any) -> None:
        if self.guard(lambda: action() or True):
            self.after(10, self.refresh)

    def copy(self, button: ctk.CTkButton, text: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update_idletasks()
        self.flash(button, "Copiado")

    def _said(self, error: Exception) -> None:
        self.app.say(str(error) if isinstance(error, (camara.g.GuionlisysError, OSError)) else f"No salió: {type(error).__name__}", "err")

    def ask(self) -> None:
        if self.go.cget("state") == "disabled" or not self.app.ready():
            return
        kind, about = self.kind.get(), self.about.get().strip()
        self.go.configure(state="disabled", text="Pensando…")

        def done(new: List[Dict[str, Any]] | None, error: Exception | None) -> None:
            self.go.configure(state="normal", text="Dame ideas")
            if error:
                self._said(error)
                return
            self.app.say(f"{len(new)} ideas para grabarte.", "ok")
            self.refresh()
            self.after(40, lambda: self.list._parent_canvas.yview_moveto(0))

        self.app.background.start(lambda: camara.ideas(kind, about, on_step=lambda m: self.app.background.send(self.app.say, m)), done)

    def write(self, idea: Dict[str, Any]) -> None:
        if self.writing or not self.app.ready():
            return
        self.writing = idea["titulo"] + idea["gancho"]
        self.after(10, self.refresh)

        def done(script: Dict[str, Any] | None, error: Exception | None) -> None:
            key, self.writing = self.writing, ""
            if error:
                self._said(error)
            else:
                self.open_one = key
                self.app.say(f"Guion listo: {script['titulo']}. Cerca de {script['palabras'] // 3} segundos hablados.", "ok")
            self.refresh()

        self.app.background.start(lambda: camara.write(idea, lambda m: self.app.background.send(self.app.say, m)), done)
