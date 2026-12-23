"""python -m unittest  (no usa internet ni claves reales)"""
import base64
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import requests
from PIL import Image

import cazador
import guionlisys as g
import terminal

REAL_PATHS = (g.ENV_FILE, g.DATA, g.ULTIMAS, g.HISTORIAL, g.CRITERIO, g.RESULTADOS)
IDEA = {"titulo": "La pecera", "gancho": "Hackearon un casino por la pecera",
        "premisa": 'Entraron por el "termómetro"; nadie lo vio.', "tecnico": "t", "giro": "g", "polemica": "p",
        "pregunta": "¿sí o no?", "verificar": "v", "origen": "entrada"}


def reply(status=200, content=None, headers=None):
    r = mock.Mock(status_code=status, headers=headers or {})
    r.json.return_value = {"choices": [{"message": {"content": content}}]}
    return r


GOOD = json.dumps({"ideas": [IDEA]})


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for name, value in {"ENV_FILE": self.dir / ".env", "DATA": self.dir / "d", "ULTIMAS": self.dir / "d/u.json",
                            "HISTORIAL": self.dir / "d/h.jsonl", "CRITERIO": self.dir / "criterio.md",
                            "RESULTADOS": self.dir / "d/r.json"}.items():
            p = mock.patch.object(g, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict("os.environ")
        p.start()
        self.addCleanup(p.stop)
        for key in g.KEYS:
            g.os.environ.pop(key, None)

    def with_keys(self):
        g.ENV_FILE.write_text("GEMINI_API_KEY=a\nGROQ_API_KEY=b\n", encoding="utf-8")

    def test_import_only_needed_keys(self):
        other = self.dir / "otro.env"
        other.write_text('# x\nGEMINI_API_KEY="abc"\nGIPHY_API_KEY=no\nGROQ_API_KEY=\n', encoding="utf-8")
        self.assertEqual(g.import_keys(other), ["GEMINI_API_KEY"])
        self.assertEqual(g.ENV_FILE.read_text(), "GEMINI_API_KEY=abc\n")

    def test_save_keys_cleans_and_deletes(self):
        g.ENV_FILE.write_text("OTRA=1\nGROQ_API_KEY=b\n", encoding="utf-8")
        g.save_keys({"GEMINI_API_KEY": " a\nb ", "GROQ_API_KEY": ""})
        self.assertEqual(g.read_env(g.ENV_FILE), {"OTRA": "1", "GEMINI_API_KEY": "ab"})

    def test_check_key(self):
        for code, expected in ((200, ""), (400, "no válida"), (401, "no válida")):
            with mock.patch.object(requests, "get", return_value=reply(code)) as get:
                self.assertIn(expected, g.check_key("GROQ_API_KEY", "x"))
                self.assertEqual(bool(g.check_key("GROQ_API_KEY", "x")), code != 200)
            self.assertEqual(get.call_args.args[0], "https://api.groq.com/openai/v1/models")

    def test_own_criterion_wins(self):
        self.assertIn("pecera", g.criterion())
        g.own_criterion().write_text("solo gatos", encoding="utf-8")
        self.assertEqual(g.own_criterion().read_text(encoding="utf-8"), "solo gatos")
        self.assertEqual(g.criterion(), "solo gatos")

    def test_user_files_live_outside_the_repo(self):
        for path in (g.HOME, *REAL_PATHS):
            self.assertNotIn(g.BASE, [path, *path.parents])

    def test_results_teach_the_ai(self):
        def system():
            return g.build_messages(g.text_entry("x"), 5, [])[0]["content"]

        self.assertNotIn("Cómo le fue de verdad", system())
        self.assertTrue(g.add_result(" La  pecera ", "Hackearon un casino"))
        self.assertFalse(g.add_result("la pecera", "Hackearon un casino"))
        for title in ("Normal", "Aburrido", "Sin nota"):
            g.add_result(title)
        self.assertNotIn("Cómo le fue de verdad", system())  # nada calificado todavía
        results = g.load_results()
        self.assertEqual([r["titulo"] for r in results], ["Sin nota", "Aburrido", "Normal", "La pecera"])
        results[1].update(puntos=1, nota="muy largo")
        results[2]["puntos"], results[3]["puntos"] = 3, 5
        g.save_results(results)
        text = system()
        good, bad = text.split("No funcionaron:")
        self.assertIn("- La pecera | gancho: Hackearon un casino | le fue muy bien", good)
        self.assertIn("- Aburrido | le fue muy mal | por qué: muy largo", bad)
        self.assertIn("(3 calificados)", good)
        self.assertIn("pocos datos", bad)
        for hidden in ("- Normal", "- Sin nota"):
            self.assertNotIn(hidden, text)

    def test_broken_results_are_not_overwritten(self):
        g.DATA.mkdir()
        g.RESULTADOS.write_text("[{roto", encoding="utf-8")
        with self.assertRaisesRegex(g.GuionlisysError, "No se puede leer"):
            g.add_result("x")
        self.assertEqual(g.RESULTADOS.read_text(encoding="utf-8"), "[{roto")

    def test_waits_for_the_minute_limit(self):
        g.ENV_FILE.write_text("GROQ_API_KEY=b\n", encoding="utf-8")
        busy = reply(429, headers={"retry-after": "7"})
        with mock.patch.object(requests, "post", side_effect=[busy, reply(content=GOOD)]), \
                mock.patch.object(g.time, "sleep") as sleep:
            self.assertEqual(g.ask_ideas(g.text_entry("hola")), [IDEA])
        sleep.assert_called_once_with(8)
        with mock.patch.object(requests, "post", return_value=reply(429, headers={"retry-after": "3600"})) as post:
            with self.assertRaises(g.GuionlisysError):
                g.ask_ideas(g.text_entry("hola"))
            post.assert_called_once()

    def hunt(self, answers, pages):
        """Una caza con titulares y páginas de mentira. ``pages``: enlace -> HTML, o None si no se deja leer."""
        items = [{"titulo": f"T{n}", "enlace": url, "fecha": "2017-01-01", "hn": "", "texto": ""} for n, url in enumerate(pages)]

        def get(url, params=None):
            if pages[url] is None:
                raise OSError("bloqueado")
            return pages[url].encode()

        with mock.patch.object(cazador, "headlines", return_value=items), mock.patch.object(cazador, "get", get), \
                mock.patch.object(requests, "post", side_effect=[reply(content=json.dumps(a)) for a in answers]) as post:
            return g.ask_ideas(g.CAZA, 5), post

    def test_hunt_reads_the_article_and_flags_what_is_not_there(self):
        self.with_keys()
        fact = "The attackers used a fish tank thermometer in 2017 to reach the high-roller database of the casino."
        page = f"<script>var x='<p>no</p>'</script><p>{fact}</p><p>corto</p>" + f"<p>{'Relleno del articulo real. ' * 20}</p>"
        idea = {**IDEA, "premisa": "Pasó en 2017.", "cita": "used a “fish tank” thermometer in 2017 to reach"}
        ideas, post = self.hunt([{"elegidos": [1, 2, 3, 3, 99]}, {"ideas": [
            {**idea, "fuente": 1}, {**idea, "fuente": 1}, "basura", {**idea, "fuente": "2", "premisa": "Se robaron 20 GB."},
            {**idea, "fuente": 9}]}], {"https://a.com/1": page, "https://a.com/2": page, "https://a.com/3": None})
        self.assertEqual([(i["enlace"], i["duda"]) for i in ideas],
                         [("https://a.com/1", ""), ("https://a.com/2", "20 no sale en el artículo")])
        sent = post.call_args.kwargs["json"]["messages"][1]["content"]
        self.assertIn(fact, sent)
        self.assertNotIn("var x", sent)
        self.assertNotIn("a.com/3", sent)
        self.assertEqual(len(cazador.load_seen()), 3)
        self.assertIn("Fuente: T0 — https://a.com/1", g.skill_prompt({"ruta": "", "ideas": ideas}, 1))

    def test_hunt_keeps_a_short_answer_if_nothing_better_comes(self):
        g.ENV_FILE.write_text("GROQ_API_KEY=b\n", encoding="utf-8")
        page = f"<p>{'Relleno del articulo real, con suficiente texto. ' * 20}</p>"
        ideas, _ = self.hunt([{"elegidos": [1, 2, 3]}, {"ideas": [{**IDEA, "fuente": 2}]}],
                             {f"https://a.com/{n}": page for n in (1, 2, 3)})
        self.assertEqual([i["enlace"] for i in ideas], ["https://a.com/2"])

    def test_invented_twist_is_flagged(self):
        self.assertIn("giro", cazador.unsupported(IDEA, "esto nunca lo dijo el articulo", "otra cosa distinta"))

    def test_only_public_links(self):
        for bad in ("file:///c:/x", "http://localhost/a", "http://192.168.0.1/a", "http://[::1]/", "javascript:alert(1)"):
            self.assertFalse(cazador.public_link(bad), bad)
        self.assertTrue(cazador.public_link("https://www.theregister.com/a"))

    def test_feeds_and_seen_headlines(self):
        rss = b"<rss><channel><title>No</title><item><title>A &lt;b&gt;uno&lt;/b&gt;</title><link>https://a.com/1</link></item></channel></rss>"
        atom = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Dos</title><link href="https://a.com/2"/></entry></feed>'
        with mock.patch.object(cazador, "get", side_effect=[rss, atom]):
            self.assertEqual([(i["titulo"], i["enlace"]) for i in cazador.from_feed("x") + cazador.from_feed("y")],
                             [("A uno", "https://a.com/1"), ("Dos", "https://a.com/2")])
        g.DATA.mkdir()
        cazador.vistos_file().write_text('["https://a.com/1"]')
        item = {"titulo": "x", "fecha": "", "hn": "", "texto": ""}
        with mock.patch.object(cazador, "from_hn", side_effect=OSError), mock.patch.object(
                cazador, "from_feed", return_value=[{**item, "enlace": f"https://a.com/{n}"} for n in (1, 2, 2)]):
            self.assertEqual([i["enlace"] for i in cazador.headlines()], ["https://a.com/2"])

    def test_no_keys(self):
        with self.assertRaisesRegex(g.GuionlisysError, "Falta una clave"):
            g.ask_ideas(g.text_entry("hola"))

    def test_falls_back_until_one_works(self):
        self.with_keys()
        with mock.patch.object(requests, "post", side_effect=[reply(429), requests.Timeout(), reply(503),
                                                                reply(content="<think>{no}</think>")]) as post:
            with self.assertRaisesRegex(g.GuionlisysError, "límite gratuito[\\s\\S]*tardó[\\s\\S]*no se entiende"):
                g.ask_ideas(g.text_entry("hola"))
            self.assertEqual(post.call_count, 4)
        with mock.patch.object(requests, "post", side_effect=[reply(500), reply(content=f"```json\n{GOOD}\n```")]):
            self.assertEqual(g.ask_ideas(g.text_entry("hola")), [IDEA])

    def test_image_goes_reduced_without_metadata_to_vision_model(self):
        g.ENV_FILE.write_text("GROQ_API_KEY=b\n", encoding="utf-8")
        path = self.dir / "foto.jpg"
        exif = Image.Exif()
        exif[0x010E] = "SECRETO"
        Image.new("RGB", (4000, 2000), "red").save(path, exif=exif)
        with mock.patch.object(requests, "post", return_value=reply(content=GOOD)) as post:
            g.ask_ideas(g.image_entry(path, "nota"))
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["model"], "qwen/qwen3.8-27b")
        text, image = body["messages"][1]["content"]
        self.assertIn("nota", text["text"])
        raw = base64.b64decode(image["image_url"]["url"].split(",")[1])
        self.assertNotIn(b"SECRETO", raw)
        self.assertEqual(Image.open(io.BytesIO(raw)).size, (1536, 768))

    def test_bad_inputs(self):
        fake = self.dir / "x.png"
        fake.write_text("no soy imagen")
        with self.assertRaises(g.GuionlisysError):
            g.image_entry(fake)
        with self.assertRaisesRegex(g.GuionlisysError, "enlaces"):
            g.text_entry("https://x.com/a/status/1")
        self.assertIsNone(g.as_image_path("a" * 5000 + ".png"))
        self.assertEqual(g.as_image_path(f"& '{fake}'"), fake)

    def test_prompt_is_one_idea_for_the_skill(self):
        batch = {"ruta": "C:/foto.png", "ideas": [{**IDEA, "origen": "memoria"}]}
        prompt = g.skill_prompt(batch, 1)
        self.assertIn('"La pecera: Entraron por el termómetro, nadie lo vio."', prompt)
        self.assertEqual(prompt.count('"'), 2)
        self.assertIn("Confirma primero", prompt)
        self.assertIn("imagen adjunta (1)", prompt)
        for number in (0, 2):
            with self.assertRaises(g.GuionlisysError):
                g.skill_prompt(batch, number)

    def test_unknown_origin_counts_as_memory(self):
        self.assertEqual(g.parse_ideas(json.dumps({"ideas": [{**IDEA, "origen": "?"}]}))[0]["origen"], "memoria")

    def test_interactive_session(self):
        self.with_keys()
        lines = iter(["más", "un texto [raro]", "más", "1", "9", "salir"])
        with mock.patch.object(terminal, "read_line", lambda: next(lines)), mock.patch.object(g, "copy_text") as copy, \
                mock.patch.object(requests, "post", return_value=reply(content=GOOD)) as post:
            terminal.interactive(5)
        self.assertEqual(post.call_count, 2)
        self.assertIn("No repitas estas: La pecera", post.call_args.kwargs["json"]["messages"][1]["content"])
        copy.assert_called_once()
        self.assertEqual([r["titulo"] for r in g.load_results()], ["La pecera"])
        self.assertEqual(len(g.HISTORIAL.read_text(encoding="utf-8").splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
