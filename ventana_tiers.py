"""La pantalla Tier lists: se elige un tema, o se escribe, y sale el guion con los casos ordenados."""
from __future__ import annotations

from typing import Any, List

import customtkinter as ctk

import guionista
import guionlisys as g
import tierlist
from estilo import C, FIELD, PLAIN, PRIMARY, UI, Page, choice, renew

AUTO = "Auto"
MUESTRA = 40  # temas que se dibujan de entrada: con cientos, abrir la pantalla se haría lento


class Tiers(Page):
    title, note, scroll = "Tier lists", "Cinco casos reales de un tema, del más suave al más salvaje. La IA los busca, lee sus fuentes y los ordena.", False

    def build(self) -> None:
        self.body.grid_columnconfigure(0, weight=1)
        self.body.grid_rowconfigure(1, weight=1)
        box = ctk.CTkFrame(self.body, fg_color=C["surface"], corner_radius=8)
        box.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=(0, 12))
        row = self.row(box, pady=(14, 8))
        self.go = ctk.CTkButton(row, text="Crear tier list", height=38, width=140, command=self.own, **PRIMARY)
        self.go.pack(side="right", padx=(8, 0))
        self.theme = ctk.CTkEntry(row, placeholder_text="Tu tema: «Los peores inventos para espiar a la pareja»", height=38, font=(UI, 14), **FIELD)
        self.theme.pack(side="left", fill="x", expand=True)
        self.theme.bind("<Return>", lambda _e: self.own())
        row = self.row(box, pady=(0, 14))
        self.text(row, "Tono", "muted", 12, side="left", padx=(0, 10))
        saved = g.load_option("tono_tier", "")
        self.tone = choice(row, [AUTO, *guionista.TONOS], saved if saved in guionista.TONOS else AUTO, lambda c: g.save_option("tono_tier", "" if c == AUTO else c))
        self.tone.pack(side="left")
        self.list = ctk.CTkScrollableFrame(self.body, fg_color=C["bg"], scrollbar_button_color=C["line"], corner_radius=0)
        self.list.grid(row=1, column=0, sticky="nsew")
        self.thinking, self.shown = False, MUESTRA
        self.new: List[str] = []   # los que se acaban de traer
        self.gone: tuple = ()      # el último que se eliminó y si estaba premiado, por si fue sin querer

    def fill(self) -> None:
        """Los premiados arriba; debajo, del más nuevo al más viejo."""
        made = {s["tema"] for s in guionista.load() if s.get("tema")}
        rows = [row for row in tierlist.load_themes() if row["gusta"] is not False]
        rows.sort(key=lambda row: not row["gusta"])
        with renew(self.list):
            head = self.row(self.list, padx=(4, 8), pady=(0, 8))
            self.text(head, f"{len(rows)} temas", "muted", bold=True, side="left")
            self.others = self.button(head, "Pensando…" if self.thinking else "Generar más temas", self.more, PLAIN, 150, side="right")
            self.others.configure(state="disabled" if self.thinking else "normal")
            if self.gone:
                self.link(head, "Deshacer eliminar", lambda: self.judge(*self.gone, "Volvió a la lista."), side="right", padx=(0, 8))
            for row in rows[:self.shown]:
                self._theme(row["tema"], row["gusta"], row["tema"] in made)
            if len(rows) > self.shown:
                self.link(self.list, f"Ver los otros {len(rows) - self.shown}", self.show_all, side="top", pady=(4, 12))

    def _theme(self, theme: str, liked: bool | None, made: bool) -> None:
        box = ctk.CTkFrame(self.list, fg_color=C["surface"], corner_radius=8)
        box.pack(fill="x", pady=(0, 8), padx=(0, 8))
        row = self.row(box, pady=10)
        make = self.button(row, "Crear", lambda: None, PLAIN, 80, side="right", padx=(8, 0))
        make.configure(command=lambda: self.create(theme, make))
        self.link(row, "Eliminar", lambda: self.judge(theme, False, "Eliminado. Los próximos temas no van a ser de ese estilo.", liked), side="right")
        if liked:
            self.link(row, "★ Premiado", lambda: self.judge(theme, None, "Premio quitado."), "ok", side="right")
        else:
            self.link(row, "☆ Premiar", lambda: self.judge(theme, True, "Premiado y arriba. Los próximos temas van a buscar ese estilo."), side="right")
        if made or theme in self.new:
            self.text(row, "ya la hiciste" if made else "nuevo", "faint" if made else "ok", 12, side="right", padx=(8, 4))
        self.text(row, theme, size=15, side="left", fill="x", expand=True)

    def judge(self, theme: str, likes: bool | None, said: str, before: bool | None = None) -> None:
        if self.guard(lambda: tierlist.judge(theme, likes) or True):
            self.gone = (theme, before) if likes is False else ()
            self.app.say(said, "ok")
            self.after(10, self.refresh)  # después: no se puede destruir el enlace que se está pulsando

    def show_all(self) -> None:
        self.shown = 10_000
        self.after(10, self.refresh)

    def own(self) -> None:
        theme = " ".join(self.theme.get().split())
        if theme:
            self.create(theme, self.go)
        else:
            self.app.say("Escribe un tema, o elige uno de abajo.", "warn")

    def create(self, theme: str, button: ctk.CTkButton) -> None:
        if button.cget("state") == "disabled":  # Enter mientras ya se está escribiendo
            return
        tone = "" if self.tone.get() == AUTO else self.tone.get()
        self.app.write_script(lambda step: guionista.write(theme, on_step=step, tone=tone, tiers=True), button)

    def more(self) -> None:
        """Trae temas nuevos y los suma: los que ya estaban se quedan."""
        if self.thinking or not self.app.ready():
            return
        self.thinking = True
        self.others.configure(state="disabled", text="Pensando…")

        def done(found: List[str] | None, error: Exception | None) -> None:
            self.thinking = False
            if error:
                self.app.say(str(error) if isinstance(error, g.GuionlisysError) else f"No pude traer temas: {type(error).__name__}", "err")
            elif (new := self.guard(lambda: tierlist.add_themes(found))) is not None:
                self.new = new
                self.app.say(f"{len(new)} temas nuevos. Los de antes siguen ahí.", "ok")
            self.refresh()
            if not error:
                self.after(30, lambda: self.list._parent_canvas.yview_moveto(0))

        self.app.background.start(tierlist.themes, done)
