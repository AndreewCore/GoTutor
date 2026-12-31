"""Proceso hijo con límites (aislamiento.py, trabajador.py) y batería de entradas hostiles.

La batería pasa por la API real: toda entrada debe terminar en una respuesta
controlada (nunca un 500) y el servidor debe seguir atendiendo.
"""

import json
import os
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import aislamiento
import servicio
from app import MAX_CODIGO, app, limite

VALIDO = 'package main\n\nimport "fmt"\n\nfunc main() {\n\tfmt.Println("hola")\n}\n'


def en_main(cuerpo: str) -> str:
    """Programa cuyo main tiene el cuerpo dado."""
    return f"package main\n\nfunc main() {{\n{cuerpo}\n}}\n"


def expresion(texto: str) -> str:
    """Programa que asigna la expresión dada a una variable."""
    return en_main(f"\tx := {texto}\n\t_ = x")


def genericos_dobles(n: int) -> str:
    """Tipos que duplican su tamaño en cada línea: el último mide 2**n."""
    lineas = "\n".join(f"\tx{i + 1} := doble(x{i})" for i in range(n))
    return ("package main\n\ntype Par[A, B any] struct {\n\ta A\n\tb B\n}\n\n"
            "func doble[T any](x T) Par[T, T] { return Par[T, T]{x, x} }\n\n"
            f"func main() {{\n\tx0 := 1\n{lineas}\n\t_ = x{n}\n}}\n")


# nombre -> código. Con "N" en el tamaño quedan muy por encima de los topes.
HOSTILES = {
    "paréntesis": expresion("(" * 5000 + "1" + ")" * 5000),
    "paréntesis sin cerrar": expresion("(" * 40000),
    "suma larga": expresion("1+" * 5000 + "1"),
    "signos": expresion("- " * 5000 + "1"),
    "bloques": en_main("{\n" * 4000 + "}\n" * 4000),
    "else if": en_main("if true {}" + " else if true {}" * 3000),
    "funciones anidadas": en_main("func() {\n" * 2000 + "}()\n" * 2000),
    "llamadas anidadas": expresion("f(" * 5000 + ")" * 5000),
    "slices de slices": en_main("var x " + "[]" * 9000 + "int\n_ = x"),
    "punteros": en_main("var x " + "*" * 9000 + "int\n_ = x"),
    "literales anidados": expresion("[]any{" * 3000 + "}" * 3000),
    "tipos func anidados": en_main("var x " + "func(" * 3000 + ")" * 3000 + "\n_ = x"),
    "structs anidados": en_main("var x " + "struct{a " * 3000 + "int" + "}" * 3000 + "\n_ = x"),
    "selectores": expresion("a" + ".b" * 9000),
    "índices": expresion("a" + "[0]" * 6000),
    "muchas sentencias": en_main("x++\n" * 24000),
    "caracteres ilegales": "@" * MAX_CODIGO,
    "número enorme": expresion("9" * 90000),
    "desplazamiento enorme": expresion("1 << 1000000000000"),
    "exponente enorme": expresion("1e999999999999"),
    "exponente hexadecimal enorme": expresion("0x1p999999999999"),
    "constantes que se elevan": en_main(
        "const c0 = 1 << 400\n" + "\n".join(f"const c{i + 1} = c{i} * c{i}" for i in range(300))),
    "arreglo enorme": en_main("var x [1 << 40][1 << 40]int\n_ = x"),
    "genéricos que se duplican": genericos_dobles(60),
    "genérico infinito": "package main\n\ntype T[P any] struct{ f *T[T[P]] }\n\nfunc main() {\n\tvar x T[int]\n\t_ = x\n}\n",
    "texto enorme": expresion('"' + "a" * 95000 + '"'),
    "cadena sin cerrar": expresion('"' + "\\" * 90000),
    "comentario sin cerrar": "/*" * 50000,
    "nulos": "\x00" * 50000,
    "unicode raro": expresion('"\u202e\u2066\ufeff\U0001f468\u200d\U0001f469"') + "\u202e\ufeff" * 20000,
    "suplentes sueltos": "package main\n" + "\ud800" * 20000,
    "marcas combinadas": "package main\nvar a" + "\u0301" * 90000 + " int\n",
    "solo saltos": "\n" * MAX_CODIGO,
}


class PruebasBateria(unittest.TestCase):
    def test_entradas_hostiles(self):
        """Cada entrada termina en 200 o en un 422 con mensaje, y ninguna fase queda en 'fallo'."""
        limite.reiniciar()

        def pedir(caso):
            """Envía un caso y devuelve su nombre y la respuesta."""
            i, (nombre, codigo) = caso
            ip = f"10.0.0.{i}"  # una por caso, para que ninguno espere por el cupo de un cliente
            return nombre, app.test_client().post("/api/analizar", json={"codigo": codigo},
                                                  environ_base={"REMOTE_ADDR": ip})

        # En paralelo, como llegarían de verdad; no más que los cupos, para no medir la cola.
        with ThreadPoolExecutor(aislamiento.SIMULTANEOS) as hilos:
            for nombre, r in hilos.map(pedir, enumerate(HOSTILES.items(), 1)):
                with self.subTest(caso=nombre):
                    self.assertIn(r.status_code, (200, 422), r.get_data(as_text=True)[:300])
                    if r.status_code == 422:
                        self.assertTrue(r.json["error"])
                        continue
                    datos = json.loads(r.data)
                    for fase in datos["fases"].values():
                        self.assertNotEqual(fase["estado"], "fallo", fase["errores"][:1])
                        self.assertLessEqual(len(fase["errores"]), servicio.MAX_ERRORES + 1)

        # El servidor sigue sano y el siguiente alumno recibe un resultado normal.
        r = app.test_client().post("/api/analizar", json={"codigo": VALIDO})
        self.assertEqual([f["estado"] for f in r.json["fases"].values()], ["ok"] * 3)


class PruebasTopes(unittest.TestCase):
    def estados(self, codigo):
        """Analiza en este proceso y devuelve los estados y la respuesta."""
        r = servicio.analizar(codigo, escribir_logs=False)
        return [r["fases"][f]["estado"] for f in servicio.FASES], r

    def test_tokens(self):
        """RBVA alrededor de MAX_TOKENS."""
        total = len(self.estados(VALIDO)[1]["tokens"])
        for tope, esperado in ((total + 1, "ok"), (total, "ok"), (total - 1, "error")):
            with self.subTest(tope=tope), mock.patch.object(servicio, "MAX_TOKENS", tope):
                estados, r = self.estados(VALIDO)
                self.assertEqual(estados[0], esperado)
                self.assertLessEqual(len(r["tokens"]), tope)
        self.assertIn("tokens", r["fases"]["lex"]["errores"][0]["mensaje"])

    def test_anidamiento(self):
        """El error señala la línea, y un programa hondo pero razonable pasa las tres fases."""
        self.assertEqual(self.estados(expresion("(" * 900 + "1" + ")" * 900))[0], ["ok"] * 3)
        estados, r = self.estados(expresion("(" * 1100 + "1" + ")" * 1100))
        self.assertEqual(estados, ["ok", "error", "pendiente"])
        self.assertEqual(r["fases"]["syn"]["errores"][0]["linea"], 4)
        self.assertIsNone(r["ast"])

    def test_errores(self):
        """Se muestran MAX_ERRORES y un aviso con los que faltan."""
        for sobran in (0, 1):
            with self.subTest(sobran=sobran):
                errores = self.estados("@" * (servicio.MAX_ERRORES + sobran))[1]["fases"]["lex"]["errores"]
                self.assertEqual(len(errores), servicio.MAX_ERRORES + sobran)
        self.assertIn("1 errores más", errores[-1]["mensaje"])


class PruebasProceso(unittest.TestCase):
    def hijo(self, programa: str) -> None:
        """Hace que el proceso hijo sea el programa de Python dado, con los límites reales."""
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        archivo = Path(carpeta.name) / "hijo.py"
        archivo.write_text(f"import sys\nsys.path.append({str(Path(aislamiento.__file__).parent)!r})\n"
                           f"import trabajador\n{programa}\n", encoding="utf-8")
        parche = mock.patch.object(aislamiento, "TRABAJADOR", archivo)
        parche.start()
        self.addCleanup(parche.stop)

    def test_mismo_resultado_que_en_el_servidor(self):
        self.assertEqual(json.loads(aislamiento.analizar(VALIDO, "x.go")),
                         servicio.analizar(VALIDO, "x.go", escribir_logs=False))

    def test_sin_secretos_en_el_entorno(self):
        self.hijo("import json, os; print(json.dumps(dict(os.environ)))")
        with mock.patch.dict(os.environ, {"CLAVE_FIREBASE": "secreto"}):
            entorno = json.loads(aislamiento.analizar(""))
        # LC_CTYPE lo agrega el propio Python al arrancar.
        self.assertLessEqual(set(entorno), {*aislamiento.ENTORNO_PERMITIDO, "LC_CTYPE"})

    def test_tiempo_maximo(self):
        self.hijo("import time; time.sleep(60)")
        with mock.patch.object(aislamiento, "SEGUNDOS", 0.5), \
             self.assertRaisesRegex(aislamiento.AnalisisInterrumpido, "tardó"):
            aislamiento.analizar("")

    @unittest.skipUnless(sys.platform == "linux", "los límites del sistema se garantizan en Linux")
    def test_limites_del_sistema(self):
        casos = {
            "tardó": "trabajador.SEGUNDOS_CPU = 1\ntrabajador._limitar(False)\nwhile True: pass",
            "memoria": "trabajador._limitar(False)\ntry: bytearray(2 ** 30)\n"
                       "except MemoryError: sys.exit(trabajador.SALIDA_MEMORIA)",
            "demasiado grande": "sys.exit(trabajador.SALIDA_GRANDE)",
            "inesperada": "import os; os.abort()",
        }
        for mensaje, programa in casos.items():
            with self.subTest(mensaje=mensaje):
                self.hijo("import resource; resource.setrlimit(resource.RLIMIT_CORE, (0, 0))\n" + programa)
                with self.assertRaisesRegex(aislamiento.AnalisisInterrumpido, mensaje):
                    aislamiento.analizar("")

    @unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0, "root no tiene límite de procesos")
    def test_no_puede_crear_procesos_ni_escribir_datos(self):
        self.hijo("import json, os, tempfile\ntrabajador._limitar(False)\nnegado = []\n"
                  "try: os.fork()\nexcept OSError: negado.append('fork')\n"
                  "try:\n    with tempfile.TemporaryFile() as f: f.write(b'x')\n"
                  "except OSError: negado.append('archivo')\nprint(json.dumps(negado))")
        self.assertEqual(json.loads(aislamiento.analizar("")), ["fork", "archivo"])

    def test_peticiones_simultaneas_no_se_mezclan(self):
        nombres = [f"variable{i}" for i in range(8)]
        # Un cliente por petición: con uno solo, la mitad esperaría un cupo y una máquina lenta la rechazaría.
        with ThreadPoolExecutor(aislamiento.SIMULTANEOS) as hilos:
            respuestas = hilos.map(lambda n: aislamiento.analizar(en_main(f"\t{n}()"), cliente=n), nombres)
            for nombre, r in zip(nombres, respuestas):
                errores = json.loads(r)["fases"]["sem"]["errores"]
                self.assertEqual(len(errores), 1)
                self.assertIn(nombre, errores[0]["mensaje"])

    def test_cupos(self):
        """Un cliente no ocupa todos los cupos, y nadie pasa del total."""
        a, b, c = (aislamiento._cupo(x) for x in "abc")
        with mock.patch.multiple(aislamiento, SIMULTANEOS=2, POR_CLIENTE=1, ESPERA_CUPO=0.01):
            with a:
                with self.assertRaises(aislamiento.ServidorOcupado), aislamiento._cupo("a"):
                    pass
                with b, self.assertRaises(aislamiento.ServidorOcupado), c:
                    pass
            with aislamiento._cupo("a"):
                pass
        self.assertEqual(dict(aislamiento._en_curso), {})

    def test_la_cola_tiene_tope(self):
        """Una ráfaga de un cliente se rechaza al momento: no deja sin hilos al servidor."""
        def pedir(_):
            """Pide un cupo y dice cuánto tardó en ser rechazado."""
            inicio = time.monotonic()
            with self.assertRaises(aislamiento.ServidorOcupado), aislamiento._cupo("a"):
                pass
            return time.monotonic() - inicio

        with mock.patch.multiple(aislamiento, POR_CLIENTE=1, COLA_POR_CLIENTE=2, ESPERA_CUPO=0.5), \
             aislamiento._cupo("a"), ThreadPoolExecutor(10) as hilos:
            esperas = list(hilos.map(pedir, range(10)))
        self.assertEqual(sum(t >= 0.5 for t in esperas), 2)
        self.assertEqual(dict(aislamiento._en_cola), {})

    def test_un_analisis_interrumpido_devuelve_su_cupo(self):
        with mock.patch.object(aislamiento, "SEGUNDOS", 0), \
             self.assertRaises(aislamiento.AnalisisInterrumpido):
            aislamiento.analizar(VALIDO)
        self.assertEqual(dict(aislamiento._en_curso), {})

    def test_logs_que_no_se_pueden_escribir(self):
        """Un disco lleno no invalida el análisis."""
        with mock.patch("bitacora.escribir", side_effect=OSError("lleno")), mock.patch("builtins.print"):
            r = servicio.analizar(VALIDO, escribir_logs=True)
        self.assertEqual((r["logs"], r["fases"]["sem"]["estado"]), ([], "ok"))

    def test_logs_solo_si_se_piden(self):
        """Con logs, el hijo los escribe con el usuario que resolvió el servidor."""
        self.assertEqual(json.loads(aislamiento.analizar(VALIDO))["logs"], [])
        with tempfile.TemporaryDirectory() as carpeta:
            self.hijo("import json, pathlib, bitacora, servicio\n"
                      f"bitacora.CARPETA = pathlib.Path({carpeta!r})\nsys.exit(trabajador.main())")
            with mock.patch("bitacora.usuario_git", return_value="prueba"):
                logs = json.loads(aislamiento.analizar(VALIDO, escribir_logs=True))["logs"]
            self.assertEqual(len(list(Path(carpeta).iterdir())), 3)
        self.assertTrue(all("-prueba-" in ruta for ruta in logs), logs)


if __name__ == "__main__":
    unittest.main()
