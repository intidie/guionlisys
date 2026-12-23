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
PRIMARY = {"fg_color": C["text"], "hover_color": "#ffffff", "text_color": C["accent_text"],
           "text_color_disabled": C["accent_text"], "font": (UI, 13, "bold")}
PLAIN = {"fg_color": C["raised"], "hover_color": C["hover"], "text_color": C["text"], "text_color_disabled": C["faint"]}
QUIET = {"fg_color": "transparent", "hover_color": C["hover"], "text_color": C["muted"]}


class Window(ctk.CTkToplevel):
    """Una ventana secundaria, encima de la principal."""

    def __init__(self, app: ctk.CTk, title: str, size: str) -> None:
        super().__init__(app, fg_color=C["bg"])
        self.app = app
        self.title(title)
        self.geometry(size)
        self.transient(app)
        self.after(80, self.focus)
        self.after(250, lambda: self.winfo_exists() and self.iconbitmap(g.BASE / "assets/icon.ico"))  # ctk pone el suyo

    def text(self, parent: Any, message: str, color: str = "text", size: int = 13, bold: bool = False, **pack: Any) -> ctk.CTkLabel:
        label = ctk.CTkLabel(parent, text=message, text_color=C[color], font=(UI, size, "bold") if bold else (UI, size),
                             justify="left", anchor="w", height=18, wraplength=pack.pop("wrap", 700))
        label.pack(**{"fill": "x", "padx": 16, **pack})
        return label
