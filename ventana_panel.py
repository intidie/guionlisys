"""El panel de avance: cómo van los últimos reels, qué falla y qué estrategias se están probando."""
from __future__ import annotations

from typing import Any, Callable, Dict, List

import customtkinter as ctk

import analisis
import aprendizaje
import estrategias
import guionlisys as g
import instagram
import patrones
from estilo import C, PLAIN, QUIET, UI, Cards

#: (medida, qué es, cómo se escribe). En todas, más es mejor: «retenidos» se enseña al revés, como los que se van.
MEDIDAS = (("vistas", "vistas del reel\ntípico", lambda v: instagram.number(v, "vistas")),
           ("retenidos", "se va en los\n3 primeros segundos", lambda v: f"{100 - v:.0f}%"),
           ("segundos", "vistos de media", lambda v: f"{instagram.number(v, 'segundos')} s"),
           ("pasados", "lo comparten\no guardan", lambda v: f"{instagram.number(100 * v, 'pasados')}%"))


class Panel(ctk.CTkScrollableFrame, Cards):
    def __init__(self, master: Any, app: Any) -> None:
        super().__init__(master, fg_color=C["bg"], scrollbar_button_color=C["line"])
        self.app, self.body, self.labels = app, self, []
        self.bind("<Configure>", self._wrap, add="+")

    def text(self, *args: Any, **pack: Any) -> ctk.CTkLabel:
        label = super().text(*args, **pack)
        self.labels.append(label)
        return label

    def _wrap(self, _event: Any = None) -> None:
        width = int(self._parent_canvas.winfo_width() / self.app._get_window_scaling()) - 50
        if width > 100:
            for label in self.labels:
                label.configure(wraplength=width)

    def refresh(self) -> None:
        place = self._parent_canvas.yview()[0]
        for child in self.winfo_children():
            child.destroy()
        self.labels = []
        try:
            results, plans = g.load_results(), estrategias.load()
            rules = aprendizaje.rules()
        except g.GuionlisysError as exc:
            self.text(self, str(exc), "err")
            return
        self._live(results)
        self._progress(results)
        self._patterns(results)
        self._months(analisis.months(analisis.mature(results)))
        self._strategies(results, plans)
        self._learned(len(rules))
        self._wrap()
        self.after(20, lambda: self.winfo_exists() and self._parent_canvas.yview_moveto(place))

    # -------------------------------------------------------------- en vivo

    def _live(self, results: List[Dict[str, Any]]) -> None:
        if not g.instagram_token():
            return
        rows, last = instagram.live(results), instagram.last_time()
        blocked = instagram.stamp().get("bloqueado")
        box = self._card("En vivo", f"Los reels de los últimos {instagram.FRESCOS} días. Se actualiza cada 15 minutos con el programa abierto"
                                    + (f"; última lectura, {last:%d/%m a las %H:%M}." if last else "."))
        if blocked:
            self.text(box, instagram.explain(200, 400, "API access blocked."), "err", pady=(0, 6))
        for n, row in enumerate(rows):
            head = ctk.CTkFrame(box, fg_color="transparent")
            head.pack(fill="x", padx=16, pady=(8 if n else 0, 0))
            ctk.CTkLabel(head, text=f"{instagram.number(row['vistas'], 'vistas')}", font=(UI, 18, "bold"), text_color=C["text"], height=24).pack(side="left")
            pace = [f"+{instagram.number(row['hora'], 'vistas')} por hora"] if row["hora"] is not None else []
            if row["ritmo"]:
                pace.append(f"{instagram.number(row['ritmo'], 'veces')}× lo que llevan otros a esta hora")
            ctk.CTkLabel(head, text="vistas" + "".join(f" · {p}" for p in pace), font=(UI, 12), text_color=C["muted"], height=24).pack(side="left", padx=(6, 0))
            self.text(box, row["titulo"], pady=0)
            for line, color in row["lectura"]:
                self.text(box, line, color, 12, pady=0)
        if not rows:
            self.text(box, "Todavía no hay reels de estos días.", "muted")
        ctk.CTkButton(box, text="Leyendo…" if self.app.syncing else "Leer ahora", width=100, height=28, command=self.app.sync,
                      state="disabled" if self.app.syncing else "normal", **PLAIN).pack(anchor="w", padx=16, pady=(8, 12))

    # -------------------------------------------------------------- patrones

    def _patterns(self, results: List[Dict[str, Any]]) -> None:
        if len(patrones.ranked(results)) < patrones.MINIMO:
            return
        found = patrones.load()["patrones"]
        box = self._card("Lo que hacen tus mejores reels", "Sale de comparar todos tus reels. La IA lo lee antes de buscar ideas y de escribir cada guion.")
        for item in found:
            self.text(box, item["patron"], bold=True, pady=(4, 0))
            proof = f"Rinden {instagram.number(item['veces'], 'veces')}×: {item['si']} reels lo hacen y {item['no']} no."
            self.text(box, proof + ("" if item["claro"] else " Todavía es una pista: podría ser casualidad."), "ok" if item["claro"] else "warn", 12, pady=0)
            self.text(box, "Por ejemplo: " + " / ".join(f"«{e[:70]}»" for e in item["ejemplos"]), "faint", 12, pady=(0, 2))
        if not found and not self.app.studying:
            self.text(box, "Todavía no se ha hecho la comparación.", "muted")
        ctk.CTkButton(box, text="Comparando…" if self.app.studying else "Comparar de nuevo" if found else "Comparar", width=130, height=28,
                      state="disabled" if self.app.studying else "normal", command=lambda: self.app.study(asked=True), **PLAIN).pack(
            anchor="w", padx=16, pady=(6, 12))

    # -------------------------------------------------------------- avance

    def _progress(self, results: List[Dict[str, Any]]) -> None:
        data = estrategias.progress(results)
        if not data:
            self.text(self._card("Tu avance"), f"Aparece cuando haya 20 reels con más de {instagram.DIAS} días leídos de Instagram. "
                                               "Conéctalo en Ajustes.", "muted", pady=(0, 12))
            return
        box = self._card(f"Tus últimos {data['reels']} reels", f"Frente a los {data['reels']} anteriores. No cuentan los de menos de "
                                                              f"{instagram.DIAS} días, que todavía suman vistas.")
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(0, 8))
        for n, (key, caption, form) in enumerate(m for m in MEDIDAS if m[0] in data["ahora"]):
            row.grid_columnconfigure(n, weight=1, uniform="tile")
            tile = ctk.CTkFrame(row, fg_color="transparent")
            tile.grid(row=0, column=n, sticky="nw")
            now, before = data["ahora"][key], data["antes"].get(key)
            ctk.CTkLabel(tile, text=form(now), font=(UI, 24, "bold"), text_color=C["text"], height=30).pack(anchor="w")
            ctk.CTkLabel(tile, text=caption, font=(UI, 12), text_color=C["muted"], justify="left").pack(anchor="w")
            if before:
                same = form(now) == form(before)
                color = "faint" if same or abs(now / before - 1) < 0.05 else "ok" if now > before else "err"
                ctk.CTkLabel(tile, text="igual que antes" if same else f"antes {form(before)}", font=(UI, 12), text_color=C[color]).pack(anchor="w")
        if data["falla"]:
            self.text(box, f"Lo que más falla: {instagram.PARTES[data['falla']]}, en {data['fallos']} de los {data['reels']}. "
                           "Es lo primero que conviene probar abajo.", "warn", pady=(2, 12))
        elif goal := analisis.hook_goal(analisis.mature(results)):
            self.text(box, f"Tu meta de gancho: que se vaya menos del {goal['meta']:.0f}%.", "muted", pady=(2, 12))

    def _months(self, rows: List[Dict[str, Any]]) -> None:
        if len(rows) < 2:
            return
        table = self._table(self._card("Mes a mes", "Vistas del reel típico."))
        top = max(r["vistas"] for r in rows)
        for n, item in enumerate(rows):
            self._cell(table, n, 0, item["mes"], width=72)
            self._bar(table, n, 1, item["vistas"] / top, width=170)
            self._cell(table, n, 2, instagram.number(item["vistas"], "vistas"), width=56)
            if item["salto"] is not None:
                self._cell(table, n, 3, f"se va el {item['salto']:.0f}%", "muted")

    # -------------------------------------------------------------- estrategias

    def _strategies(self, results: List[Dict[str, Any]], plans: List[Dict[str, Any]]) -> None:
        self.text(self, "Estrategias", size=15, bold=True, padx=4, pady=(8, 0))
        self.text(self, "Pon una en prueba: un guion la lleva y el siguiente no. Así se ve si el cambio es por ella y no por el mes o el tema.",
                  "muted", 12, padx=4, pady=(0, 8))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=(0, 6), pady=(0, 8))
        self.new = ctk.CTkEntry(row, placeholder_text="Prueba algo tuyo: «empezar siempre con una pregunta»", height=32, fg_color=C["field"],
                                border_color=C["line"], border_width=1, text_color=C["text"])
        self.new.pack(side="left", fill="x", expand=True)
        self.new.bind("<Return>", lambda _e: self.add())
        ctk.CTkButton(row, text="Añadir", width=80, height=32, command=self.add, **PLAIN).pack(side="left", padx=(8, 0))
        failing = (estrategias.progress(results) or {}).get("falla")
        plans.sort(key=lambda p: (("prueba", "idea", "siempre").index(p["estado"]), p["parte"] != failing))
        for plan in plans:
            self._strategy(results, plan)

    def _strategy(self, results: List[Dict[str, Any]], plan: Dict[str, Any]) -> None:
        testing, always, name = plan["estado"] == "prueba", plan["estado"] == "siempre", plan["nombre"]
        box = ctk.CTkFrame(self, fg_color=C["surface"], border_width=1 if testing else 0, border_color=C["muted"])
        box.pack(fill="x", pady=(0, 8), padx=(0, 6))
        head = ctk.CTkFrame(box, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(10, 0))
        ctk.CTkLabel(head, text=name, font=(UI, 14, "bold"), text_color=C["text"], height=20).pack(side="left")
        tag = "En prueba" if testing else "Siempre activa" if always else f"Para {instagram.PARTES[plan['parte']]}" if plan["parte"] in instagram.PARTES else ""
        ctk.CTkLabel(head, text=tag, font=(UI, 12), text_color=C["ok" if testing or always else "faint"], height=20).pack(side="right")
        self.text(box, plan["instruccion"], "muted", 12, pady=(2, 4))
        found = estrategias.outcome(results, name)
        if found["con"]["guiones"] or found["sin"]["guiones"]:
            for title, side in (("Con ella", found["con"]), ("Sin ella", found["sin"])):
                waiting = side["guiones"] - side["reels"]
                parts = [f"{side['reels']} {'reel' if side['reels'] == 1 else 'reels'}"]
                if side["reels"]:
                    parts.append(f"{instagram.number(side['vistas'], 'vistas')} vistas")
                    if side["salto"] is not None:
                        parts.append(f"se va el {side['salto']:.0f}%")
                if waiting:
                    parts.append(f"{waiting} sin publicar o con pocos días")
                self.text(box, f"{title}: {' · '.join(parts)}", size=12, pady=1)
        if testing or found["veces"]:
            self.text(box, *self._verdict(found), 12, pady=(4, 0))
        foot = ctk.CTkFrame(box, fg_color="transparent")
        foot.pack(fill="x", padx=16, pady=(8, 10))
        if testing:
            ctk.CTkButton(foot, text="Parar", width=80, height=28, command=lambda: self._do(estrategias.test, name, False), **PLAIN).pack(side="left")
        elif not always:
            ctk.CTkButton(foot, text="Probar", width=80, height=28, command=lambda: self._do(estrategias.test, name), **PLAIN).pack(side="left")
        if not always:
            ctk.CTkButton(foot, text="Usar siempre", width=100, height=28, command=lambda: self._do(estrategias.adopt, name), **QUIET).pack(
                side="left", padx=8)
        ctk.CTkButton(foot, text="Quitar", width=60, height=28, command=lambda: self._do(estrategias.remove, name), **QUIET).pack(side="right")

    @staticmethod
    def _verdict(found: Dict[str, Any]) -> tuple:
        if found["faltan"]:
            return f"Todavía no se sabe: faltan al menos {found['faltan']} reels de cada lado, con más de {instagram.DIAS} días.", "faint"
        change = round(100 * (found["veces"] - 1))
        times = f"rinde un {abs(change)}% {'más' if change > 0 else 'menos'}" if change else "rinde lo mismo"
        whole = "Juntando vistas, retención y compartidos,"
        if not found["claro"]:
            return f"{whole} {times}, pero todavía puede ser casualidad. Sigue probando.", "warn"
        if change > 0:
            return f"Funciona. {whole} {times}. Puedes usarla siempre.", "ok"
        return f"No te funciona. {whole} {times}. Mejor quítala.", "err"

    def _learned(self, count: int) -> None:
        box = self._card("Lo que ha aprendido de ti")
        self.text(box, f"{count} {'regla' if count == 1 else 'reglas'}. Salen de lo que corriges en deiLafe y de lo que le dices que no te gustó.",
                  "muted", 12, pady=(0, 6))
        ctk.CTkButton(box, text="Ver y cambiar", width=120, height=28, command=self.app.open_lessons, **PLAIN).pack(anchor="w", padx=16, pady=(0, 12))

    def add(self) -> None:
        self._do(estrategias.add, self.new.get())

    def _do(self, action: Callable[..., None], *args: Any) -> None:
        try:
            action(*args)
        except (g.GuionlisysError, OSError) as exc:
            self.app.say(str(exc), "err")
            return
        self.after(10, self.refresh)  # después: no se puede destruir el botón que se está pulsando
