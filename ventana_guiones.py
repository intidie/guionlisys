"""Las pantallas Guiones y Lo aprendido."""
from __future__ import annotations

import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox
from tkinter import font as tkfont
from typing import Any, Dict, List

import customtkinter as ctk

import aprendizaje
import guionista
import guionlisys as g
import instagram
import pruebas
import tierlist
from estilo import C, CHECK, FIELD, PRIMARY, QUIET, UI, Page, renew, scale
from tabla import Table
from ventana_cuota import Quota

#: Los colores de siempre de las tier lists, apagados para que no griten.
NIVELES = {"S": "#d98478", "A": "#d9a878", "B": "#d4c06a", "C": "#a9c27f", "D": "#8fb1b9"}


class Scripts(Page):
    """A la izquierda, la lista; a la derecha, el guion elegido."""

    title, note, scroll = "Guiones", "Los guiones creados, listos para deiLafe.", False

    def build(self) -> None:
        self.auto = ctk.CTkCheckBox(self.actions, text="Abrir deiLafe al terminar", **CHECK,
                                    command=lambda: g.save_option("abrir_deilafe", bool(self.auto.get())))
        if g.load_option("abrir_deilafe", True):
            self.auto.select()
        self.auto.pack()
        self.body.grid_columnconfigure(0, weight=4, uniform="col")
        self.body.grid_columnconfigure(1, weight=9, uniform="col")
        self.body.grid_rowconfigure(1, weight=1)
        self.quota = Quota(self.app, self.body)
        self.quota.grid(row=0, column=0, sticky="ew", padx=(0, 10), pady=(0, 10))
        self.list = Table(self.body, (("titulo", "Guion", 0, "w"), ("estado", "", 84, "e")), self.open)
        self.list.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        self.detail = ctk.CTkScrollableFrame(self.body, fg_color=C["bg"], scrollbar_button_color=C["line"], corner_radius=0)
        self.detail.grid(row=0, column=1, rowspan=2, sticky="nsew")
        self.chosen = ""
        self.working = ""  # el guion que se está subiendo o del que se escribe la versión B: de uno en uno

    def opened(self) -> None:
        self.quota.read()

    def fill(self) -> None:
        self.quota.read(60)  # después de escribir uno, que se vea lo que gastó
        self.scripts = guionista.load()
        self.trials = {t["gancho"]: t for t in self.guard(pruebas.load) or []}
        self.reels = {r["gancho"]: r for r in g.load_results() if r["reel"] and r["gancho"]}
        self.list.show([{"titulo": s["titulo"], "estado": self._state(s)[0], "color": self._state(s)[1]} for s in self.scripts])
        if not self.scripts:
            with renew(self.detail):
                self.text(self.detail, "Aquí quedan tus guiones.\nPulsa «Crear guion» en cualquier idea.", "faint", 14, pady=80)
            return
        self.list.pick(next((n for n, s in enumerate(self.scripts) if s["fecha"] + s["titulo"] == self.chosen), 0))

    def _state(self, script: Dict[str, Any]) -> tuple:
        reel = self.reels.get(script["gancho"])
        if not reel:
            return ("en prueba", "muted") if script["gancho"] in self.trials else ("por grabar", "text")
        return (f"{instagram.number(reel['datos']['vistas'], 'vistas')} vistas" if reel["datos"].get("vistas") else "publicado"), "ok"

    def newest(self) -> None:
        """Abre el que se acaba de escribir."""
        self.chosen = ""
        self.refresh()

    def open(self, number: int) -> None:
        script = self.scripts[number]
        self.chosen = script["fecha"] + script["titulo"]
        with renew(self.detail, top=True):
            self._script(script)

    def _script(self, script: Dict[str, Any]) -> None:
        box = ctk.CTkFrame(self.detail, fg_color=C["surface"], corner_radius=8)
        box.pack(fill="x", padx=(0, 8), pady=(0, 12))
        self.text(box, script["titulo"], size=17, bold=True, pady=(12, 0))
        self.text(box, f"{script['palabras']} palabras · ~{script['segundos']} s · tono {script['tono']} · {script['fecha']}", "faint", 12)
        if reel := self.reels.get(script["gancho"]):
            self.text(box, f"Publicado el {reel['fecha']} · {self._state(script)[0]}", "ok", 12)
        for warning in script["avisos"]:
            self.text(box, f"Revisa: {warning}", "warn", 12, pady=(2, 0))
        if script.get("tier"):
            self._board(box, script["tier"])
        if script.get("estrategia", "").startswith("con: "):
            self.text(box, f"Prueba la estrategia «{script['estrategia'][5:]}»", "ok", 12, pady=(2, 0))
        foot = self.row(box, pady=(10, 0))
        self.button(foot, "Abrir en deiLafe", lambda: self.deilafe(script), PRIMARY, 140)
        for name, value in (("Copiar guion", tierlist.marked(script)), ("Copiar pie", script["pie"]), ("Copiar título", script["titulo"])):
            button = self.button(foot, name, lambda: None, padx=(8, 0))
            button.configure(command=lambda b=button, v=value: self.copy(b, v))
        self.link(foot, "Borrar", lambda: self.remove(script), side="right")
        liked = script.get("gusta")
        self.link(foot, "★ Me encantó" if liked else "☆ Me encantó", lambda: self.like(script, not liked), "ok" if liked else "muted", side="right")
        self._read(box, script["guion"], 15)
        self._trial(box, script)
        if script["otros_ganchos"] and script["gancho"] not in self.trials:
            self.text(box, "Otros ganchos para probar", "muted", 12, pady=(4, 2))
            for hook in script["otros_ganchos"]:
                line = self.row(box, pady=1)
                self.link(line, "Usar", lambda h=hook: self.use(script, h), "ok")
                self.text(line, hook, side="left", padx=6, fill="x", expand=True)
        line = self.row(box, pady=(10, 0))
        dislike = ctk.CTkEntry(line, placeholder_text="¿Qué no te gustó? Escríbelo y no lo repite", height=30, **FIELD)
        self.button(line, "Que aprenda", lambda: self.teach(dislike, script), side="right", padx=(8, 0))
        dislike.pack(side="left", fill="x", expand=True)
        dislike.bind("<Return>", lambda _e: self.teach(dislike, script))
        self.text(box, "Pie de Instagram", "muted", 12, pady=(12, 0))
        self._read(box, script["pie"], 13)
        if script["respaldo"]:
            self.text(box, "Qué dicen tus números", "muted", 12)
            for line in script["respaldo"]:
                self.text(box, f"•  {line}", pady=1)
        links = self.row(box, padx=10, pady=(8, 12))
        for url in script["fuentes"]:
            if url.startswith(("https://", "http://")):
                self.link(links, url.split("/")[2].removeprefix("www."), lambda u=url: webbrowser.open(u), "ok")

    def _board(self, box: Any, tier: List[Dict[str, str]]) -> None:
        """El tablero: una fila por nivel, con el S arriba."""
        board, by = self.row(box, pady=(10, 2)), scale(box)
        board.grid_columnconfigure(1, weight=1)
        for y, (level, color) in enumerate(NIVELES.items()):
            names = "   ·   ".join(t["nombre"] for t in tier if t["nivel"] == level)
            tk.Label(board, text=level, bg=color, fg=C["accent_text"], font=(UI, -round(15 * by), "bold"), width=3, bd=0).grid(row=y, column=0, sticky="nsew", pady=round(by))
            tk.Label(board, text=names, bg=C["raised"], fg=C["text"], font=(UI, -round(13 * by)), anchor="w", bd=0, padx=round(10 * by), pady=round(6 * by)).grid(
                row=y, column=1, sticky="nsew", pady=round(by))

    def like(self, script: Dict[str, Any], on: bool) -> None:
        if self.guard(lambda: guionista.like(script, on) or True):
            self.app.say("Anotado: los próximos guiones van a aprender de este." if on else "Ya no se usa de ejemplo.", "ok")
            self.after(10, self.refresh)  # después: no se puede destruir el enlace que se está pulsando

    # -------------------------------------------------------------- reel de prueba

    def _trial(self, box: Any, script: Dict[str, Any]) -> None:
        """Subir el video como prueba, crear la versión B y ver cuál de las dos retuvo más."""
        trial, plan = self.trials.get(script["gancho"]), self.guard(lambda: guionista.tested(script))
        if script["gancho"] in self.reels and not trial:
            return  # ya se publicó: otra vez el mismo video, Instagram lo frena
        other = next((s for s in self.scripts if s.get("pareja") and s["pareja"] == script.get("pareja") and s is not script), None)
        self.text(box, "Reel de prueba", "muted", 12, pady=(4, 2))
        if trial:
            numbers = trial["datos"]
            said = (f"{instagram.number(numbers['vistas'], 'vistas')} vistas · se va el {numbers['salto']:.0f}% en 3 s · ven {instagram.number(numbers.get('segundos', 0), 'segundos')} s"
                    if "salto" in numbers and "vistas" in numbers else "Instagram todavía no da números.")
            hours = pruebas.age(trial)
            self.text(box, f"Subido hace {hours:.0f} h. {said}" if hours < 48 else f"Subido hace {hours / 24:.0f} días. {said}")
            if trial["abierto"]:
                self.text(box, "Ya la ven todos: desde ahora es un reel más en tus números.", "muted", 12)
            rival = self.trials.get(other["gancho"]) if other else None
            if rival:
                self.text(box, *self._duel(trial, rival), 12)
        else:
            self.text(box, "Instagram se lo enseña primero a quien no te sigue y no sale en tu perfil.", "faint", 12)
        foot = self.row(box, padx=16, pady=(6, 8))
        if not trial:
            up = self.button(foot, "Subiendo…" if self.working == script["gancho"] else "Subir como prueba…", lambda: self.upload(script), width=150)
            up.configure(state="disabled" if self.working else "normal")
        elif trial["enlace"].startswith("https://"):
            self.link(foot, "Ver el reel", lambda: webbrowser.open(trial["enlace"]), "ok")
        if trial and not trial["abierto"]:
            self.link(foot, "Ya la ven todos", lambda: self.shared(trial), "muted", padx=(6, 0))
        if other:
            self.link(foot, f"Ir a la versión {other.get('version') or 'A'}", lambda: self.go(other), "text", padx=(6, 0))
        elif plan and not trial:
            twin = self.button(foot, "Crear versión B", lambda: self.pair(script), width=130, padx=(8, 0))
            twin.configure(state="disabled" if self.working else "normal")
            self.text(box, f"La B es la misma historia con otro gancho, para probar «{plan['nombre']}». Sube las dos el mismo día y se ve cuál retiene más.", "faint", 12, pady=(0, 6))

    @staticmethod
    def _duel(trial: Dict[str, Any], rival: Dict[str, Any]) -> tuple:
        if not pruebas.ready(trial) or not pruebas.ready(rival):
            return f"Para comparar las dos hacen falta {pruebas.HORAS} horas y {pruebas.VISTAS} vistas en cada una.", "faint"
        gap = trial["datos"]["salto"] - rival["datos"]["salto"]
        if abs(gap) < 3:
            return "Las dos retuvieron casi igual.", "muted"
        return (f"Esta retuvo {'más' if gap < 0 else 'menos'} que la otra: se fue el {trial['datos']['salto']:.0f}% contra el {rival['datos']['salto']:.0f}%. "
                + ("Para mostrarla a todos, compártela desde la app de Instagram." if gap < 0 and not trial["abierto"] else "")).strip(), "ok" if gap < 0 else "warn"

    def shared(self, trial: Dict[str, Any]) -> None:
        pruebas.opened(trial["reel"])
        self.app.changed("Guiones", "Estrategias")
        self.app.say("Anotado. En la próxima lectura entra en Reels como uno normal.", "ok")

    def go(self, script: Dict[str, Any]) -> None:
        self.after(10, lambda: self.list.pick(self.scripts.index(script)))  # después: no se puede destruir el enlace que se está pulsando

    def upload(self, script: Dict[str, Any]) -> None:
        if self.working:
            return
        if not g.instagram_token():
            self.app.open("Ajustes")
            self.app.say("Para subir reels hace falta el token de Instagram.", "warn")
            return
        path = filedialog.askopenfilename(parent=self, title=f"El video de «{script['titulo']}»", filetypes=[("Video", " ".join(f"*{t}" for t in pruebas.TIPOS))])
        if not path or not messagebox.askyesno("Subir a Instagram", f"Se va a publicar en tu Instagram como reel de prueba:\n\n{Path(path).name}\n\nGancho: {script['gancho']}\n\n"
                                               "Lo verán personas que no te siguen. ¿Lo subo?" + ("" if pruebas.load() else "\n\nEs la primera prueba: súbela con un "
                                               "video que no te importe que vea todo el mundo, por si Instagram no respeta que es de prueba."), parent=self):
            return
        self._work(script, lambda step: pruebas.publish(script, Path(path), step), "Subida. Mira en Instagram que salga como reel de prueba; si la ve todo el mundo, pulsa «Ya la ven todos».")

    def pair(self, script: Dict[str, Any]) -> None:
        if not self.working and self.app.ready():
            self._work(script, lambda step: guionista.twin(script, step), "Versión B lista. Solo cambia la primera frase: graba esa y deja el resto igual.")

    def _work(self, script: Dict[str, Any], action: Any, said: str) -> None:
        self.working = script["gancho"]
        self.after(10, self.refresh)

        def done(result: Dict[str, Any] | None, error: Exception | None) -> None:
            self.working = ""
            if result and result.get("version"):
                self.chosen = result["fecha"] + result["titulo"]
            self.app.changed("Guiones", "Reels", "Estrategias")
            if error:
                self.app.say(str(error) if isinstance(error, (g.GuionlisysError, OSError)) else f"No se pudo: {type(error).__name__}", "err")
            else:
                self.app.say(said, "ok")

        self.app.background.start(lambda: action(lambda m: self.app.background.send(self.app.say, m)), done)

    def _read(self, parent: Any, content: str, size: int) -> None:
        """Un texto entero a la vista, que se puede seleccionar."""
        by = scale(parent)
        area = tk.Text(parent, wrap="word", bg=C["field"], fg=C["text"], font=(UI, -round(size * by)), bd=0, highlightthickness=0, height=4, padx=round(12 * by),
                       pady=round(10 * by), spacing2=round(3 * by), selectbackground=C["muted"], selectforeground=C["bg"], cursor="arrow")
        area.insert("1.0", content)
        area.configure(state="disabled")
        area.pack(fill="x", padx=round(16 * by), pady=(round(8 * by), round(10 * by)))

        line = tkfont.Font(font=area.cget("font")).metrics("linespace")

        def grow(_event: Any = None) -> None:
            # En píxeles: el alto en renglones no cuenta el aire que se les pone en medio y se comería el último.
            tall = area.count("1.0", "end", "update", "ypixels")
            tall = tall[-1] if isinstance(tall, tuple) else tall
            lines = -(-(tall or 0) // line)
            if lines and lines != int(area.cget("height")):
                area.configure(height=lines)

        area.bind("<Configure>", grow)
        # Sin esto, la rueda del mouse se queda en el texto y la página no baja.
        area.bind("<MouseWheel>", lambda e: (self.detail._mouse_wheel_all(e), "break")[1])

    def copy(self, button: ctk.CTkButton, value: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(value)
        self.update_idletasks()
        self.flash(button, "Copiado")

    def use(self, script: Dict[str, Any], hook: str) -> None:
        if self.guard(lambda: guionista.use_hook(script, hook) or True):
            self.app.changed("Guiones", "Reels")
            self.app.say("Gancho cambiado. Si ya tenías deiLafe abierto, vuelve a pulsar «Abrir en deiLafe».", "ok")

    def teach(self, entry: ctk.CTkEntry, script: Dict[str, Any]) -> None:
        text = entry.get()
        if self.guard(lambda: aprendizaje.add_rule(text, script["titulo"]) or True):
            entry.delete(0, "end")
            self.app.say("Aprendido: lo tendrá en cuenta desde el próximo guion.", "ok")
            self.app.changed("Lo aprendido", "Estrategias")

    def deilafe(self, script: Dict[str, Any]) -> None:
        self.app.say("Abriendo deiLafe…")
        self.guard(lambda: guionista.open_deilafe(script))

    def remove(self, script: Dict[str, Any]) -> None:
        self.guard(lambda: guionista.save([s for s in guionista.load() if s != script]))
        self.app.changed("Guiones")


class Lessons(Page):
    """Las reglas que la IA lee antes de cada guion: se ven, se añaden y se borran."""

    title, note = "Lo aprendido", "Lo lee antes de escribir cada guion. Sale de lo que cambias en deiLafe y de lo que le dices que no te gustó. Si una regla está mal, bórrala."

    def fill(self) -> None:
        row = self.row(self.body, padx=(0, 8), pady=(0, 10))
        self.new = ctk.CTkEntry(row, placeholder_text="Añade una regla: «no empieces con una pregunta»", height=32, **FIELD)
        self.button(row, "Añadir", self.add, width=80, height=32, side="right", padx=(8, 0))
        self.new.pack(side="left", fill="x", expand=True)
        self.new.bind("<Return>", lambda _e: self.add())
        rules: List[Dict[str, Any]] = aprendizaje.rules()
        if not rules:
            self.text(self.body, "Todavía nada. Corrige un guion en deiLafe o dile qué no te gustó.", "faint", 14, pady=60)
        for rule in rules:
            box = self.card()
            line = self.row(box, pady=(10, 0))
            self.link(line, "Borrar", lambda r=rule: self.change(lambda: aprendizaje.remove_rule(r["regla"])), side="right")
            self.text(line, rule["regla"], side="left", fill="x", expand=True)
            source = "Lo dijiste tú" if rule["fija"] else f"Lo corregiste {rule['veces']} {'vez' if rule['veces'] == 1 else 'veces'}"
            self.text(box, source + (f" · {rule['de']}" if rule["de"] else ""), "faint", 12, pady=(0, 10))

    def opened(self) -> None:
        """Cada vez que se entra, mira si el usuario corrigió algo en deiLafe."""
        if g.has_ai():
            self.app.background.start(aprendizaje.learn_from_corrections, self._learned)

    def _learned(self, read: int | None, error: Exception | None) -> None:
        if error:
            self.app.say(str(error), "err")
        elif read:
            self.app.changed("Lo aprendido", "Estrategias")

    def add(self) -> None:
        self.change(lambda: aprendizaje.add_rule(self.new.get()))

    def change(self, action: Any) -> None:
        if self.guard(lambda: action() or True):
            self.after(10, lambda: self.app.changed("Lo aprendido", "Estrategias"))  # después: no se puede destruir el botón que se está pulsando
