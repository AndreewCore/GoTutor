"""El curso: cada reto se aprueba con su solución y con nada de lo que ya es público."""

import json
import shutil
import unittest
from pathlib import Path
from unittest import mock

import app as modulo_app
import curso
import servicio
from analizador.lexico import analizar_lexico
from app import app, limite
from curso.calificador import piezas

from .compilador import rechazados
from .test_especificacion import leer_datos

RAIZ = Path(__file__).resolve().parents[2]
RETOS = list(curso.RETOS.values())
VACIOS = {"vacío": "", "solo package": "package main\n", "main vacío": "package main\n\nfunc main() {}\n"}


def analizar(codigo: str) -> dict:
    """Resultado de las tres fases, sin logs."""
    return servicio.analizar(codigo, "main.go", escribir_logs=False)


def motivos(reto, codigo: str) -> list[str]:
    """Por qué `codigo` no aprueba el reto."""
    return curso.calificar(reto, analizar(codigo))


class PruebasContenido(unittest.TestCase):
    def test_forma(self):
        ids = [x.id for m in curso.MODULOS for x in (m, *m.retos)]
        self.assertEqual(len(ids), len(set(ids)), "hay ids repetidos")
        for m in curso.MODULOS:
            with self.subTest(m.id):
                self.assertRegex(m.id, r"^[a-z0-9]+(-[a-z0-9]+)*$")
                self.assertTrue(m.explicacion and m.nota and m.secciones)
                # Cada módulo tiene retos de los dos tipos.
                self.assertEqual({r.tipo for r in m.retos}, {"corrige", "provoca"})
                for r in m.retos:
                    self.assertRegex(r.id, r"^[a-z0-9]+(-[a-z0-9]+)*$")
                    self.assertIn(r.caso, curso.CASOS)
                    self.assertTrue(r.pide and all(r.pistas))
                    self.assertEqual(r.error is not None, r.tipo == "provoca")

    def test_cada_caso_del_catalogo_esta_en_un_modulo(self):
        """Y en uno solo, para que recorrer los módulos sea recorrer el catálogo."""
        casos = [id_ for m in curso.publico() for id_ in m["casos"]]
        self.assertEqual(sorted(casos), sorted(curso.CASOS))

    def test_cada_codigo_es_de_un_solo_caso(self):
        """Un caso visto se reconoce por su código."""
        for id_, caso in curso.CASOS.items():
            self.assertEqual(curso.caso_de(caso["codigo"]), id_)

    def test_los_ejemplos_no_tienen_errores(self):
        for m in curso.MODULOS:
            with self.subTest(m.id):
                self.assertEqual({d["estado"] for d in analizar(m.ejemplo)["fases"].values()}, {"ok"})

    def test_los_fragmentos_se_parten_como_en_el_analizador(self):
        for r in RETOS:
            for forma in (f.replace("…", "x") for p in (*r.pide, *filter(None, [r.error])) for f in p.formas):
                with self.subTest(reto=r.id, forma=forma):
                    tokens, errores = analizar_lexico(forma)
                    self.assertEqual(errores, [])
                    self.assertEqual(list(piezas(forma)), [t.valor for t in tokens if t.valor != r"\n"])

    def test_contra_el_compilador(self):
        """Go acepta los ejemplos y las soluciones de corregir, y rechaza lo demás que tiene errores."""
        programas = {(m.id, "ejemplo"): m.ejemplo for m in curso.MODULOS}
        programas |= {(r.id, campo): getattr(r, campo) for r in RETOS for campo in ("inicial", "solucion")}
        malos = {(r.id, "inicial" if r.tipo == "corrige" else "solucion") for r in RETOS}
        self.assertEqual(rechazados(programas), malos)


class PruebasRetos(unittest.TestCase):
    def test_la_solucion_aprueba(self):
        for r in RETOS:
            with self.subTest(r.id):
                self.assertEqual(motivos(r, r.solucion), [])

    def test_el_codigo_inicial_no_aprueba(self):
        for r in RETOS:
            with self.subTest(r.id):
                resultado = analizar(r.inicial)
                self.assertTrue(curso.calificar(r, resultado))
                reglas = {(e["fase"], e["regla"]) for d in resultado["fases"].values() for e in d["errores"]}
                # El de corregir trae el error de su caso; el de provocar empieza sin errores.
                self.assertTrue(curso.objetivo(r) in reglas if r.tipo == "corrige" else not reglas, reglas)

    def test_un_programa_vacio_no_aprueba(self):
        for r in RETOS:
            for nombre, codigo in VACIOS.items():
                with self.subTest(reto=r.id, programa=nombre):
                    self.assertTrue(motivos(r, codigo))

    def test_borrar_lo_que_falla_no_aprueba(self):
        """Quitar una línea cualquiera, o todas las que tienen errores, no es corregir."""
        for r in (r for r in RETOS if r.tipo == "corrige"):
            lineas = r.inicial.splitlines()
            fallan = {e["linea"] - 1 for d in analizar(r.inicial)["fases"].values() for e in d["errores"]}
            for quitar in [fallan, *({i} for i in range(len(lineas)))]:
                codigo = "\n".join(x for i, x in enumerate(lineas) if i not in quitar) + "\n"
                with self.subTest(reto=r.id, sin=sorted(i + 1 for i in quitar)):
                    self.assertTrue(motivos(r, codigo))

    def test_comentar_lo_pedido_no_aprueba(self):
        """Los comentarios y las cadenas no cuentan como código."""
        for r in RETOS:
            comentado = "package main\n\n" + "".join(f"// {x}\n" for x in r.solucion.splitlines()) + "\nfunc main() {}\n"
            with self.subTest(r.id):
                self.assertTrue(motivos(r, comentado))

    @unittest.skipUnless(shutil.which("node"), "se necesita Node para leer especificacion.js")
    def test_lo_publico_no_aprueba(self):
        """Ni el catálogo, ni la documentación, ni los ejemplos del curso resuelven un reto si se copian tal cual."""
        publicos = {(c["id"], campo): c[campo] for c in curso.CASOS.values() for campo in ("codigo", "corregido")}
        publicos |= {("especificación", ej["id"]): ej["codigo"] for ej in leer_datos()["ejemplos"]}
        publicos |= {(m.id, "ejemplo"): m.ejemplo for m in curso.MODULOS}
        publicos |= {(p.name, ""): p.read_text(encoding="utf-8") for p in (RAIZ / "algoritmos").glob("*.go")}
        publicos |= {(r.id, "inicial"): r.inicial for r in RETOS}
        self.assertGreater(len(publicos), 400)
        for clave, codigo in publicos.items():
            resultado = analizar(codigo)
            for r in RETOS:
                with self.subTest(publico=clave, reto=r.id):
                    self.assertTrue(curso.calificar(r, resultado))


class PruebasCalificador(unittest.TestCase):
    def setUp(self):
        self.corrige = curso.RETOS["declaraciones-saldo"]
        self.provoca = curso.RETOS["declaraciones-sin-usar"]

    def test_no_depende_del_mensaje(self):
        """Si cambia la redacción de un error, el reto se sigue aprobando."""
        resultado = analizar(self.provoca.solucion)
        for e in resultado["fases"]["sem"]["errores"]:
            e["mensaje"] = e["sugerencia"] = "otro texto"
        self.assertEqual(curso.calificar(self.provoca, resultado), [])
        for e in resultado["fases"]["sem"]["errores"]:
            e["regla"] = "Canales"
        self.assertIn("«Canales»", curso.calificar(self.provoca, resultado)[0])

    def test_el_error_pedido_tiene_que_ser_el_unico(self):
        codigo = self.provoca.solucion.replace("intentos := 3\n", "intentos := 3\n\tvar n int = \"uno\"\n\t_ = n\n")
        self.assertIn("Deja solo el error pedido", motivos(self.provoca, codigo)[0])

    def test_el_error_tiene_que_estar_donde_se_pide(self):
        """Otro error de la misma regla no cuenta, ni solo ni junto al pedido."""
        for codigo in (self.provoca.inicial, self.provoca.solucion):
            codigo = codigo.replace("intentos := 3\n", "intentos := 3\n\totra := 1\n")
            self.assertIn("en otro lugar", motivos(self.provoca, codigo)[0])
        # Tampoco en la misma línea.
        codigo = self.provoca.inicial.replace("intentos := 3\n", "intentos := 3; otra := 1\n")
        self.assertIn("en otro lugar", motivos(self.provoca, codigo)[0])
        abierta = curso.RETOS["literales-abierta"]
        codigo = abierta.inicial.replace("Println(saludo)\n", 'Println(saludo)\n\tfmt.Println("x)\n')
        self.assertIn("en otro lugar", motivos(abierta, codigo)[0])

    def test_formas_equivalentes(self):
        """Lo que se cambia en la solución, y si el programa todavía cumple lo pedido."""
        for id_, viejo, nuevo, aprueba in (
            ("expresiones-rango", "edad >= 13 && edad <= 19", "(20 > edad && (12 < edad))", True),
            ("expresiones-rango", "edad >= 13 && edad <= 19", "edad >= 13 || edad <= 19", False),
            ("expresiones-etiqueta", 'fmt.Sprint("Precio: ", precio)', 'fmt.Sprintf("%s%d", "Precio: ", precio)', True),
            ("control-stock", "if stock > 0 {", "if (1 <= stock) {", True),
            ("control-stock", "if stock > 0 {", "if stock > 0 {} else {", False),
            ("tipos-promedio", "float64(suma) / float64(cantidad)", "(float64(suma) / float64(cantidad))", True),
            ("structs-puntero", "&Contador{valor: 10}", "&Contador{10}", True),
            ("structs-puntero", "&Contador{valor: 10}", "&Contador{}", False),
            ("colecciones-ultima", "notas[2]", "notas[len(notas)-1]", True),
            ("concurrencia-defer", "defer despedir()", 'fmt.Println("Inicio")\n\tdefer despedir()', False),
            *(("tipos-constante", "impuesto = 12", f"impuesto {op} 4", True) for op in ("%=", "&=", "|=", "^=", "&^=", "<<=", ">>=")),
        ):
            with self.subTest(id_, nuevo=nuevo):
                reto = curso.RETOS[id_]
                self.assertIn(viejo, reto.solucion)
                self.assertEqual(motivos(reto, reto.solucion.replace(viejo, nuevo)) == [], aprueba)

    def test_los_enteros_se_comparan_por_valor(self):
        millon = curso.RETOS["literales-millon"]
        for numero, aprueba in (("10_00_000", True), ("0xF4240", True), ("0o3641100", True), ("03641100", True),
                                ("1_000_001", False), ("100_000", False), ("1e6", False)):
            with self.subTest(numero):
                self.assertEqual(motivos(millon, millon.solucion.replace("1_000_000", numero)) == [], aprueba)
        # `_120` es un nombre, no un número.
        codigo = self.corrige.solucion.replace("saldo = saldo - 120", "saldo -= _120") + "\nconst _120 = 1\n"
        self.assertEqual(len(motivos(self.corrige, codigo)), 1)

    def test_una_palabra_reservada_y_no_cualquier_token(self):
        reservada = curso.RETOS["tokens-reservada"]
        for nombre, aprueba in (("range", True), ("type", True), ("map", True), ("func", True), (",", False), ("2", False), ("limite", False)):
            with self.subTest(nombre):
                self.assertEqual(motivos(reservada, reservada.inicial.replace("limite := 10", f"{nombre} := 10")) == [], aprueba)

    def test_el_punto_y_coma_es_opcional_antes_de_la_llave(self):
        codigo = self.corrige.solucion.replace("saldo)\n}", "saldo) }")
        self.assertEqual(motivos(self.corrige, codigo), [])

    def test_no_importan_los_espacios_ni_los_comentarios(self):
        codigo = self.corrige.solucion.replace("saldo = saldo - 120", "saldo=saldo /* retiro */ -120 ;")
        self.assertEqual(motivos(self.corrige, codigo), [])

    def test_lo_pedido_tiene_que_estar_en_su_funcion(self):
        codigo = self.corrige.solucion.replace("func main()", "func otra()") + "\nfunc main() {}\n"
        self.assertEqual(len(motivos(self.corrige, codigo)), len(self.corrige.pide))

    def test_la_instruccion_termina_donde_se_pide(self):
        codigo = self.corrige.solucion.replace("saldo - 120", "saldo - 120 + 120")
        self.assertEqual(len(motivos(self.corrige, codigo)), 1)

    def test_lo_pedido_dentro_de_una_cadena_no_cuenta(self):
        codigo = self.corrige.solucion.replace("saldo = saldo - 120", 'fmt.Println("saldo = saldo - 120 ;")')
        self.assertEqual(len(motivos(self.corrige, codigo)), 1)

    def test_un_fallo_del_analizador_no_aprueba(self):
        resultado = analizar(self.corrige.solucion)
        resultado["fases"]["sem"]["estado"] = "no_impl"
        self.assertTrue(curso.calificar(self.corrige, resultado))


class PruebasApi(unittest.TestCase):
    def setUp(self):
        limite.reiniciar()
        self.cliente = app.test_client()
        self.reto = curso.RETOS["declaraciones-saldo"]

    def calificar(self, id_reto=None, **cuerpo):
        """Envía un intento."""
        return self.cliente.post(f"/api/curso/retos/{id_reto or self.reto.id}", json=cuerpo)

    def test_el_curso_no_incluye_soluciones_ni_pistas(self):
        r = self.cliente.get("/api/curso")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([m["id"] for m in r.json["modulos"]], [m.id for m in curso.MODULOS])
        claves = {k for m in r.json["modulos"] for reto in m["retos"] for k in reto}
        self.assertEqual(claves, {"id", "tipo", "titulo", "enunciado", "inicial", "pide", "regla", "error", "pistas"})
        textos = json.dumps(r.json, ensure_ascii=False)
        for reto in RETOS:
            self.assertNotIn(json.dumps(reto.solucion, ensure_ascii=False), textos)
            for pista in reto.pistas:
                self.assertNotIn(json.dumps(pista, ensure_ascii=False), textos)

    def test_calificar(self):
        r = self.calificar(codigo=self.reto.solucion)
        self.assertEqual((r.status_code, r.json["aprobado"], r.json["motivos"]), (200, True, []))
        self.assertEqual(r.json["solucion"], self.reto.solucion)
        r = self.calificar(codigo=self.reto.inicial.replace("\n", "\r\n"))
        self.assertFalse(r.json["aprobado"])
        self.assertEqual(r.json["fases"]["sem"]["errores"][0]["linea"], 7)
        self.assertNotIn("solucion", r.json)

    def test_peticiones_mal_formadas(self):
        self.assertEqual(self.calificar("no-existe", codigo="").status_code, 404)
        self.assertEqual(self.calificar().status_code, 400)
        self.assertEqual(self.calificar(codigo=5).status_code, 400)
        self.assertEqual(self.calificar(codigo="x" * (modulo_app.MAX_CODIGO + 1)).status_code, 413)

    def test_un_programa_muy_anidado(self):
        """Cabe en los límites del análisis, pero no en los del lector de JSON."""
        codigo = "package main\n\nvar x = " + "(" * 900 + "1" + ")" * 900 + "\n\nfunc main() {}\n"
        self.assertIn(self.calificar(codigo=codigo).status_code, (200, 422))
        with mock.patch.object(modulo_app.aislamiento, "analizar", return_value=b"[" * 200_000):
            self.assertEqual(self.calificar(codigo="").status_code, 422)

    def test_comparte_el_limite_de_analisis(self):
        with mock.patch.object(limite, "espera", return_value=3):
            r = self.calificar(codigo="")
        self.assertEqual((r.status_code, r.headers["Retry-After"]), (429, "3"))

    def test_el_codigo_no_llega_a_los_logs(self):
        """Ni con los logs encendidos, como en `python app.py`."""
        with mock.patch.dict(app.config, LOGS=True), \
                mock.patch.object(modulo_app.aislamiento, "analizar", wraps=modulo_app.aislamiento.analizar) as analizar_aislado:
            self.calificar(codigo=self.reto.solucion)
        self.assertIs(analizar_aislado.call_args.args[2], False)


class PruebasAyuda(unittest.TestCase):
    def setUp(self):
        limite.reiniciar()
        self.cliente = app.test_client()
        self.reto = curso.RETOS["declaraciones-saldo"]

    def pedir(self, pase=None, reto=None):
        """Pide la ayuda que sigue."""
        return self.cliente.post(f"/api/curso/retos/{reto or self.reto.id}/ayuda", json={"pase": pase})

    def intentar(self, codigo, pase=None):
        """Envía un intento y devuelve su pase."""
        return self.cliente.post(f"/api/curso/retos/{self.reto.id}", json={"codigo": codigo, "pase": pase}).json["pase"]

    def las_tres(self, pase=None):
        """Pide las tres pistas y devuelve los textos y el último pase."""
        textos = []
        for _ in range(3):
            r = self.pedir(pase).json
            textos.append((r["tipo"], r["texto"]))
            pase = r["pase"]
        return textos, pase

    def test_las_pistas_van_en_orden_y_la_solucion_al_final(self):
        textos, pase = self.las_tres()
        self.assertEqual(textos, [("pista", p) for p in self.reto.pistas])
        # Sin un intento propio no hay solución.
        r = self.pedir(pase)
        self.assertEqual(r.status_code, 409)
        self.assertNotIn("texto", r.json)
        # El código inicial o uno vacío no son un intento, ni con otros espacios.
        for codigo in ("", " \n", self.reto.inicial, self.reto.inicial.replace("\t", "  ").replace("\n", "\r\n")):
            self.assertEqual(self.pedir(self.intentar(codigo, pase)).status_code, 409)
        r = self.pedir(self.intentar(self.reto.inicial.replace("120", "12"), pase))
        self.assertEqual((r.status_code, r.json["tipo"], r.json["texto"]), (200, "solucion", self.reto.solucion))

    def test_el_intento_puede_ir_antes_de_las_pistas(self):
        textos, pase = self.las_tres(self.intentar("package main\n"))
        self.assertEqual([t for t, _ in textos], ["pista"] * 3)
        self.assertEqual(self.pedir(pase).json["tipo"], "solucion")

    def test_un_pase_que_no_es_valido_empieza_de_cero(self):
        _, bueno = self.las_tres(self.intentar("package main\n"))
        self.assertTrue(bueno.startswith("3i."))
        firma = bueno.partition(".")[2]
        ajeno = curso.Pases("otra clave").dar(self.reto, curso.Avance(3, True))
        for malo in (None, 5, [], "", ".", "3i", "3i.", f"3i.{'0' * 64}", f"2i.{firma}", f"3-.{firma}", f"3i.{firma}ñ", ajeno):
            with self.subTest(pase=malo):
                self.assertEqual(self.pedir(malo).json["numero"], 1)
        # Ni vale para otro reto.
        self.assertEqual(self.pedir(bueno, "tokens-moneda").json["numero"], 1)

    def test_el_secreto_se_comparte_entre_servidores_y_no_se_ve(self):
        avance = curso.Avance(2, False)
        pase = curso.Pases("SECRETO").dar(self.reto, avance)
        self.assertEqual(curso.Pases("SECRETO").leer(self.reto, pase), avance)
        self.assertNotIn("SECRETO", pase)
        self.assertEqual(curso.Pases().leer(self.reto, pase), curso.Avance())
        # Sin un secreto de verdad, la firma no se puede adivinar.
        for vacio in ("", " ", "\n\t "):
            self.assertEqual(curso.Pases(vacio).leer(self.reto, curso.Pases(vacio).dar(self.reto, avance)), curso.Avance())

    def test_reto_inexistente_y_limite(self):
        self.assertEqual(self.pedir(reto="no-existe").status_code, 404)
        with mock.patch.object(limite, "espera", return_value=3):
            self.assertEqual(self.pedir().status_code, 429)


if __name__ == "__main__":
    unittest.main()
