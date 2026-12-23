"""Colores, botones y base de las ventanas."""
from __future__ import annotations

from typing import Any

import customtkinter as ctk

import guionlisys as g

#: La misma paleta de deiLafe: grises y un solo acento.
C = {"bg": "#121212", "surface": "#171717", "raised": "#1f1f1f", "field": "#1a1a1a", "line": "#2b2b2b",
     "hover": "#2a2a2a", "text": "#e7e5e1", "muted": "#9a978f", "faint": "#77746e", "accent_text": "#121212",
     "ok": "#8fb996", "warn": "#d4b26a", "err": "#d98478"}
UI = "Segoe UI"
BARRA = 260  # ancho de una barra completa
PRIMARY = {"fg_color": C["text"], "hover_color": "#ffffff", "text_color": C["accent_text"],
           "text_color_disabled": C["accent_text"], "font": (UI, 13, "bold")}
PLAIN = {"fg_color": C["raised"], "hover_color": C["hover"], "text_color": C["text"], "text_color_disabled": C["faint"]}
QUIET = {"fg_color": "transparent", "hover_color": C["hover"], "text_color": C["muted"]}


class Cards:
    """Textos, tarjetas, tablas y barras. Quien la use pone en ``self.body`` dónde van las tarjetas."""

    body: Any

    def text(self, parent: Any, message: str, color: str = "text", size: int = 13, bold: bool = False, **pack: Any) -> ctk.CTkLabel:
        label = ctk.CTkLabel(parent, text=message, text_color=C[color], font=(UI, size, "bold") if bold else (UI, size),
                             justify="left", anchor="w", height=18, wraplength=pack.pop("wrap", 700))
        label.pack(**{"fill": "x", "padx": 16, **pack})
        return label

    def _card(self, title: str, note: str = "") -> ctk.CTkFrame:
        box = ctk.CTkFrame(self.body, fg_color=C["surface"])
        box.pack(fill="x", pady=(0, 10), padx=(0, 6))
        self.text(box, title, size=14, bold=True, pady=(12, 2 if note else 8))
        if note:
            self.text(box, note, "muted", 12, pady=(0, 8))
        return box

    def _bar(self, table: ctk.CTkFrame, row: int, column: int, share: float, color: str = "muted", width: int = BARRA) -> None:
        track = ctk.CTkFrame(table, fg_color=C["raised"], width=width, height=10, corner_radius=4)
        track.grid(row=row, column=column, padx=10, pady=5)
        track.grid_propagate(False)
        fill = ctk.CTkFrame(track, fg_color=C[color], width=max(6, int(width * min(1.0, share))), height=10, corner_radius=4)
        fill.place(x=0, y=0)

    def _cell(self, table: ctk.CTkFrame, row: int, column: int, text: str, color: str = "text", width: int = 0, side: str = "w") -> None:
        ctk.CTkLabel(table, text=text, text_color=C[color], font=(UI, 13), anchor=side, width=width, height=20).grid(
            row=row, column=column, sticky="w")

    def _table(self, box: ctk.CTkFrame) -> ctk.CTkFrame:
        table = ctk.CTkFrame(box, fg_color="transparent")
        table.pack(anchor="w", padx=16, pady=(0, 12))
        return table


class Window(ctk.CTkToplevel, Cards):
    """Una ventana secundaria, encima de la principal."""

    def __init__(self, app: ctk.CTk, title: str, size: str) -> None:
        super().__init__(app, fg_color=C["bg"])
        self.app = app
        self.title(title)
        self.geometry(size)
        self.transient(app)
        self.after(80, self.focus)
        self.after(250, lambda: self.winfo_exists() and self.iconbitmap(g.BASE / "assets/icon.ico"))  # ctk pone el suyo
