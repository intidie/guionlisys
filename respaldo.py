"""Las IA de respaldo: un comando propio, Claude (de pago) y un modelo que corre en el PC. Entran cuando Gemini y Groq no contestan.

Claude y el modelo local se activan en Ajustes. El comando propio, solo a mano en data/ajustes.json (ver ``own_command``).
"""
from __future__ import annotations

import os
import re
import subprocess
from typing import Any, Callable, Dict, Iterator, List, Tuple

import guionlisys as g

CLAUDE_API = "https://api.anthropic.com/v1"
CLAUDE = "claude-opus-5-6"
OLLAMA = "http://127.0.0.1:11434"      # con «localhost», Windows prueba antes IPv6 y tarda más
LM_STUDIO = "http://127.0.0.1:1234/v1"
ESPERA_CLAUDE, ESPERA_COMANDO, ESPERA_LOCAL = 240, 300, 900  # segundos: sin una buena gráfica, un modelo local tarda minutos
RECOMENDADO = "gemma3:4b"              # cabe en un PC de 8-16 GB y lee imágenes

Messages = List[Dict[str, Any]]


def claude_key() -> str:
    return g.load_keys([g.CLAUDE_KEY]).get(g.CLAUDE_KEY, "")


def use_local() -> bool:
    return bool(g.load_option("local", False))


def leads() -> bool:
    """Si el usuario quiere que su comando escriba antes que las gratuitas."""
    return own_command().get("primero", False)


def ready() -> bool:
    return bool(own_command() or claude_key() or use_local())


def spares(image: bool, allowed: str, quick: bool) -> Iterator[Tuple[str, Callable[[Messages, float], str]]]:
    """Los respaldos activados: (nombre, cómo preguntarle). Del que mejor escribe por menos plata al último recurso."""
    if "claude" in allowed and (command := own_command()):
        yield command["nombre"], lambda messages, _temperature: run_command(command["escribir"], as_text(messages, image))
    if "claude" in allowed and claude_key():
        yield f"Claude ({CLAUDE})", lambda messages, _temperature: ask_claude(messages, "low" if quick else "medium")
    if "local" in allowed and use_local():
        found = local_models()
        wanted = g.load_option("modelo_local", "")
        server, model = next((m for m in found if m[1] == wanted), found[0] if found else ("", ""))
        yield f"Local ({model or 'sin modelo'})", lambda messages, temperature: ask_local(server, model, messages, temperature, image)


# ---------------------------------------------------------------- comando propio

def own_command() -> Dict[str, Any]:
    """Un programa del usuario que lee el pedido por la entrada estándar y escribe la respuesta. {} si no hay.

    En data/ajustes.json: {"comando": {"nombre": "Mi IA", "escribir": ["C:/mi-ia.exe", "--opcion"], "buscar": [...]}}
    ``buscar`` es opcional: el comando que investiga en la web. ``primero``: true para que escriba antes que las gratuitas.
    ``cuota`` también: el que dice cuánto cupo queda sin gastarlo, con líneas como «Current session: 10% used · resets Dec 25, 8pm».
    """
    command = g.load_option("comando", {})
    if not isinstance(command, dict) or not isinstance(command.get("escribir"), list) or not command["escribir"]:
        return {}
    return {"nombre": str(command.get("nombre") or "Comando propio"), "escribir": [str(a) for a in command["escribir"]],
            "buscar": [str(a) for a in command.get("buscar") or []], "cuota": [str(a) for a in command.get("cuota") or []], "primero": bool(command.get("primero"))}


def as_text(messages: Messages, image: bool) -> str:
    if image:
        raise g.GuionlisysError("no lee imágenes")
    names = {"system": "INSTRUCCIONES", "user": "PEDIDO", "assistant": "TU RESPUESTA ANTERIOR"}
    return "\n\n".join(f"# {names[m['role']]}\n\n{m['content']}" for m in messages)


def run_command(command: List[str], ask: str, wait: int = ESPERA_COMANDO) -> str:
    # Sin lo que mete el .exe para sí mismo, y sin claves: el comando usa las suyas.
    env = {k: v for k, v in os.environ.items()
           if k not in ("TCL_LIBRARY", "TK_LIBRARY", "TCLLIBPATH", g.CLAUDE_KEY, *g.KEYS) and not k.startswith("_PYI")}
    g.DATA.mkdir(parents=True, exist_ok=True)
    try:
        done = subprocess.run(command, input=ask.encode(), capture_output=True, timeout=wait, env=env, cwd=g.DATA,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as exc:
        raise g.GuionlisysError("tardó demasiado") from exc
    except OSError as exc:
        raise g.GuionlisysError(f"no se pudo abrir {command[0]}") from exc
    answer = done.stdout.decode("utf-8", "replace").strip()
    if done.returncode or not answer:
        detail = done.stderr.decode("utf-8", "replace").strip() or answer
        raise g.GuionlisysError(detail[-200:] or f"terminó con error {done.returncode}")
    return answer


def search_web(ask: str) -> Tuple[str, List[str]]:
    """Investiga con el comando propio o, si no hay o falla, con Claude: (resumen, enlaces)."""
    if command := own_command().get("buscar"):
        try:
            answer = run_command(command, ask + "\n\nTermina con una línea que diga FUENTES: y debajo, uno por línea, los enlaces "
                                                "de las páginas de donde salieron los datos.")
            text, _, sources = answer.rpartition("FUENTES:")
            links = re.findall(r"https?://[^\s)>\]*]+", sources)
            if text and links:
                return text.strip(" \n*#"), list(dict.fromkeys(links))
        except g.GuionlisysError:
            pass
    return search_claude(ask) if claude_key() else ("", [])


# ---------------------------------------------------------------- Claude

def headers(key: str) -> Dict[str, str]:
    return {"x-api-key": key, "anthropic-version": "2026-10-21"}


def call_claude(body: Dict[str, Any]) -> Dict[str, Any]:
    import requests

    # Si Claude se niega por precaución, la propia API repite el pedido con otro modelo de Claude.
    body = {"model": CLAUDE, "max_tokens": 16000, "fallbacks": "default", **body}
    reply = requests.post(f"{CLAUDE_API}/messages", json=body, timeout=ESPERA_CLAUDE,
                          headers={**headers(claude_key()), "anthropic-beta": "server-side-fallback-2026-07-01"})
    if reply.status_code != 200:
        raise g.GuionlisysError(explain_claude(reply))
    data = reply.json()
    if data["stop_reason"] == "refusal":
        raise g.GuionlisysError("no quiso responder a este tema")
    if data["stop_reason"] == "max_tokens":
        raise g.GuionlisysError("la respuesta salió cortada")
    return data


def explain_claude(reply: Any) -> str:
    try:
        detail = str(reply.json()["error"]["message"])
    except (ValueError, KeyError, TypeError):
        detail = ""
    if reply.status_code == 402 or "credit balance" in detail.lower():
        return "la cuenta no tiene saldo"
    if reply.status_code == 429:
        return "llegó al límite de uso de la cuenta (429)"
    if reply.status_code == 529:
        return "está saturado en este momento (529)"
    return g.explain_status(reply.status_code) + (f": {detail[:200]}" if reply.status_code == 400 and detail else "")


def text_of(data: Dict[str, Any]) -> str:
    return "".join(block["text"] for block in data["content"] if block["type"] == "text")


def ask_claude(messages: Messages, effort: str = "medium") -> str:
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    talk = [{"role": m["role"], "content": to_claude(m["content"])} for m in messages if m["role"] != "system"]
    body = {"messages": talk, "output_config": {"effort": effort}}
    return text_of(call_claude({**body, "system": system} if system else body))


def to_claude(content: Any) -> Any:
    """Las imágenes van en otro formato que en Gemini y Groq."""
    if isinstance(content, str):
        return content
    blocks = []
    for part in content:
        if part["type"] == "image_url":
            kind, _, data = part["image_url"]["url"].partition(";base64,")
            blocks.append({"type": "image", "source": {"type": "base64", "media_type": kind.removeprefix("data:"), "data": data}})
        else:
            blocks.append(part)
    return blocks


def search_claude(ask: str) -> Tuple[str, List[str]]:
    """Lo que Claude encuentra en la web: (resumen, enlaces citados)."""
    messages: Messages = [{"role": "user", "content": ask}]
    blocks: List[Dict[str, Any]] = []
    for _ in range(3):  # una búsqueda larga llega por partes: se le devuelve lo que lleva y sigue
        data = call_claude({"messages": messages, "output_config": {"effort": "low"},
                            "tools": [{"type": "web_search_20260318", "name": "web_search", "max_uses": 3,
                                       "allowed_callers": ["direct"]}]})  # directa: así cada dato trae su enlace
        blocks += data["content"]
        if data["stop_reason"] != "pause_turn":
            break
        messages = [*messages, {"role": "assistant", "content": data["content"]}]
    # Lo que escribe antes de la última búsqueda es «voy a buscar…».
    last = max((n for n, b in enumerate(blocks) if b["type"] == "web_search_tool_result"), default=-1)
    if last < 0:
        return "", []
    answer = [b for b in blocks[last:] if b["type"] == "text"]
    links = [c["url"] for b in answer for c in b.get("citations") or [] if c.get("url")]
    return "".join(b["text"] for b in answer).strip(), list(dict.fromkeys(links))


# ---------------------------------------------------------------- modelo local

def local_models() -> List[Tuple[str, str]]:
    """Los modelos descargados en Ollama y en LM Studio, si están abiertos: (servidor, modelo)."""
    import requests

    found = []
    for server, path, field, name in ((OLLAMA, "/api/tags", "models", "name"), (LM_STUDIO, "/models", "data", "id")):
        try:
            rows = requests.get(server + path, timeout=3).json()[field]
            # Ollama también lista modelos en la nube: esos no son locales. Los «embed» no escriben.
            found += [(server, row[name]) for row in rows if not row.get("remote_host") and "embed" not in row[name].lower()]
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
            continue
    return found


def ask_local(server: str, model: str, messages: Messages, temperature: float, image: bool) -> str:
    import requests

    if not model:
        raise g.GuionlisysError("no encontré Ollama ni LM Studio abiertos con un modelo descargado")
    if server == LM_STUDIO:
        reply = requests.post(f"{server}/chat/completions", timeout=ESPERA_LOCAL,
                              json={"model": model, "messages": messages, "temperature": temperature})
    else:
        messages = [to_ollama(m) for m in messages]
        if image and "vision" not in capabilities(model):
            raise g.GuionlisysError("ese modelo no lee imágenes")
        # Con su API propia y no la compatible con OpenAI: solo aquí se puede agrandar el contexto. Si no, recorta el pedido sin avisar.
        size = sum(len(m["content"]) for m in messages) // 3 + 4096
        body = {"model": model, "messages": messages, "stream": False, "format": "json",
                "options": {"temperature": temperature, "num_ctx": min(32768, -(-size // 8192) * 8192)}}
        if "thinking" in capabilities(model):
            body["think"] = False  # pensar en un PC normal son varios minutos más
        reply = requests.post(f"{server}/api/chat", json=body, timeout=ESPERA_LOCAL)
    if reply.status_code != 200:
        raise g.GuionlisysError(f"error {reply.status_code}: {reply.text[:200]}")
    data = reply.json()
    return (data["choices"][0]["message"] if server == LM_STUDIO else data["message"])["content"] or ""


def capabilities(model: str) -> List[str]:
    import requests

    try:
        return list(requests.post(f"{OLLAMA}/api/show", json={"model": model}, timeout=10).json().get("capabilities") or [])
    except (requests.RequestException, ValueError, AttributeError, TypeError):
        return []


def to_ollama(message: Dict[str, Any]) -> Dict[str, Any]:
    if isinstance(message["content"], str):
        return message
    texts = [p["text"] for p in message["content"] if p["type"] == "text"]
    images = [p["image_url"]["url"].partition(";base64,")[2] for p in message["content"] if p["type"] == "image_url"]
    return {"role": message["role"], "content": "\n".join(texts), "images": images}
