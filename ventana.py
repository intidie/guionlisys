"""La ventana de Guionlisys: texto o imagen a la izquierda, ideas a la derecha y las claves en Ajustes."""
from __future__ import annotations

import os
import queue
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog
from typing import Any, Callable, Dict, List

import customtkinter as ctk
from PIL import Image
from tkinterdnd2 import DND_FILES, TkinterDnD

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

#: (variable, nombre, para qué, dónde se consigue)
APIS = (("GEMINI_API_KEY", "Gemini", "La principal: texto e imágenes. Gratis, con límite de uso.",
         "https://aistudio.google.com/apikey"),
        ("GROQ_API_KEY", "Groq", "De respaldo, por si Gemini falla o se acaba. Gratis, con límite de uso.",
         "https://console.groq.com/keys"))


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
        self.settings: Settings | None = None

        self.grid_columnconfigure(0, weight=2, uniform="col")
        self.grid_columnconfigure(1, weight=3, uniform="col")
        self.grid_rowconfigure(1, weight=1)
        self._build_header()
        self._build_input()
        self.list = ctk.CTkScrollableFrame(self, fg_color=C["bg"], scrollbar_button_color=C["line"])
        self.list.grid(row=1, column=1, sticky="nsew", padx=(0, 8), pady=(0, 14))
        self.list.bind("<Configure>", self._wrap, add="+")

        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<Drop>>", self._drop)
        try:
            self.show(g.load_last())
        except (g.GuionlisysError, ValueError, KeyError):
            self._hint("Aquí salen las ideas.\n\nPega a la izquierda algo que hayas visto, o suelta una imagen.")
        if not g.load_keys():
            self.say("Para empezar, pon una clave en Ajustes.", "warn")

    # -------------------------------------------------------------- construcción

    def _build_header(self) -> None:
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=16, pady=(12, 10))
        ctk.CTkLabel(bar, text="Guionlisys", font=(UI, 18, "bold"), text_color=C["text"]).pack(side="left")
        ctk.CTkButton(bar, text="Ajustes", width=90, command=self.open_settings, **PLAIN).pack(side="right")

    def _build_input(self) -> None:
        side = ctk.CTkFrame(self, fg_color=C["surface"])
        side.grid(row=1, column=0, sticky="nsew", padx=(16, 10), pady=(0, 16))
        side.grid_columnconfigure(0, weight=1)
        side.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(side, text="¿Qué viste?", font=(UI, 14, "bold"), text_color=C["text"]).grid(
            row=0, column=0, sticky="w", padx=14, pady=(12, 6))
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
        self.go = ctk.CTkButton(row, text="Dame ideas", height=38, command=self.generate, **PRIMARY)
        self.go.pack(side="left", fill="x", expand=True)
        self.more = ctk.CTkButton(row, text="Más ideas", width=96, height=38, state="disabled",
                                  command=self.generate_more, **PLAIN)
        self.more.pack(side="left", padx=(8, 0))
        self.status = ctk.CTkLabel(side, text="", text_color=C["muted"], anchor="w", justify="left", wraplength=360)
        self.status.grid(row=5, column=0, sticky="ew", padx=14, pady=(0, 12))
        side.bind("<Configure>", lambda e: self.status.configure(
            wraplength=max(200, int(e.width / self._get_window_scaling()) - 36)))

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

    def generate_more(self) -> None:
        if self.entry:
            self._ask(self.entry, self.seen)

    def _ask(self, entry: Dict[str, str], seen: List[str]) -> None:
        if self.go.cget("state") == "disabled":  # Ctrl+Enter mientras ya está pensando
            return
        if not g.load_keys():
            self.say("Falta una clave: pégala en Ajustes.", "warn")
            self.open_settings()
            return
        count = int(self.count.get().split()[0])
        self.go.configure(state="disabled", text="Pensando…")
        self.more.configure(state="disabled")
        self.entry, self.seen = entry, seen

        def work() -> Dict[str, Any]:
            return g.save(entry, g.ask_ideas(entry, count, seen, lambda m: self.background.send(self.say, m)))

        self.background.start(work, self._answered)

    def _answered(self, batch: Dict[str, Any] | None, error: Exception | None) -> None:
        self.go.configure(state="normal", text="Dame ideas")
        self.more.configure(state="normal")  # si falló, «Más ideas» sirve para reintentar
        if error:
            self.say(str(error), "err")
            return
        self.seen = self.seen + [idea["titulo"] for idea in batch["ideas"]]
        self.say(f"{len(batch['ideas'])} ideas. Copia el prompt de la que te guste.", "ok")
        self.show(batch)

    def _clear_list(self) -> None:
        for child in self.list.winfo_children():
            child.destroy()
        self.labels = []

    def _hint(self, message: str) -> None:
        self._clear_list()
        ctk.CTkLabel(self.list, text=message, text_color=C["faint"], font=(UI, 14)).pack(pady=120)

    def show(self, batch: Dict[str, Any]) -> None:
        self.batch = batch
        self._clear_list()
        for number, idea in enumerate(batch["ideas"], 1):
            self._card(number, idea)
        self._wrap()
        self.list._parent_canvas.yview_moveto(0)

    def _card(self, number: int, idea: Dict[str, str]) -> None:
        card = ctk.CTkFrame(self.list, fg_color=C["surface"])
        card.pack(fill="x", pady=(0, 10), padx=(0, 6))

        def line(text: str, color: str = "text", font: tuple = (UI, 13), top: int = 0) -> None:
            label = ctk.CTkLabel(card, text=text, text_color=C[color], font=font, justify="left", anchor="w", height=18)
            label.pack(fill="x", padx=16, pady=(top, 3))
            self.labels.append(label)

        line(f"{number}. {idea['titulo']}", "muted", (UI, 12), 10)
        line(idea["gancho"], font=(UI, 17, "bold"))
        line(idea["premisa"], top=2)
        for name, field in (("Técnico", "tecnico"), ("Giro", "giro"), ("Polémica", "polemica")):
            if idea[field]:
                line(f"{name}: {idea[field]}", "muted", top=2)
        foot = ctk.CTkFrame(card, fg_color="transparent")
        foot.pack(fill="x", padx=16, pady=(8, 12))
        known = idea["origen"] == "entrada"
        ctk.CTkLabel(foot, text="Sale de lo que pasaste" if known else "De memoria de la IA: puede estar mal",
                     text_color=C["ok" if known else "warn"], font=(UI, 12)).pack(side="left")
        button = ctk.CTkButton(foot, text="Copiar prompt", width=120, **PLAIN)
        button.configure(command=lambda: self.copy_prompt(number, button))
        button.pack(side="right")

    def _wrap(self, _event: Any = None) -> None:
        width = int(self.list._parent_canvas.winfo_width() / self._get_window_scaling()) - 50
        if width > 100:
            for label in self.labels:
                label.configure(wraplength=width)

    def copy_prompt(self, number: int, button: ctk.CTkButton) -> None:
        self.clipboard_clear()
        self.clipboard_append(g.skill_prompt(self.batch, number))
        self.update_idletasks()
        button.configure(text="Copiado")
        self.after(1600, lambda: button.winfo_exists() and button.configure(text="Copiar prompt"))
        extra = f" Adjunta también la imagen: {self.batch['ruta']}" if self.batch["ruta"] else ""
        self.say("Prompt copiado: pégalo en Claude." + extra, "ok")

    # -------------------------------------------------------------- ajustes

    def open_settings(self) -> None:
        if self.settings and self.settings.winfo_exists():
            self.settings.focus()
        else:
            self.settings = Settings(self)


class Settings(ctk.CTkToplevel):
    def __init__(self, app: App) -> None:
        super().__init__(app, fg_color=C["bg"])
        self.app = app
        self.title("Ajustes")
        self.after(250, lambda: self.winfo_exists() and self.iconbitmap(g.BASE / "assets/icon.ico"))  # ctk pone el suyo
        self.geometry("620x440")
        self.resizable(False, False)
        self.transient(app)
        self.after(80, self.focus)

        ctk.CTkLabel(self, text="Claves de IA", font=(UI, 15, "bold"), text_color=C["text"]).pack(
            anchor="w", padx=20, pady=(16, 0))
        ctk.CTkLabel(self, text=f"Con una basta. Se guardan solo en este PC: {g.ENV_FILE}",
                     text_color=C["muted"]).pack(anchor="w", padx=20)
        self.entries: Dict[str, ctk.CTkEntry] = {}
        self.results: Dict[str, ctk.CTkLabel] = {}
        stored = g.load_keys()
        for key, name, use, url in APIS:
            box = ctk.CTkFrame(self, fg_color=C["surface"])
            box.pack(fill="x", padx=20, pady=(10, 0))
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
            result = ctk.CTkLabel(box, text=use, text_color=C["faint"], font=(UI, 12))
            result.grid(row=2, column=0, columnspan=3, sticky="w", padx=14, pady=(0, 8))
            self.entries[key], self.results[key] = entry, result

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(12, 0))
        self.visible = ctk.CTkCheckBox(row, text="Mostrar claves", command=self._toggle, text_color=C["text"],
                                       fg_color=C["text"], hover_color="#ffffff", checkmark_color=C["accent_text"])
        self.visible.pack(side="left")
        ctk.CTkButton(row, text="Traer de otro .env…", width=170, command=self.bring, **PLAIN).pack(side="right")
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", side="bottom", padx=20, pady=16)
        ctk.CTkButton(row, text="Editar mi criterio", width=130, command=lambda: os.startfile(g.own_criterion()),
                      **QUIET).pack(side="left")
        ctk.CTkLabel(row, text=f"v{g.__version__}", text_color=C["faint"], font=(UI, 11)).pack(side="left", padx=6)
        ctk.CTkButton(row, text="Guardar", width=110, command=self.save, **PRIMARY).pack(side="right")
        ctk.CTkButton(row, text="Cancelar", width=90, command=self.destroy, **QUIET).pack(side="right", padx=8)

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
        try:
            g.save_keys({key: entry.get() for key, entry in self.entries.items()})
        except OSError as exc:
            self.tell(APIS[0][0], f"No se pudo guardar: {exc}", "err")
            return
        self.app.say("Claves guardadas." if g.load_keys() else "No hay ninguna clave.", "ok" if g.load_keys() else "warn")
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
