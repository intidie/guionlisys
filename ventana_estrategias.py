"""La pantalla Estrategias: qué hacen los mejores reels y qué formas de escribir se están probando."""
from __future__ import annotations

from typing import Any, Callable, Dict, List

import customtkinter as ctk

import estrategias
import guionlisys as g
import instagram
import patrones
from estilo import C, FIELD, Page


class Strategies(Page):
    title, note = "Estrategias", "Pon una en prueba: un guion la lleva y el siguiente no. Así se ve si el cambio es por ella y no por el mes o el tema."

    def fill(self) -> None:
        results, plans = g.load_results(), estrategias.load()
        row = self.row(self.body, padx=(0, 8), pady=(0, 10))
        self.new = ctk.CTkEntry(row, placeholder_text="Prueba algo tuyo: «empezar siempre con una pregunta»", height=32, **FIELD)
        self.button(row, "Añadir", lambda: self._act(estrategias.add, self.new.get()), width=80, height=32, side="right", padx=(8, 0))
        self.new.pack(side="left", fill="x", expand=True)
        self.new.bind("<Return>", lambda _e: self._act(estrategias.add, self.new.get()))
        failing = (estrategias.progress(results) or {}).get("falla")
        plans.sort(key=lambda p: (("prueba", "idea", "siempre").index(p["estado"]), p["parte"] != failing))
        for plan in plans:
            self._strategy(results, plan)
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

    def _strategy(self, results: List[Dict[str, Any]], plan: Dict[str, Any]) -> None:
        testing, always, name = plan["estado"] == "prueba", plan["estado"] == "siempre", plan["nombre"]
        box = self.card()
        if testing:
            box.configure(border_width=1, border_color=C["muted"])
        head = self.row(box, pady=(10, 0))
        tag = "En prueba" if testing else "Siempre activa" if always else f"Para {instagram.PARTES[plan['parte']]}" if plan["parte"] in instagram.PARTES else ""
        self.text(head, name, size=14, bold=True, side="left")
        self.text(head, tag, "ok" if testing or always else "faint", 12, side="right")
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
        foot = self.row(box, padx=10, pady=(4, 8))
        if testing:
            self.link(foot, "Parar", lambda: self._act(estrategias.test, name, False), "text")
        elif not always:
            self.link(foot, "Probar", lambda: self._act(estrategias.test, name), "text")
        if not always:
            self.link(foot, "Usar siempre", lambda: self._act(estrategias.adopt, name))
        self.link(foot, "Quitar", lambda: self._act(estrategias.remove, name), side="right")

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

    def _act(self, action: Callable[..., None], *args: Any) -> None:
        if self.guard(lambda: action(*args) or True):
            self.after(10, lambda: self.app.changed("Estrategias", "Lo aprendido"))  # después: no se puede destruir el botón que se está pulsando
