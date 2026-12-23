"""Guionlisys en la terminal. Sin argumentos abre la sesión interactiva; ``--help`` muestra los demás usos."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

from rich.console import Console
from rich.markup import escape
from rich.panel import Panel

import guionlisys as g

AYUDA = """[bold]Escribe o pega lo que viste[/] y salen ideas. También:
  [cyan]cazar[/]                busca temas por ti
  [cyan]arrastra una imagen[/]  ideas a partir de ella
  [cyan]pegar[/]                usa lo que copiaste (imagen, captura o texto largo)
  [cyan]3[/]                    copia el prompt de la idea 3, listo para la skill
  [cyan]más[/]                  otras ideas de lo mismo
  [cyan]ver[/]                  vuelve a mostrar las últimas ideas
  [cyan]salir[/]"""

console = Console()


def show(batch: Dict[str, Any]) -> None:
    for number, idea in enumerate(batch["ideas"], 1):
        source = ("[green]sale de lo que pasaste[/]" if idea["origen"] == "entrada"
                  else "[yellow]de memoria de la IA: puede estar mal[/]")
        body = f"[bold]{escape(idea['gancho'])}[/]\n\n{escape(idea['premisa'])}"
        for label, field in (("Técnico", "tecnico"), ("Giro", "giro"), ("Polémica", "polemica")):
            if idea[field]:
                body += f"\n[cyan]{label}:[/] {escape(idea[field])}"
        if idea.get("enlace"):
            body += f"\n[cyan]Fuente:[/] {escape(idea['enlace'])}"
            source = f"[yellow]revisa: {escape(idea['duda'])}[/]" if idea.get("duda") else "[green]sale del artículo[/]"
        console.print(Panel(body, title=f"{number}. {escape(idea['titulo'])}", subtitle=source, title_align="left",
                            subtitle_align="right"))


def give_prompt(batch: Dict[str, Any], number: int) -> None:
    prompt = g.skill_prompt(batch, number)
    console.print(prompt, markup=False, highlight=False)
    copied = g.copy_text(prompt)
    g.add_result(batch["ideas"][number - 1]["titulo"], batch["ideas"][number - 1]["gancho"])
    console.print("\n[green]Copiado: pégalo en Claude.[/]" if copied else "\n[yellow]No se pudo copiar: selecciónalo.[/]")
    if batch["ruta"]:
        console.print(f"Adjunta también la imagen: {escape(batch['ruta'])}")


def run(entry: Dict[str, str], count: int, avoid: List[str] | None = None) -> Dict[str, Any]:
    with console.status("Pensando ideas...") as status:
        ideas = g.ask_ideas(entry, count, avoid, status.update)
    batch = g.save(entry, ideas)
    show(batch)
    return batch


# ---------------------------------------------------------------- terminal

def read_line() -> str:
    """Una línea, o todas las de un texto pegado de golpe (si no, cada una gastaría una consulta)."""
    line = input("\nguionlisys> ")
    if sys.platform == "win32" and sys.stdin.isatty():
        import msvcrt

        time.sleep(0.05)
        while msvcrt.kbhit():
            line += "\n" + input()
            time.sleep(0.05)
    return line.strip()


def interactive(count: int) -> None:
    console.print(Panel(AYUDA, title="Guionlisys", title_align="left"))
    entry: Dict[str, str] | None = None
    seen: List[str] = []
    while True:
        try:
            line = read_line()
        except (EOFError, KeyboardInterrupt):
            return
        command = line.lower()
        try:
            if not line:
                continue
            if command in ("salir", "exit", "q"):
                return
            if command in ("ayuda", "help", "?"):
                console.print(AYUDA)
            elif command == "ver":
                show(g.load_last())
            elif command.isdecimal():
                give_prompt(g.load_last(), int(command))
                console.print("[dim]Escribe otro número, «más» u otra cosa que hayas visto.[/]")
            elif command in ("más", "mas"):
                if entry is None:
                    raise g.GuionlisysError("Primero escribe «cazar», o pásame un texto o una imagen.")
                seen += [i["titulo"] for i in run(entry, count, seen)["ideas"]]
            else:
                path = g.as_image_path(line)
                new = g.CAZA if command == "cazar" else g.clipboard_entry() if command == "pegar" else g.image_entry(path) if path else g.text_entry(line)
                entry, seen = new, []  # antes de pedir: si la IA falla, «más» reintenta con esto
                seen += [i["titulo"] for i in run(entry, count)["ideas"]]
        except g.GuionlisysError as exc:
            console.print(f"[red]{escape(str(exc))}[/]")
        except KeyboardInterrupt:
            console.print("[yellow]Cancelado.[/]")


def main(argv: List[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="guionlisys", description="Ideas de guion a partir de un texto o una imagen.")
    parser.add_argument("-n", type=int, default=5, choices=range(1, 11), metavar="1-10", help="cuántas ideas (5)")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("texto", help="ideas a partir de un texto").add_argument("texto", nargs="+")
    image = sub.add_parser("imagen", help="ideas a partir de una imagen")
    image.add_argument("ruta", type=Path)
    image.add_argument("nota", nargs="*", help="algo que la IA deba saber de la imagen")
    sub.add_parser("pegar", help="usa lo que copiaste").add_argument("nota", nargs="*")
    sub.add_parser("cazar", help="busca temas por ti")
    sub.add_parser("ver", help="muestra las últimas ideas")
    sub.add_parser("prompt", help="copia el prompt de una idea").add_argument("numero", type=int)
    sub.add_parser("claves", help="copia las claves de otro .env").add_argument("ruta", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "texto":
            run(g.text_entry(" ".join(args.texto)), args.n)
        elif args.command == "imagen":
            run(g.image_entry(args.ruta, " ".join(args.nota)), args.n)
        elif args.command == "pegar":
            run(g.clipboard_entry(" ".join(args.nota)), args.n)
        elif args.command == "cazar":
            run(g.CAZA, args.n)
        elif args.command == "ver":
            show(g.load_last())
        elif args.command == "prompt":
            give_prompt(g.load_last(), args.numero)
        elif args.command == "claves":
            console.print("Claves copiadas: " + ", ".join(g.import_keys(args.ruta)))
        else:
            interactive(args.n)
    except g.GuionlisysError as exc:
        console.print(f"[red]{escape(str(exc))}[/]")
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
