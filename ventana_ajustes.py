"""La pantalla Ajustes: las claves y qué IA escribe."""
from __future__ import annotations

import os
import webbrowser
from pathlib import Path
from tkinter import filedialog
from typing import Any, Dict, List

import customtkinter as ctk

import guionista
import guionlisys as g
import respaldo
from estilo import C, CHECK, FIELD, MENU, PRIMARY, UI, Page

#: (variable, nombre, para qué, dónde se consigue)
APIS = (("GEMINI_API_KEY", "Gemini", "La principal: texto e imágenes. Gratis, con límite de uso.",
         "https://aistudio.google.com/apikey"),
        ("GROQ_API_KEY", "Groq", "De respaldo, por si Gemini falla o se acaba. Gratis, con límite de uso.",
         "https://console.groq.com/keys"),
        (g.CLAUDE_KEY, "Claude (opcional, de pago)", "Entra si Gemini y Groq se quedan sin cupo. Se paga por uso: calcula entre 10 y 50 "
         "centavos de dólar por guion.", "https://platform.claude.com/settings/keys"),
        (g.INSTAGRAM, "Instagram (opcional)", "Para leer cómo le fue a cada reel y, si se lo pides, subir reels de prueba. Es el token de tu app de Meta.",
         "https://developers.facebook.com/apps/"))
AUTOMATICO = "Elegir solo"


class Settings(Page):
    title, note = "Ajustes", f"De IA, con una clave basta. Se guardan solo en este PC: {g.ENV_FILE}"

    def build(self) -> None:
        self.button(self.actions, "Guardar", self.save, PRIMARY, 110)

    def fill(self) -> None:
        self.entries: Dict[str, ctk.CTkEntry] = {}
        self.results: Dict[str, Any] = {}
        stored = g.load_keys([key for key, *_ in APIS])
        for key, name, use, url in APIS:
            box = self.card(name)
            row = self.row(box)
            entry = ctk.CTkEntry(row, show="•", placeholder_text="Pega aquí la clave", height=30, **FIELD)
            if stored.get(key):
                entry.insert(0, stored[key])
            self.link(row, "Conseguir", lambda u=url: webbrowser.open(u), side="right", padx=(6, 0))
            self.button(row, "Probar", lambda k=key: self.check(k), width=70, side="right", padx=(8, 0))
            entry.pack(side="left", fill="x", expand=True)
            self.entries[key], self.results[key] = entry, self.text(box, use, "faint", 12, pady=(6, 12))
        row = self.row(self.body, padx=(4, 8), pady=(0, 12))
        self.visible = ctk.CTkCheckBox(row, text="Mostrar claves", command=self._toggle, **CHECK)
        self.visible.pack(side="left")
        self.button(row, "Traer de otro .env…", self.bring, width=160, side="right")
        self.first = None
        if command := respaldo.own_command():
            self._command(command)
        self._local()
        row = self.row(self.body, padx=(0, 8), pady=(4, 12))
        self.link(row, "Editar mi criterio", lambda: os.startfile(g.own_criterion()))
        self.link(row, "Editar mi voz", lambda: os.startfile(guionista.own_style()))

    def _command(self, command: Dict[str, Any]) -> None:
        box = self.card()
        self.first = ctk.CTkCheckBox(box, text=f"Escribir primero con {command['nombre']}", font=(UI, 13, "bold"), **CHECK)
        self.first.pack(anchor="w", padx=16, pady=(12, 6))
        if command["primero"]:
            self.first.select()
        self.text(box, "Para las ideas y los guiones. Gasta de lo que tengas en ese programa y tarda más. Si falla, siguen las gratuitas.", "faint", 12, pady=(0, 12))

    def _local(self) -> None:
        box = self.card()
        row = self.row(box, pady=(12, 6))
        self.local = ctk.CTkCheckBox(row, text="Modelo en este PC (opcional)", font=(UI, 13, "bold"), **CHECK)
        self.local.pack(side="left")
        if respaldo.use_local():
            self.local.select()
        self.button(row, "Buscar", self.find_local, width=70, side="right", padx=(8, 0))
        self.model = ctk.CTkOptionMenu(row, values=[AUTOMATICO], width=190, height=30, **MENU)
        self.model.set(g.load_option("modelo_local", "") or AUTOMATICO)
        self.model.pack(side="right")
        self.results["local"] = self.text(box, "El último recurso: gratis y sin internet, pero escribe peor y puede tardar varios minutos. Funciona con Ollama o LM Studio.",
                                          "faint", 12, pady=(0, 12))

    def find_local(self) -> None:
        self.tell("local", "Buscando…", "muted")

        def done(found: List[tuple] | None, error: Exception | None) -> None:
            if not found:
                self.tell("local", str(error) if error else f"No hay ninguno. Instala Ollama (ollama.com), y en una terminal: ollama pull {respaldo.RECOMENDADO}", "warn")
                return
            names = [model for _server, model in found]
            self.model.configure(values=[AUTOMATICO, *names])
            if self.model.get() not in names:
                self.model.set(AUTOMATICO)
            self.local.select()
            self.tell("local", f"Encontrado: {', '.join(names[:4])}. Falta pulsar Guardar.", "ok")

        self.app.background.start(respaldo.local_models, done)

    def _toggle(self) -> None:
        for entry in self.entries.values():
            entry.configure(show="" if self.visible.get() else "•")

    def tell(self, key: str, message: str, kind: str) -> None:
        self.results[key].configure(text=message, fg=C[kind])

    def check(self, key: str) -> None:
        value = "".join(self.entries[key].get().split())
        if not value:
            self.tell(key, "Pega primero la clave.", "warn")
            return
        self.tell(key, "Probando…", "muted")

        def done(problem: str | None, error: Exception | None) -> None:
            problem = str(error) if error else problem
            self.tell(key, f"No sirve: {problem}" if problem else "Funciona.", "err" if problem else "ok")

        self.app.background.start(lambda: g.check_key(key, value), done)

    def bring(self) -> None:
        path = filedialog.askopenfilename(parent=self, title="Archivo .env con tus claves", filetypes=[("Claves", ".env *.env"), ("Todos", "*.*")])
        if not path:
            return
        try:
            found = g.keys_in(Path(path))
        except (g.GuionlisysError, OSError, UnicodeDecodeError) as exc:
            self.tell(APIS[0][0], str(exc), "err")
            return
        for key, value in found.items():
            self.entries[key].delete(0, "end")
            self.entries[key].insert(0, value)
            self.tell(key, "Traída. Falta pulsar Guardar.", "ok")

    def save(self) -> None:
        before = g.instagram_token()
        try:
            g.save_keys({key: entry.get() for key, entry in self.entries.items()})
            g.save_option("local", bool(self.local.get()))
            if self.first:
                g.save_option("comando", {**g.load_option("comando", {}), "primero": bool(self.first.get())})
            g.save_option("modelo_local", "" if self.model.get() == AUTOMATICO else self.model.get())
        except OSError as exc:
            self.app.say(f"No se pudo guardar: {exc}", "err")
            return
        self.app.say("Ajustes guardados." if g.has_ai() else "No hay ninguna IA configurada.", "ok" if g.has_ai() else "warn")
        self.app.changed(besides="Ajustes")
        if g.instagram_token() not in ("", before):
            self.app.open("En vivo")
            self.app.sync()
