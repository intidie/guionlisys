"""La ventana de Guionlisys: a la izquierda, por dónde moverse; a la derecha, la pantalla elegida."""
from __future__ import annotations

import gc
import os
import queue
import sys
import threading
import time
import tkinter as tk
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List

import customtkinter as ctk
from PIL import Image
from tkinterdnd2 import DND_FILES, TkinterDnD

import analisis
import estrategias
import graficas
import guionista
import guionlisys as g
import horas
import instagram
import oido
import patrones
import pronostico
import pruebas
import tienda
from estilo import C, QUIET, UI, Cards, Page
from ventana_ajustes import Settings
from ventana_estrategias import Strategies
from ventana_guiones import Lessons, Scripts
from ventana_camara import Camera
from ventana_ideas import Ideas
from ventana_medir import Forecast, Live, Stats
from ventana_reels import Reels
from ventana_tiers import Tiers

MENU = (("Crear", (Ideas, Tiers, Camera, Scripts)), ("Medir", (Live, Reels, Stats, Forecast)), ("Mejorar", (Strategies, Lessons)), ("", (Settings,)))
TURNO = .05    # segundos seguidos que se dedican a los resultados de fondo
PEGADA = 8     # segundos sin responder para darla por congelada
PANTALLAS: Dict[str, type] = {page.title: page for _name, pages in MENU for page in pages}


class Background:
    """Trabajo en otro hilo. Tk solo se puede tocar desde el suyo: los resultados vuelven por una cola."""

    def __init__(self, widget: tk.Misc) -> None:
        self.widget, self.queue, self.beat = widget, queue.Queue(), 0
        gc.disable()  # Python limpia desde el hilo que le toque, y soltar una letra o una imagen vieja fuera del de Tk puede trabar la ventana: se limpia en _tidy
        self._poll()

    def _poll(self) -> None:
        self.widget.after(60, self._poll)  # primero: si un resultado da error, los siguientes siguen llegando
        self.beat += 1
        self._tidy()
        until = time.monotonic() + TURNO
        while not self.queue.empty():
            callback, args = self.queue.get()
            callback(*args)
            if time.monotonic() > until:  # tras días sin abrir llegan muchos de golpe: el resto, después de atender al mouse
                break

    @staticmethod
    def _tidy() -> None:
        """La limpieza de memoria de Python, con sus mismos límites pero siempre en el hilo de la ventana."""
        for level in (2, 1, 0):
            if gc.get_count()[level] > gc.get_threshold()[level]:
                gc.collect(level)
                break

    def send(self, callback: Callable, *args: Any) -> None:
        self.queue.put((callback, args))

    def start(self, work: Callable[[], Any], done: Callable[[Any, Exception | None], None]) -> None:
        def body() -> None:
            try:
                result, error = work(), None
            except Exception as exc:  # noqa: BLE001 - se le muestra al usuario
                result, error = None, exc
            self.send(done, result, error)

        threading.Thread(target=body, daemon=True).start()


def freeze_file() -> Path:
    return g.DATA / "bloqueo.txt"


def guard(app: "App") -> None:
    """Si la ventana se congela, deja escrito en qué línea estaba: sin eso, un cuelgue que pasa a veces no hay quien lo encuentre."""
    main, seen, still = threading.get_ident(), -1, 0

    def watch() -> None:
        nonlocal seen, still
        while not app.closed:
            time.sleep(PEGADA / 4)  # se cuentan vueltas y no segundos: así un PC suspendido no parece un cuelgue
            still = still + 1 if app.background.beat == seen else 0
            seen = app.background.beat
            if still == 4 and not app.closed:
                stack = "".join(traceback.format_stack(sys._current_frames().get(main)))
                try:
                    freeze_file().write_text(f"Guionlisys {g.__version__} · {datetime.now():%Y-%m-%d %H:%M:%S} · pantalla {app.current}\nAviso: {app.said}\n\n{stack}", encoding="utf-8")
                except OSError:
                    pass

    threading.Thread(target=watch, daemon=True).start()


class App(ctk.CTk, TkinterDnD.DnDWrapper, Cards):
    closed = False

    def __init__(self) -> None:
        super().__init__(fg_color=C["bg"])
        self.TkdndVersion = TkinterDnD._require(self)
        self.title("Guionlisys")
        self.iconbitmap(g.BASE / "assets/icon.ico")
        self.geometry("1240x780")
        self.minsize(1040, 600)
        self.background = Background(self)
        self.pages: Dict[str, Page] = {}
        self.current = ""
        self.syncing = self.labeling = self.studying = False
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_menu()
        self.stage = ctk.CTkFrame(self, fg_color="transparent")
        self.stage.grid(row=0, column=1, sticky="nsew", padx=(18, 8), pady=(14, 0))
        self.stage.grid_columnconfigure(0, weight=1)
        self.stage.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, minsize=round(34 * self._get_window_scaling()))
        foot = tk.Frame(self, bg=C["bg"])
        foot.grid(row=1, column=1, sticky="ew", padx=(22, 12))
        self.said = ""
        self.status = self.text(foot, "", "muted", 12, padx=0)  # su ancho lo manda la ventana, nunca el texto
        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<Drop>>", self._drop)
        last = g.load_option("pantalla", "Ideas")
        self.open(last if last in PANTALLAS and last != "Ajustes" else "Ideas")
        if not g.has_ai():
            self.say("Para empezar, pon una clave en Ajustes.", "warn")
        if freeze_file().exists():
            freeze_file().replace(freeze_file().with_name("bloqueo_anterior.txt"))
            self.say("La vez pasada la ventana se congeló. El motivo quedó guardado en data/bloqueo_anterior.txt.", "warn")
        self.after(1500, self._watch)
        self.after(3000, lambda: guard(self))  # después de abrir: en un PC lento, arrancar no es un cuelgue

    def destroy(self) -> None:
        self.closed = True
        super().destroy()

    # -------------------------------------------------------------- pantallas

    def _build_menu(self) -> None:
        side = ctk.CTkFrame(self, fg_color=C["surface"], corner_radius=0, width=176)
        side.grid(row=0, column=0, rowspan=2, sticky="nsew")
        side.pack_propagate(False)
        self.text(side, "Guionlisys", size=17, bold=True, padx=15, pady=(16, 6))
        self.buttons: Dict[str, ctk.CTkButton] = {}
        bottom = ctk.CTkFrame(side, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", pady=(0, 12))
        for name, pages in MENU:
            place = side if name else bottom
            if name:
                self.text(place, name, "faint", 11, padx=15, pady=(14, 3))
            for page in pages:
                button = ctk.CTkButton(place, text=page.title, anchor="w", height=32, corner_radius=6, font=(UI, 13), command=lambda t=page.title: self.open(t), **QUIET)
                button.pack(fill="x", padx=8, pady=1)
                self.buttons[page.title] = button
        self.read = self.text(bottom, "", "faint", 11, padx=15, pady=(6, 0))
        self.text(bottom, f"v{g.__version__}", "faint", 11, padx=15)
        self._told_read()

    def _told_read(self) -> None:
        last = instagram.last_time()
        self.read.configure(text="Leyendo Instagram…" if self.syncing else f"Instagram: {last:%d/%m, %H:%M}" if last else "Instagram sin leer")

    def open(self, name: str) -> Page:
        """Muestra una pantalla. La construye la primera vez y la rehace solo si algo cambió."""
        page = self.pages.get(name)
        if not page:
            page = self.pages[name] = PANTALLAS[name](self, self.stage)
        if name != self.current:
            if self.current:
                self.pages[self.current].grid_remove()
                self.buttons[self.current].configure(**QUIET)
            self.buttons[name].configure(fg_color=C["raised"], text_color=C["text"])
            self.current = name
            page.grid(row=0, column=0, sticky="nsew")
            self.say("")
            g.save_option("pantalla", name)
            if hasattr(page, "opened"):
                page.opened()
        if page.stale:
            page.refresh()
        if name in ("Estadísticas", "Reels"):
            self.label_reels()
        return page

    def changed(self, *names: str, besides: str = "") -> None:
        """Cambiaron los datos de esas pantallas (o de todas): la que se ve se rehace ya y las demás, al abrirlas."""
        for name, page in self.pages.items():
            if name != besides and name != "Ajustes" and (not names or name in names):
                page.stale = True
        if self.pages[self.current].stale:
            self.pages[self.current].refresh()

    def say(self, message: str, kind: str = "muted") -> None:
        self.said = message
        self.status.configure(text=message, fg=C[kind])

    def ready(self) -> bool:
        if not g.has_ai():
            self.open("Ajustes")
            self.say("Falta una clave: pégala aquí.", "warn")
        return g.has_ai()

    def _drop(self, event: Any) -> None:
        if paths := self.tk.splitlist(event.data):
            self.open("Ideas").drop(Path(paths[0]))

    def _try(self, action: Callable[[], Any]) -> Any:
        try:
            return action()
        except g.GuionlisysError as exc:
            self.say(str(exc), "err")
            return None

    def write_script(self, work: Callable[[Callable[[str], None]], Dict[str, Any]], button: ctk.CTkButton, title: str = "") -> None:
        """Escribe un guion en segundo plano y lo abre. ``title`` es el de la idea de la que sale, si sale de una."""
        if not self.ready():
            return
        name = button.cget("text")
        button.configure(state="disabled", text="Escribiendo…")

        def done(script: Dict[str, Any] | None, error: Exception | None) -> None:
            if button.winfo_exists():
                button.configure(state="normal", text=name)
            if error:
                self.say(str(error) if isinstance(error, (g.GuionlisysError, OSError)) else f"No pude escribir el guion: {type(error).__name__}", "err")
                return
            # El gancho y el pie de verdad: con ellos se reconoce el reel cuando se publique.
            self._try(lambda: g.add_result(title or script["titulo"], script["gancho"], script["pie"], script.get("estrategia", "")))
            self.changed()
            scripts = self.open("Guiones")
            scripts.newest()
            self.say(f"Guion listo: {script['titulo']}. Léelo antes de grabarlo.", "ok")
            if g.load_option("abrir_deilafe", True) and guionista.find_deilafe():
                scripts.deilafe(script)

        self.background.start(lambda: work(lambda m: self.background.send(self.say, m)), done)

    # -------------------------------------------------------------- Instagram y análisis

    def label_reels(self) -> None:
        """La IA pone el tema y el enfoque a los reels que no los tienen, para poder compararlos."""
        results = self._try(g.load_results)
        if self.labeling or not results or not g.load_keys() or not analisis.unlabeled(results):
            return
        self.labeling = True

        def done(tags: Dict[str, Dict[str, str]] | None, error: Exception | None) -> None:
            self.labeling = False
            if tags and not error:  # si falló, se reintenta en la próxima lectura: el resto del análisis no lo necesita
                self._try(lambda: analisis.apply(tags))
                self.changed("Reels", "Estadísticas", "Pronóstico")

        self.background.start(lambda: analisis.label(results), done)

    def _watch(self) -> None:
        """Mientras está abierto, lee los números de los reels nuevos cada 15 minutos y los de todos dos veces al día."""
        if what := instagram.due():
            self.sync(only_new=what == "nuevos")
        self.after(5 * 60 * 1000, self._watch)

    def study(self, asked: bool = False) -> None:
        """Busca qué hacen los mejores reels. Solo, cuando entra uno nuevo entre los mejores."""
        results = self._try(g.load_results)
        if self.studying or results is None or not g.has_ai() or not (asked or patrones.due(results)):
            return
        self.studying = True
        self.changed("Estrategias")

        def done(_found: Dict[str, Any] | None, error: Exception | None) -> None:
            self.studying = False
            if error and asked:
                self.say(str(error) if isinstance(error, g.GuionlisysError) else f"No pude comparar los reels: {type(error).__name__}", "err")
            self.changed("Estrategias")

        self.background.start(lambda: patrones.find(results), done)

    def sync(self, only_new: bool = False) -> None:
        """Lee los reels de Instagram en segundo plano y actualiza los puntajes. ``only_new``: los de los últimos días."""
        token = g.instagram_token()
        if not token:
            self.open("Ajustes")
            return
        if self.syncing:
            return
        self._busy(True)

        def done(reels: List[Dict[str, Any]] | None, error: Exception | None) -> None:
            self.syncing = False
            try:
                if error:
                    raise error
                found = oido.store(reels, only_new)  # aquí y no en el otro hilo: la lista puede haber cambiado mientras tanto
                pronostico.remember(g.load_results())
            except (g.GuionlisysError, OSError) as exc:
                if isinstance(exc, instagram.Blocked):
                    self._try(lambda: instagram.note(bloqueado=f"{datetime.now():%Y-%m-%dT%H:%M:%S}"))
                    self.changed("En vivo")
                self.say(str(exc), "err")
                self._busy(False)
                return
            except Exception as exc:  # noqa: BLE001 - una respuesta rara de Instagram no debe quedarse en silencio
                self.say(f"No pude leer Instagram: {type(exc).__name__}", "err")
                self._busy(False)
                return
            self._busy(False)
            decided = self._try(lambda: estrategias.decide(g.load_results()))
            self.changed(besides="" if found else "Ideas")
            if decided:
                self.say(decided, "ok")
            elif found:
                self.say(recognized(found), "ok")
            elif not only_new:
                self.say(f"Instagram: {len(reels)} reels leídos." if reels else "Tu cuenta no tiene reels todavía.", "ok")
            self.label_reels()
            self.study()

        def read() -> List[Dict[str, Any]]:
            known = None if only_new else {r["reel"] for r in g.load_results() if r["reel"]}
            reels = pruebas.refresh(token, instagram.fetch(token, days=instagram.FRESCOS if only_new else 0, known=known))
            horas.remember(token, reels)
            tienda.remember(token)
            oido.listen(reels)
            return reels

        self.background.start(read, done)

    def _busy(self, on: bool) -> None:
        self.syncing = on
        self._told_read()
        if live := self.pages.get("En vivo"):
            live.busy()


def recognized(titles: List[str]) -> str:
    """«Reconocí el reel de «A», «B» y 6 más.»: tras varios días sin abrir pueden ser muchos."""
    names = [f"«{title}»" for title in titles]
    shown, rest = (names, 0) if len(names) <= 3 else (names[:2], len(names) - 2)
    said = f"{', '.join(shown)} y {rest} más" if rest else " y ".join(filter(None, (", ".join(shown[:-1]), shown[-1])))
    return f"Reconocí {'el reel' if len(names) == 1 else 'los reels'} de {said}. Ya {'cuenta con su guion' if len(names) == 1 else 'cuentan con sus guiones'}."


def settles(window: App, limit: float = 40) -> None:
    """Que ninguna pantalla se quede dando vueltas, con avisos de cualquier largo y en varios tamaños. Si una no para, cierra el programa con error."""
    fuse = threading.Timer(limit, lambda: os._exit(3))
    fuse.daemon = True
    fuse.start()
    for size in ("1040x600", "1500x850"):
        window.geometry(size)
        for name in PANTALLAS:
            window.open(name)
            for words in (1, 25, 60, 200):
                window.say("palabra " * words + "\n  y otro renglón" * (words // 25))
                window.update()
    fuse.cancel()


def self_test() -> int:
    """``--probar``: que al .exe no le falte nada (ventana, gráficas, imágenes, internet). Lo usa GitHub antes de publicarlo."""
    window, failed = App(), []
    window.background.start = lambda *_: None  # solo se mira la ventana: que no gaste cuota ni lea Instagram
    window.report_callback_exception = lambda *error: failed.append(error)
    for name in PANTALLAS:
        window.open(name)
        window.update()
    chart = graficas.Chart(window.pages["Lo aprendido"].body, graficas.histogram([900.0, 1500, 1800, 4000, 37000], "vistas"))
    window.open("Lo aprendido")
    window.update()
    chart.render()
    settles(window)
    window.destroy()
    if failed or not chart.hits:
        return 1
    g.encode_image(Image.new("RGB", (8, 8)))
    for _ in range(3):  # Groq tiene que contestar que esa clave no vale; se reintenta por si es un corte de red
        answer = g.check_key("GROQ_API_KEY", "clave-de-prueba")
        if "no válida" in answer:
            break
        time.sleep(3)
    g.DATA.mkdir(parents=True, exist_ok=True)
    (g.DATA / "probar.txt").write_text(answer, encoding="utf-8")
    return 0 if "no válida" in answer else 1


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    if "--probar" in sys.argv:
        sys.exit(self_test())
    App().mainloop()
