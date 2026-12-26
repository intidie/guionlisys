"""La barra de cuota de la pantalla Guiones: cuánto le queda a cada IA y cuándo se recarga."""
from __future__ import annotations

import tkinter as tk
from typing import Any

import customtkinter as ctk

import cuota
from estilo import C, Cards, scale


class Quota(ctk.CTkFrame, Cards):
    def __init__(self, app: Any, parent: Any) -> None:
        super().__init__(parent, fg_color=C["surface"], corner_radius=8)
        self.app, self.reading, self.shown = app, False, None
        self.inside = tk.Frame(self, bg=C["surface"])
        self.inside.pack(fill="x", padx=round(12 * scale(self)), pady=round(10 * scale(self)))
        self.show()
        self.after(60_000, self._tick)

    def show(self) -> None:
        """Se rehace solo si cambió algo: los minutos que faltan pasan sin que parpadee."""
        rows = cuota.rows()
        if rows == self.shown:
            return
        self.shown = rows
        for child in self.inside.winfo_children():
            child.destroy()
        head = self.row(self.inside, padx=0)
        self.text(head, "Cuota disponible" if rows else "Sin claves: ponlas en Ajustes", "muted", 12, bold=True, side="left")
        if rows:
            self.text(head, "se recarga en", "faint", 12, side="right")
        for row in rows:
            left = row["queda"]
            line = self.row(self.inside, padx=0, pady=(7, 3))
            self.text(line, row["nombre"], size=12, side="left")
            self.text(line, row["texto"], "muted" if left is None or left > .1 else "err", 12, side="right")
            bar = ctk.CTkProgressBar(self.inside, height=5, corner_radius=2, border_width=0, fg_color=C["line"],
                                     progress_color=C["line"] if not left else C["ok" if left > .3 else "warn" if left > .1 else "err"])
            bar.set(left or 0)
            bar.pack(fill="x")

    def read(self, every: float = cuota.CADA) -> None:
        """Vuelve a preguntar, si toca. No gasta cuota."""
        self.show()
        if self.reading or not cuota.due(every):
            return
        self.reading = True

        def done(_result: Any, _error: Exception | None) -> None:
            self.reading = False
            if self.winfo_exists():
                self.show()

        self.app.background.start(cuota.refresh, done)

    def _tick(self) -> None:
        self.after(60_000, self._tick)
        if self.winfo_viewable():
            self.read()
