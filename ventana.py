"""La ventana de Guionlisys: texto o imagen a la izquierda, ideas a la derecha y las claves en Ajustes."""
from __future__ import annotations

import os
import queue
import sys
import threading
import time
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog
from typing import Any, Callable, Dict, List

import customtkinter as ctk
from PIL import Image
from tkinterdnd2 import DND_FILES, TkinterDnD

import analisis
import cazador
import guionista
import guionlisys as g
import instagram
import oido
import patrones
import premiadas
import respaldo
from estilo import C, PLAIN, PRIMARY, QUIET, UI, Window
from ventana_analisis import Analysis
from ventana_guiones import Lessons, Scripts
from ventana_panel import Panel

#: (variable, nombre, para qué, dónde se consigue)
APIS = (("GEMINI_API_KEY", "Gemini", "La principal: texto e imágenes. Gratis, con límite de uso.",
         "https://aistudio.google.com/apikey"),
        ("GROQ_API_KEY", "Groq", "De respaldo, por si Gemini falla o se acaba. Gratis, con límite de uso.",
         "https://console.groq.com/keys"),
        (g.CLAUDE_KEY, "Claude (opcional, de pago)", "Entra si Gemini y Groq se quedan sin cupo. Se paga por uso: calcula entre 10 y 50 "
         "centavos de dólar por guion.", "https://platform.claude.com/settings/keys"),
        (g.INSTAGRAM, "Instagram (opcional)", "Para leer cómo le fue a cada reel. Es el token de tu app de Meta; solo se lee.",
         "https://developers.facebook.com/apps/"))
AUTOMATICO = "Elegir solo"
AUTO = "Auto"  # el tono lo elige la IA
TODO = "De todo"  # las cuatro vetas mezcladas
IDEAS, AVANCE = "Ideas", "Avance y estrategias"
FILAS = 20  # reels que se ven de una vez en Resultados: con más, tarda en abrir


def mark(buttons: ctk.CTkSegmentedButton, choice: str) -> None:
    """Marca la opción elegida, que va en claro: su letra tiene que ser oscura."""
    buttons.set(choice)
    for name, button in buttons._buttons_dict.items():
        button.configure(text_color=C["accent_text"] if name == choice else C["text"])


class Background:
    """Trabajo en otro hilo. Tk solo se puede tocar desde el suyo: los resultados vuelven por una cola."""

    def __init__(self, widget: tk.Misc) -> None:
        self.widget, self.queue = widget, queue.Queue()
        self._poll()

    def _poll(self) -> None:
        self.widget.after(60, self._poll)  # primero: si un resultado da error, los siguientes siguen llegando
        while not self.queue.empty():
            callback, args = self.queue.get()
            callback(*args)

    def send(self, callback: Callable, *args: Any) -> None:
        self.queue.put((callback, args))

    def start(self, work: Callable[[], Any], done: Callable[[Any, Exception | None], None]) -> None:
        def body() -> None:
            try:
                result, error = work(), None
            except Exception as exc:  # noqa: BLE001 - se le muestra al usuario
                result, error = None, exc
            self.send(done, result, error)

        threading.Thread(target=body, daemon=True).start()


class App(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self) -> None:
        super().__init__(fg_color=C["bg"])
        self.TkdndVersion = TkinterDnD._require(self)
        self.title("Guionlisys")
        self.iconbitmap(g.BASE / "assets/icon.ico")
        self.geometry("1120x720")
        self.minsize(860, 560)
        self.background = Background(self)
        self.image: Dict[str, str] | None = None   # la imagen cargada, sin la nota
        self.entry: Dict[str, str] | None = None   # lo último que se pidió, para «Más ideas»
        self.seen: List[str] = []
        self.batch: Dict[str, Any] | None = None
        self.labels: List[ctk.CTkLabel] = []
        self.prized: List[Dict[str, Any]] = []
        self.settings: Settings | None = None
        self.results: Results | None = None
        self.scripts: Scripts | None = None
        self.analysis: Analysis | None = None
        self.lessons: Lessons | None = None
        self.syncing = self.labeling = self.studying = False

        self.grid_columnconfigure(0, weight=2, uniform="col")
        self.grid_columnconfigure(1, weight=3, uniform="col")
        self.grid_rowconfigure(1, weight=1)
        self._build_header()
        self._build_input()
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew", padx=(0, 8), pady=(0, 14))
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)
        self.tabs = ctk.CTkSegmentedButton(right, values=[IDEAS, AVANCE], height=32, fg_color=C["raised"], unselected_color=C["raised"],
                                           unselected_hover_color=C["hover"], selected_color=C["text"], selected_hover_color="#ffffff",
                                           command=self.show_tab)
        self.tabs.grid(row=0, column=0, sticky="w", padx=(4, 0), pady=(0, 8))
        self.list = ctk.CTkScrollableFrame(right, fg_color=C["bg"], scrollbar_button_color=C["line"])
        self.list.grid(row=1, column=0, sticky="nsew")
        self.panel = Panel(right, self)
        self.panel.grid(row=1, column=0, sticky="nsew")
        self.list.bind("<Configure>", self._wrap, add="+")

        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<Drop>>", self._drop)
        try:
            self.show(g.load_last())
        except (g.GuionlisysError, ValueError, KeyError):
            self.show({"ideas": []})
        self.show_tab(IDEAS if g.load_option("pestana", AVANCE) == IDEAS else AVANCE)
        if not g.has_ai():
            self.say("Para empezar, pon una clave en Ajustes.", "warn")
        self.after(1500, self._watch)

    # -------------------------------------------------------------- construcción

    def _build_header(self) -> None:
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=16, pady=(12, 10))
        ctk.CTkLabel(bar, text="Guionlisys", font=(UI, 18, "bold"), text_color=C["text"]).pack(side="left")
        ctk.CTkButton(bar, text="Ajustes", width=90, command=self.open_settings, **PLAIN).pack(side="right")
        for name, command in (("Análisis", self.open_analysis), ("Resultados", self.open_results), ("Guiones", self.open_scripts)):
            ctk.CTkButton(bar, text=name, width=100, command=command, **PLAIN).pack(side="right", padx=(0, 8))

    def _build_input(self) -> None:
        side = ctk.CTkFrame(self, fg_color=C["surface"])
        side.grid(row=1, column=0, sticky="nsew", padx=(16, 10), pady=(0, 16))
        side.grid_columnconfigure(0, weight=1)
        side.grid_rowconfigure(1, weight=1)
        top = ctk.CTkFrame(side, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 6))
        self.hunt = ctk.CTkButton(top, text="Búscame temas", height=42, command=self.hunt_topics, **PRIMARY)
        self.hunt.pack(fill="x")
        self.vein = ctk.CTkSegmentedButton(top, values=[TODO, *cazador.VETAS], height=30, fg_color=C["raised"], unselected_color=C["raised"],
                                           unselected_hover_color=C["hover"], selected_color=C["text"], selected_hover_color="#ffffff",
                                           text_color=C["text"], font=(UI, 12), command=self._set_vein)
        self.vein.pack(fill="x", pady=(8, 0))
        self.own = ctk.CTkLabel(top, text="", font=(UI, 13, "bold"), text_color=C["text"])
        self.own.pack(anchor="w", pady=(16, 0))
        saved = g.load_option("veta", "")
        self._set_vein(saved if saved in cazador.VETAS else TODO)
        self.text = ctk.CTkTextbox(side, wrap="word", fg_color=C["field"], text_color=C["text"], font=(UI, 14),
                                   border_width=1, border_color=C["line"], undo=True)
        self.text.grid(row=1, column=0, sticky="nsew", padx=14)
        self.text.bind("<<Paste>>", self._paste_key)
        self.text.bind("<Control-Return>", self._enter_key)

        self.picture = ctk.CTkFrame(side, fg_color=C["raised"])
        self.thumb = ctk.CTkLabel(self.picture, text="")
        self.thumb.pack(side="left", padx=8, pady=8)
        self.picture_name = ctk.CTkLabel(self.picture, text="", text_color=C["muted"], anchor="w", justify="left",
                                         wraplength=170)
        self.picture_name.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(self.picture, text="Quitar", width=60, command=self.clear_image, **QUIET).pack(side="right",
                                                                                                     padx=8)
        row = ctk.CTkFrame(side, fg_color="transparent")
        row.grid(row=3, column=0, sticky="ew", padx=14, pady=(10, 0))
        ctk.CTkButton(row, text="Elegir imagen…", width=120, command=self.choose_image, **PLAIN).pack(side="left")
        ctk.CTkButton(row, text="Pegar", width=70, command=self.paste, **PLAIN).pack(side="left", padx=8)
        self.count = ctk.CTkOptionMenu(row, values=["3 ideas", "5 ideas", "8 ideas"], width=96, fg_color=C["raised"],
                                       button_color=C["raised"], button_hover_color=C["hover"], text_color=C["text"])
        self.count.set("5 ideas")
        self.count.pack(side="right")

        row = ctk.CTkFrame(side, fg_color="transparent")
        row.grid(row=4, column=0, sticky="ew", padx=14, pady=10)
        self.go = ctk.CTkButton(row, text="Dame ideas", height=38, command=self.generate, **PLAIN)
        self.go.pack(side="left", fill="x", expand=True)
        self.more = ctk.CTkButton(row, text="Más ideas", width=96, height=38, state="disabled",
                                  command=self.generate_more, **PLAIN)
        self.more.pack(side="left", padx=(8, 0))
        self.status = ctk.CTkLabel(side, text="", text_color=C["muted"], anchor="w", justify="left", wraplength=360)
        self.direct = ctk.CTkButton(side, text="Escribir el guion de esto", height=34, command=self.script_this, **PLAIN)
        self.direct.grid(row=5, column=0, sticky="ew", padx=14, pady=(0, 10))
        tones = ctk.CTkFrame(side, fg_color="transparent")
        tones.grid(row=6, column=0, sticky="ew", padx=14, pady=(0, 10))
        ctk.CTkLabel(tones, text="Tono de los guiones", font=(UI, 12), text_color=C["muted"], height=18).pack(anchor="w", pady=(0, 4))
        self.tone = ctk.CTkSegmentedButton(tones, values=[AUTO, *guionista.TONOS], height=30, fg_color=C["raised"],
                                           unselected_color=C["raised"], unselected_hover_color=C["hover"], selected_color=C["text"],
                                           selected_hover_color="#ffffff", text_color=C["text"], command=self._set_tone)
        self.tone.pack(fill="x")
        saved = g.load_option("tono", "")
        self._set_tone(saved if saved in guionista.TONOS else AUTO)
        self.status.grid(row=7, column=0, sticky="ew", padx=14, pady=(0, 12))
        side.bind("<Configure>", lambda e: self.status.configure(
            wraplength=max(200, int(e.width / self._get_window_scaling()) - 36)))

    def show_tab(self, choice: str) -> None:
        mark(self.tabs, choice)
        if choice == AVANCE:
            self.list.grid_remove()
            self.panel.grid()
            self.panel.refresh()
        else:
            self.panel.grid_remove()
            self.list.grid()
        if choice != g.load_option("pestana", AVANCE):
            g.save_option("pestana", choice)

    def refresh_panel(self) -> None:
        if self.tabs.get() == AVANCE:
            self.panel.refresh()

    def open_lessons(self) -> None:
        if self.lessons and self.lessons.winfo_exists():
            self.lessons.focus()
        else:
            self.lessons = Lessons(self)

    def lessons_changed(self) -> None:
        if self.lessons and self.lessons.winfo_exists():
            self.lessons.refresh()
        self.refresh_panel()

    def _set_vein(self, choice: str) -> None:
        mark(self.vein, choice)
        self.own.configure(text="O cuenta aquí la teoría" if choice == cazador.TEORIAS else "O parte de algo que viste")
        if choice != (g.load_option("veta", "") or TODO):
            g.save_option("veta", "" if choice == TODO else choice)

    def _set_tone(self, choice: str) -> None:
        mark(self.tone, choice)
        if choice != (g.load_option("tono", "") or AUTO):
            g.save_option("tono", "" if choice == AUTO else choice)

    def chosen_tone(self) -> str:
        return "" if self.tone.get() == AUTO else self.tone.get()

    # -------------------------------------------------------------- entrada

    def say(self, message: str, kind: str = "muted") -> None:
        self.status.configure(text=message, text_color=C[kind])

    def _try(self, action: Callable[[], Any]) -> Any:
        try:
            return action()
        except g.GuionlisysError as exc:
            self.say(str(exc), "err")
            return None

    def set_image(self, image: Dict[str, str] | None) -> None:
        if not image:
            return
        self.image = image
        with Image.open(image["ruta"]) as source:
            small = source.convert("RGB")
        small.thumbnail((192, 192))
        scale = 96 / max(small.size)
        size = tuple(max(1, round(side * scale)) for side in small.size)
        self.thumb.configure(image=ctk.CTkImage(small, size=size))
        self.picture_name.configure(text=Path(image["ruta"]).name)
        self.picture.grid(row=2, column=0, sticky="ew", padx=14, pady=(10, 0))
        self.say("Imagen lista. Si quieres, escribe arriba algo que deba saber.")

    def clear_image(self) -> None:
        self.image = None
        self.picture.grid_remove()
        self.say("")

    def choose_image(self) -> None:
        path = filedialog.askopenfilename(parent=self, title="Imagen", filetypes=[
            ("Imágenes", " ".join(f"*{ext}" for ext in sorted(g.IMAGE_EXT))), ("Todos", "*.*")])
        if path:
            self._try(lambda: self.set_image(g.image_entry(Path(path))))

    def _drop(self, event: Any) -> None:
        paths = [Path(p) for p in self.tk.splitlist(event.data)]
        if paths:
            self._try(lambda: self.set_image(g.image_entry(paths[0])))

    def _copied_text(self) -> str:
        try:
            return self.clipboard_get()
        except tk.TclError:  # no hay texto copiado
            return ""

    def paste(self) -> None:
        text = self._copied_text()
        if text.strip():
            self.text.insert("insert", text)
            return
        try:
            image = g.clipboard_image()
        except g.GuionlisysError as exc:
            self.say(str(exc), "err")
            return
        if image:
            self.set_image(image)
        else:
            self.say("No hay nada copiado.", "warn")

    def _paste_key(self, _event: Any) -> str | None:
        if self._copied_text():
            return None  # texto: que lo pegue la caja, como siempre
        self.paste()
        return "break"

    def _enter_key(self, _event: Any) -> str:
        self.generate()
        return "break"

    # -------------------------------------------------------------- ideas

    def generate(self) -> None:
        note = self.text.get("1.0", "end").strip()
        entry = {**self.image, "texto": note} if self.image else self._try(lambda: g.text_entry(note))
        if entry:
            self._ask(entry, [])

    def hunt_topics(self) -> None:
        vein = self.vein.get()
        self._ask({**g.CAZA, "veta": "" if vein == TODO else vein}, [])  # tarda uno o dos minutos: el estado va contando por dónde va

    def generate_more(self) -> None:
        if self.entry:
            self._ask(self.entry, self.seen)

    def _ask(self, entry: Dict[str, str], seen: List[str]) -> None:
        if self.go.cget("state") == "disabled":  # Ctrl+Enter mientras ya está pensando
            return
        if not g.has_ai():
            self.say("Falta una clave: pégala en Ajustes.", "warn")
            self.open_settings()
            return
        if entry["tipo"] != "caza" and self.vein.get() == cazador.TEORIAS:
            entry = {**entry, "veta": cazador.TEORIAS}
        count = int(self.count.get().split()[0])
        self.hunt.configure(state="disabled")
        self.go.configure(state="disabled", text="Pensando…")
        self.more.configure(state="disabled")
        self.entry, self.seen = entry, seen
        avoid = seen + [t for row in self.prized if (t := row["ideas"][0]["titulo"]) not in seen]

        def work() -> Dict[str, Any]:
            return g.save(entry, g.ask_ideas(entry, count, avoid, lambda m: self.background.send(self.say, m)))

        self.background.start(work, self._answered)

    def _answered(self, batch: Dict[str, Any] | None, error: Exception | None) -> None:
        self.hunt.configure(state="normal")
        self.go.configure(state="normal", text="Dame ideas")
        self.more.configure(state="normal")  # si falló, «Más ideas» sirve para reintentar
        if error:
            self.say(str(error), "err")
            return
        self.seen = self.seen + [idea["titulo"] for idea in batch["ideas"]]
        self.say(f"{len(batch['ideas'])} ideas. Copia el prompt de la que te guste.", "ok")
        self.show(batch)
        self.show_tab(IDEAS)

    def _clear_list(self) -> None:
        for child in self.list.winfo_children():
            child.destroy()
        self.labels = []

    def show(self, batch: Dict[str, Any]) -> None:
        self.batch = batch
        self._fill()
        self.list._parent_canvas.yview_moveto(0)

    def _fill(self) -> None:
        """Las ancladas arriba y debajo la última tanda, sin repetirlas."""
        self._clear_list()
        self.prized = self._try(premiadas.load) or []
        pinned = [row for row in self.prized if row["anclada"]]
        rest = [(n, idea) for n, idea in enumerate(self.batch["ideas"], 1) if not any(premiadas.same(row, idea) for row in self.prized if row["anclada"] or not row["gusta"])]
        for title, cards in (("Ancladas", [(row, 1, row["ideas"][0]) for row in pinned]), ("Últimas ideas", [(self.batch, n, i) for n, i in rest])):
            if cards and pinned:
                ctk.CTkLabel(self.list, text=title, font=(UI, 13, "bold"), text_color=C["muted"], height=20).pack(anchor="w", padx=4, pady=(0, 6))
            for batch, number, idea in cards:
                self._card(batch, number, idea)
        if not pinned and not rest:
            ctk.CTkLabel(self.list, text="Aquí salen las ideas.\n\nPulsa «Búscame temas», o dale algo que hayas visto.", text_color=C["faint"],
                         font=(UI, 14)).pack(pady=120)
        self._wrap()

    def _prize(self, action: Callable[..., None], *args: Any, said: str) -> None:
        """Premiar, desanclar o quitar el premio."""
        if self._try(lambda: action(*args) or True):
            self.say(said, "ok")
            self.after(10, self._fill)  # después: no se puede destruir el botón que se está pulsando

    def _card(self, batch: Dict[str, Any], number: int, idea: Dict[str, str]) -> None:
        prize = next((row for row in self.prized if premiadas.same(row, idea)), None)
        pinned = batch is prize
        card = ctk.CTkFrame(self.list, fg_color=C["surface"])
        card.pack(fill="x", pady=(0, 10), padx=(0, 6))

        def line(text: str, color: str = "text", font: tuple = (UI, 13), top: int = 0) -> None:
            label = ctk.CTkLabel(card, text=text, text_color=C[color], font=font, justify="left", anchor="w", height=18)
            label.pack(fill="x", padx=16, pady=(top, 3))
            self.labels.append(label)

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=(16, 8), pady=(8, 0))
        name = ctk.CTkLabel(head, text=" · ".join(filter(None, (idea.get("veta"), idea["titulo"]))) if pinned else f"{number}. " + " · ".join(filter(None, (idea.get("veta"), idea["titulo"]))), text_color=C["muted"], font=(UI, 12), justify="left",
                            anchor="w", height=18)
        name.pack(side="left", fill="x", expand=True)
        name.margin = 180  # lo que ocupan los botones
        self.labels.append(name)
        if prize:
            star, does = "★ Premiada", lambda: self._prize(premiadas.remove, idea, said="Premio quitado.")
        else:
            star, does = "☆ Premiar", lambda: self._prize(
                premiadas.award, batch, idea, said="Premiada y anclada arriba. Las próximas ideas buscarán ese estilo.")
        ctk.CTkButton(head, text=star, width=84, height=24, font=(UI, 12), command=does,
                      **{**QUIET, "text_color": C["ok" if prize else "muted"]}).pack(side="right")
        if not prize:
            ctk.CTkButton(head, text="Aburrida", width=70, height=24, font=(UI, 12), **QUIET, command=lambda: self._prize(
                premiadas.bore, idea, said="Anotado: no traerá más de ese estilo.")).pack(side="right")
        if pinned:
            ctk.CTkButton(head, text="Desanclar", width=74, height=24, font=(UI, 12), **QUIET, command=lambda: self._prize(
                premiadas.unpin, idea, said="Ya no está anclada, pero la IA sigue aprendiendo de ella.")).pack(side="right")
        line(idea["gancho"], font=(UI, 17, "bold"))
        line(idea["premisa"], top=2)
        theory = idea.get("veta") == cazador.TEORIAS
        for name, field in (("Documentado" if theory else "Cómo", "tecnico"), ("La teoría" if theory else "Giro", "giro"), ("Polémica", "polemica")):
            if idea[field]:
                line(f"{name}: {idea[field]}", "muted", top=2)
        foot = ctk.CTkFrame(card, fg_color="transparent")
        foot.pack(fill="x", padx=16, pady=(8, 12))
        known = idea["origen"] == "entrada"
        link = idea.get("enlace", "")
        if link.startswith(("https://", "http://")):
            site = link.split("/")[2].removeprefix("www.")
            ctk.CTkButton(foot, text=f"Leer la fuente: {site}", width=60, command=lambda: webbrowser.open(link),
                          **{**QUIET, "text_color": C["ok"]}).pack(side="left")
            if idea.get("duda"):
                line(f"Revisa: {idea['duda']}.", "warn", (UI, 12), 2)
                self.labels[-1].pack_configure(before=foot)
        else:
            ctk.CTkLabel(foot, text="Sale de lo que pasaste" if known else "De memoria de la IA: puede estar mal",
                         text_color=C["ok" if known else "warn"], font=(UI, 12)).pack(side="left")
        make = ctk.CTkButton(foot, text="Crear guion", width=110, **PRIMARY)
        make.configure(command=lambda: self.script_idea(batch, number, make))
        make.pack(side="right")
        button = ctk.CTkButton(foot, text="Copiar prompt", width=110, **QUIET)
        button.configure(command=lambda: self.copy_prompt(batch, number, button))
        button.pack(side="right", padx=6)

    def _wrap(self, _event: Any = None) -> None:
        width = int(self.list._parent_canvas.winfo_width() / self._get_window_scaling()) - 50
        if width > 100:
            for label in self.labels:
                label.configure(wraplength=width - getattr(label, "margin", 0))

    def copy_prompt(self, batch: Dict[str, Any], number: int, button: ctk.CTkButton) -> None:
        self.clipboard_clear()
        self.clipboard_append(g.skill_prompt(batch, number))
        self.update_idletasks()
        button.configure(text="Copiado")
        self.after(1600, lambda: button.winfo_exists() and button.configure(text="Copiar prompt"))
        extra = f" Adjunta también la imagen: {batch['ruta']}" if batch["ruta"] else ""
        self.say("Prompt copiado: pégalo en Claude." + extra + "\nCuando lo publiques, califícalo en Resultados.", "ok")
        idea = batch["ideas"][number - 1]
        self._try(lambda: g.add_result(idea["titulo"], idea["gancho"]))
        if self.results and self.results.winfo_exists():
            self.results.refresh()

    # -------------------------------------------------------------- guiones

    def script_idea(self, batch: Dict[str, Any], number: int, button: ctk.CTkButton) -> None:
        idea, tone = batch["ideas"][number - 1], self.chosen_tone()
        self._write(lambda step: guionista.write(g.idea_card(batch, number), idea.get("enlace", ""), on_step=step, tone=tone), button, idea["titulo"])

    def script_this(self) -> None:
        """El guion de lo que hay escrito o de la imagen, sin pasar por las ideas."""
        note = self.text.get("1.0", "end").strip()
        entry = {**self.image, "texto": note} if self.image else self._try(lambda: g.text_entry(note))
        if entry:
            tone = self.chosen_tone()
            if self.vein.get() == cazador.TEORIAS:
                entry["texto"] += f"\n\n{g.TEORIA}: se cuenta como teoría, sin decir si es verdad o mentira."
            self._write(lambda step: guionista.write(entry["texto"], image=entry["imagen"], on_step=step, tone=tone), self.direct, "")

    def _write(self, work: Callable[[Callable[[str], None]], Dict[str, Any]], button: ctk.CTkButton, title: str) -> None:
        if not g.has_ai():
            self.say("Falta una clave: pégala en Ajustes.", "warn")
            self.open_settings()
            return
        name = button.cget("text")
        button.configure(state="disabled", text="Escribiendo…")

        def done(script: Dict[str, Any] | None, error: Exception | None) -> None:
            if button.winfo_exists():
                button.configure(state="normal", text=name)
            if error:
                self.say(str(error) if isinstance(error, (g.GuionlisysError, OSError)) else f"No pude escribir el guion: {type(error).__name__}", "err")
                return
            # El gancho y el pie de verdad: con ellos se reconoce el reel cuando se publique.
            self._try(lambda: g.add_result(title or script["titulo"], script["gancho"], script["pie"], script.get("estrategia", "")))
            self.refresh_panel()
            if self.results and self.results.winfo_exists():
                self.results.refresh()
            self.say(f"Guion listo: {script['titulo']}. Léelo antes de grabarlo.", "ok")
            self.open_scripts()
            self.scripts.refresh()
            if g.load_option("abrir_deilafe", True) and guionista.find_deilafe():
                self.scripts.deilafe(script)

        self.background.start(lambda: work(lambda m: self.background.send(self.say, m)), done)

    def open_scripts(self) -> None:
        if self.scripts and self.scripts.winfo_exists():
            self.scripts.focus()
        else:
            self.scripts = Scripts(self)

    # -------------------------------------------------------------- ajustes

    def open_settings(self) -> None:
        if self.settings and self.settings.winfo_exists():
            self.settings.focus()
        else:
            self.settings = Settings(self)

    # -------------------------------------------------------------- resultados

    def open_results(self) -> None:
        if self.results and self.results.winfo_exists():
            self.results.focus()
        elif self._try(g.load_results) is not None:
            self.results = Results(self)

    def open_analysis(self) -> None:
        if self.analysis and self.analysis.winfo_exists():
            self.analysis.focus()
        else:
            self.analysis = Analysis(self)
        self.label_reels()

    def label_reels(self) -> None:
        """La IA pone el tema y el enfoque a los reels que no los tienen, para poder compararlos."""
        results = self._try(g.load_results)
        if self.labeling or not results or not g.load_keys() or not analisis.unlabeled(results):
            return
        self.labeling = True

        def done(tags: Dict[str, Dict[str, str]] | None, error: Exception | None) -> None:
            self.labeling = False
            if error:
                return  # se reintenta en la próxima lectura; el resto del análisis no lo necesita
            self._try(lambda: analisis.apply(tags))
            for window in (self.results, self.analysis):
                if window and window.winfo_exists():
                    window.refresh()

        self.background.start(lambda: analisis.label(results), done)

    def _watch(self) -> None:
        """Mientras está abierto, lee los números de los reels nuevos cada 15 minutos y los de todos dos veces al día."""
        if what := instagram.due():
            self.sync(only_new=what == "nuevos")
        self.after(5 * 60 * 1000, self._watch)

    def study(self, asked: bool = False) -> None:
        """Busca qué hacen los mejores reels. Solo, cuando entra uno nuevo entre los mejores."""
        results = self._try(g.load_results)
        if self.studying or results is None or not g.has_ai() or not (asked or patrones.due(results)):
            return
        self.studying = True
        self.refresh_panel()

        def done(_found: Dict[str, Any] | None, error: Exception | None) -> None:
            self.studying = False
            if error and asked:
                self.say(str(error) if isinstance(error, g.GuionlisysError) else f"No pude comparar los reels: {type(error).__name__}", "err")
            self.refresh_panel()

        self.background.start(lambda: patrones.find(results), done)

    def sync(self, only_new: bool = False) -> None:
        """Lee los reels de Instagram en segundo plano y actualiza los puntajes. ``only_new``: los de los últimos días."""
        token = g.instagram_token()
        if not token:
            self.open_settings()
            return
        if self.syncing:
            return
        self.syncing = True
        self._synced("Leyendo tus reels en Instagram…", "muted")

        def done(reels: List[Dict[str, Any]] | None, error: Exception | None) -> None:
            self.syncing = False
            try:
                if error:
                    raise error
                found = oido.store(reels, only_new)  # aquí y no en el otro hilo: la lista puede haber cambiado mientras tanto
            except (g.GuionlisysError, OSError) as exc:
                if isinstance(exc, instagram.Blocked):
                    self._try(lambda: instagram.note(bloqueado=f"{datetime.now():%Y-%m-%dT%H:%M:%S}"))
                    self.refresh_panel()
                self._synced(str(exc), "err")
                return
            except Exception as exc:  # noqa: BLE001 - una respuesta rara de Instagram no debe quedarse en silencio
                self._synced(f"No pude leer Instagram: {type(exc).__name__}", "err")
                return
            if self.results and self.results.winfo_exists():
                self.results.refresh()
            if self.analysis and self.analysis.winfo_exists():
                self.analysis.refresh()
            self.refresh_panel()
            if self.scripts and self.scripts.winfo_exists() and found:
                self.scripts.refresh()
            if found:
                self.say("Reconocí el reel de " + ", ".join(f"«{title}»" for title in found) + ". Ya cuenta con su guion.", "ok")
            if not only_new:
                self._synced(f"Instagram: {len(reels)} reels leídos." if reels else "Tu cuenta no tiene reels todavía.", "ok")
            self.label_reels()
            self.study()

        def read() -> List[Dict[str, Any]]:
            reels = instagram.fetch(token, days=instagram.FRESCOS if only_new else 0)
            oido.listen(reels)
            return reels

        self.background.start(read, done)

    def _synced(self, message: str, kind: str) -> None:
        if self.results and self.results.winfo_exists():
            self.results.message.configure(text=message, text_color=C[kind])
            self.results.update_button()
        elif kind == "err":  # si nadie está mirando Resultados, solo se avisa cuando falla
            self.say(message, "err")


class Results(Window):
    """Los temas usados y cómo les fue. Cada cambio se guarda al momento y cuenta para las próximas ideas."""

    def __init__(self, app: App) -> None:
        super().__init__(app, "Resultados", "800x680")
        self.minsize(700, 400)
        self.shown = FILAS

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(16, 0))
        ctk.CTkLabel(row, text="¿Cómo les fue a tus reels?", font=(UI, 15, "bold"), text_color=C["text"]).pack(side="left")
        self.button = ctk.CTkButton(row, width=190, command=app.sync, **PLAIN)
        self.button.pack(side="right")
        ctk.CTkLabel(self, justify="left", text_color=C["muted"], text=(
            "1 = muy mal, 3 = como siempre, 5 = muy bien, comparado con lo que sueles sacar. Con Instagram conectado\n"
            "se califican solos; hasta los 7 días es provisional. Si cambias el número, el tuyo manda.")).pack(anchor="w", padx=20)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(12, 8))
        self.new = ctk.CTkEntry(row, placeholder_text="Añade un reel que ya publicaste: ¿de qué era?", height=32,
                                fg_color=C["field"], border_color=C["line"], border_width=1, text_color=C["text"])
        self.new.pack(side="left", fill="x", expand=True)
        self.new.bind("<Return>", lambda _e: self.add())
        ctk.CTkButton(row, text="Añadir", width=80, height=32, command=self.add, **PLAIN).pack(side="left", padx=(8, 0))
        self.message = ctk.CTkLabel(self, text="", text_color=C["muted"], anchor="w")
        self.message.pack(fill="x", padx=20)
        self.list = ctk.CTkScrollableFrame(self, fg_color=C["bg"], scrollbar_button_color=C["line"])
        self.list.pack(fill="both", expand=True, padx=(12, 8), pady=(0, 12))
        self.refresh()
        self.update_button()
        if app.syncing:
            self.message.configure(text="Leyendo tus reels en Instagram…")

    def update_button(self) -> None:
        self.button.configure(state="disabled" if self.app.syncing else "normal", text=(
            "Leyendo…" if self.app.syncing else "Actualizar de Instagram" if g.instagram_token() else "Conectar Instagram"))

    def _change(self, action: Callable[[], Any]) -> Any:
        try:
            return action()
        except (g.GuionlisysError, OSError) as exc:
            self.message.configure(text=str(exc), text_color=C["err"])
            return None

    def _count(self) -> None:
        seen = [r for r in self.items if not r["oculto"]]
        rated = sum(r["puntos"] is not None for r in seen)
        last = instagram.last_time()
        self.message.configure(text_color=C["muted"], text=(
            "" if not seen else f"{rated} de {len(seen)} calificados."
            + (" Con unos 10 se empieza a ver un patrón." if rated < 10 else "")
            + (f" Instagram leído el {last:%d/%m a las %H:%M}." if last else "")))

    def refresh(self) -> None:
        for child in self.list.winfo_children():
            child.destroy()
        items = self._change(g.load_results)
        if items is None:
            return
        self.items = items
        self.usual, self.causes = instagram.normal(items), instagram.diagnose(items)
        self._count()
        # primero las ideas sin calificar ni reel, que esperan algo del usuario; luego, lo más nuevo
        seen = sorted((r for r in items if not r["oculto"]), key=lambda r: r["fecha"], reverse=True)
        seen.sort(key=lambda r: bool(r["reel"]) or r["puntos"] is not None)
        if not seen:
            ctk.CTkLabel(self.list, text_color=C["faint"], text=(
                "Aquí aparece cada idea a la que le copies el prompt.\nTambién puedes añadir arriba reels que ya tenías.")
                         ).pack(pady=80)
        for item in seen[:self.shown]:
            self._row(item)
        if len(seen) > self.shown:
            ctk.CTkButton(self.list, text=f"Ver más ({len(seen) - self.shown})", command=self._more, **QUIET).pack(pady=8)

    def _more(self) -> None:
        self.shown += FILAS
        self.refresh()

    def _save(self) -> None:
        self._change(lambda: g.save_results(self.items))

    def _row(self, item: Dict[str, Any]) -> None:
        box = ctk.CTkFrame(self.list, fg_color=C["surface"])
        box.pack(fill="x", pady=(0, 8), padx=(8, 6))
        box.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(box, text=item["gancho"] or item["titulo"], font=(UI, 14, "bold"), text_color=C["text"], anchor="w",
                     justify="left", wraplength=400).grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 0))
        detail = f"{item['titulo']} · {item['fecha']}" if item["gancho"] else item["fecha"]
        if data := instagram.summary(item["datos"]):
            detail += f"\n{data}"
        if cause := instagram.verdict(self.causes.get(item["reel"])):
            detail += f"\n{cause}"
        ctk.CTkLabel(box, text=detail, font=(UI, 12), text_color=C["faint"], anchor="w", justify="left", height=18,
                     wraplength=460).grid(row=1, column=0, sticky="ew", padx=14)
        points = ctk.CTkSegmentedButton(box, values=[str(n) for n in g.PUNTOS], fg_color=C["field"], width=180,
                                        selected_color=C["text"], selected_hover_color="#ffffff",
                                        unselected_color=C["field"], unselected_hover_color=C["hover"],
                                        text_color=C["muted"], dynamic_resizing=False)
        label = ctk.CTkLabel(box, text="", font=(UI, 12), height=18, width=180)

        def paint() -> None:
            score = item["puntos"]
            early = instagram.recent(item) and not item["manual"]
            times = instagram.times(item, self.usual)
            label.configure(text="Sin calificar todavía" if not score else f"Va {g.PUNTOS[score]} (provisional)" if early
                            else f"Le fue {g.PUNTOS[score]}" + (f"\n{times} tus vistas normales" if times else ""),
                            text_color=C["faint" if not score else "err" if score < 3 else "muted" if score == 3 else "ok"])
            for value, button in points._buttons_dict.items():  # el elegido es claro: su número va en oscuro
                button.configure(text_color=C["accent_text"] if value == str(score) else C["muted"])

        def rate(value: str) -> None:
            item.update(puntos=int(value), manual=True)
            self._save()
            self._count()
            paint()

        points.configure(command=rate)
        if item["puntos"]:
            points.set(str(item["puntos"]))
        points.grid(row=0, column=1, padx=14, pady=(10, 0))
        label.grid(row=1, column=1)
        paint()

        note = ctk.CTkEntry(box, placeholder_text="¿Por qué crees que le fue así? (opcional)", fg_color=C["field"],
                            border_color=C["line"], border_width=1, text_color=C["text"])
        if item["nota"]:
            note.insert(0, item["nota"])

        def keep_note(_event: Any = None) -> None:
            text = " ".join(note.get().split())
            if text != item["nota"]:
                item["nota"] = text
                self._save()

        note.bind("<KeyRelease>", keep_note)
        note.bind("<FocusOut>", keep_note, add="+")
        note.grid(row=2, column=0, sticky="ew", padx=14, pady=(8, 6))
        ctk.CTkButton(box, text="Quitar", width=60, command=lambda: self.remove(item), **QUIET).grid(
            row=2, column=1, sticky="e", padx=14, pady=(8, 6))
        foot = ctk.CTkFrame(box, fg_color="transparent", height=1)
        foot.grid(row=3, column=0, columnspan=2, sticky="ew", padx=8, pady=(0, 6))
        if item["enlace"].startswith("https://"):
            ctk.CTkButton(foot, text="Ver el reel", width=60, command=lambda: webbrowser.open(item["enlace"]),
                          **{**QUIET, "text_color": C["ok"]}).pack(side="left")
        if item["reel"] and item["titulo"] != self._reel_name(item):
            ctk.CTkButton(foot, text="No es este reel", width=60, command=lambda: self.separate(item), **QUIET).pack(side="left")
        elif not item["reel"]:
            self._link_menu(foot, item)

    @staticmethod
    def _reel_name(item: Dict[str, Any]) -> str:
        return instagram.own_entry(item)["titulo"]

    def _link_menu(self, foot: ctk.CTkFrame, item: Dict[str, Any]) -> None:
        """Para decir cuál es el reel de una idea cuando no se reconoció solo."""
        free = [r for r in self.items if r["reel"] and not r["oculto"] and r["titulo"] == self._reel_name(r)]
        free.sort(key=lambda r: r["fecha"], reverse=True)
        names = {f"{n}. {r['titulo'][:60]} ({r['fecha']})": r for n, r in enumerate(free[:15], 1)}
        if not names:
            return
        menu = ctk.CTkOptionMenu(foot, values=list(names), width=170, height=26, fg_color=C["raised"], text_color=C["muted"],
                                 button_color=C["raised"], button_hover_color=C["hover"], dynamic_resizing=False,
                                 command=lambda name: self.unite(item, names[name]))
        menu.set("¿Cuál reel es?")
        menu.pack(side="left", padx=6, pady=(0, 4))

    def unite(self, item: Dict[str, Any], reel: Dict[str, Any]) -> None:
        instagram.join(self.items, item, reel)
        self._rescore()

    def separate(self, item: Dict[str, Any]) -> None:
        reel = item["reel"]
        instagram.unlink(self.items, item)
        self._change(lambda: oido.forget(reel) or True)
        self._rescore()

    def _rescore(self) -> None:
        instagram.score(self.items)
        self._save()
        self.after(10, self.refresh)  # después: el menú que se acaba de usar no se puede destruir mientras se cierra

    def add(self) -> None:
        added = self._change(lambda: g.add_result(self.new.get()))
        if added is None:
            return
        self.new.delete(0, "end")
        self.refresh()
        if not added:
            self.message.configure(text="Ese ya estaba en la lista.", text_color=C["warn"])

    def remove(self, item: Dict[str, Any]) -> None:
        if item["reel"]:
            item["oculto"] = True
        else:
            self.items = [r for r in self.items if r is not item]
        self._rescore()


class Settings(Window):
    def __init__(self, app: App) -> None:
        super().__init__(app, "Ajustes", "660x700")
        self.resizable(False, False)

        ctk.CTkLabel(self, text="Claves", font=(UI, 15, "bold"), text_color=C["text"]).pack(
            anchor="w", padx=20, pady=(16, 0))
        ctk.CTkLabel(self, text=f"De IA, con una basta. Se guardan solo en este PC: {g.ENV_FILE}",
                     text_color=C["muted"]).pack(anchor="w", padx=20)
        self.entries: Dict[str, ctk.CTkEntry] = {}
        self.results: Dict[str, ctk.CTkLabel] = {}
        stored = g.load_keys([key for key, *_ in APIS])
        area = ctk.CTkScrollableFrame(self, fg_color="transparent")
        for key, name, use, url in APIS:
            box = ctk.CTkFrame(area, fg_color=C["surface"])
            box.pack(fill="x", padx=(8, 4), pady=(10, 0))
            box.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(box, text=name, font=(UI, 13, "bold"), text_color=C["text"]).grid(
                row=0, column=0, sticky="w", padx=14, pady=(8, 0))
            entry = ctk.CTkEntry(box, show="•", placeholder_text="Pega aquí la clave", fg_color=C["field"],
                                 border_color=C["line"], border_width=1, text_color=C["text"])
            if stored.get(key):
                entry.insert(0, stored[key])
            entry.grid(row=1, column=0, sticky="ew", padx=(14, 6), pady=4)
            ctk.CTkButton(box, text="Probar", width=70, command=lambda k=key: self.check(k), **PLAIN).grid(row=1, column=1)
            ctk.CTkButton(box, text="Conseguir", width=84, command=lambda u=url: webbrowser.open(u), **QUIET).grid(
                row=1, column=2, padx=(4, 10))
            result = ctk.CTkLabel(box, text=use, text_color=C["faint"], font=(UI, 12), justify="left", wraplength=560)
            result.grid(row=2, column=0, columnspan=3, sticky="w", padx=14, pady=(0, 8))
            self.entries[key], self.results[key] = entry, result
        self.first = None
        if command := respaldo.own_command():
            self._build_command(area, command)
        self._build_local(area)

        row = ctk.CTkFrame(area, fg_color="transparent")
        row.pack(fill="x", padx=(8, 4), pady=(12, 0))
        self.visible = ctk.CTkCheckBox(row, text="Mostrar claves", command=self._toggle, text_color=C["text"],
                                       fg_color=C["text"], hover_color="#ffffff", checkmark_color=C["accent_text"])
        self.visible.pack(side="left")
        ctk.CTkButton(row, text="Traer de otro .env…", width=170, command=self.bring, **PLAIN).pack(side="right")
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", side="bottom", padx=20, pady=16)
        ctk.CTkButton(row, text="Editar mi criterio", width=130, command=lambda: os.startfile(g.own_criterion()),
                      **QUIET).pack(side="left")
        ctk.CTkButton(row, text="Editar mi voz", width=110, command=lambda: os.startfile(guionista.own_style()),
                      **QUIET).pack(side="left")
        ctk.CTkLabel(row, text=f"v{g.__version__}", text_color=C["faint"], font=(UI, 11)).pack(side="left", padx=6)
        ctk.CTkButton(row, text="Guardar", width=110, command=self.save, **PRIMARY).pack(side="right")
        ctk.CTkButton(row, text="Cancelar", width=90, command=self.destroy, **QUIET).pack(side="right", padx=8)
        area.pack(fill="both", expand=True, padx=(12, 6), pady=(4, 0))  # al final: los botones de abajo se quedan con su sitio

    def _build_command(self, area: ctk.CTkScrollableFrame, command: Dict[str, Any]) -> None:
        box = ctk.CTkFrame(area, fg_color=C["surface"])
        box.pack(fill="x", padx=(8, 4), pady=(10, 0))
        self.first = ctk.CTkCheckBox(box, text=f"Escribir primero con {command['nombre']}", font=(UI, 13, "bold"), text_color=C["text"],
                                     fg_color=C["text"], hover_color="#ffffff", checkmark_color=C["accent_text"])
        self.first.pack(anchor="w", padx=14, pady=(10, 4))
        if command["primero"]:
            self.first.select()
        ctk.CTkLabel(box, text="Para las ideas y los guiones. Gasta de lo que tengas en ese programa y tarda más. Si falla, siguen las gratuitas.",
                     text_color=C["faint"], font=(UI, 12), justify="left", wraplength=560).pack(anchor="w", padx=14, pady=(0, 8))

    def _build_local(self, area: ctk.CTkScrollableFrame) -> None:
        box = ctk.CTkFrame(area, fg_color=C["surface"])
        box.pack(fill="x", padx=(8, 4), pady=(10, 0))
        box.grid_columnconfigure(0, weight=1)
        self.local = ctk.CTkCheckBox(box, text="Modelo en este PC (opcional)", font=(UI, 13, "bold"), text_color=C["text"],
                                     fg_color=C["text"], hover_color="#ffffff", checkmark_color=C["accent_text"])
        self.local.grid(row=0, column=0, sticky="w", padx=14, pady=(10, 4))
        if respaldo.use_local():
            self.local.select()
        self.model = ctk.CTkOptionMenu(box, values=[AUTOMATICO], width=190, fg_color=C["field"], button_color=C["field"],
                                       button_hover_color=C["line"], text_color=C["text"])
        self.model.set(g.load_option("modelo_local", "") or AUTOMATICO)
        self.model.grid(row=0, column=1, padx=4, pady=(8, 4))
        ctk.CTkButton(box, text="Buscar", width=70, command=self.find_local, **PLAIN).grid(row=0, column=2, padx=(4, 10), pady=(8, 4))
        self.results["local"] = ctk.CTkLabel(
            box, text="El último recurso: gratis y sin internet, pero escribe peor y puede tardar varios minutos. Funciona con Ollama o LM Studio.",
            text_color=C["faint"], font=(UI, 12), justify="left", wraplength=560)
        self.results["local"].grid(row=1, column=0, columnspan=3, sticky="w", padx=14, pady=(0, 8))

    def find_local(self) -> None:
        self.tell("local", "Buscando…", "muted")

        def done(found: List[tuple] | None, error: Exception | None) -> None:
            if not self.winfo_exists():
                return
            if not found:
                self.tell("local", str(error) if error else "No hay ninguno. Instala Ollama (ollama.com), y en una terminal: "
                          f"ollama pull {respaldo.RECOMENDADO}", "warn")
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
        if self.winfo_exists():
            self.results[key].configure(text=message, text_color=C[kind])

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
        path = filedialog.askopenfilename(parent=self, title="Archivo .env con tus claves",
                                          filetypes=[("Claves", ".env *.env"), ("Todos", "*.*")])
        if not path:
            return
        first = APIS[0][0]
        try:
            found = g.keys_in(Path(path))
        except (g.GuionlisysError, OSError, UnicodeDecodeError) as exc:
            self.tell(first, str(exc), "err")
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
            self.tell(APIS[0][0], f"No se pudo guardar: {exc}", "err")
            return
        self.app.say("Ajustes guardados." if g.has_ai() else "No hay ninguna IA configurada.", "ok" if g.has_ai() else "warn")
        if self.app.results and self.app.results.winfo_exists():
            self.app.results.update_button()
        if g.instagram_token() not in ("", before):
            self.app.open_results()
            self.app.sync()
        self.destroy()


def self_test() -> int:
    """``--probar``: que al .exe no le falte nada (ventana, imágenes, internet). Lo usa GitHub antes de publicarlo."""
    window = App()
    window.after(500, window.destroy)
    window.mainloop()
    g.encode_image(Image.new("RGB", (8, 8)))
    for _ in range(3):  # Groq tiene que contestar que esa clave no vale; se reintenta por si es un corte de red
        answer = g.check_key("GROQ_API_KEY", "clave-de-prueba")
        if "no válida" in answer:
            break
        time.sleep(3)
    g.DATA.mkdir(parents=True, exist_ok=True)
    (g.DATA / "probar.txt").write_text(answer, encoding="utf-8")
    return 0 if "no válida" in answer else 1


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    if "--probar" in sys.argv:
        sys.exit(self_test())
    App().mainloop()
