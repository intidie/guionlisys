"""La pantalla Ideas: a la izquierda se piden y a la derecha salen."""
from __future__ import annotations

import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog
from typing import Any, Callable, Dict, List

import customtkinter as ctk
from PIL import Image

import cazador
import guionista
import guionlisys as g
import premiadas
import repetidos
from estilo import C, FIELD, MENU, PLAIN, PRIMARY, QUIET, UI, Page, choice, renew

AUTO = "Auto"     # el tono lo elige la IA
TODO = "Todo"  # todas las vetas mezcladas
REPETIR = {repetidos.PERMITIR: "Puede volver sobre historias que ya contaste.",
           repetidos.EVITAR: "No trae historias que ya contaste o que ya te salieron.",
           repetidos.VARIAR: "Además cambia el tipo de historia: otro culpable, otra víctima, otro daño."}


class Ideas(Page):
    title, note, scroll = "Ideas", "Busca temas solo, o dale algo que hayas visto.", False

    def build(self) -> None:
        self.image: Dict[str, str] | None = None   # la imagen cargada, sin la nota
        self.entry: Dict[str, str] | None = None   # lo último que se pidió, para «Más ideas»
        self.seen: List[str] = []
        self.batch: Dict[str, Any] = {"ideas": []}
        self.prized: List[Dict[str, Any]] = []
        try:
            self.batch = g.load_last()
        except (g.GuionlisysError, ValueError, KeyError):
            pass
        self.body.grid_columnconfigure(0, weight=2, uniform="col")
        self.body.grid_columnconfigure(1, weight=3, uniform="col")
        self.body.grid_rowconfigure(0, weight=1)
        side = ctk.CTkFrame(self.body, fg_color="transparent")
        side.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self._hunt_box(side)
        self._own_box(side)
        self.list = ctk.CTkScrollableFrame(self.body, fg_color=C["bg"], scrollbar_button_color=C["line"], corner_radius=0)
        self.list.grid(row=0, column=1, sticky="nsew")

    def _hunt_box(self, side: Any) -> None:
        box = ctk.CTkFrame(side, fg_color=C["surface"], corner_radius=8)
        box.pack(fill="x", pady=(0, 10))
        row = self.row(box, padx=14, pady=(14, 8))
        self.count = ctk.CTkOptionMenu(row, values=["3 ideas", "5 ideas", "8 ideas"], width=92, height=40, **MENU)
        self.count.set("5 ideas")
        self.count.pack(side="right", padx=(8, 0))
        self.hunt = ctk.CTkButton(row, text="Búscame temas", height=40, command=self.hunt_topics, **PRIMARY)
        self.hunt.pack(side="left", fill="x", expand=True)
        saved = g.load_option("veta", "")
        self.vein = choice(box, [TODO, *cazador.VETAS], saved if saved in cazador.VETAS else TODO, self._set_vein, font=(UI, 11))
        self.vein.pack(fill="x", padx=14)
        self.text(box, "Temas repetidos", "muted", 12, padx=14, pady=(12, 4))
        choice(box, list(repetidos.MODOS), repetidos.mode(), self._set_repeat).pack(fill="x", padx=14)
        self.repeat = self.text(box, REPETIR[repetidos.mode()], "faint", 12, padx=14, pady=(4, 12))

    def _own_box(self, side: Any) -> None:
        box = ctk.CTkFrame(side, fg_color=C["surface"], corner_radius=8)
        box.pack(fill="both", expand=True)
        self.own = self.text(box, "", bold=True, padx=14, pady=(12, 6))
        foot = ctk.CTkFrame(box, fg_color="transparent")
        foot.pack(side="bottom", fill="x", padx=14, pady=(0, 14))
        row = ctk.CTkFrame(foot, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        self.button(row, "Elegir imagen…", self.choose_image, QUIET, 110)
        self.button(row, "Pegar", self.paste, QUIET, 60)
        self.more = self.button(row, "Más ideas", self.generate_more, QUIET, 80, side="right")
        self.more.configure(state="disabled")
        row = ctk.CTkFrame(foot, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        self.go = ctk.CTkButton(row, text="Dame ideas", height=34, command=self.generate, **PLAIN)
        self.go.pack(side="left", fill="x", expand=True)
        self.direct = ctk.CTkButton(row, text="Escribir el guion", height=34, command=self.script_this, **PLAIN)
        self.direct.pack(side="left", fill="x", expand=True, padx=(8, 0))
        self.text(foot, "Tono de los guiones", "muted", 12, padx=0, pady=(12, 4))
        saved = g.load_option("tono", "")
        self.tone = choice(foot, [AUTO, *guionista.TONOS], saved if saved in guionista.TONOS else AUTO, lambda c: g.save_option("tono", "" if c == AUTO else c))
        self.tone.pack(fill="x")
        self.picture = ctk.CTkFrame(box, fg_color=C["raised"])
        self.thumb = ctk.CTkLabel(self.picture, text="")
        self.thumb.pack(side="left", padx=8, pady=8)
        ctk.CTkButton(self.picture, text="Quitar", width=60, command=self.clear_image, **QUIET).pack(side="right", padx=8)
        self.picture_name = self.text(self.picture, "", "muted", 12, padx=(0, 6), pady=20)
        self.words = ctk.CTkTextbox(box, wrap="word", font=(UI, 14), undo=True, height=60, **FIELD)
        self.words.pack(fill="both", expand=True, padx=14)
        self.words.bind("<<Paste>>", self._paste_key)
        self.words.bind("<Control-Return>", self._enter_key)
        self._name_own()

    # -------------------------------------------------------------- opciones

    def _name_own(self) -> None:
        self.own.configure(text="O cuenta aquí la teoría" if self.vein.get() == cazador.TEORIAS else "O parte de algo que viste")

    def _set_vein(self, chosen: str) -> None:
        self._name_own()
        g.save_option("veta", "" if chosen == TODO else chosen)

    def _set_repeat(self, chosen: str) -> None:
        g.save_option("repetidos", chosen)
        self.repeat.configure(text=REPETIR[chosen])

    def chosen_tone(self) -> str:
        return "" if self.tone.get() == AUTO else self.tone.get()

    # -------------------------------------------------------------- imagen y texto

    def set_image(self, image: Dict[str, str] | None) -> None:
        if not image:
            return
        self.image = image
        with Image.open(image["ruta"]) as source:
            small = source.convert("RGB")
        small.thumbnail((144, 144))
        by = 72 / max(small.size)
        self.thumb.configure(image=ctk.CTkImage(small, size=tuple(max(1, round(side * by)) for side in small.size)))
        self.picture_name.configure(text=Path(image["ruta"]).name)
        self.picture.pack(fill="x", padx=14, pady=(8, 0), after=self.words)
        self.app.say("Imagen lista. Si quieres, escribe arriba algo que deba saber.")

    def clear_image(self) -> None:
        self.image = None
        self.picture.pack_forget()
        self.app.say("")

    def choose_image(self) -> None:
        path = filedialog.askopenfilename(parent=self, title="Imagen", filetypes=[
            ("Imágenes", " ".join(f"*{ext}" for ext in sorted(g.IMAGE_EXT))), ("Todos", "*.*")])
        if path:
            self.guard(lambda: self.set_image(g.image_entry(Path(path))))

    def drop(self, path: Path) -> None:
        self.guard(lambda: self.set_image(g.image_entry(path)))

    def _copied_text(self) -> str:
        try:
            return self.clipboard_get()
        except tk.TclError:  # no hay texto copiado
            return ""

    def paste(self) -> None:
        text = self._copied_text()
        if text.strip():
            self.words.insert("insert", text)
            return
        try:
            image = g.clipboard_image()
        except g.GuionlisysError as exc:
            self.app.say(str(exc), "err")
            return
        if image:
            self.set_image(image)
        else:
            self.app.say("No hay nada copiado.", "warn")

    def _paste_key(self, _event: Any) -> str | None:
        if self._copied_text():
            return None  # texto: que lo pegue la caja, como siempre
        self.paste()
        return "break"

    def _enter_key(self, _event: Any) -> str:
        self.generate()
        return "break"

    def _given(self) -> Dict[str, str] | None:
        note = self.words.get("1.0", "end").strip()
        return {**self.image, "texto": note} if self.image else self.guard(lambda: g.text_entry(note))

    # -------------------------------------------------------------- pedir

    def generate(self) -> None:
        if entry := self._given():
            self._ask(entry, [])

    def hunt_topics(self) -> None:
        vein = self.vein.get()
        self._ask({**g.CAZA, "veta": "" if vein == TODO else vein}, [])  # tarda uno o dos minutos: el estado va contando por dónde va

    def generate_more(self) -> None:
        if self.entry:
            self._ask(self.entry, self.seen)

    def _ask(self, entry: Dict[str, str], seen: List[str]) -> None:
        if self.go.cget("state") == "disabled" or not self.app.ready():  # Ctrl+Enter mientras ya está pensando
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
            return g.save(entry, g.ask_ideas(entry, count, avoid, lambda m: self.app.background.send(self.app.say, m)))

        self.app.background.start(work, self._answered)

    def _answered(self, batch: Dict[str, Any] | None, error: Exception | None) -> None:
        self.hunt.configure(state="normal")
        self.go.configure(state="normal", text="Dame ideas")
        self.more.configure(state="normal")  # si falló, «Más ideas» sirve para reintentar
        if error:
            self.app.say(str(error), "err")
            return
        self.seen = self.seen + [idea["titulo"] for idea in batch["ideas"]]
        self.app.say(f"{len(batch['ideas'])} ideas nuevas.", "ok")
        self.batch = batch
        self.app.open("Ideas")
        self.refresh()
        self.after(30, lambda: self.list._parent_canvas.yview_moveto(0))

    # -------------------------------------------------------------- tarjetas

    def fill(self) -> None:
        """Las ancladas arriba y debajo la última tanda, sin repetirlas."""
        self.prized = self.guard(premiadas.load) or []
        self.memory = repetidos.Memory()
        pinned = [row for row in self.prized if row["anclada"]]
        rest = [(n, idea) for n, idea in enumerate(self.batch["ideas"], 1) if not any(premiadas.same(row, idea) for row in self.prized if row["anclada"] or not row["gusta"])]
        with renew(self.list):
            for title, cards in (("Ancladas", [(row, 1, row["ideas"][0]) for row in pinned]), ("Últimas ideas", [(self.batch, n, i) for n, i in rest])):
                if cards and pinned:
                    self.text(self.list, title, "muted", bold=True, padx=4, pady=(0, 6))
                for batch, number, idea in cards:
                    self._card(batch, number, idea)
            if not pinned and not rest:
                self.text(self.list, "Aquí salen las ideas.\n\nPulsa «Búscame temas», o dale algo que hayas visto.", "faint", 14, pady=100)

    def _prize(self, action: Callable[..., None], *args: Any, said: str) -> None:
        """Premiar, desanclar o quitar el premio."""
        if self.guard(lambda: action(*args) or True):
            self.app.say(said, "ok")
            self.after(10, self.refresh)  # después: no se puede destruir el botón que se está pulsando

    def _card(self, batch: Dict[str, Any], number: int, idea: Dict[str, str]) -> None:
        prize = next((row for row in self.prized if premiadas.same(row, idea)), None)
        pinned = batch is prize
        box = self.card(parent=self.list)
        head = self.row(box, pady=(8, 0))
        if prize:
            self.link(head, "★ Premiada", lambda: self._prize(premiadas.remove, idea, said="Premio quitado."), "ok", side="right")
        else:
            self.link(head, "☆ Premiar", lambda: self._prize(premiadas.award, batch, idea, said="Premiada y anclada arriba. Las próximas ideas buscarán ese estilo."), side="right")
            self.link(head, "Aburrida", lambda: self._prize(premiadas.bore, idea, said="Anotado: no traerá más de ese estilo."), side="right")
        if pinned:
            self.link(head, "Desanclar", lambda: self._prize(premiadas.unpin, idea, said="Ya no está anclada, pero la IA sigue aprendiendo de ella."), side="right")
        name = " · ".join(filter(None, (idea.get("veta"), idea["titulo"])))
        self.text(head, name if pinned else f"{number}. {name}", "muted", 12, side="left", fill="x", expand=True)
        self.text(box, idea["gancho"], size=17, bold=True, pady=(2, 4))
        self.text(box, idea["premisa"], pady=(0, 4))
        theory = idea.get("veta") == cazador.TEORIAS
        for label, field in (("Documentado" if theory else "Cómo", "tecnico"), ("La teoría" if theory else "Giro", "giro"), ("Polémica", "polemica")):
            if idea[field]:
                self.text(box, f"{label}: {idea[field]}", "muted", pady=(0, 4))
        if found := self.memory.find(idea, str(batch.get("fecha") or "")):
            self.text(box, repetidos.explain(found, idea["titulo"]) + ".", "warn", 12, pady=(0, 2))
        if idea.get("duda") and idea.get("enlace"):
            self.text(box, f"Revisa: {idea['duda']}.", "warn", 12, pady=(0, 2))
        foot = self.row(box, padx=(10, 16), pady=(4, 12))
        make = self.button(foot, "Crear guion", lambda: None, PRIMARY, 110, side="right")
        make.configure(command=lambda: self.script_idea(batch, number, make))
        copy = self.button(foot, "Copiar prompt", lambda: None, QUIET, 110, side="right", padx=6)
        copy.configure(command=lambda: self.copy_prompt(batch, number, copy))
        link = idea.get("enlace", "")
        if link.startswith(("https://", "http://")):
            self.link(foot, f"Leer la fuente: {link.split('/')[2].removeprefix('www.')}", lambda: webbrowser.open(link), "ok")
        else:
            known = idea["origen"] == "entrada"
            self.text(foot, "Sale de lo que pasaste" if known else "De memoria de la IA: puede estar mal", "ok" if known else "warn", 12, side="left", padx=6)

    def copy_prompt(self, batch: Dict[str, Any], number: int, button: ctk.CTkButton) -> None:
        self.clipboard_clear()
        self.clipboard_append(g.skill_prompt(batch, number))
        self.update_idletasks()
        self.flash(button, "Copiado")
        self.app.say("Prompt copiado: pégalo en Claude." + (f" Adjunta también la imagen: {batch['ruta']}" if batch["ruta"] else ""), "ok")
        idea = batch["ideas"][number - 1]
        if self.guard(lambda: g.add_result(idea["titulo"], idea["gancho"])):
            self.app.changed(besides="Ideas")

    # -------------------------------------------------------------- guiones

    def script_idea(self, batch: Dict[str, Any], number: int, button: ctk.CTkButton) -> None:
        idea, tone = batch["ideas"][number - 1], self.chosen_tone()
        self._write(lambda step: guionista.write(g.idea_card(batch, number), idea.get("enlace", ""), on_step=step, tone=tone), button, idea["titulo"])

    def script_this(self) -> None:
        """El guion de lo que hay escrito o de la imagen, sin pasar por las ideas."""
        if entry := self._given():
            tone = self.chosen_tone()
            if self.vein.get() == cazador.TEORIAS:
                entry["texto"] += f"\n\n{g.TEORIA}: se cuenta como teoría, sin decir si es verdad o mentira."
            self._write(lambda step: guionista.write(entry["texto"], image=entry["imagen"], on_step=step, tone=tone), self.direct, "")

    def _write(self, work: Callable[[Callable[[str], None]], Dict[str, Any]], button: ctk.CTkButton, title: str) -> None:
        if not self.app.ready():
            return
        name = button.cget("text")
        button.configure(state="disabled", text="Escribiendo…")

        def done(script: Dict[str, Any] | None, error: Exception | None) -> None:
            if button.winfo_exists():
                button.configure(state="normal", text=name)
            if error:
                self.app.say(str(error) if isinstance(error, (g.GuionlisysError, OSError)) else f"No pude escribir el guion: {type(error).__name__}", "err")
                return
            # El gancho y el pie de verdad: con ellos se reconoce el reel cuando se publique.
            self.guard(lambda: g.add_result(title or script["titulo"], script["gancho"], script["pie"], script.get("estrategia", "")))
            self.app.changed()
            self.app.say(f"Guion listo: {script['titulo']}. Léelo antes de grabarlo.", "ok")
            scripts = self.app.open("Guiones")
            scripts.newest()
            if g.load_option("abrir_deilafe", True) and guionista.find_deilafe():
                scripts.deilafe(script)

        self.app.background.start(lambda: work(lambda m: self.app.background.send(self.app.say, m)), done)
