"""La ventana Análisis: qué hace que a unos reels les vaya mejor que a otros."""
from __future__ import annotations

from typing import Any, Dict, List

import customtkinter as ctk

import analisis
import guionlisys as g
import instagram
from estilo import C, UI, Window

BARRA = 260  # ancho de una barra completa


class Analysis(Window):
    def __init__(self, app: Any) -> None:
        super().__init__(app, "Análisis", "780x720")
        self.minsize(780, 400)
        self.body = ctk.CTkScrollableFrame(self, fg_color=C["bg"], scrollbar_button_color=C["line"])
        self.body.pack(fill="both", expand=True, padx=(12, 8), pady=12)
        self.refresh()

    def refresh(self) -> None:
        for child in self.body.winfo_children():
            child.destroy()
        try:
            data = analisis.report(g.load_results())
        except g.GuionlisysError as exc:
            self.text(self.body, str(exc), "err")
            return
        if data["reels"] < 10:
            self.text(self.body, f"Hacen falta 10 reels con más de {instagram.DIAS} días leídos de Instagram, y hay {data['reels']}. "
                                 "Conéctalo en Ajustes.", "muted", 14, pady=60)
            return
        self._hook(data)
        self._drivers(data["medidas"])
        self._months(data["meses"])
        self._groups("Según cómo entras al tema", data["enfoques"])
        self._groups("Según el tema", data["temas"])
        self.text(self.body, f"Sale de {data['reels']} reels con más de {instagram.DIAS} días. Dice qué cosas van juntas, no cuál causa "
                             "la otra. «Todavía no es claro» significa que con estos reels podría ser casualidad. El tema y el enfoque "
                             "los pone la IA leyendo el pie.", "faint", 12, pady=(4, 10))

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

    def _hook(self, data: Dict[str, Any]) -> None:
        goal, months = data["gancho"], [m for m in data["meses"] if m["salto"] is not None]
        if not goal:
            return
        box = self._card("Tu meta: el gancho")
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(0, 6))
        tiles = [(f"{goal['meta']:.0f}%", "como mucho debería irse en\nlos 3 primeros segundos", "text")]
        if months:
            now = months[-1]
            tiles.append((f"{now['salto']:.0f}%", f"se te fue en {now['mes']}\nen el reel típico",
                          "ok" if now["salto"] <= goal["meta"] else "err"))
        for value, caption, color in tiles:
            tile = ctk.CTkFrame(row, fg_color="transparent")
            tile.pack(side="left", padx=(0, 40))
            ctk.CTkLabel(tile, text=value, font=(UI, 34, "bold"), text_color=C[color], height=40).pack(anchor="w")
            ctk.CTkLabel(tile, text=caption, font=(UI, 12), text_color=C["muted"], justify="left").pack(anchor="w")
        self.text(box, f"El tercio de reels que mejor retiene saca {instagram.number(goal['vistas'], 'vistas')} vistas. El tercio que peor "
                       f"retiene ({goal['peor']:.0f}% o más se va), {instagram.number(goal['vistas_peor'], 'vistas')}.", pady=(4, 12))

    def _drivers(self, rows: List[Dict[str, Any]]) -> None:
        if not rows:
            return
        box = self._card("Qué va de la mano con las vistas", "Barra llena: cuando una sube, la otra también, siempre.")
        table = self._table(box)
        for n, item in enumerate(rows):
            self._cell(table, n, 0, item["nombre"], width=230)
            self._bar(table, n, 1, max(0.0, item["valor"]))
            word = "todavía no es claro" if not item["claro"] else "muy fuerte" if item["valor"] >= 0.7 else "fuerte" if item["valor"] >= 0.5 \
                else "algo" if item["valor"] > 0 else "al revés"
            self._cell(table, n, 2, word, "text" if item["claro"] else "faint")

    def _months(self, rows: List[Dict[str, Any]]) -> None:
        if len(rows) < 2:
            return
        table = self._table(self._card("Mes a mes", "Vistas del reel típico y cuánta gente se va en 3 segundos."))
        top = max(r["vistas"] for r in rows)
        for n, item in enumerate(rows):
            self._cell(table, n, 0, item["mes"], width=80)
            self._cell(table, n, 1, f"{item['reels']} reels", "faint", 60)
            self._bar(table, n, 2, item["vistas"] / top)
            self._cell(table, n, 3, instagram.number(item["vistas"], "vistas"), width=70)
            if item["salto"] is not None:
                self._cell(table, n, 4, f"se va el {item['salto']:.0f}%", "muted")

    def _groups(self, title: str, rows: List[Dict[str, Any]]) -> None:
        if not rows:
            return
        table = self._table(self._card(title, "Cuántas veces lo normal rinden. 1× es como siempre."))
        top = max(r["veces"] for r in rows)
        for n, item in enumerate(rows):
            self._cell(table, n, 0, item["nombre"], width=190)
            self._cell(table, n, 1, f"{item['reels']} reels", "faint", 60)
            self._bar(table, n, 2, item["veces"] / top)
            self._cell(table, n, 3, f"{instagram.number(item['veces'], 'veces')}×", width=50)
            self._cell(table, n, 4, "" if item["claro"] else "todavía no es claro", "faint")
