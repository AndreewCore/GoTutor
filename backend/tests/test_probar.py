"""Los scripts probar_*.py, que generan el log de cada entrega.

Cada uno debe escribir solo el log de su fase, devolver 0 si su fase corrió
(con o sin errores del código Go) y 1 si una fase anterior falló.
"""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bitacora
import probar_lexico
import probar_semantico
import probar_sintactico

ALGORITMOS = Path(__file__).resolve().parents[2] / "algoritmos"


class PruebasScripts(unittest.TestCase):
    def setUp(self):
        """Logs en una carpeta temporal; la variable de entorno se restaura al terminar."""
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.logs = Path(carpeta.name)
        for parche in (mock.patch.object(bitacora, "CARPETA", self.logs),
                       mock.patch.object(bitacora, "usuario_git", return_value="prueba"),
                       mock.patch.dict(os.environ)):
            parche.start()
            self.addCleanup(parche.stop)

    def correr(self, script, archivo: str, *extra: str) -> tuple[int, str]:
        """Ejecuta `script.main` sobre un archivo de algoritmos/; devuelve (código, salida)."""
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            codigo = script.main([str(ALGORITMOS / archivo), *extra])
        return codigo, salida.getvalue()

    def logs_escritos(self) -> list[str]:
        """Fase de cada log escrito (lexico, sintactico o semantico)."""
        return sorted(p.name.split("-")[0] for p in self.logs.iterdir())

    def test_cada_script_escribe_solo_su_log(self):
        for script, fase in ((probar_lexico, "lexico"), (probar_sintactico, "sintactico"),
                             (probar_semantico, "semantico")):
            with self.subTest(fase=fase):
                for log in self.logs.iterdir():
                    log.unlink()
                codigo, _ = self.correr(script, "algoritmo1.go")
                self.assertEqual(codigo, 0)
                self.assertEqual(self.logs_escritos(), [fase])

    def test_errores_de_su_fase_devuelven_cero(self):
        for script, archivo in ((probar_lexico, "algoritmo1_error1.go"),
                                (probar_sintactico, "algoritmo1_errorsyn1.go"),
                                (probar_semantico, "algoritmo1_errorsem1.go")):
            with self.subTest(archivo=archivo):
                codigo, salida = self.correr(script, archivo)
                self.assertEqual(codigo, 0)
                self.assertRegex(salida, r"\[\d+:\d+\]")

    def test_fase_anterior_con_errores_devuelve_uno(self):
        for script, archivo in ((probar_sintactico, "algoritmo1_error1.go"),
                                (probar_semantico, "algoritmo1_errorsyn1.go")):
            with self.subTest(archivo=archivo):
                for log in self.logs.iterdir():
                    log.unlink()
                codigo, _ = self.correr(script, archivo)
                self.assertEqual(codigo, 1)
                self.assertEqual(self.logs_escritos(), [])

    def test_opcion_usuario(self):
        self.correr(probar_lexico, "algoritmo1.go", "--usuario", "Ana Pérez")
        self.assertEqual(os.environ["GOTUTOR_USUARIO_GIT"], "Ana Pérez")


if __name__ == "__main__":
    unittest.main()
