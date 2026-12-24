"""La pantalla Reels: cada reel con sus números y su puntaje. Lo que se cambia se guarda al momento y cuenta para las próximas ideas."""
from __future__ import annotations

import webbrowser
from typing import Any, Dict

import customtkinter as ctk

import estadistica
import graficas
import guionlisys as g
import instagram
import oido
import repetidos
from estilo import C, FIELD, MENU, Page, choice, renew
from tabla import Table

COLOR = {1: "err", 2: "err", 4: "ok", 5: "ok"}


class Reels(Page):
    title, scroll = "Reels", False
    note = "1 = muy mal, 3 = como siempre, 5 = muy bien. Se califican solos con Instagram; hasta los 7 días es provisional. Si cambias el número, el tuyo manda."

    def build(self) -> None:
        self.new = ctk.CTkEntry(self.actions, placeholder_text="Añadir uno: ¿de qué era?", width=200, height=30, **FIELD)
        self.new.pack(side="left", padx=(12, 8))
        self.new.bind("<Return>", lambda _e: self.add())
        self.button(self.actions, "Añadir", self.add, width=70)
        self.body.grid_columnconfigure(0, weight=3)
        self.body.grid_columnconfigure(1, weight=0, minsize=330)
        self.body.grid_rowconfigure(1, weight=1)
        self.search = ctk.CTkEntry(self.body, placeholder_text="Buscar por palabra, tema o enfoque", height=30, **FIELD)
        self.search.grid(row=0, column=0, sticky="ew", padx=(0, 10), pady=(0, 8))
        self.search.bind("<KeyRelease>", lambda _e: self._list())
        self.list = Table(self.body, (("fecha", "Fecha", 58, "w"), ("reel", "Reel", 0, "w"), ("vistas", "Vistas", 60, "e"), ("salto", "Se va", 52, "e"), ("segundos", "Vistos", 58, "e"),
                                      ("pasados", "Comparten", 78, "e"), ("puntos", "Le fue", 88, "e")), self.open, ("segundos", "pasados", "salto"))
        self.list.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        self.detail = ctk.CTkScrollableFrame(self.body, width=320, fg_color=C["surface"], scrollbar_button_color=C["line"], corner_radius=8)
        self.detail.grid(row=0, column=1, rowspan=2, sticky="nsew")
        self.current: Dict[str, Any] | None = None

    def fill(self) -> None:
        self.items = g.load_results()
        self.usual, self.causes = instagram.normal(self.items), instagram.diagnose(self.items)
        self._list()

    def _list(self) -> None:
        wanted = repetidos.words(self.search.get())
        seen = [r for r in self.items if not r["oculto"]]
        self.shown = sorted((r for r in seen if not wanted or all(any(own.startswith(w) for own in repetidos.words(" ".join((r["titulo"], r["gancho"], r["tema"], r["grupo"], r["enfoque"]))))
                                                                  for w in wanted)), key=lambda r: (r["fecha"], bool(r["reel"])), reverse=True)
        rows = []
        for r in self.shown:
            row = {"fecha": graficas.day_text(r["fecha"]), "_fecha": r["fecha"], "reel": r["gancho"] or r["titulo"], "_puntos": r["puntos"],
                   "puntos": ("va " if r["puntos"] and self._early(r) else "") + g.PUNTOS.get(r["puntos"], "" if r["reel"] else "sin publicar"), "color": COLOR.get(r["puntos"], "text" if r["reel"] else "faint")}
            for name, form in estadistica.MEDIDAS.items():
                if (value := estadistica.value(r, name)) is not None:
                    row.update({name: form.text(value), f"_{name}": value})
            rows.append(row)
        self.list.show(rows)
        rated = sum(r["puntos"] is not None for r in seen)
        last = instagram.last_time()
        self.app.say(f"{rated} de {len(seen)} calificados." + (f" Instagram leído el {last:%d/%m a las %H:%M}." if last else ""))
        if self.shown:
            same = next((n for n, r in enumerate(self.shown) if self.current and (r["titulo"], r["reel"]) == (self.current["titulo"], self.current["reel"])), 0)
            self.list.pick(same)
        else:
            with renew(self.detail):
                self.text(self.detail, "Nada con esa búsqueda." if seen else "Aquí aparece cada idea que uses y cada reel que publiques.", "faint", pady=40)

    @staticmethod
    def _early(item: Dict[str, Any]) -> bool:
        return instagram.recent(item) and not item["manual"]

    def open(self, number: int) -> None:
        item = self.current = self.shown[number]
        with renew(self.detail, top=True):
            self._reel(self.detail, item)

    def _reel(self, box: Any, item: Dict[str, Any]) -> None:
        self.text(box, item["gancho"] or item["titulo"], size=15, bold=True, pady=(8, 2))
        self.text(box, " · ".join(filter(None, (item["titulo"] if item["gancho"] else "", item["fecha"], item["grupo"], item["enfoque"]))), "faint", 12)
        if instagram.measures(item["datos"]):
            rows = [["", "Este", "Lo normal"]]
            for name, form in estadistica.MEDIDAS.items():
                if (value := estadistica.value(item, name)) is not None:
                    usual = {"salto": 100 - self.usual.get("retenidos", 0), "pasados": 100 * self.usual.get("pasados", 0)}.get(name, self.usual.get(name, 0))
                    rows.append([form.nombre, form.text(value), form.text(usual) if self.usual else "—"])
            self.row(box, pady=(8, 0))
            self.table(box, rows)
            if cause := instagram.verdict(self.causes.get(item["reel"])):
                self.text(box, cause, pady=(0, 6))
        elif not item["reel"]:
            self.text(box, "Todavía no reconozco su reel. Cuando lo publiques se une solo; si no, dime cuál es.", "muted", 12, pady=(8, 6))
        said = self.text(box, "", "muted", 12, pady=(6, 4))

        def paint() -> None:
            score, times = item["puntos"], instagram.times(item, self.usual)
            said.configure(fg=C[COLOR.get(score, "muted")], text="Sin calificar todavía" if not score else f"Va {g.PUNTOS[score]} (provisional)" if self._early(item)
                           else f"Le fue {g.PUNTOS[score]}" + (f": {times} tus vistas normales" if times else ""))

        def rate(points: str) -> None:
            item.update(puntos=int(points), manual=True)
            self._save()
            self.after(10, self._list)

        choice(box, [str(n) for n in g.PUNTOS], str(item["puntos"] or ""), rate, dynamic_resizing=False, width=280).pack(anchor="w", padx=16)
        paint()
        note = ctk.CTkEntry(box, placeholder_text="¿Por qué crees que le fue así?", height=30, **FIELD)
        if item["nota"]:
            note.insert(0, item["nota"])

        def keep(_event: Any = None) -> None:
            text = " ".join(note.get().split())
            if text != item["nota"]:
                item["nota"] = text
                self._save()

        note.bind("<KeyRelease>", keep)
        note.bind("<FocusOut>", keep, add="+")
        note.pack(fill="x", padx=16, pady=(12, 8))
        foot = self.row(box, padx=10, pady=(0, 10))
        if item["enlace"].startswith("https://"):
            self.link(foot, "Ver el reel", lambda: webbrowser.open(item["enlace"]), "ok")
        if item["reel"] and item["titulo"] != self._own_title(item):
            self.link(foot, "No es este reel", lambda: self.separate(item))
        self.link(foot, "Quitar", lambda: self.remove(item), side="right")
        if not item["reel"]:
            self._link_menu(item)

    @staticmethod
    def _own_title(item: Dict[str, Any]) -> str:
        return instagram.own_entry(item)["titulo"]

    def _link_menu(self, item: Dict[str, Any]) -> None:
        """Para decir cuál es el reel de una idea cuando no se reconoció solo."""
        free = sorted((r for r in self.items if r["reel"] and not r["oculto"] and r["titulo"] == self._own_title(r)), key=lambda r: r["fecha"], reverse=True)
        names = {f"{n}. {r['titulo'][:60]} ({r['fecha']})": r for n, r in enumerate(free[:15], 1)}
        if names:
            menu = ctk.CTkOptionMenu(self.detail, values=list(names), width=280, height=28, dynamic_resizing=False, command=lambda name: self.unite(item, names[name]), **MENU)
            menu.set("¿Cuál reel es?")
            menu.pack(anchor="w", padx=16, pady=(0, 12))

    def _save(self) -> None:
        if self.guard(lambda: g.save_results(self.items) or True):
            self.app.changed(besides="Reels")

    def unite(self, item: Dict[str, Any], reel: Dict[str, Any]) -> None:
        instagram.join(self.items, item, reel)
        self._rescore()

    def separate(self, item: Dict[str, Any]) -> None:
        reel = item["reel"]
        instagram.unlink(self.items, item)
        self.guard(lambda: oido.forget(reel))
        self._rescore()

    def _rescore(self) -> None:
        instagram.score(self.items)
        self._save()
        self.after(10, self.refresh)  # después: el menú que se acaba de usar no se puede destruir mientras se cierra

    def add(self) -> None:
        added = self.guard(lambda: g.add_result(self.new.get()))
        if added is None:
            return
        self.new.delete(0, "end")
        self.app.changed()
        if not added:
            self.app.say("Ese ya estaba en la lista.", "warn")

    def remove(self, item: Dict[str, Any]) -> None:
        if item["reel"]:
            item["oculto"] = True
        else:
            self.items = [r for r in self.items if r is not item]
        self.current = None
        self._rescore()
