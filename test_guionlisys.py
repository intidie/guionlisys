"""python -m unittest  (no usa internet ni claves reales)"""
import base64
import http.server
import io
import json
import random
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import requests
from PIL import Image

import analisis
import aprendizaje
import cazador
import estadistica
import estrategias
import guionista
import horas
import guionlisys as g
import instagram
import oido
import patrones
import premiadas
import pronostico
import pruebas
import repetidos
import respaldo
import terminal

REAL_PATHS = (g.ENV_FILE, g.DATA, g.ULTIMAS, g.HISTORIAL, g.CRITERIO, g.RESULTADOS)
IDEA = {"titulo": "La pecera", "gancho": "Hackearon un casino por la pecera",
        "premisa": 'Entraron por el "termómetro"; nadie lo vio.', "tecnico": "t", "giro": "g", "polemica": "p",
        "pregunta": "¿sí o no?", "verificar": "v", "origen": "entrada"}


def claude(text="", stop="end_turn", content=None, status=200, error=""):
    r = mock.Mock(status_code=status, headers={})
    r.json.return_value = {"error": {"message": error}} if error else {
        "stop_reason": stop, "content": content or [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}]}
    return r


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
                            "RESULTADOS": self.dir / "d/r.json", "HOME": self.dir}.items():
            p = mock.patch.object(g, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict("os.environ")
        p.start()
        self.addCleanup(p.stop)
        for key in (*g.KEYS, g.CLAUDE_KEY, g.INSTAGRAM):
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
        self.assertIn("Seis vetas", g.criterion())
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
        good, bad = text.split("FRACASARON")
        self.assertIn("- La pecera | gancho: Hackearon un casino\n", good)
        self.assertIn("- Aburrido | por qué: muy largo", bad)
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

    @staticmethod
    def reel(n, views, fecha="2026-01-01", pie="", **datos):
        return {"reel": str(n), "pie": pie or f"Pie {n}", "tema": pie or f"Pie {n}", "enlace": f"https://i/{n}", "fecha": fecha, "datos": {"vistas": views, **datos}}

    def test_results_from_older_versions_stay_as_rated_by_the_user(self):
        g.DATA.mkdir()
        g.RESULTADOS.write_text('[{"titulo": "A", "puntos": 2}, {"titulo": "B", "puntos": null}]', encoding="utf-8")
        self.assertEqual([(r["puntos"], r["manual"], r["reel"]) for r in g.load_results()], [(2, True, ""), (None, False, "")])

    def test_instagram_scores_by_how_far_from_normal(self):
        views = {1: 300, 2: 700, 3: 1000, 4: 1000, 5: 1100, 6: 1500, 7: 12000}
        reels = [self.reel(n, v) for n, v in views.items()]
        self.assertEqual([r["puntos"] for r in instagram.merge([], reels[:4])], [None] * 4)  # muy pocos para comparar
        new = [self.reel(8, 100, fecha="2999-01-01", salto=50), self.reel(9, 5000, fecha="2999-01-01")]
        results = instagram.merge([], [{**r, "datos": {**r["datos"], "salto": 50}} for r in reels] + new)
        points = {r["reel"]: r["puntos"] for r in results}
        # al 8, recién publicado, no se le castiga por llevar pocas vistas; al 9 ya se le premia
        self.assertEqual(points, {"1": 1, "2": 2, "3": 3, "4": 3, "5": 3, "6": 4, "7": 5, "8": 3, "9": 5})
        self.assertIn("Pie 9 | 5,0×", g.lessons(results))  # recién publicado y ya va mejor que nunca: enseña desde ya
        self.assertNotIn("Pie 8", g.lessons(results))  # el otro es provisional
        next(r for r in results if r["reel"] == "1").update(puntos=5, manual=True)
        next(r for r in results if r["reel"] == "7")["oculto"] = True
        results = instagram.merge(results, reels)
        points = {r["reel"]: r["puntos"] for r in results}
        self.assertEqual((points["1"], points["7"], len(results)), (5, None, 9))  # el quitado no vuelve a entrar
        self.assertIn("Corregido", [r["titulo"] for r in instagram.merge(results, [self.reel(3, 1, pie="Corregido")])])

    def test_missing_numbers_are_not_zeros(self):
        reels = [self.reel(n, 100 * n) for n in range(1, 6)] + [{**self.reel(7, 0), "datos": {}}]
        self.assertIsNone(next(r for r in instagram.merge([], reels) if r["reel"] == "7")["puntos"])
        self.assertEqual(instagram.measures({"vistas": 100, "compartidos": 3}), {"vistas": 100})

    def test_reel_finds_its_idea_and_can_be_undone(self):
        idea = g.new_result("El casino y la pecera", "Hackearon un casino por la pecera", fecha="2026-01-01")
        other = g.new_result("El robot del ascensor", fecha="2026-01-01")
        mine = self.reel(1, 100, pie="Hackean un casino usando el termómetro de la pecera")
        results = instagram.merge([idea, other], [mine, self.reel(2, 50, pie="Un casino cualquiera")])
        found = next(r for r in results if r["reel"] == "1")
        self.assertEqual((found["gancho"], len(results)), (idea["gancho"], 3))
        self.assertEqual(len(instagram.merge([idea], [{**mine, "fecha": "2025-12-31"}])), 2)  # anterior a la idea
        instagram.unlink(results, found)
        self.assertEqual((found["reel"], found["datos"], len(results)), ("", {}, 4))
        results = instagram.merge(results, [mine])
        self.assertEqual(len(results), 4)  # no se vuelve a unir solo
        found = next(r for r in results if r["gancho"])
        instagram.join(results, found, next(r for r in results if r["reel"] == "1"))
        self.assertEqual((found["reel"], len(results)), ("1", 3))

    def test_ai_gets_the_extraordinary_first(self):
        reels = [self.reel(n, v, segundos=10.0, salto=50, compartidos=v // 50, guardados=0)
                 for n, v in enumerate((100, 1000, 1000, 1000, 1000, 9000, 30000), 1)]
        text = g.lessons(instagram.merge([], reels))
        best, worst = text.split("FRACASARON")
        self.assertLess(best.index("Pie 7 | 30,0× sus vistas normales, 50% se fue"), best.index("Pie 6 | 9,0×"))
        self.assertIn("- Pie 1 | 0,1×", worst)
        self.assertNotIn("Pie 3", text)
        self.assertIn("Lo normal suyo: 50% se va en los 3 primeros segundos (mide el gancho), 10,0 s vistos", text)

    def test_fetch_reads_reels_without_leaking_the_token(self):
        token, calls = "SECRETO", []

        def get(url, params, timeout, headers):
            calls.append((url, params))
            self.assertEqual(headers["Authorization"], "Bearer SECRETO")
            self.assertNotIn(token, url + str(params))
            path = url.removeprefix(instagram.API + "/")
            media = {"caption": "#hola\nLa pecera #casino", "timestamp": "2026-01-02T03:04:05+0000", "permalink": "https://i/1", "media_url": "https://v/1"}
            if path == "me/assigned_instagram_accounts":
                data = {"data": [{"id": "77", "username": "u"}]}
            elif path == "77/media" and "after" not in params:
                data = {"data": [{"id": "1", "media_product_type": "REELS", **media}, {"id": "2", "media_product_type": "FEED"}],
                        "paging": {"cursors": {"after": "X"}, "next": f"https://x?access_token={token}"}}
            elif path == "77/media":
                data = {"data": [{"id": "3", "media_product_type": "REELS"}], "paging": {"cursors": {"after": "Y"}}}
            elif path == "1/insights":
                data = {"data": [{"name": "views", "values": [{"value": 9}]}, {"name": "shares", "values": []},
                                 {"name": "ig_reels_avg_watch_time", "values": [{"value": 8349}]}]}
            else:
                r = mock.Mock(status_code=400)
                r.json.return_value = {"error": {"code": 100, "message": f"no {token}"}}
                return r
            r = mock.Mock(status_code=200)
            r.json.return_value = data
            return r

        with mock.patch.object(requests, "get", get):
            reels = instagram.fetch(token)
        self.assertEqual(reels, [{"reel": "1", "pie": "La pecera", "tema": "La pecera", "enlace": "https://i/1", "video": "https://v/1", "hora": "2026-01-02T03:04:05+0000", "fecha": "2026-01-02",
                                  "datos": {"vistas": 9, "segundos": 8.3}},
                                 {"reel": "3", "pie": "", "tema": "", "enlace": "", "video": "", "hora": "", "fecha": "", "datos": {}}])
        calls.clear()
        with mock.patch.object(requests, "get", get):
            self.assertEqual(instagram.fetch(token, days=3), [])  # no hay nuevos: ni una consulta de números, y la cuenta ya se sabe
        self.assertEqual([url.removeprefix(instagram.API + "/") for url, _p in calls], ["77/media"])
        shut = mock.Mock(status_code=400)
        shut.json.return_value = {"error": {"code": 200, "error_subcode": 5258005, "message": "API access blocked."}}
        with mock.patch.object(requests, "get", return_value=shut), self.assertRaisesRegex(instagram.Blocked, "developers.facebook.com"):
            instagram.fetch(token)
        for code, expected in ((190, "Genera otro"), (10, "manage_insights"), (4, "esperar"), (1, "error \\(1\\)")):
            bad = mock.Mock(status_code=400)
            bad.json.return_value = {"error": {"code": code, "message": f"Malformed {token}"}}
            with mock.patch.object(requests, "get", return_value=bad):
                self.assertRegex(g.check_key(g.INSTAGRAM, token), expected)
                self.assertNotIn(token, g.check_key(g.INSTAGRAM, token))

    def many(self):
        """30 reels: los de «desmentido» retienen mal y se ven poco; los de «herramienta o truco», al revés."""
        reels = []
        for n in range(30):
            good = n % 2
            item = instagram.own_entry(self.reel(n, (4000 if good else 1000) + 37 * n, fecha=f"2026-0{1 + n // 10}-1{n % 10}",
                                                 salto=(40 if good else 60) + n % 7, segundos=10 + n % 5))
            reels.append({**item, "enfoque": "herramienta o truco" if good else "desmentido", "grupo": "a" if n % 3 else "b"})
        return reels

    def test_analysis_finds_what_goes_with_views(self):
        self.assertAlmostEqual(analisis.spearman([1, 2, 3, 4], [10, 20, 30, 4000]), 1)
        self.assertAlmostEqual(analisis.spearman([1, 2, 2, 4], [9, 5, 5, 1]), -1)
        self.assertEqual(analisis.spearman([1, 1, 1], [1, 2, 3]), 0)
        goal = analisis.hook_goal(self.many())
        self.assertLess(goal["meta"], 47)
        self.assertGreater(goal["vistas"], goal["vistas_peor"])
        self.assertEqual([(e["nombre"], e["claro"]) for e in analisis.groups(self.many(), "enfoque")], [("herramienta o truco", True), ("desmentido", True)])
        self.assertFalse(any(t["claro"] for t in analisis.groups(self.many(), "grupo")))  # el tema aquí no cambia nada, y tiene que decirlo
        text = g.lessons(self.many())
        self.assertIn("rinden más: herramienta o truco", text)
        self.assertNotIn("- Temas", text)
        self.assertEqual(analisis.guide([]), "")

    def test_statistics_describe_the_reels(self):
        reels = pronostico.ordered(self.many())
        about = estadistica.describe([1, 2, 3, 4, 100])
        self.assertEqual((about["mediana"], about["media"], about["q1"], about["q3"]), (3, 22, 2, 4))
        for data, log in (([300, 900, 5000, 37000], True), ([100, 260], True), ([24, 40, 41, 68], False), ([.5, .9, 1.4], False)):
            bars = estadistica.bins(data, log)
            self.assertEqual(sum(count for *_, count in bars), len(data))
            self.assertTrue(all(a[1] == b[0] for a, b in zip(bars, bars[1:])))
        self.assertEqual([r["nombre"] for r in estadistica.groups(reels, "enfoque", "salto")], ["herramienta o truco", "desmentido"])  # que se vayan menos es mejor
        links = {c["nombre"]: c for c in estadistica.correlations(reels, reels)}
        self.assertTrue(links["Cuántos se van en 3 s"]["claro"] and links["Cuántos se van en 3 s"]["alto"] < 0)
        self.assertFalse(estadistica.correlation([1, 2, 3, 4, 5, 6], [2, 1, 4, 3, 6, 5][::-1])["bajo"] > 0)
        self.assertEqual(len({day for day, _ in estadistica.moving(reels, "vistas")}), len(estadistica.moving(reels, "vistas")))
        self.assertIn("El gancho manda", estadistica.findings(reels, reels)[0][0])
        rising = [{"fecha": f"2026-01-{n + 1:02}", "datos": {"vistas": 1000 * 2 ** (n / 30)}} for n in range(20)]
        self.assertAlmostEqual(estadistica.trend(rising)["mes"], 100, places=3)  # se duplican cada mes
        self.assertTrue(estadistica.trend(rising)["claro"])
        self.assertEqual(estadistica.trend(rising[:5]), {})

    def noisy(self, size, seed):
        dice = random.Random(seed)
        reels = []
        for n in range(size):
            skip = dice.uniform(30, 70)
            views = round(2 ** (16 - .1 * skip + dice.gauss(0, .5)))
            reels.append(instagram.own_entry(self.reel(n, views, fecha=f"{datetime(2025, 1, 1) + timedelta(days=n):%Y-%m-%d}", salto=round(skip, 1))))
        return reels

    def test_forecast_ranges_hold_what_they_promise(self):
        hits = total = 0
        for seed in range(12):
            found = pronostico.next_reel(self.noisy(60, seed))
            self.assertTrue(found["bajo"] < found["medio"] < found["alto"])
            hits, total = hits + found["aciertos"], total + len(found["pruebas"])
        self.assertTrue(.72 < hits / total < .9, hits / total)  # promete 8 de cada 10
        self.assertIsNone(pronostico.next_reel(self.noisy(15, 1)))  # muy pocos para prometer nada
        many = pronostico.next_many(found)
        self.assertEqual(many, pronostico.next_many(found))
        self.assertTrue(many["bajo"] < many["medio"] < many["alto"] and 0 <= many["alguno"] <= 1)
        model = pronostico.hook_model(self.noisy(80, 3))
        self.assertAlmostEqual(model["pendiente"], -.1, delta=.02)
        self.assertGreater(model["explica"], .7)
        self.assertGreater(pronostico.with_hook(model, 35)["medio"], pronostico.with_hook(model, 60)["medio"])
        self.assertIsNone(pronostico.hook_model(self.noisy(10, 3)))
        self.assertEqual([pronostico.rough(v) for v in (1683, 21240, 87)], ["1.700", "21.000", "87"])

    def test_moving_reels_are_projected_and_checked_later(self):
        final = lambda age: 1 - (age / 400) ** -.6 * .03  # la misma forma para todos
        curves = {str(n): {"publicado": "x", "puntos": [[a, round(1000 * (n + 1) * final(a) * (1 - 2.2 / (a + 2)))] for a in range(3 + n, 150, 9)]} for n in range(8)}
        curves["80"] = {"publicado": "x", "puntos": [[24, 3000], [30, 3300]]}
        g.DATA.mkdir()
        g.write_json(instagram.curves_file(), curves)
        new = instagram.own_entry(self.reel(80, 3300, fecha=f"{datetime.now():%Y-%m-%d}"))
        rows = pronostico.moving([new])
        self.assertEqual([r["reel"]["reel"] for r in rows], ["80"])
        self.assertTrue(3300 <= rows[0]["bajo"] < rows[0]["medio"] < rows[0]["alto"] < 12000, rows[0])
        pronostico.remember([new])
        first = pronostico.saved()
        self.assertEqual(list(first), ["80"])
        g.write_json(instagram.curves_file(), {**curves, "80": {"publicado": "x", "puntos": [[24, 3000], [30, 3300], [60, 9000]]}})
        pronostico.remember([new])
        self.assertEqual(pronostico.saved(), first)  # lo dicho, dicho
        self.assertEqual(pronostico.checked([new]), (0, 0))
        old = {**new, "fecha": "2026-01-01"}
        self.assertEqual(pronostico.checked([{**old, "datos": {"vistas": first["80"]["medio"]}}]), (1, 1))
        self.assertEqual(pronostico.checked([{**old, "datos": {"vistas": 90000}}]), (0, 1))

    def test_repeated_stories_are_found_and_left_out(self):
        def idea(title, hook, text="", **more):
            return {**IDEA, "titulo": title, "gancho": hook, "premisa": text, **more}

        told = [idea("Sífilis a propósito en Guatemala", "EE.UU. contagió sífilis a guatemaltecos", "Médicos infectaron a presos y soldados de Guatemala entre 1946 y 1948."),
                idea("Palantir adivinaba crímenes", "Palantir calculaba quién iba a matar", "La policía de Nueva Orleans usó el programa seis años sin avisar."),
                *[idea(f"Caso {w}", f"Una historia de {w}", f"Pasó algo raro con {w} en {w}landia.") for w in ("volcanes", "ballenas", "relojes", "puentes", "tranvías")]]
        g.DATA.mkdir()
        g.HISTORIAL.write_text("".join(json.dumps({"fecha": f"2026-01-0{n + 1}T10:00", "ideas": [i]}) + "\n" for n, i in enumerate(told)), encoding="utf-8")
        again = idea("Los médicos que enfermaban", "Infectaron con sífilis a presos de Guatemala", "Lo pagó el gobierno de EE.UU. en 1946.")
        same_name = idea("La demanda contra Palantir", "Un soldado demandó a su jefe", "Un juez de Texas abrió el caso.")
        new = idea("El router del vecino", "Su router puede ser parte de un ataque", "Un grupo ruso tomó mil aparatos viejos.")
        memory = repetidos.Memory()
        self.assertEqual([(f or {}).get("titulo") for f in map(memory.find, (again, same_name, new))],
                         ["Sífilis a propósito en Guatemala", "Palantir adivinaba crímenes", None])
        self.assertIsNone(memory.find(told[0], "2026-01-01T10:00"))  # no se compara consigo misma
        self.assertIn("Ya te había salido una parecida", repetidos.explain(memory.find(again), again["titulo"]))
        self.assertEqual(repetidos.fresh([again, new]), [new])
        self.assertEqual(repetidos.fresh([again]), [again])  # mejor repetida que nada; la tarjeta lo avisa
        pairs = [({"titulo": "Guatemala syphilis experiment"}, "Infectaron con sífilis a presos y soldados de Guatemala en 1946"), ({"titulo": "Router"}, "Botnet rusa")]
        self.assertEqual(repetidos.unused(pairs, 1), pairs[1:])
        self.assertEqual(repetidos.unused(pairs, 2), [pairs[1], pairs[0]])  # si no alcanzan, al final los conocidos
        self.assertIn("Palantir adivinaba crímenes", repetidos.prompt())
        self.assertNotIn("molde", repetidos.prompt())
        g.save_option("repetidos", repetidos.VARIAR)
        self.assertIn("molde", repetidos.prompt())
        g.save_option("repetidos", repetidos.PERMITIR)
        self.assertEqual((repetidos.prompt(), repetidos.fresh([again]), repetidos.unused(pairs, 1)), ("", [again], pairs))
        g.save_option("repetidos", "otra cosa")
        self.assertEqual(repetidos.mode(), repetidos.EVITAR)

    def test_labels_come_from_closed_lists(self):
        self.with_keys()
        reels = [instagram.own_entry(self.reel(n, 10)) for n in (1, 2, 3)]
        tags = [{"n": 1, "grupo": " Seguridad ", "enfoque": "desmentido"}, {"n": 2, "grupo": "x", "enfoque": "inventado"},
                {"n": 3, "grupo": "seguridad", "enfoque": "herramienta o truco"}, {"n": 9, "grupo": "y", "enfoque": "desmentido"}]
        with mock.patch.object(requests, "post", return_value=reply(content=json.dumps({"reels": tags}))):
            found = analisis.label(reels)
        self.assertEqual(found, {"1": {"grupo": "seguridad", "enfoque": "desmentido"}, "3": {"grupo": "seguridad", "enfoque": "herramienta o truco"}})
        g.save_results(reels)
        analisis.apply(found)
        self.assertEqual([r["reel"] for r in analisis.unlabeled(g.load_results())], ["2"])

    HOOK = "Su tele lo espía en pijama"
    TALK = (HOOK + " [foto de una tele]. " + "Los pillaron vendiendo lo que usted ve sin avisar ni mierda [foto de una sala]. " * 11
            + "¿Usted la apagaría, sí o no? [sin imagen]")

    def script(self, **more):
        return {"ganchos": [self.HOOK, "Otro"], "titulo": "Su tele lo espía", "guion": self.TALK.replace("mierda", "nada").replace("nada", "mierda", 2),
                "tono": "Humor", "enfoque": "desmentido", "pie": "Nadie leyó el contrato. 📺\n\n#tele #privacidad #vizio", **more}

    def test_script_rules(self):
        def problems(material="", **more):
            return " | ".join(guionista.review(guionista.parse_script(json.dumps(self.script(**more))), material))

        self.assertEqual(problems(), "")
        text = self.script()["guion"]
        for change, expected in (({"guion": text + " Eran 11.500 teles."}, "cifras no están en el material, quítalas: 11500"),
                                 ({"guion": text.replace("mierda", "nada")}, "groserías"), ({"tono": "Ultra serio"}, "demasiadas groserías"),
                                 ({"tono": "Serio"}, "deja 1 como mucho"), ({"guion": text + " Un chavo lo hizo."}, "cambie «chavo»"),
                                 ({"tono": "Ultra serio", "guion": text + " Ya [gif de reacción: alguien triste]."}, "gifs de reacción"),
                                 ({"guion": text + " Cabe destacar eso."}, "«Cabe destacar»"), ({"guion": "Hola. " + text}, "empezar por el gancho"),
                                 ({"guion": text * 2}, "palabras habladas"), ({"pie": "Comenta SÍ\n#a #b #c"}, "Instagram lo castiga"),
                                 ({"pie": "Nada"}, "0 hashtags"), ({"pie": self.HOOK + "\n#a #b #c"}, "repite el gancho")):
            self.assertIn(expected, problems(**change))
        self.assertEqual(problems("vendieron 11,500 teles", guion=text + " Eran 11.500 teles."), "")

    # ------------------------------------------------------------ aprendizaje

    def used(self, name, before, after):
        folder = aprendizaje.used_folder()
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.usado.json").write_text(json.dumps({"antes": before, "despues": after}), encoding="utf-8")

    def test_learns_from_what_the_user_changes_in_deilafe(self):
        self.with_keys()
        before = "Los pillaron [foto de una tele]. Fue en 2017. ¿Sí o no? Chao."
        self.used("Igual", before, before.replace("Fue en", "Fue, en"))  # solo una coma
        self.used("Otro", before, "Esto es un guion que no tiene absolutamente nada que ver con ese.")
        with mock.patch.object(requests, "post") as post:
            self.assertEqual(aprendizaje.learn_from_corrections(), 0)
            post.assert_not_called()

        def says(**rule):
            return reply(content=json.dumps({"reglas": [{"regla": "No cierres con «chao»", "igual_a": 0, "contradice": 0, **rule}]}))

        self.used("Tele", before, before.replace(" Chao.", " Piénselo."))
        with mock.patch.object(requests, "post", return_value=reply(503)):
            self.assertEqual(aprendizaje.learn_from_corrections(), 0)  # sin IA: queda pendiente
        with mock.patch.object(requests, "post", return_value=says()) as post:
            self.assertEqual(aprendizaje.learn_from_corrections(), 1)
            self.assertEqual(aprendizaje.learn_from_corrections(), 0)  # no lee dos veces lo mismo
            post.assert_called_once()
        self.assertIn("ANTES: Chao.\nDESPUÉS: Piénselo.", post.call_args.kwargs["json"]["messages"][0]["content"])
        self.used("Radio", before, before.replace(" Chao.", " Ojo."))
        with mock.patch.object(requests, "post", return_value=says(regla="Nada de chao", igual_a=1)):
            aprendizaje.learn_from_corrections()
        self.assertEqual([(r["regla"], r["veces"], r["fija"]) for r in aprendizaje.rules()], [("No cierres con «chao»", 2, False)])
        self.used("Casete", before, before.replace(" Chao.", " Chao pues."))
        with mock.patch.object(requests, "post", return_value=says(regla="Cierra con «chao pues»", contradice=1)):
            aprendizaje.learn_from_corrections()
        self.assertEqual([r["regla"] for r in aprendizaje.rules()], ["Cierra con «chao pues»"])

    def test_what_the_user_says_rules(self):
        self.with_keys()
        aprendizaje._merge([{"regla": "deducida", "igual_a": "", "contradice": ""}], "x")
        aprendizaje.add_rule("  sin   groserías ", "La tele")
        aprendizaje._merge([{"regla": "más groserías", "igual_a": "", "contradice": "sin groserías"}], "x")
        self.assertEqual([r["regla"] for r in aprendizaje.rules()], ["sin groserías", "deducida"])
        clean = guionista.parse_script(json.dumps(self.script(guion=self.script()["guion"].replace("mierda", "nada"))))
        self.assertEqual(guionista.review(clean, ""), [])  # ya no se le exigen
        aprendizaje.remove_rule("deducida")
        sent = []
        with mock.patch.object(requests, "post", side_effect=lambda url, json=None, **_: sent.append(str(json)) or (
                reply(content='{"sin_respaldo": []}') if "sin_respaldo" in str(json) else self.writer(pie="Nada"))):
            done = guionista.write("Las teles")
        self.assertTrue(any("ya te corrigió el usuario" in s and "- sin groserías" in s for s in sent))
        self.assertIn("El pie tiene 0 hashtags: deja de 3 a 5", done["fallos"])
        with self.assertRaises(g.GuionlisysError):
            aprendizaje.add_rule(" ")

    def test_repeated_faults_are_told_in_advance(self):
        scripts = [{"fallos": [f"El gancho tiene {n} palabras: máximo 10", "x: «algo»"][:1 + n % 2]} for n in (12, 13, 14, 15)] + [{}]
        self.assertEqual(aprendizaje.repeated(scripts), ["El gancho tiene palabras: máximo 10"])
        self.assertIn("Fallos que repites", aprendizaje.prompt(scripts))
        self.assertEqual(aprendizaje.prompt([]), "")

    def test_each_reel_says_which_part_failed(self):
        def reel(n, skip, seconds, shares):
            return self.reel(n, 1000, salto=skip, segundos=seconds, compartidos=shares, guardados=0)

        reels = [reel(n, 50 + n % 5, 10 + n % 3, 30 + n % 4) for n in range(20)]
        reels += [reel(90, 85, 3.2, 31), reel(91, 52, 3, 31), reel(92, 52, 11, 300)]
        found = instagram.diagnose(instagram.merge([], reels))
        self.assertEqual([instagram.verdict(found[r["reel"]]) for r in reels[-3:]], ["Falló el gancho.", "Falló la historia.", "Funcionó el tema."])
        self.assertEqual((instagram.diagnose([]), instagram.verdict(None)), ({}, ""))

    def test_only_one_strategy_at_a_time_and_scripts_alternate(self):
        self.assertTrue(all(len(p[2]) <= 300 for p in estrategias.PROPUESTAS))  # enteras en la libreta
        self.assertEqual(estrategias.assign([]), ("", ""))
        first, second = (p[0] for p in estrategias.PROPUESTAS[:2])
        estrategias.test(first)
        estrategias.test(second)
        self.assertEqual([r["nombre"] for r in estrategias.load() if r["estado"] == "prueba"], [second])
        marks = []
        for n in range(6):
            marks.append(estrategias.assign(g.load_results())[0])
            g.add_result(f"T{n}", f"G{n}", "Nadie leyó el contrato de su televisor Vizio" if n == 2 else "", marks[-1])
        self.assertEqual(marks, [f"con: {second}", f"con: {second}", f"sin: {second}"] * 2)
        kept = instagram.merge(g.load_results(), [self.reel(7, 100, "2999-01-01", "Nadie leyó el contrato de su televisor Vizio")])
        self.assertEqual([r["estrategia"] for r in kept if r["reel"]], [f"sin: {second}"])  # la marca sigue al publicarlo
        for wrong in ("  ", second):
            with self.assertRaises(g.GuionlisysError):
                estrategias.add(wrong)
        estrategias.add("Empezar siempre con una pregunta")
        estrategias.adopt("Empezar siempre con una pregunta")
        self.assertEqual([r["regla"] for r in aprendizaje.rules()], ["Empezar siempre con una pregunta"])
        self.assertEqual(estrategias.load()[-1]["estado"], "siempre")
        estrategias.remove("Empezar siempre con una pregunta")
        self.assertEqual(aprendizaje.rules(), [])
        estrategias.adopt(first)
        aprendizaje.remove_rule(aprendizaje.rules()[0]["regla"])
        self.assertNotIn("siempre", [r["estado"] for r in estrategias.load()])

    def test_strategies_are_judged_by_retention(self):
        plan = {"nombre": "X", "parte": "gancho"}

        def side(mark, skips, start, **more):
            return [g.new_result(f"{mark}{n}", estrategia=f"{mark}: X", **self.reel(start + n, 1000, **{"salto": v, "segundos": 10, **more})) for n, v in enumerate(skips)]

        dice = random.Random(2)
        usual = [g.new_result(f"u{n}", **self.reel(100 + n, 1000 + n, salto=dice.gauss(50, 9), segundos=dice.gauss(11, 3))) for n in range(40)]
        few = estrategias.outcome(usual + side("con", [30] * 4, 0) + side("sin", [60] * 8, 50), plan)
        self.assertEqual((few["faltan"], few["claro"], few["con"]["reels"], few["sin"]["reels"]), ({"con": 4}, False, 4, 8))
        good = estrategias.outcome(usual + side("con", [38, 41, 35, 44, 40, 39, 42, 41], 0) + side("sin", [55, 58, 52, 60], 50), plan)
        self.assertEqual((good["medida"], good["claro"], good["mejor"], round(good["con"]["valor"])), ("salto", True, True, 40))
        bad = estrategias.outcome(usual + side("sin", [38, 41, 35, 44], 0) + side("con", [55, 58, 52, 60, 54, 57, 53, 56], 50), plan)
        self.assertEqual((bad["claro"], bad["mejor"]), (True, False))
        # Ocho contra seis con poca diferencia: aunque sean muy parejos entre sí, se compara con lo que varían todos sus reels.
        near = estrategias.outcome(usual + side("con", [45] * 8, 0) + side("sin", [51] * 6, 50), plan)
        self.assertEqual((near["claro"], near["mejor"], near["fin"]), (False, True, False))
        self.assertGreater(near["harian"], 14)
        # El guion corto se juzga por cuánto lo ven, no por el gancho.
        story = estrategias.outcome(usual + side("con", [50] * 8, 0, segundos=18) + side("sin", [30] * 8, 50, segundos=9), {**plan, "parte": "historia"})
        self.assertEqual((story["medida"], story["claro"], story["mejor"], round(story["con"]["valor"])), ("segundos", True, True, 18))
        # Con dos días basta; los de hoy no cuentan todavía.
        for days, counted in ((0, 0), (1, 0), (2, 6), (5, 6)):
            day = f"{datetime.now() - timedelta(days=days):%Y-%m-%d}"
            self.assertEqual(estrategias.outcome([{**r, "fecha": day} for r in side("con", [40] * 6, 0)], plan)["con"]["reels"], counted, days)

    def ready_script(self, hook="Un casino perdió todo por una pecera", **more):
        text = hook + ". [foto de una pecera] El termómetro estaba en internet y por ahí entraron a robar la lista de apostadores. ¿Usted qué tiene conectado?"
        return {"fecha": "2026-01-01 10:00", "titulo": "La pecera", "gancho": hook, "guion": text, "pie": "Pie", "tono": "Serio", "enfoque": "", "otros_ganchos": ["Otro gancho"],
                "fuentes": [], "avisos": [], "respaldo": [], "palabras": 30, "segundos": 8, "modelo": "x", "fallos": ["Tiene 9 palabras"], "estrategia": "", **more}

    def test_trial_reel_is_uploaded_once_and_only_to_meta(self):
        g.ENV_FILE.write_text("INSTAGRAM_TOKEN=secreto\n".replace("INSTAGRAM_TOKEN", g.INSTAGRAM), encoding="utf-8")
        g.DATA.mkdir()
        instagram.note(cuenta="77")
        video, sent = self.dir / "v.mp4", []
        video.write_bytes(b"video de mentira")
        address = "https://rupload.facebook.com/ig-api-upload/v27.0/55"

        def answer(body, status=200):
            r = mock.Mock(status_code=status)
            r.json.return_value = body
            return r

        def post(url, data=None, headers=None, timeout=0):
            sent.append((url, data if isinstance(data, dict) else data.read(), headers))
            return answer({"success": True} if "rupload" in url else {"id": "900"} if "publish" in url else {"id": "55", "uri": address})

        states = iter(["IN_PROGRESS", "FINISHED"])

        def get(url, params=None, timeout=0, headers=None):
            return answer({"status_code": next(states)} if url.endswith("/55") else {"permalink": "https://www.instagram.com/reel/x/"})

        with mock.patch.object(requests, "post", side_effect=post), mock.patch.object(requests, "get", side_effect=get), mock.patch.object(pruebas.time, "sleep"):
            done = pruebas.publish(self.ready_script(), video)
            self.assertEqual((done["reel"], done["enlace"], done["abierto"]), ("900", "https://www.instagram.com/reel/x/", False))
            self.assertEqual([u.rpartition("/")[2] for u, *_ in sent], ["media", "55", "media_publish"])
            self.assertEqual((sent[0][1]["media_type"], json.loads(sent[0][1]["trial_params"]), sent[0][1]["caption"]), ("REELS", {"graduation_strategy": "MANUAL"}, "Pie"))
            self.assertEqual((sent[1][1], sent[1][2]["file_size"], sent[1][2]["Authorization"]), (b"video de mentira", "16", "OAuth secreto"))
            self.assertNotIn("secreto", pruebas.trials_file().read_text(encoding="utf-8"))
            for again in (self.ready_script(), self.ready_script("Otro gancho distinto")):  # ni el mismo guion ni el mismo video
                with self.assertRaises(g.GuionlisysError):
                    pruebas.publish(again, video)
            self.assertEqual(len(sent), 3)
            address = "https://malo.example/ig-api-upload/55"
            video.write_bytes(b"otro video")
            with self.assertRaisesRegex(g.GuionlisysError, "dirección"):
                pruebas.publish(self.ready_script("Otro gancho distinto"), video)
            self.assertEqual(len(sent), 4)  # el token no salió hacia allá
        denied = answer({"error": {"code": 10, "message": "no permission"}}, 400)
        with mock.patch.object(requests, "post", return_value=denied), self.assertRaisesRegex(g.GuionlisysError, "instagram_content_publish"):
            pruebas.publish(self.ready_script("Otro gancho distinto"), video)
        with mock.patch.object(requests, "post", side_effect=requests.ConnectionError) as cut, self.assertRaisesRegex(g.GuionlisysError, "Mira en tu cuenta"):
            pruebas.publish(self.ready_script("Otro gancho distinto"), video)
        self.assertEqual(cut.call_count, 1)  # repetirlo podría publicarlo dos veces
        with self.assertRaisesRegex(g.GuionlisysError, "mp4"):
            pruebas.check_file(self.dir / "v.avi")

    def trial(self, reel, mark, pair, skip, hours=30, views=900, **more):
        return {"reel": reel, "gancho": f"Gancho {reel}", "titulo": "T", "estrategia": f"{mark}: X", "pareja": pair, "enlace": "", "huella": reel, "abierto": False,
                "subido": (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(), "datos": {"vistas": views, "salto": skip}, **more}

    def test_trial_reels_stay_out_of_the_statistics(self):
        g.write_json(pruebas.trials_file(), [self.trial("1", "con", "p", 40), self.trial("2", "sin", "p", 50), self.trial("3", "sin", "", 50, hours=900), self.trial("5", "con", "", 44, hours=80),
                                             self.trial("6", "con", "", 44, hours=80, views=90)])
        pruebas.opened("2")  # ya lo compartió con todos: es un reel más
        listed = [{"reel": n} for n in "123456"]
        with mock.patch.object(instagram, "call", return_value={"permalink": "https://x"}), \
                mock.patch.object(instagram, "insights", return_value={"vistas": 1200, "salto": 38}) as read:
            self.assertEqual([r["reel"] for r in pruebas.refresh("t", listed)], ["2", "4"])
            self.assertEqual([c.args[0] for c in read.call_args_list], ["1", "6"])  # ni el que ya ven todos, ni los viejos, ni el que ya tiene lo que hacía falta
        kept = {t["reel"]: t for t in pruebas.load()}
        self.assertEqual((kept["1"]["datos"]["salto"], kept["2"]["datos"]["salto"], kept["2"]["abierto"]), (38, 50, True))

    def test_pairs_compare_the_same_story(self):
        plan = {"nombre": "X", "parte": "gancho"}

        def twins(gaps, **more):
            g.write_json(pruebas.trials_file(), [t for n, gap in enumerate(gaps) for t in (self.trial(f"a{n}", "con", f"p{n}", 45 + n + gap, **more), self.trial(f"b{n}", "sin", f"p{n}", 45 + n))])
            return estrategias.verdict([], plan)

        good = twins([-15, -12, -18, -14, -16])
        self.assertEqual((good["por"], good["claro"], good["mejor"]), ("parejas", True, True))
        self.assertEqual(twins([15, 12, 18, 14, 16])["mejor"], False)
        self.assertFalse(twins([-5, 4, -6, 3, 2])["claro"])
        for few in (twins([-20, -20, -20]), twins([-20] * 6, hours=5), twins([-20] * 6, views=50)):  # pocas, muy nuevas o casi sin vistas
            self.assertEqual((few["claro"], few["por"]), (False, "reels"))

    def test_best_hours_come_from_the_followers(self):
        g.DATA.mkdir()
        instagram.note(cuenta="77")
        end = "2026-12-23T08:00:00+0000"  # medianoche en el Pacífico
        local = lambda hour: (datetime(2026, 12, 23, 8 + hour, tzinfo=timezone.utc)).astimezone().hour
        value = {str(h): 1000 if h in (3, 11) else 400 + h for h in range(24)}
        answer = {"data": [{"values": [{"end_time": end, "value": value}, {"end_time": end, "value": {}}]}]}
        reel = {"reel": "1", "hora": "2026-12-20T18:00:00+0000"}
        with mock.patch.object(instagram, "call", return_value=answer) as asked:
            horas.remember("t", [reel])
            horas.remember("t", [reel])
            self.assertEqual(asked.call_count, 1)  # una vez al día
        people = horas.load()["conectados"]
        self.assertEqual((people[local(3)], people[local(11)], sorted(horas.best(people))), (1000, 1000, sorted((local(3), local(11)))))
        self.assertEqual([horas.clock(h) for h in (0, 1, 12, 13, 20)], ["12 am", "1 am", "12 pm", "1 pm", "8 pm"])
        self.assertEqual(horas.busy([100 if 11 <= h <= 22 else 50 for h in range(24)]), (11, 22))
        g.write_json(horas.hours_file(), {**horas.load(), "leido": ""})
        with mock.patch.object(instagram, "call", side_effect=instagram.ApiError(100, "menos de 100 seguidores")):
            horas.remember("t", [{"reel": "2", "hora": "2026-12-21T18:00:00+0000"}])  # no tumba la lectura ni borra lo que había
        self.assertEqual((horas.load()["conectados"], sorted(horas.load()["publicados"])), (people, ["1", "2"]))
        # La hora solo se nombra si de verdad se nota.
        def posted(hour, views, start):
            day = datetime(2026, 11, 1, hour).astimezone()
            return [(g.new_result(f"h{start + n}", **self.reel(start + n, views + 10 * n)), (day + timedelta(days=n)).strftime("%Y-%m-%dT%H:%M:%S%z")) for n in range(10)]

        for late, said in ((1000, "no se ha notado"), (9000, "de 6 a 9 pm rinden")):
            rows = posted(13, 1000, 0) + posted(19, late, 50)
            g.write_json(horas.hours_file(), {"publicados": {r["reel"]: when for r, when in rows}})
            self.assertIn(said, horas.noticed([r for r, _ in rows])[0])

    def test_queue_moves_on_by_itself(self):
        g.DATA.mkdir()
        first, second, third = (p[0] for p in estrategias.PROPUESTAS[:3])
        state = lambda: {r["nombre"]: r["estado"] for r in estrategias.load() if r["estado"] != "idea"}
        for name in (second, first, third):
            estrategias.queue(name)
        self.assertEqual([(r["nombre"], r["estado"]) for r in estrategias.load()][:3], [(second, "prueba"), (first, "fila"), (third, "fila")])
        self.assertEqual(estrategias.decide([]), "")
        verdict = lambda **found: mock.patch.object(estrategias, "verdict", return_value={"claro": False, "mejor": None, "fin": False, **found})
        with verdict(claro=True, mejor=True):
            self.assertIn(f"Ahora se prueba «{first}»", estrategias.decide([]))
        self.assertEqual(state(), {first: "prueba", third: "fila", second: "siempre"})
        self.assertEqual(len(aprendizaje.rules()), 1)
        with verdict(fin=True):
            self.assertIn("no se notó", estrategias.decide([]))
        with verdict(claro=True, mejor=False):
            self.assertIn("Ya no quedan", estrategias.decide([]))
        self.assertEqual(state(), {second: "siempre"})
        self.assertEqual({r["nota"] for r in estrategias.load() if r["nota"]}, {"funcionó", "no se notó", "no funcionó"})
        estrategias.test(first)  # puesta a mano y sin nadie esperando: no se decide sola
        with verdict(claro=True, mejor=True):
            self.assertEqual(estrategias.decide([]), "")
        estrategias.queue(third)
        estrategias.test(first, False)
        self.assertEqual(state(), {third: "prueba", second: "siempre"})

    def test_version_b_only_changes_the_hook(self):
        self.with_keys()
        name = estrategias.PROPUESTAS[0][0]
        base = self.ready_script(estrategia=f"sin: {name}")
        guionista.save([base])
        g.add_result(base["titulo"], base["gancho"], base["pie"], base["estrategia"])
        hooks = {"ganchos": [base["gancho"], "Le robaron 900 millones a un casino", "¿Sabías que un termómetro robó un casino?", "Un termómetro vació un casino"]}
        with mock.patch.object(requests, "post", return_value=reply(content=json.dumps(hooks))) as post:
            done = guionista.twin(base)
        self.assertEqual(done["gancho"], "Un termómetro vació un casino")  # ni el mismo, ni cifras nuevas, ni frases de robot
        self.assertEqual(done["guion"].partition("]")[2], base["guion"].partition("]")[2])
        self.assertEqual((done["estrategia"], done["titulo"], done["version"]), (f"con: {name}", "La pecera (B)", "B"))
        self.assertIn(estrategias.PROPUESTAS[0][2], json.dumps(post.call_args.kwargs["json"], ensure_ascii=False))
        kept = guionista.load()
        self.assertEqual([s["gancho"] for s in kept], [done["gancho"], base["gancho"]])
        self.assertEqual({k: v for k, v in kept[1].items() if k != "pareja"}, base)  # el original no se toca
        self.assertEqual(kept[0]["pareja"], kept[1]["pareja"])
        self.assertEqual({r["estrategia"] for r in g.load_results()}, {f"con: {name}", f"sin: {name}"})
        self.assertEqual(aprendizaje.repeated([done] * 15 + [base] * 3), aprendizaje.repeated([base] * 3))  # no cambia lo que lee la IA
        with self.assertRaises(g.GuionlisysError):
            guionista.twin(kept[1])
        self.assertEqual(guionista.with_hook({**base, "guion": base["gancho"] + " [foto]. Sigue."}, "¿Y su pecera?")["guion"], "¿Y su pecera? [foto] Sigue.")
        # Al publicar las dos, cada una encuentra su reel aunque digan casi lo mismo.
        reels = [instagram.own_entry(self.reel(n, 100, "2999-01-01", f"Algo {n}")) for n in (1, 2)]
        g.save_results(reels + g.load_results())
        g.write_json(oido.heard_file(), {"1": guionista.without_clues(done["guion"]), "2": guionista.without_clues(base["guion"])})
        oido.match()
        self.assertEqual({r["reel"]: r["gancho"] for r in g.load_results() if r["reel"]}, {"1": done["gancho"], "2": base["gancho"]})

    def test_looking_after_every_reel_does_not_invent_winners(self):
        dice, wrong, found = random.Random(5), 0, 0
        usual = [g.new_result(f"u{n}", **self.reel(100 + n, 1000, salto=dice.gauss(50, 9))) for n in range(50)]
        for effect in (0, -12):
            for _ in range(40):
                reels = [g.new_result(f"{n}", estrategia=f"{'con' if n % 2 else 'sin'}: X", **self.reel(n, 1000, salto=dice.gauss(50 + effect * (n % 2), 9))) for n in range(40)]
                clear = any(estrategias.outcome(usual + reels[:size], {"nombre": "X", "parte": ""})["claro"] for size in range(12, 41, 2))
                wrong, found = wrong + (clear and not effect), found + bool(clear and effect)
        self.assertLessEqual(wrong, 6)
        self.assertGreaterEqual(found, 34)

    def test_progress_compares_the_last_reels(self):
        days = [f"2026-01-{n + 1:02}" for n in range(20)]
        reels = [g.new_result(f"r{n}", **self.reel(n, 1000 if n < 10 else 2000, fecha=day)) for n, day in enumerate(days)]
        found = estrategias.progress(reels)
        self.assertEqual((found["ahora"]["vistas"], found["antes"]["vistas"], found["falla"]), (2000, 1000, ""))
        self.assertIsNone(estrategias.progress(reels[:19]))

    def test_strategy_reaches_the_script(self):
        self.with_keys()
        estrategias.test("Guion corto")
        sent = []
        with mock.patch.object(requests, "post", side_effect=lambda url, json=None, **_: sent.append(str(json)) or (
                reply(content='{"sin_respaldo": []}') if "sin_respaldo" in str(json) else self.writer())):
            done = guionista.write("Las teles")
            self.assertTrue(any("Entre 120 y 135 palabras habladas" in s for s in sent))
            g.add_result(done["titulo"], done["gancho"], done["pie"], done["estrategia"])
            g.add_result("Otro", "Otro gancho", "", done["estrategia"])  # dos con ella: toca uno sin ella
            sent.clear()
            self.assertEqual((done["estrategia"], guionista.write("Otra")["estrategia"]), ("con: Guion corto", "sin: Guion corto"))
            self.assertFalse(any("Se está probando" in s for s in sent))

    def test_reel_is_recognized_by_what_it_says(self):
        self.with_keys()
        talk = "Ticketmaster hackeó [foto de un hacker] a la competencia usando claves robadas por un antiguo empleado durante varios meses seguidos"
        guionista.save([{"titulo": "Ticket", "gancho": "Ticketmaster hackeó", "guion": talk}, {"titulo": "Tele", "gancho": "Su tele", "guion": "Su televisor vendía todo lo que usted miraba"}])
        for hook in ("Ticketmaster hackeó", "Su tele"):
            g.add_result(f"R {hook}", hook, "", f"con: {hook}")
        said = {"https://v/1": "Tiquetmaster jaqueó a la competencia usando claves robadas por un antiguo empleado durante varios meses", "https://v/2": "Hoy cociné arroz con pollo para toda la familia"}

        def reel(n, fecha="2999-01-01"):
            return {**self.reel(n, 100, fecha, f"Otro pie {n}"), "video": f"https://v/{n}"}

        def hear(url, headers, files, timeout):
            self.assertEqual((url, files["language"]), (oido.URL, (None, "es")))
            r = mock.Mock(status_code=200)
            r.json.return_value = {"text": said[files["url"][1]]}
            return r

        reels = [reel(1), reel(2), reel(3, "2020-01-01")]  # el tercero es anterior a los guiones: ni se oye
        with mock.patch.object(requests, "post", side_effect=hear) as post:
            oido.listen(reels)
            self.assertEqual(oido.store(reels), ["R Ticketmaster hackeó"])
            oido.listen(reels)
            self.assertEqual(post.call_count, 2)  # cada reel se oye una vez
        results = g.load_results()
        self.assertEqual([(r["reel"], r["estrategia"]) for r in results if r["reel"] and r["gancho"]], [("1", "con: Ticketmaster hackeó")])
        self.assertEqual(len(results), 4)
        self.assertNotIn("https://v/", g.RESULTADOS.read_text(encoding="utf-8"))
        item = next(r for r in results if r["reel"] == "1")
        instagram.unlink(results, item)  # el usuario dice que no era ese
        g.save_results(results)
        oido.forget("1")
        self.assertEqual(oido.store(reels), [])

    def test_when_to_read_instagram(self):
        def ago(**time):
            return (datetime.now() - timedelta(**time)).isoformat()

        self.assertEqual(instagram.due(), "")  # sin token
        g.save_keys({g.INSTAGRAM: "t"})
        self.assertEqual(instagram.due(), "todo")
        for marks, expected in (({"actualizado": ago(minutes=5)}, ""), ({"actualizado": ago(minutes=20)}, "nuevos"), ({"rapido": ago(minutes=5)}, ""),
                                ({"actualizado": ago(hours=13)}, "todo"), ({"bloqueado": ago(hours=1)}, ""), ({"bloqueado": ago(hours=4)}, "todo"),
                                ({"bloqueado": "", "version": "0.1", "actualizado": ago(minutes=1)}, "todo")):
            instagram.note(**{"version": g.__version__, **marks})
            self.assertEqual(instagram.due(), expected, marks)
        instagram.store([], only_new=True)
        self.assertEqual((instagram.stamp()["bloqueado"], instagram.stamp()["version"]), ("", "0.1"))

    def test_live_reels_are_read_in_words_and_against_the_same_age(self):
        now = datetime.now(timezone.utc)
        old = [self.reel(n, 1000, salto=50, segundos=10, compartidos=10, guardados=20) for n in range(10)]
        hot = {**self.reel(50, 3000, fecha=f"{now:%Y-%m-%d}", salto=20, segundos=20, compartidos=50, guardados=250), "hora": f"{now - timedelta(hours=10):%Y-%m-%dT%H:%M:%S}+0000"}
        instagram.store(old + [hot])
        self.assertEqual(instagram.curves()["50"]["puntos"], [[10.0, 3000]])
        curves = {str(n): {"publicado": "x", "puntos": [[9, 900], [11, 1100]]} for n in range(5)}
        curves["50"] = {"publicado": "y", "puntos": [[9, 2500], [10, 3000]]}
        g.write_json(instagram.curves_file(), curves)
        row, = instagram.live(g.load_results())
        self.assertEqual((row["vistas"], row["hora"], row["ritmo"]), (3000, 500, 3))
        self.assertEqual([(line.split(":")[0], color) for line, color in row["lectura"]],
                         [("Buen gancho", "ok"), ("La historia engancha", "ok"), ("Lo guardan y comparten mucho", "ok")])
        self.assertIsNone(instagram.views_at([[1, 10], [20, 100]], 8))  # lecturas demasiado lejanas para saberlo

    def test_patterns_are_checked_with_all_the_reels(self):
        self.with_keys()
        results = instagram.merge([], [self.reel(f"1{n:02}", 4000 if n < 8 else 1000, pie=f"Reel {n:02} de prueba", salto=30 if n < 8 else 60) for n in range(20)])
        order = sorted(results, key=lambda r: r["reel"][::-1])
        good = [n for n, r in enumerate(order, 1) if int(r["reel"]) < 108]
        pattern = {"patron": "Acusa", "prueba": "¿Acusa?", "regla": "Acusa de frente"}
        answers = [reply(content=json.dumps({"patrones": [pattern, {**pattern, "patron": "Mentira"}, {**pattern, "patron": "Raro"}]})),
                   reply(content=json.dumps({"P1": good, "P2": [n for n in range(1, 21) if n not in good], "P3": [1]}))]
        self.assertTrue(patrones.due(results))
        with mock.patch.object(requests, "post", side_effect=answers) as post:
            found = patrones.find(results)["patrones"]
        self.assertEqual([(p["patron"], p["claro"], p["si"], p["no"]) for p in found], [("Acusa", True, 8, 12)])  # los que no se sostienen, fuera
        self.assertNotIn("lo normal", post.call_args.kwargs["json"]["messages"][0]["content"])  # al marcar no ve los números
        self.assertFalse(patrones.due(results))
        self.assertIn("- Acusa de frente (los que lo hacen rinden", g.system_prompt())
        patrones.patterns_file().write_text("{", encoding="utf-8")
        self.assertEqual(patrones.prompt(), "")
        with self.assertRaisesRegex(g.GuionlisysError, "Hacen falta 16"):
            patrones.find(results[:5])

    def test_reel_that_cannot_be_heard(self):
        for status, kept in ((429, None), (500, None), (400, ""), (413, "")):
            with mock.patch.object(requests, "post", return_value=mock.Mock(status_code=status)):
                self.assertEqual(oido.transcribe("https://v", "k"), kept)
        with mock.patch.object(requests, "post", side_effect=requests.ConnectionError):
            self.assertIsNone(oido.transcribe("https://v", "k"))
        with mock.patch.object(requests, "post") as post:
            oido.listen([])  # sin clave ni guiones pendientes
            post.assert_not_called()

    def test_prized_ideas_stay_and_teach(self):
        idea, other = {**IDEA, "enlace": "https://x", "fuente": "F"}, {**IDEA, "titulo": "Otra", "gancho": "Otro gancho"}
        batch = {"tipo": "imagen", "texto": "nota", "ruta": "C:/x.png", "ideas": [other, idea]}
        self.assertNotIn("premió", g.system_prompt())
        premiadas.award(batch, idea)
        premiadas.award(batch, other)
        premiadas.award(batch, idea)  # dos veces no la repite
        rows = premiadas.load()
        self.assertEqual([r["ideas"][0]["titulo"] for r in rows], ["La pecera", "Otra"])
        self.assertIn("imagen adjunta", g.idea_card(rows[0], 1))  # el guion sabe de dónde salió
        premiadas.unpin(idea)
        self.assertEqual([r["anclada"] for r in premiadas.load()], [False, True])
        self.assertIn("- La pecera | gancho: Hackearon un casino por la pecera", g.system_prompt())  # sigue enseñando
        premiadas.remove(idea)
        self.assertNotIn("La pecera |", g.system_prompt())
        premiadas.prized_file().write_text("[{", encoding="utf-8")
        with self.assertRaises(g.GuionlisysError):
            premiadas.load()

    def test_brand_is_never_part_of_the_joke(self):
        text = "Pagaron 11.500 dólares. ¿Sí o no? Y si lo van a extorsionar en internet, que sea con Inti Net [logo de Inti Net]. Link en bio. Mándeselo a... [sin imagen]"
        for tone, count in (("Humor", 4), ("Serio", 4), ("Ultra serio", 1)):
            allowed = guionista.signatures(tone)
            self.assertEqual(len(allowed), count)
            signed = guionista.sign(text, tone)
            self.assertIn(signed, [f"Pagaron 11.500 dólares. ¿Sí o no? {s} [logo de Inti Net]. Mándeselo a... [sin imagen]" for s in allowed])
            self.assertEqual(guionista.sign(signed, tone), signed)  # la que ya está aprobada no se toca
        self.assertEqual(guionista.sign("Hola [logo de Inti Net]. Chao", "Humor"), "Hola [logo de Inti Net]. Chao")
        g.HOME.joinpath("guion.md").write_text("## Firma de la marca\n\n- Mi firma: Inti Net.\n", encoding="utf-8")
        self.assertIn("? Mi firma: Inti Net [logo", guionista.sign(text, "Humor"))

    def test_chosen_tone_wins(self):
        self.assertEqual(guionista.parse_script(json.dumps(self.script()), "Serio")["tono"], "Serio")
        self.with_keys()
        sent = []
        with mock.patch.object(requests, "post", side_effect=lambda url, json=None, **_: sent.append(str(json)) or (
                reply(content='{"sin_respaldo": []}') if "sin_respaldo" in str(json) else self.writer())):
            self.assertEqual(guionista.write("Las teles", tone="Ultra serio")["tono"], "Ultra serio")
        self.assertTrue(any("El tono ya está elegido: Ultra serio" in s for s in sent))

    def test_script_is_researched_fixed_and_saved_with_its_backing(self):
        self.with_keys()
        g.save_results(self.many())
        page = {"type": "browser.open", "output": "L0: \nL1: URL: https://ftc.gov/x\nL2: 11500 teles"}
        sent, fixes = [], []

        def ai(url, json=None, **_):  # tres escritores a la vez: uno falla, otro incumple dos reglas y otro una
            asked = json["messages"][-1]["content"]
            if "tools" in json:
                return self.researcher("Vendían datos【1†L2】.", [page])
            if "sin_respaldo" in asked:
                return reply(content='{"sin_respaldo": []}')
            if asked.startswith("Corrige"):
                fixes.append(asked)
                return self.writer()
            sent.append(json["messages"])
            return {"gemini-3.1-flash-lite": self.writer(pie="Nada", ganchos=["Hola a todos"]), "qwen/qwen3.8-27b": self.writer(pie="Nada"),
                    }.get(json["model"], reply(503))

        with mock.patch.object(requests, "post", side_effect=ai), mock.patch.object(cazador, "get", side_effect=OSError):
            done = guionista.write("Las teles", "https://a.com/1")
        self.assertIn("0 hashtags", fixes[0])
        self.assertNotIn("empezar por el gancho", fixes[0])  # partió del que tenía menos fallos
        self.assertEqual((done["avisos"], done["fuentes"], done["gancho"]), ([], ["https://ftc.gov/x"], self.HOOK))
        self.assertEqual(done["otros_ganchos"], ["Hola a todos", "Otro"])  # también los de las versiones descartadas
        self.assertIn("0 de tus 15 reels de «desmentido»", done["respaldo"][0])
        self.assertEqual(guionista.load(), [done])
        self.assertIn("Vendían datos.", sent[0][1]["content"])
        self.assertIn("Meta del gancho", sent[0][0]["content"])

    def test_script_without_sources_says_so_and_survives_busy_writers(self):
        self.with_keys()

        def ai(url, json=None, **_):
            if "tools" in json:
                return self.researcher("Me acuerdo de que sí", [])  # contestó sin abrir ninguna página
            if "sin_respaldo" in json["messages"][-1]["content"]:
                return reply(content='{"sin_respaldo": ["Los pillaron", "Con Inti Net no", "¿Cierto?"]}')
            self.assertNotIn("Me acuerdo", json["messages"][1]["content"])
            return self.writer() if json["model"] == "gemini-3.5-flash" else reply(503)

        with mock.patch.object(requests, "post", side_effect=ai):
            done = guionista.write("Las teles")
        self.assertIn("ninguna fuente", done["avisos"][0])
        self.assertEqual(done["avisos"][1], "No lo encontré en las fuentes: «Los pillaron»")
        self.assertIn("gemini-3.5-flash", done["modelo"])

    @staticmethod
    def researcher(text, tools):
        answer = mock.Mock(status_code=200)
        answer.json.return_value = {"choices": [{"message": {"content": text, "executed_tools": tools}}]}
        return answer

    def writer(self, **more):
        return reply(content=json.dumps(self.script(**more)))

    def test_changing_the_hook_keeps_the_rest(self):
        script = {"titulo": "T", "gancho": "Su tele lo espía.", "otros_ganchos": ["¿Quién mira su tele?", "Lo venden"], "palabras": 1, "segundos": 1,
                  "guion": "Su tele lo espía [foto de una tele]. Ni mierda."}
        g.add_result("T", "Su tele lo espía.")
        for hook, start in (("Lo venden", "Lo venden [foto"), ("¿Quién mira su tele?", "¿Quién mira su tele? [foto"), ("Su tele lo espía.", "Su tele lo espía [foto")):
            guionista.save([script])
            guionista.use_hook(script, hook) if hook != script["gancho"] else None
            script = guionista.load()[0]
            self.assertTrue(script["guion"].startswith(start), script["guion"])
            self.assertEqual((script["gancho"], g.load_results()[0]["gancho"], len(set(script["otros_ganchos"]))), (hook, hook, 2))
        self.assertEqual(script["guion"], "Su tele lo espía [foto de una tele]. Ni mierda.")  # ir y volver lo deja igual
        plain = {**script, "guion": "Su tele lo espía. Ni mierda."}
        guionista.save([plain])
        guionista.use_hook(plain, "Lo venden")
        self.assertEqual((guionista.load()[0]["guion"], guionista.load()[0]["palabras"]), ("Lo venden. Ni mierda.", 4))

    def test_script_goes_to_deilafe(self):
        with mock.patch.object(guionista, "find_deilafe", return_value="x.lnk"), mock.patch.object(guionista.os, "startfile", create=True) as start:
            guionista.open_deilafe({"titulo": '¿Su "tele" lo espía? ../..', "guion": "Hola ñ", "tono": "Ultra serio"})
        args = start.call_args.kwargs["arguments"]
        path = Path(args.split('"')[1])
        self.assertEqual((path.name, path.parent, path.read_text(encoding="utf-8")), ("Su tele lo espía.txt", g.DATA / "deilafe", "Hola ñ"))
        self.assertTrue(args.endswith('"--tono=Ultra serio"'))
        with mock.patch.object(guionista, "find_deilafe", return_value=""), self.assertRaisesRegex(g.GuionlisysError, "No encuentro deiLafe"):
            guionista.open_deilafe({"titulo": "x", "guion": "x", "tono": "Humor"})

    def test_published_reel_is_recognized_by_the_script_caption(self):
        g.add_result("Tele", "Su tele lo espía", "Nadie leyó el contrato de su televisor Vizio. Vendían el historial minuto a minuto.")
        reel = {**self.reel(5, 100, fecha="2999-01-01", pie="Nadie leyó el contrato"), "tema": "Nadie leyó el contrato de su televisor Vizio. Vendían"}
        self.assertEqual([r["gancho"] for r in instagram.merge(g.load_results(), [reel])], ["Su tele lo espía"])

    def test_instagram_token_is_not_an_ai_key(self):
        g.save_keys({g.INSTAGRAM: "t"})
        self.assertEqual((g.load_keys(), g.instagram_token()), ({}, "t"))

    def test_waits_for_the_minute_limit(self):
        g.ENV_FILE.write_text("GROQ_API_KEY=b\n", encoding="utf-8")
        busy = reply(429, headers={"retry-after": "7"})
        with mock.patch.object(requests, "post", side_effect=[busy, busy, reply(content=GOOD)]), \
                mock.patch.object(g.time, "sleep") as sleep:
            self.assertEqual(g.ask_ideas(g.text_entry("hola")), [IDEA])
        sleep.assert_called_once_with(8)
        with mock.patch.object(requests, "post", return_value=reply(429, headers={"retry-after": "3600"})) as post:
            with self.assertRaises(g.GuionlisysError):
                g.ask_ideas(g.text_entry("hola"))
            self.assertEqual(post.call_count, 2)  # los dos modelos de Groq, sin segunda vuelta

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
        ideas, _ = self.hunt([{"elegidos": [1, 2, 3]}, *[{"ideas": [{**IDEA, "fuente": 2}]}] * 2],
                             {f"https://a.com/{n}": page for n in (1, 2, 3)})
        self.assertEqual([i["enlace"] for i in ideas], ["https://a.com/2"])

    def test_invented_twist_is_flagged(self):
        self.assertIn("giro", cazador.unsupported(IDEA, "esto nunca lo dijo el articulo", "otra cosa distinta"))
        quote = "stole about $6.3 billion in crypto"
        self.assertEqual(cazador.unsupported({**IDEA, "gancho": "Se robaron 6.300 millones"}, quote, f"They {quote}."), "")
        self.assertIn("6400", cazador.unsupported({**IDEA, "gancho": "Se robaron 6.400 millones"}, quote, f"They {quote}."))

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
        with mock.patch.object(cazador, "from_hn", side_effect=OSError), mock.patch.object(cazador, "from_wiki", side_effect=ValueError), \
                mock.patch.object(cazador, "from_github", side_effect=KeyError), \
                mock.patch.object(cazador, "get", side_effect=OSError), mock.patch.object(cazador, "from_feed", return_value=[{**item, "enlace": f"https://a.com/{n}"} for n in (1, 2, 2)]):
            self.assertEqual([i["enlace"] for i in cazador.headlines()], ["https://a.com/2"])

    def test_wikipedia_and_github_as_sources(self):
        def get(url, params=None):
            if url == cazador.GITHUB:
                return json.dumps({"items": [{"name": n, "description": d, "html_url": f"https://github.com/a/{n}", "stargazers_count": 9, "full_name": f"a/{n}"}
                                             for n, d in (("keys", "Print a key from a photo"), ("awesome-x", "list"), ("z", None), ("cn", "数字隐私"))]}).encode()
            if "raw.githubusercontent" in url:
                return b"# Keys\n<img src=x>![a](b)```code```" + b"Turns a [photo](http://x) into a key. " * 10
            if params.get("list"):
                return json.dumps({"query": {"categorymembers": [{"title": "List of scandals"}, {"title": "Banana Massacre"}]}}).encode()
            if params.get("titles") == "No existe":
                return json.dumps({"query": {"pages": {"-1": {"title": "No existe"}}}}).encode()
            text = "Intro del caso. " * 10 + "\n== X ==\n" + "Relleno aburrido sin nada. " * 60 + "\n" + "The boycott started when infants died in 1974. " * 8
            return json.dumps({"query": {"pages": {"7": {"title": "Caso", "fullurl": "https://en.wikipedia.org/wiki/Caso", "extract": text}}}}).encode()

        with mock.patch.object(cazador, "get", get):
            self.assertEqual([i["titulo"] for i in cazador.from_github("q")], ["keys: Print a key from a photo"])
            repo = cazador.read(cazador.from_github("q")[0])
            self.assertIn("Turns a photo into a key", repo)
            self.assertNotIn("code", repo)
            self.assertEqual([i["enlace"] for i in cazador.from_wiki("c")], ["https://en.wikipedia.org/wiki/Banana_Massacre"])
            item = {**cazador.wiki_item("No existe"), "busca": "infants boycott"}  # la IA se equivocó de título: se busca
            text = cazador.read(item)
            self.assertEqual((item["enlace"], item["titulo"]), ("https://en.wikipedia.org/wiki/Caso", "Caso"))
            self.assertTrue(text.startswith("Intro del caso."))
            self.assertIn("infants died in 1974", text)
            self.assertLessEqual(len(text), cazador.ARTICULO + 10)

    def test_hunt_mixes_veins_with_cases_the_ai_knows(self):
        items = [{"titulo": f"T{n}", "enlace": f"https://a.com/{n}", "fecha": "", "hn": "", "texto": "x " * 300, "veta": v} for n, v in enumerate(cazador.VETAS)]
        answer = json.dumps({"elegidos": [1, 4], "propuestos": [{"veta": "Teorías", "articulo": "Danny Casolaro", "busca": "octopus"},
                                                                {"veta": "Repos", "articulo": "inventado"}, "basura"]})
        self.with_keys()
        with mock.patch.object(requests, "post", return_value=reply(content=answer)) as post:
            chosen = cazador.choose(items, 5, lambda _s: None)
            self.assertEqual([i["enlace"] for i in chosen], ["https://a.com/0", "https://en.wikipedia.org/wiki/Danny_Casolaro", "https://a.com/3"])
            self.assertIn("[Repos · ] T2", post.call_args.kwargs["json"]["messages"][1]["content"])
        pairs = [({"veta": v}, v) for v in ("IA", "IA", "Repos")]
        self.assertEqual([p[1] for p in cazador.balanced(pairs, ("Repos", "IA"))], ["Repos", "IA", "IA"])

    def test_old_cases_are_the_exception(self):
        now = cazador.date.today().year
        old = [({**cazador.wiki_item(f"V{n}")}, f"In 19{n}1, a company knew.") for n in (6, 7, 8)]
        new = [({**cazador.wiki_item("N")}, f"Between 1990 and {now - 1}, a company knew. Plans until {now + 9}."),
               ({"titulo": "H", "enlace": "h", "fecha": f"{now}-01-02"}, "In 1971..."), ({"titulo": "R", "enlace": "r", "fecha": "más de 2.000 estrellas"}, "x")]
        self.assertEqual([cazador.year(*p) for p in old + new], [1961, 1971, 1981, now - 1, now, now])
        self.assertEqual(cazador.year(cazador.wiki_item("X"), "sin años"), 0)
        self.assertEqual(cazador.recent(old + new, 3), new + old[:1])
        self.assertEqual(cazador.recent(old + new, 5), new + old[:2])  # sin ellos no alcanza

    def test_people_tell_their_own_stories(self):
        long = "I kept finding notes in my flat. " * 14
        thread = ("<style>.js-subbuzz__title-text{x:y}</style>" + "".join(f'<span class="js-subbuzz__title-text">{t}</span>' for t in
                  ("Reddit user X asked...", f"&quot;{long}&quot;</span><picture>Foto</picture><script>{{1}}</script><p>&quot;It was me&quot;</p>"
                   '<p>-<a href="https://www.reddit.com/r/x/">&nbsp;Pepe_1</a></p><p>Otra cosa</p><span>', "&quot;Corta&quot;"))).encode()
        series = b'<a href="/lifeandstyle/2022/oct/14/experience-dad" data-x aria-label="Experience: I turned my dad in">x</a>'
        odd = (b"""<a class='title' href='https://d.com/a/'>Lost</a><br/><a class="description" href='https://d.com/a/'>He vanished.</a></td><td class="desktop-column type">Article</td>"""
               b"""<a class='title' href='https://d.com/b/'>Ads</a><br/><a class="description" href='https://d.com/b/'>x</a></td><td class="desktop-column type">Site News</td>""")
        with mock.patch.object(cazador, "get", side_effect=[thread, series, odd]):
            [story], [lived], [rare] = cazador.from_thread("a/b"), cazador.from_experiences(3), cazador.from_oddities()
        self.assertEqual((lived["titulo"], lived["enlace"]), ("I turned my dad in", "https://www.theguardian.com/lifeandstyle/2022/oct/14/experience-dad"))
        self.assertEqual((cazador.year(lived, ""), rare["titulo"]), (2022, "Lost: He vanished."))
        self.assertTrue(cazador.public_link(story["enlace"]))
        self.assertTrue(story["relato"].endswith('"It was me" (Lo contó Pepe_1 en Reddit.)'))  # con su desenlace y quién lo contó
        self.assertTrue(story["titulo"].endswith("It was me"))  # quien escoge ve cómo termina
        self.assertIn("It was me", cazador.read(story))  # sin volver a la red: el texto ya venía
        card = g.idea_card({"ruta": "", "ideas": [{**IDEA, "veta": cazador.RELATOS, "relato": story["relato"], "enlace": story["enlace"], "fuente": story["titulo"]}]}, 1)
        self.assertIn("Es un testimonio", card)
        self.assertIn("It was me", card)
        old = [({"veta": cazador.RELATOS, "enlace": str(n), "fecha": "1999-"}, "x") for n in range(3)]
        self.assertEqual(cazador.recent(old, 2), old)  # aquí la fecha da igual
        pairs = [({"veta": v}, n) for n, v in enumerate(("IA", "IA", "Relatos", "Relatos", "Relatos"))]
        self.assertEqual([p[1] for p in cazador.balanced(pairs, ("IA", "Relatos"))], [0, 2, 3, 1, 4])

    def test_only_recent_stories_from_hacker_news_and_github(self):
        with mock.patch.object(cazador, "get", return_value=b'{"hits": []}') as get:
            cazador.from_hn("spyware")
        since = int(get.call_args.args[1]["numericFilters"].rpartition(">")[2])
        self.assertAlmostEqual(since, cazador.time.time() - cazador.RECIENTE * 86400, delta=60)
        with mock.patch.object(cazador, "from_github") as github:
            for source in cazador.sources(cazador.REPOS):
                source()
        self.assertEqual(sum(" created:>20" in c.args[0] for c in github.call_args_list), 3)
        self.assertTrue(all(cazador.sources(vein) for vein in cazador.VETAS))

    def test_theory_is_told_as_a_theory(self):
        self.with_keys()
        idea = {**IDEA, "veta": cazador.TEORIAS}
        card = g.idea_card({"ruta": "", "ideas": [idea]}, 1)
        self.assertIn("- Documentado: t\n- La teoría: g", card)
        self.assertNotIn(g.TEORIA, g.idea_card({"ruta": "", "ideas": [IDEA]}, 1))
        sent = []

        def ai(url, json=None, **_):
            sent.append(str(json))
            if "tools" in json:
                return self.researcher(f"Hubo cuentas falsas【1†L2】.\n{guionista.EN_CONTRA} nadie mostró órdenes.",
                                       [{"type": "browser.open", "output": "L0: \nL1: URL: https://r.com/x\nL2: x"}])
            return reply(content='{"sin_respaldo": []}') if "sin_respaldo" in str(json) else self.writer()

        with mock.patch.object(requests, "post", side_effect=ai):
            done = guionista.write(card)
        self.assertEqual(done["avisos"][0], "Es una teoría y se cuenta como teoría. En contra: nadie mostró órdenes.")
        self.assertTrue(any("No digas si es verdad o mentira" in s for s in sent))
        with mock.patch.object(requests, "post", return_value=reply(content=GOOD)) as post:
            ideas = g.ask_ideas({**g.text_entry("La CIA hace memes"), "veta": cazador.TEORIAS})
            self.assertEqual(ideas[0]["veta"], cazador.TEORIAS)
            self.assertIn("Es una teoría. Trátala así", post.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertTrue(guionista.is_theory("dicen que la CIA hace memes"))
        self.assertFalse(guionista.is_theory("Hackearon un casino"))

    def test_boring_ideas_teach_too(self):
        premiadas.bore(IDEA)
        self.assertIn("## Ideas que le aburrieron\n\n- La pecera", g.system_prompt())
        self.assertNotIn("que el usuario premió\n", g.system_prompt())
        premiadas.award({}, IDEA)  # cambió de opinión
        self.assertNotIn("le aburrieron\n", g.system_prompt())

    def test_skipped_ideas_teach_too(self):
        made, skipped, bored, asked = ({**IDEA, "titulo": t} for t in ("Hecha", "Pasada", "Marcada", "De mi texto"))
        g.save({**g.CAZA}, [made, skipped, bored])
        g.save(g.text_entry("x"), [asked])
        premiadas.bore(bored)
        g.write_json(g.RESULTADOS, [g.new_result("Hecha", "g")])
        done, passed = premiadas.judged_alone()
        self.assertEqual([i["titulo"] for i in passed], ["Pasada"])
        self.assertIn("dejó pasar: no lo convencieron\n\n- Pasada | gancho", g.system_prompt())
        self.assertEqual([i["titulo"] for i in done], ["Hecha"])
        self.assertIn("convirtió en guion\n\n- Hecha", g.system_prompt())

    def test_own_command_can_lead(self):
        self.with_keys()
        code = "import sys; sys.stdin.buffer.read(); sys.stdout.buffer.write(%r.encode())" % GOOD
        for leads, command, calls in ((False, code, 1), (True, code, 0), (True, "raise SystemExit('sin cupo')", 1)):
            g.save_option("comando", {"escribir": [sys.executable, "-c", command], "primero": leads})
            with mock.patch.object(requests, "post", return_value=reply(content=GOOD)) as post:
                self.assertEqual(g.ask_ideas(g.text_entry("hola")), [IDEA])
                self.assertEqual(post.call_count, calls)

    def test_no_keys(self):
        with self.assertRaisesRegex(g.GuionlisysError, "Falta una clave"):
            g.ask_ideas(g.text_entry("hola"))

    def test_falls_back_until_one_works(self):
        self.with_keys()
        with mock.patch.object(requests, "post", side_effect=[reply(429), requests.Timeout(), reply(503), reply(400), reply(500),
                                                                reply(content="<think>{no}</think>")]) as post:
            with self.assertRaisesRegex(g.GuionlisysError, "límite gratuito[\\s\\S]*tardó[\\s\\S]*no se entiende"):
                g.ask_ideas(g.text_entry("hola"))
            self.assertEqual(post.call_count, len(g.MODELOS))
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

    # ------------------------------------------------------------ respaldos

    def test_claude_enters_only_after_the_free_ones(self):
        self.with_keys()
        g.save_keys({g.CLAUDE_KEY: "c"})
        steps = []
        with mock.patch.object(requests, "post", side_effect=[reply(429)] * len(g.MODELOS) + [claude(GOOD)]) as post:
            self.assertEqual(g.ask_ideas({**g.text_entry("hola"), "imagen": ""}, on_step=steps.append), [IDEA])
        self.assertIn("Claude", steps[-1])
        body, headers = post.call_args.kwargs["json"], post.call_args.kwargs["headers"]
        self.assertEqual((headers["x-api-key"], "Authorization" in headers), ("c", False))
        self.assertNotIn("temperature", body)
        self.assertIn("ideas", body["system"])
        self.assertEqual([m["role"] for m in body["messages"]], ["user"])
        with mock.patch.object(requests, "post", return_value=reply(content=GOOD)) as post:
            g.ask_ideas(g.text_entry("hola"))
        self.assertIn("gemini", post.call_args.kwargs["json"]["model"])

    def test_claude_key_only_from_settings_and_never_for_labels(self):
        g.os.environ[g.CLAUDE_KEY] = "de otro programa"
        self.assertFalse(g.has_ai())
        g.save_keys({g.CLAUDE_KEY: "c"})
        self.assertTrue(g.has_ai())
        reels = [g.new_result("x", reel="1", tema="algo")]
        with mock.patch.object(requests, "post") as post, self.assertRaises(g.GuionlisysError):
            analisis.label(reels)
        post.assert_not_called()

    def test_claude_reads_images_and_explains_failures(self):
        g.save_keys({g.CLAUDE_KEY: "c"})
        image = [{"type": "text", "text": "t"}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,QUJD"}}]
        self.assertEqual(respaldo.to_claude(image)[1]["source"], {"type": "base64", "media_type": "image/jpeg", "data": "QUJD"})
        for answer, expected in ((claude(status=400, error="Your credit balance is too low"), "no tiene saldo"),
                                 (claude(stop="refusal"), "no quiso"), (claude("{", stop="max_tokens"), "cortada"),
                                 (claude(status=401, error="x"), "no válida"), (claude("nada"), "no se entiende")):
            with mock.patch.object(requests, "post", return_value=answer), self.assertRaisesRegex(g.GuionlisysError, expected):
                g.ask_ideas(g.text_entry("hola"))

    def test_claude_searches_when_groq_does_not_answer(self):
        g.save_keys({"GROQ_API_KEY": "b", g.CLAUDE_KEY: "c"})
        hit = {"type": "web_search_tool_result", "content": [{"url": "https://no-citada.com"}]}
        said = {"type": "text", "text": "Pasó en 2017.", "citations": [{"url": "https://a.com"}]}
        paused = claude(stop="pause_turn", content=[{"type": "text", "text": "Voy a buscar."}])
        with mock.patch.object(requests, "post", side_effect=[reply(429), reply(429), paused, claude(content=[hit, said])]) as post:
            self.assertEqual(guionista.research("x"), {"resumen": "Pasó en 2017.", "fuentes": ["https://a.com"], "texto": ""})
        self.assertEqual(post.call_args.kwargs["json"]["messages"][-1]["role"], "assistant")
        with mock.patch.object(requests, "post", return_value=reply(content="no encontré nada")) as post:
            self.assertEqual(guionista.research("x")["fuentes"], [])
        self.assertEqual(post.call_count, 2)  # Groq contestó: no se paga por repetirlo

    def test_local_model(self):
        asked = []

        class Ollama(http.server.BaseHTTPRequestHandler):
            def answer(self, data):
                raw = json.dumps(data).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                self.answer({"models": [{"name": "nomic-embed-text"}, {"name": "grande:cloud", "remote_host": "https://ollama.com"},
                                        {"name": "uno:4b"}, {"name": "dos:4b"}]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                asked.append((self.path, body))
                self.answer({"capabilities": ["completion", "thinking"]} if self.path == "/api/show" else {"message": {"content": GOOD}})

            def log_message(self, *_):
                pass

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Ollama)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with mock.patch.object(respaldo, "OLLAMA", f"http://127.0.0.1:{server.server_port}"), \
                mock.patch.object(respaldo, "LM_STUDIO", "http://127.0.0.1:9"):
            self.assertEqual([m for _s, m in respaldo.local_models()], ["uno:4b", "dos:4b"])
            with self.assertRaisesRegex(g.GuionlisysError, "Falta una clave"):  # apagado mientras no se active
                g.ask_ideas(g.text_entry("hola"))
            g.save_option("local", True)
            self.assertEqual(g.ask_ideas(g.text_entry("hola " * 6000)), [IDEA])
            path, body = asked[-1]
            self.assertEqual((path, body["model"], body["think"], body["stream"]), ("/api/chat", "uno:4b", False, False))
            self.assertGreater(body["options"]["num_ctx"], 8192)
            g.save_option("modelo_local", "dos:4b")
            g.ask_ideas(g.text_entry("hola"))
            self.assertEqual(asked[-1][1]["model"], "dos:4b")
            with self.assertRaisesRegex(g.GuionlisysError, "no lee imágenes"):
                g.ask_ideas({**g.text_entry("hola"), "tipo": "imagen", "imagen": "data:image/jpeg;base64,QUJD"})

    def test_own_command_goes_first_and_searches(self):
        g.save_keys({g.CLAUDE_KEY: "c"})
        code = "import sys, os; sys.stdin.buffer.read(); assert 'ANTHROPIC_API_KEY' not in os.environ; sys.stdout.buffer.write(%r.encode())"
        g.os.environ[g.CLAUDE_KEY] = "no debe pasar"
        found = "Pasó en 2017.\n\n**FUENTES:**\n- https://a.com/x\n- <https://b.com>"
        g.save_option("comando", {"nombre": "Mi IA", "escribir": [sys.executable, "-c", code % GOOD],
                                  "buscar": [sys.executable, "-c", code % found]})
        with mock.patch.object(requests, "post") as post:
            self.assertEqual(g.ask_ideas(g.text_entry("hola ñ")), [IDEA])
            self.assertEqual(guionista.research("x"), {"resumen": "Pasó en 2017.", "fuentes": ["https://a.com/x", "https://b.com"], "texto": ""})
            post.assert_not_called()
            post.return_value = claude(GOOD)  # si el comando falla, sigue el siguiente
            g.save_option("comando", {"escribir": [sys.executable, "-c", "raise SystemExit('sin sesión')"]})
            self.assertEqual(g.ask_ideas(g.text_entry("hola")), [IDEA])
            post.assert_called_once()
        g.save_keys({g.CLAUDE_KEY: ""})
        with self.assertRaisesRegex(g.GuionlisysError, "Comando propio: sin sesi"):
            g.ask_ideas(g.text_entry("hola"))
        for wrong in ("x", {"escribir": "x"}, {}):
            g.save_option("comando", wrong)
            self.assertFalse(g.has_ai())

    def test_local_model_missing(self):
        g.save_option("local", True)
        with mock.patch.object(respaldo, "OLLAMA", "http://127.0.0.1:9"), mock.patch.object(respaldo, "LM_STUDIO", "http://127.0.0.1:9"), \
                self.assertRaisesRegex(g.GuionlisysError, "no encontré Ollama"):
            g.ask_ideas(g.text_entry("hola"))

    def test_script_with_only_claude_is_corrected_and_checked(self):
        g.save_keys({g.CLAUDE_KEY: "c"})
        script = json.dumps({"ganchos": ["Hackearon un casino"], "titulo": "t", "guion": "Hackearon un casino. " + "algo " * 70, "tono": "Humor",
                             "enfoque": "", "pie": "p"})
        facts = json.dumps({"sin_respaldo": []})

        def answer(_url, json, **_):
            if json.get("tools"):
                return claude("no hay nada")
            return claude(facts if "sin_respaldo" in str(json["messages"]) else script)

        with mock.patch.object(requests, "post", side_effect=answer):
            done = guionista.write("un casino")
        self.assertIn("Claude", done["modelo"])
        self.assertFalse(any("Ninguna IA pudo" in a for a in done["avisos"]))
        with mock.patch.object(requests, "post", side_effect=answer), mock.patch.object(guionista, "unsupported", return_value=None):
            self.assertIn("Ninguna IA pudo", guionista.write("un casino")["avisos"][0])


if __name__ == "__main__":
    unittest.main()
