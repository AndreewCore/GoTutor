"""Logs por fase en backend/logs (bitacora.py)."""

import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import bitacora
from analizador.modelos import ErrorAnalisis, Nodo, Simbolo, Token

AHORA = datetime(2026, 11, 2, 14, 5, 30)


def _fases(lex="ok", syn="pendiente", sem="pendiente", errores_lex=()):
    """Estados de fase con la forma que arma servicio.analizar."""
    return {"lex": {"estado": lex, "errores": list(errores_lex)},
            "syn": {"estado": syn, "errores": []},
            "sem": {"estado": sem, "errores": []}}


class PruebasBitacora(unittest.TestCase):
    def setUp(self):
        """Redirige los logs a una carpeta temporal con fecha y usuario fijos."""
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.carpeta = Path(carpeta.name)
        reloj = mock.Mock(wraps=datetime)
        reloj.now.return_value = AHORA
        for objetivo, valor in [("CARPETA", self.carpeta), ("datetime", reloj)]:
            parche = mock.patch.object(bitacora, objetivo, valor)
            parche.start()
            self.addCleanup(parche.stop)
        parche = mock.patch.object(bitacora, "usuario_git", return_value="prueba")
        parche.start()
        self.addCleanup(parche.stop)

    def leer(self, ruta):
        """Contenido de un log a partir de la ruta que devuelve escribir()."""
        return (self.carpeta / Path(ruta).name).read_text(encoding="utf-8")

    def test_nombre_del_archivo(self):
        rutas = bitacora.escribir("main.go", _fases(), [Token("ID", "x", 1, 1)], None, None)
        self.assertEqual(rutas, ["logs/lexico-prueba-02-11-2026-14h05.txt"])

    def test_solo_fases_ejecutadas(self):
        rutas = bitacora.escribir("main.go", _fases(lex="no_impl"), None, None, None)
        self.assertEqual(rutas, [])

    def test_mismo_minuto_no_sobrescribe(self):
        error = ErrorAnalisis("lex", 2, 3, "Carácter no reconocido: '@'.")
        primera = bitacora.escribir("a.go", _fases(), [Token("ID", "x", 1, 1)], None, None)
        segunda = bitacora.escribir("b.go", _fases(lex="error", errores_lex=[error]), [], None, None)
        self.assertEqual(primera, segunda)
        texto = self.leer(primera[0])
        self.assertIn("GoTutor — a.go", texto)
        self.assertIn("GoTutor — b.go", texto)
        self.assertLess(texto.index("a.go"), texto.index(bitacora.SEPARADOR), "el orden es cronológico")
        self.assertLess(texto.index(bitacora.SEPARADOR), texto.index("b.go"))
        self.assertIn("[2:3] Carácter no reconocido: '@'.", texto)

    def test_primer_analisis_sin_separador(self):
        rutas = bitacora.escribir("main.go", _fases(), [], None, None)
        self.assertNotIn(bitacora.SEPARADOR, self.leer(rutas[0]))

    def test_log_sintactico_con_arbol_y_marca_de_error(self):
        hoja = Nodo("Ident", "x", 2)
        hoja.error = "sem"
        ast = Nodo("Program", "", 1, [hoja])
        rutas = bitacora.escribir("main.go", _fases(syn="ok"), [], ast, None)
        texto = self.leer(rutas[1])
        self.assertIn("Program  (L1)\n  Ident x  (L2)  <-- error sem", texto)
        self.assertIn("ERRORES\nSin errores.", texto)

    def test_log_semantico_con_tabla(self):
        simbolos = [Simbolo("x", "int", "Variable", "main", 3, usos=2)]
        rutas = bitacora.escribir("main.go", _fases(syn="ok", sem="error"), [], Nodo("Program", "", 1), simbolos)
        self.assertEqual([r.split("-")[0] for r in rutas], ["logs/lexico", "logs/sintactico", "logs/semantico"])
        self.assertIn("x\tint\tVariable\tmain\tL3\tusos=2", self.leer(rutas[2]))

    def test_fase_con_fallo_tambien_deja_log(self):
        rutas = bitacora.escribir("main.go", _fases(lex="fallo"), None, None, None)
        self.assertIn("TOKENS", self.leer(rutas[0]))

    def test_usuario_sin_tildes(self):
        self.assertEqual(bitacora._limpiar("Samuel Echeverría"), "SamuelEcheverria")
        self.assertEqual(bitacora._limpiar("ñandú/../x"), "nandu..x")



class PruebasUsuarioGit(unittest.TestCase):
    """De dónde sale el usuario del nombre del log (sin la caché de usuario_git)."""

    calcular = staticmethod(bitacora.usuario_git.__wrapped__)

    def test_la_variable_de_entorno_tiene_prioridad(self):
        with mock.patch.dict("os.environ", {"GOTUTOR_USUARIO_GIT": "Ana María"}), \
             mock.patch("subprocess.run") as git:
            self.assertEqual(self.calcular(), "AnaMaria")
        git.assert_not_called()

    def test_sin_git_queda_desconocido(self):
        with mock.patch.dict("os.environ", {"GOTUTOR_USUARIO_GIT": ""}), \
             mock.patch("subprocess.run", side_effect=OSError):
            self.assertEqual(self.calcular(), "desconocido")

    def test_nombre_de_git_config(self):
        with mock.patch.dict("os.environ", {"GOTUTOR_USUARIO_GIT": ""}), \
             mock.patch("subprocess.run", return_value=mock.Mock(stdout="Ana Pérez\n")):
            self.assertEqual(self.calcular(), "AnaPerez")


if __name__ == "__main__":
    unittest.main()
