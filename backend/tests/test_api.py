"""Pruebas de la integración (API + orquestación), independientes del analizador.

Ejecutar desde backend/:  python -m unittest
"""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import servicio
from analizador.modelos import ErrorAnalisis, Nodo, Simbolo, Token
import app as modulo_app
from app import MAX_CODIGO, app

CODIGO = 'package main\n\nfunc main() {\n}\n'


def _lex_ok(codigo):
    """Lexer falso que siempre reconoce un token."""
    return [Token("PACKAGE", "package", 1, 1)], []


def _syn_ok(codigo):
    """Parser falso que devuelve un árbol mínimo."""
    return Nodo("Program", "", 1, [Nodo("PackageClause", "main", 1)]), []


class PruebasServicio(unittest.TestCase):
    def analizar(self):
        """Analiza sin escribir logs para no ensuciar backend/logs."""
        return servicio.analizar(CODIGO, "main.go", escribir_logs=False)

    def test_lexico_real_reconoce_el_programa(self):
        """El léxico real tokeniza un programa válido sin errores."""
        r = self.analizar()
        self.assertEqual(r["fases"]["lex"]["estado"], "ok")
        self.assertEqual(r["tokens"][0]["tipo"], "PACKAGE")

    def test_fase_sin_implementar_detiene_las_demas(self):
        """Una fase que lanza NotImplementedError sale como no_impl y deja pendientes las siguientes."""
        # Se simula con mock porque el léxico real ya está implementado y
        # el mecanismo debe seguir probado aunque las fases avancen.
        with mock.patch.object(servicio, "analizar_lexico", side_effect=NotImplementedError):
            r = self.analizar()
        self.assertEqual(r["fases"]["lex"]["estado"], "no_impl")
        self.assertEqual(r["fases"]["syn"]["estado"], "pendiente")
        self.assertIsNone(r["tokens"])

    def test_error_lexico_detiene_las_demas_fases(self):
        err = ErrorAnalisis("lex", 1, 5, "Carácter no reconocido: '@'.")
        with mock.patch.object(servicio, "analizar_lexico", return_value=([], [err])):
            r = self.analizar()
        self.assertEqual(r["fases"]["lex"]["estado"], "error")
        self.assertEqual(r["fases"]["lex"]["errores"][0]["columna"], 5)
        self.assertEqual(r["fases"]["syn"]["estado"], "pendiente")

    def test_tres_fases_ok(self):
        simbolos = [Simbolo("main", "func()", "Función", "global", 3)]
        with mock.patch.object(servicio, "analizar_lexico", _lex_ok), \
             mock.patch.object(servicio, "analizar_sintactico", _syn_ok), \
             mock.patch.object(servicio, "analizar_semantico", return_value=(simbolos, [])):
            r = self.analizar()
        self.assertEqual([r["fases"][f]["estado"] for f in servicio.FASES], ["ok", "ok", "ok"])
        self.assertEqual(r["ast"]["hijos"][0]["dato"], "main")
        self.assertEqual(r["simbolos"][0]["nombre"], "main")

    def test_excepcion_del_analizador_se_reporta_como_fallo(self):
        with mock.patch.object(servicio, "analizar_lexico", _lex_ok), \
             mock.patch.object(servicio, "analizar_sintactico", side_effect=KeyError("x")), \
             mock.patch("traceback.print_exc"):
            r = self.analizar()
        self.assertEqual(r["fases"]["syn"]["estado"], "fallo")
        self.assertIn("sintactico.py", r["fases"]["syn"]["errores"][0]["mensaje"])


class PruebasApi(unittest.TestCase):
    def setUp(self):
        self.cliente = app.test_client()

    def test_salud(self):
        self.assertTrue(self.cliente.get("/api/salud").json["ok"])

    def test_falta_codigo(self):
        self.assertEqual(self.cliente.post("/api/analizar", json={}).status_code, 400)

    def test_analizar(self):
        with mock.patch.object(servicio, "analizar", return_value={"ok": 1}) as m:
            r = self.cliente.post("/api/analizar", json={"codigo": "a\r\nb", "archivo": "x.go"})
        self.assertEqual(r.status_code, 200)
        m.assert_called_once_with("a\nb", "x.go")

    def test_retorno_de_carro_suelto(self):
        # Los editores del Mac clásico guardan solo \r; también rompería las líneas de PLY.
        with mock.patch.object(servicio, "analizar", return_value={}) as m:
            self.cliente.post("/api/analizar", json={"codigo": "a\rb\r\nc"})
        m.assert_called_once_with("a\nb\nc", "main.go")

    def test_cuerpo_que_no_es_json(self):
        r = self.cliente.post("/api/analizar", data="codigo=x", content_type="text/plain")
        self.assertEqual(r.status_code, 400)

    def test_codigo_que_no_es_texto(self):
        self.assertEqual(self.cliente.post("/api/analizar", json={"codigo": 5}).status_code, 400)

    def test_cuerpo_json_que_no_es_objeto(self):
        for cuerpo in ([1], [], "x", 5, None, True):
            with self.subTest(cuerpo=cuerpo):
                self.assertEqual(self.cliente.post("/api/analizar", json=cuerpo).status_code, 400)

    def test_codigo_nulo(self):
        self.assertEqual(self.cliente.post("/api/analizar", json={"codigo": None}).status_code, 400)

    def test_tamano_del_codigo(self):
        # RBVA alrededor de MAX_CODIGO (y el mínimo: código vacío).
        for largo, estado in ((0, 200), (1, 200), (MAX_CODIGO - 1, 200), (MAX_CODIGO, 200),
                              (MAX_CODIGO + 1, 413)):
            with self.subTest(largo=largo), \
                 mock.patch.object(servicio, "analizar", return_value={}) as m:
                r = self.cliente.post("/api/analizar", json={"codigo": "x" * largo})
                self.assertEqual(r.status_code, estado)
                self.assertEqual(m.called, estado == 200)

    def test_largo_del_nombre_de_archivo(self):
        # RBVA alrededor del límite de 120 caracteres.
        for largo, esperado in ((1, 1), (119, 119), (120, 120), (121, 120), (500, 120)):
            with self.subTest(largo=largo), \
                 mock.patch.object(servicio, "analizar", return_value={}) as m:
                self.cliente.post("/api/analizar", json={"codigo": "", "archivo": "a" * largo})
                self.assertEqual(len(m.call_args.args[1]), esperado)

    def test_nombre_de_archivo_ausente_o_raro(self):
        for archivo, esperado in ((None, "main.go"), ("", "main.go"), (5, "5")):
            with self.subTest(archivo=archivo), \
                 mock.patch.object(servicio, "analizar", return_value={}) as m:
                self.cliente.post("/api/analizar", json={"codigo": "", "archivo": archivo})
                self.assertEqual(m.call_args.args[1], esperado)

    def test_frontend_sin_compilar(self):
        with mock.patch.object(modulo_app, "DIST", Path("/ruta/que/no/existe")):
            r = self.cliente.get("/")
        self.assertEqual(r.status_code, 404)
        self.assertIn("pnpm", r.get_data(as_text=True))

    def test_frontend_compilado(self):
        with tempfile.TemporaryDirectory() as dist:
            (Path(dist) / "index.html").write_text("inicio", encoding="utf-8")
            (Path(dist) / "app.js").write_text("js", encoding="utf-8")
            with mock.patch.object(modulo_app, "DIST", Path(dist)):
                # Una ruta que no es archivo es de la SPA: se responde index.html.
                for ruta, esperado in (("/app.js", "js"), ("/ejemplos", "inicio"), ("/", "inicio")):
                    with self.cliente.get(ruta) as r:
                        self.assertEqual(r.get_data(as_text=True), esperado, ruta)


if __name__ == "__main__":
    unittest.main()
