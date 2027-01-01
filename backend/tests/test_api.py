"""Pruebas de la integración (API + orquestación), independientes del analizador.

Ejecutar desde backend/:  python -m unittest
"""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import aislamiento
import servicio
from analizador.modelos import ErrorAnalisis, Nodo, Simbolo, Token
import app as modulo_app
from app import CABECERAS, MAX_CODIGO, MAX_CUERPO, app, limite, limite_cuenta
from identidad import SesionInvalida, SinVerificar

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
             mock.patch("traceback.print_tb"), mock.patch("builtins.print"):
            r = self.analizar()
        self.assertEqual(r["fases"]["syn"]["estado"], "fallo")
        self.assertIn("sintactico.py", r["fases"]["syn"]["errores"][0]["mensaje"])


class PruebasApi(unittest.TestCase):
    def setUp(self):
        self.cliente = app.test_client()
        limite.reiniciar()
        limite_cuenta.reiniciar()

    def test_salud(self):
        self.assertTrue(self.cliente.get("/api/salud").json["ok"])

    def test_falta_codigo(self):
        self.assertEqual(self.cliente.post("/api/analizar", json={}).status_code, 400)

    def test_analizar(self):
        with mock.patch.object(aislamiento, "analizar", return_value=b'{"ok": 1}') as m:
            r = self.cliente.post("/api/analizar", json={"codigo": "a\r\nb", "archivo": "x.go"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json, {"ok": 1})
        m.assert_called_once_with("a\nb", "x.go", False, "127.0.0.1")

    def test_retorno_de_carro_suelto(self):
        # Solo se normaliza CRLF; un \r suelto es espacio en blanco en Go.
        with mock.patch.object(aislamiento, "analizar", return_value=b"{}") as m:
            self.cliente.post("/api/analizar", json={"codigo": "a\rb\r\nc"})
        m.assert_called_once_with("a\rb\nc", "main.go", False, "127.0.0.1")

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
                 mock.patch.object(aislamiento, "analizar", return_value=b"{}") as m:
                r = self.cliente.post("/api/analizar", json={"codigo": "x" * largo})
                self.assertEqual(r.status_code, estado)
                self.assertEqual(m.called, estado == 200)

    def test_largo_del_nombre_de_archivo(self):
        # RBVA alrededor del límite de 120 caracteres.
        for largo, esperado in ((1, 1), (119, 119), (120, 120), (121, 120), (500, 120)):
            with self.subTest(largo=largo), \
                 mock.patch.object(aislamiento, "analizar", return_value=b"{}") as m:
                self.cliente.post("/api/analizar", json={"codigo": "", "archivo": "a" * largo})
                self.assertEqual(len(m.call_args.args[1]), esperado)

    def test_nombre_de_archivo_ausente_o_raro(self):
        for archivo, esperado in ((None, "main.go"), ("", "main.go"), (5, "5")):
            with self.subTest(archivo=archivo), \
                 mock.patch.object(aislamiento, "analizar", return_value=b"{}") as m:
                self.cliente.post("/api/analizar", json={"codigo": "", "archivo": archivo})
                self.assertEqual(m.call_args.args[1], esperado)

    def test_cuerpo_demasiado_grande(self):
        """Un cuerpo enorme se rechaza sin leerlo, con el mismo aviso en JSON."""
        r = self.cliente.post("/api/analizar", data=b"x" * (MAX_CUERPO + 1), content_type="application/json")
        self.assertEqual(r.status_code, 413)
        self.assertIn("demasiado grande", r.json["error"])

    def test_json_con_anidamiento_extremo(self):
        r = self.cliente.post("/api/analizar", data=b"[" * 500_000, content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_analisis_interrumpido_y_servidor_ocupado(self):
        """Los límites del proceso hijo llegan como un mensaje, no como un error 500."""
        for exc, estado in ((aislamiento.AnalisisInterrumpido("tardó"), 422), (aislamiento.ServidorOcupado(), 503)):
            with self.subTest(estado=estado), mock.patch.object(aislamiento, "analizar", side_effect=exc):
                r = self.cliente.post("/api/analizar", json={"codigo": ""})
                self.assertEqual(r.status_code, estado)
                self.assertTrue(r.json["error"])
                self.assertEqual("Retry-After" in r.headers, estado == 503)

    def test_limite_de_peticiones_por_ip(self):
        """Pasado el límite responde 429 solo a esa IP, y no cuenta las demás rutas."""
        def pedir(ip):
            """Pide un análisis desde `ip` y devuelve la respuesta."""
            return self.cliente.post("/api/analizar", json={"codigo": ""}, environ_base={"REMOTE_ADDR": ip})

        with mock.patch.object(aislamiento, "analizar", return_value=b"{}"), \
             mock.patch.object(limite, "por_minuto", 2):
            self.assertEqual([pedir("1.1.1.1").status_code for _ in range(3)], [200, 200, 429])
            self.assertGreaterEqual(int(pedir("1.1.1.1").headers["Retry-After"]), 1)
            self.assertEqual(pedir("2.2.2.2").status_code, 200)
            self.assertEqual(self.cliente.get("/api/salud").status_code, 200)

    def pedir_con_token(self, token, ip="1.1.1.1"):
        """Pide un análisis con ese token de sesión, desde `ip`."""
        return self.cliente.post("/api/analizar", json={"codigo": ""}, environ_base={"REMOTE_ADDR": ip},
                                 headers={"Authorization": f"Bearer {token}"})

    def test_limite_por_cuenta(self):
        """La cuenta tiene su propio límite aunque cambie de IP, y no gasta el de otra cuenta."""
        with mock.patch.object(aislamiento, "analizar", return_value=b"{}") as analizar, \
             mock.patch.object(modulo_app, "verificador") as verificador, \
             mock.patch.object(limite_cuenta, "por_minuto", 2):
            verificador.uid.side_effect = lambda token: token
            estados = [self.pedir_con_token("ana", f"1.1.1.{i}").status_code for i in range(3)]
            self.assertEqual(estados, [200, 200, 429])
            self.assertIn("Retry-After", self.pedir_con_token("ana", "1.1.1.9").headers)
            self.assertEqual(self.pedir_con_token("beto").status_code, 200)
            self.assertEqual(analizar.call_args.args[3], "cuenta:beto")

    def test_con_cuenta_sigue_el_limite_por_ip(self):
        """Cambiar de cuenta o inventar tokens no esquiva el límite de la IP."""
        with mock.patch.object(aislamiento, "analizar", return_value=b"{}"), \
             mock.patch.object(modulo_app, "verificador") as verificador, \
             mock.patch.object(limite, "por_minuto", 2):
            verificador.uid.side_effect = ["ana", SesionInvalida]
            self.assertEqual([self.pedir_con_token("x").status_code for _ in range(3)], [200, 401, 429])
            self.assertEqual(verificador.uid.call_count, 2)

    def test_sesion_invalida_y_sin_verificar(self):
        """Un token malo es un 401 sin análisis; si Google no responde, se atiende como invitado."""
        with mock.patch.object(aislamiento, "analizar", return_value=b"{}") as analizar, \
             mock.patch.object(modulo_app, "verificador") as verificador:
            verificador.uid.side_effect = SesionInvalida
            r = self.pedir_con_token("malo")
            self.assertEqual((r.status_code, r.headers["WWW-Authenticate"]), (401, "Bearer"))
            self.assertTrue(r.json["error"])
            analizar.assert_not_called()
            verificador.uid.side_effect = SinVerificar
            self.assertEqual(self.pedir_con_token("x").status_code, 200)
            self.assertEqual(analizar.call_args.args[3], "1.1.1.1")

    def test_sin_proyecto_se_ignora_el_token(self):
        with mock.patch.object(aislamiento, "analizar", return_value=b"{}"), \
             mock.patch.object(modulo_app, "verificador", None):
            self.assertEqual(self.pedir_con_token("x").status_code, 200)

    def test_x_forwarded_for_no_se_cree(self):
        """Sin un proxy declarado, inventar la cabecera no esquiva el límite."""
        with mock.patch.object(aislamiento, "analizar", return_value=b"{}"), \
             mock.patch.object(limite, "por_minuto", 1):
            estados = [self.cliente.post("/api/analizar", json={"codigo": ""},
                                         headers={"X-Forwarded-For": f"9.9.9.{i}"}).status_code for i in range(2)]
        self.assertEqual(estados, [200, 429])

    def test_cabeceras_de_seguridad(self):
        """Todas las respuestas llevan las cabeceras, también las de error."""
        for ruta in ("/api/salud", "/", "/api/no-existe"):
            with self.cliente.get(ruta) as r:
                for nombre, valor in CABECERAS.items():
                    self.assertEqual(r.headers.get(nombre), valor, ruta)
        self.assertNotIn("unsafe", CABECERAS["Content-Security-Policy"])
        self.assertEqual(self.cliente.get("/api/salud").headers["Cache-Control"], "no-store")

    def test_cabeceras_para_firebase(self):
        """Con proyecto se agrega solo lo que usa el inicio de sesión; sin él, nada."""
        sin, con = (modulo_app.cabeceras(p) for p in ("", "gotutor-prueba"))
        for origen in ("https://apis.google.com", "https://identitytoolkit.googleapis.com",
                       "https://securetoken.googleapis.com", "https://firestore.googleapis.com",
                       "frame-src https://gotutor-prueba.firebaseapp.com;"):
            with self.subTest(origen=origen):
                self.assertIn(origen, con["Content-Security-Policy"])
                self.assertNotIn(origen, sin["Content-Security-Policy"])
        self.assertNotIn("unsafe", con["Content-Security-Policy"])
        self.assertEqual(sin["Cross-Origin-Opener-Policy"], "same-origin")
        self.assertEqual(con["Cross-Origin-Opener-Policy"], "same-origin-allow-popups")

    def test_id_de_proyecto(self):
        """El id entra en la CSP: no puede traer otra directiva. Valores límite: 6 y 30 caracteres."""
        for bueno in ("", "a" * 6, "a" * 30, "demo-gotutor"):
            with self.subTest(valor=bueno):
                self.assertEqual(modulo_app.proyecto_de_firebase(bueno), bueno)
        for malo in ("a" * 5, "a" * 31, "gotutor; script-src *", "Gotutor", "gotutor-", "1gotutor", "gotutor\n"):
            with self.subTest(valor=malo), self.assertRaises(ValueError):
                modulo_app.proyecto_de_firebase(malo)

    def test_sin_depuracion(self):
        """La consola de depuración permitiría ejecutar Python en el servidor."""
        self.assertFalse(app.debug)
        self.assertNotIn("debug=True", Path(modulo_app.__file__).read_text(encoding="utf-8"))

    def test_logs_apagados_por_defecto(self):
        self.assertFalse(app.config["LOGS"])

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
