"""La pantalla Estrategias: qué hacen los mejores reels y qué formas de escribir se están probando."""
from __future__ import annotations

from typing import Any, Callable, Dict, List

import customtkinter as ctk

import estadistica
import estrategias
import guionlisys as g
import instagram
import patrones
from estilo import C, FIELD, Page


class Strategies(Page):
    title, note = "Estrategias", "La que está en prueba va en 2 de cada 3 guiones; el otro sirve para comparar. Se juzga por la retención, y al decidirse pasa sola a la siguiente de la fila."

    def fill(self) -> None:
        results, plans = g.load_results(), estrategias.load()
        row = self.row(self.body, padx=(0, 8), pady=(0, 10))
        self.new = ctk.CTkEntry(row, placeholder_text="Prueba algo tuyo: «empezar siempre con una pregunta»", height=32, **FIELD)
        self.button(row, "Añadir", lambda: self._act(estrategias.add, self.new.get()), width=80, height=32, side="right", padx=(8, 0))
        self.new.pack(side="left", fill="x", expand=True)
        self.new.bind("<Return>", lambda _e: self._act(estrategias.add, self.new.get()))
        failing = (estrategias.progress(results) or {}).get("falla")
        plans.sort(key=lambda p: (estrategias.ORDEN.index(p["estado"]), p["estado"] == "idea" and p["parte"] != failing))
        line = [p["nombre"] for p in plans if p["estado"] == "fila"]
        for plan in plans:
            self._strategy(results, plan, line)
        self._patterns(results)

    def _patterns(self, results: List[Dict[str, Any]]) -> None:
        if len(patrones.ranked(results)) < patrones.MINIMO:
            return
        found = patrones.load()["patrones"]
        box = self.card("Lo que hacen tus mejores reels", "Sale de comparar todos tus reels. La IA lo lee antes de buscar ideas y de escribir cada guion.")
        for item in found:
            self.text(box, item["patron"], bold=True, pady=(4, 0))
            proof = f"Rinden {instagram.number(item['veces'], 'veces')}×: {item['si']} reels lo hacen y {item['no']} no."
            self.text(box, proof + ("" if item["claro"] else " Todavía es una pista: podría ser casualidad."), "ok" if item["claro"] else "warn", 12)
            self.text(box, "Por ejemplo: " + " / ".join(f"«{e[:70]}»" for e in item["ejemplos"]), "faint", 12, pady=(0, 2))
        if not found and not self.app.studying:
            self.text(box, "Todavía no se ha hecho la comparación.", "muted")
        button = self.button(self.row(box, pady=(6, 12)), "Comparando…" if self.app.studying else "Comparar de nuevo" if found else "Comparar", lambda: self.app.study(asked=True), width=130)
        button.configure(state="disabled" if self.app.studying else "normal")

    def _strategy(self, results: List[Dict[str, Any]], plan: Dict[str, Any], line: List[str]) -> None:
        state, name = plan["estado"], plan["nombre"]
        testing, always = state == "prueba", state == "siempre"
        box = self.card()
        if testing:
            box.configure(border_width=1, border_color=C["muted"])
        head = self.row(box, pady=(10, 0))
        tag = {"prueba": "En prueba", "fila": f"En fila: {line.index(name) + 1 if name in line else ''}", "siempre": "Siempre activa"}.get(state) or (
            f"Probada: {plan['nota']}" if plan["nota"] else f"Para {instagram.PARTES[plan['parte']]}" if plan["parte"] in instagram.PARTES else "")
        self.text(head, name, size=14, bold=True, side="left")
        self.text(head, tag, "ok" if testing or always else "muted" if state == "fila" else "faint", 12, side="right")
        self.text(box, plan["instruccion"], "muted", 12, pady=(2, 4))
        found = estrategias.verdict(results, plan)
        usual, twins = found["reels"], found["parejas"]
        if usual["con"]["guiones"] or usual["sin"]["guiones"]:
            for title, side in (("Con ella", usual["con"]), ("Sin ella", usual["sin"])):
                waiting = side["guiones"] - side["reels"]
                parts = [f"{side['reels']} {'reel' if side['reels'] == 1 else 'reels'}"]
                if side["reels"]:
                    parts.append(self._told(usual, side))
                    if side["vistas"] is not None:
                        parts.append(f"{instagram.number(side['vistas'], 'vistas')} vistas")
                if waiting:
                    parts.append(f"{waiting} sin publicar o con menos de {estrategias.ESPERA} días")
                self.text(box, f"{title}: {' · '.join(parts)}", size=12, pady=1)
        if twins["parejas"] or twins["esperan"]:
            parts = [f"{twins['parejas']} {'lista' if twins['parejas'] == 1 else 'listas'}"]
            if twins["parejas"]:
                parts.append(f"se va el {twins['con']:.0f}% con ella y el {twins['sin']:.0f}% sin ella")
            if twins["esperan"]:
                parts.append(f"{twins['esperan']} esperando números")
            self.text(box, f"Parejas de prueba: {' · '.join(parts)}", size=12, pady=1)
        if testing or not found["faltan"]:
            self.text(box, *self._verdict(found), 12, pady=(4, 0))
        foot = self.row(box, padx=10, pady=(4, 8))
        if testing:
            self.link(foot, "Parar", lambda: self._act(estrategias.test, name, False), "text")
        elif not always:
            self.link(foot, "Probar ya", lambda: self._act(estrategias.test, name), "text")
            self.link(foot, *(("Sacar de la fila", lambda: self._act(estrategias.queue, name, False)) if state == "fila" else ("Poner en fila", lambda: self._act(estrategias.queue, name))))
        if not always:
            self.link(foot, "Usar siempre", lambda: self._act(estrategias.adopt, name))
        self.link(foot, "Quitar", lambda: self._act(estrategias.remove, name), side="right")

    @staticmethod
    def _told(found: Dict[str, Any], side: Dict[str, Any]) -> str:
        value = estadistica.MEDIDAS[found["medida"]].text(side["valor"])
        return {"salto": f"se va el {value} en 3 s", "segundos": f"ven {value}", "pasados": f"lo comparte o guarda el {value}"}[found["medida"]]

    @staticmethod
    def _verdict(found: Dict[str, Any]) -> tuple:
        twins = found["por"] == "parejas"
        if found["faltan"]:
            need = found["reels"]["faltan"]
            left = " y ".join(f"{need[k]} {'reel' if need[k] == 1 else 'reels'} {k} ella" for k in ("con", "sin") if k in need)
            hook = found["reels"]["medida"] == "salto"
            return (f"Todavía no se sabe. Faltan al menos {left}, con más de {estrategias.ESPERA} días"
                    + (f", o {found['parejas']['faltan']} {'pareja' if found['parejas']['faltan'] == 1 else 'parejas'} de prueba." if hook and found["parejas"]["faltan"] else ".")), "faint"
        if found["claro"]:
            return ("Funciona. Puedes usarla siempre.", "ok") if found["mejor"] else ("No te funciona. Mejor quítala.", "err")
        if found["fin"]:
            return "No se nota: si cambia algo, es muy poco. Prueba otra.", "warn"
        way = "Van iguales" if found["mejor"] is None else "Va mejor con ella" if found["mejor"] else "Va peor con ella"
        most = estrategias.TOPE_PAREJAS if twins else sum(estrategias.TOPE.values())
        more = (f"Si sigue así, se sabrá con {found['harian']} parejas." if twins else f"Si sigue así, se sabrá con unos {found['harian']} reels entre los dos lados."
                ) if found["harian"] and found["harian"] <= most else "La diferencia es pequeña."
        return f"{way}, pero todavía puede ser casualidad. {more}", "warn"

    def _act(self, action: Callable[..., None], *args: Any) -> None:
        if self.guard(lambda: action(*args) or True):
            self.after(10, lambda: self.app.changed("Estrategias", "Lo aprendido"))  # después: no se puede destruir el botón que se está pulsando
