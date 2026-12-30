"""La tabla de las listas: ordenable, con miles de filas sin frenarse."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List, Sequence, Tuple

import customtkinter as ctk

from estilo import C, UI, on_width, scale


class Table(ctk.CTkFrame):
    """``columns``: (clave, título, ancho o 0 para lo que sobre, lado). Cada fila es un dict; ``color`` tiñe la fila y ``_clave`` es el valor con que se ordena.
    ``spare``: las columnas que se esconden, en ese orden, cuando a la que se estira no le queda sitio."""

    def __init__(self, parent: Any, columns: Sequence[Tuple[str, str, int, str]], chosen: Callable[[int], Any], spare: Sequence[str] = ()) -> None:
        super().__init__(parent, fg_color=C["surface"], corner_radius=8)
        by = scale(self)
        look = ttk.Style(self)
        look.theme_use("clam")
        look.layout("G.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        look.configure("G.Treeview", background=C["surface"], fieldbackground=C["surface"], foreground=C["text"], rowheight=round(30 * by), borderwidth=0,
                       font=(UI, -round(13 * by)))
        look.map("G.Treeview", background=[("selected", C["hover"])], foreground=[("selected", "#ffffff")])
        look.configure("G.Treeview.Heading", background=C["surface"], foreground=C["muted"], relief="flat", borderwidth=0, font=(UI, -round(12 * by)), padding=round(6 * by))
        look.map("G.Treeview.Heading", background=[("active", C["raised"])])
        self.columns, self.chosen, self.rows, self.sort = columns, chosen, [], ("", False)
        self.tree = ttk.Treeview(self, columns=[c[0] for c in columns], show="headings", selectmode="browse", style="G.Treeview")
        for key, title, width, side in columns:
            self.tree.heading(key, text=title, anchor=side, command=lambda k=key: self._order(k))
            self.tree.column(key, width=round((width or 160) * by), minwidth=round(40 * by), stretch=not width, anchor=side)
        for name in ("ok", "warn", "err", "faint", "muted", "text"):
            self.tree.tag_configure(name, foreground=C[name])
        bar = ctk.CTkScrollbar(self, command=self.tree.yview, button_color=C["line"], fg_color="transparent", width=14)
        self.tree.configure(yscrollcommand=lambda a, b: (bar.set(a, b), bar.grid() if float(b) - float(a) < 1 else bar.grid_remove()))
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
        bar.grid(row=0, column=1, sticky="ns", pady=8, padx=(0, 2))
        self.tree.bind("<<TreeviewSelect>>", self._picked)
        self.spare, self.seen = spare, tuple(c[0] for c in columns)
        on_width(self.tree, lambda width: self._fit(width / by))

    def _fit(self, width: float) -> None:
        seen = [c[0] for c in self.columns]
        for name in self.spare:
            if width - sum(c[2] for c in self.columns if c[0] in seen) < 220:
                seen.remove(name)
        if tuple(seen) != self.seen:
            self.seen = tuple(seen)
            self.tree.configure(displaycolumns=seen)

    def _picked(self, _event: tk.Event) -> None:
        if picked := self.tree.selection():
            self.chosen(int(picked[0]))

    def _order(self, key: str) -> None:
        self.sort = (key, not self.sort[1] if self.sort[0] == key else True)
        self._place_rows()

    def _place_rows(self) -> None:
        self.tree.delete(*self.tree.get_children())
        order = list(range(len(self.rows)))
        key, down = self.sort
        if key:
            value = lambda n: self.rows[n].get(f"_{key}", self.rows[n].get(key))
            known = sorted((n for n in order if value(n) not in (None, "")), key=value, reverse=down)
            order = known + [n for n in order if n not in known]  # los que no tienen dato, siempre al final
        for n in order:
            self.tree.insert("", "end", iid=str(n), values=[self.rows[n].get(c[0], "") for c in self.columns], tags=(self.rows[n].get("color", "text"),))
        for name, title, _width, _side in self.columns:
            self.tree.heading(name, text=title + ((" ↓" if down else " ↑") if name == key and title else ""))

    def show(self, rows: List[Dict[str, Any]]) -> None:
        self.rows = rows
        self._place_rows()

    def pick(self, number: int) -> None:
        """Elige una fila y la deja a la vista."""
        if self.tree.exists(str(number)):
            self.tree.selection_set(str(number))
            self.tree.see(str(number))
