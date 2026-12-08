"""El lexer frente a la sección «Lexical elements» de la especificación de Go.

Cada clase corresponde a un apartado de https://go.dev/ref/spec y prueba una
forma válida y el error de cada forma inválida.
"""

import unittest

from analizador.lexico import analizar_lexico, reservadas
from analizador.punto_y_coma import VALOR_AUTOMATICO


def tipos(codigo: str) -> list[tuple[str, str]]:
    """Tokeniza `codigo` sin errores y devuelve (tipo, valor), sin los ';' insertados.

    La inserción de ';' tiene sus propias pruebas en test_punto_y_coma.py.
    """
    toks, errores = analizar_lexico(codigo)
    assert not errores, [e.mensaje for e in errores]
    return [(t.tipo, t.valor) for t in toks if t.valor != VALOR_AUTOMATICO]


def errores(codigo: str) -> list[str]:
    """Mensajes de los errores léxicos de `codigo`."""
    return [e.mensaje for e in analizar_lexico(codigo)[1]]


class RepresentacionDelCodigo(unittest.TestCase):
    def test_bom_al_inicio_se_ignora(self):
        self.assertEqual(tipos("\ufeffpackage main"), [("PACKAGE", "package"), ("ID", "main")])

    def test_bom_en_medio_es_error(self):
        self.assertIn("BOM", errores("x \ufeff y")[0])

    def test_nul_es_error(self):
        self.assertIn("NUL", errores("a\x00b")[0])


class Tokens(unittest.TestCase):
    def test_espacios_separan_tokens(self):
        self.assertEqual(tipos("a\t b\r\nc"), [("ID", "a"), ("ID", "b"), ("ID", "c")])

    def test_token_mas_largo(self):
        self.assertEqual(tipos("x+++y"),
                         [("ID", "x"), ("INCREMENTO", "++"), ("MAS", "+"), ("ID", "y")])

    def test_caracter_fuera_del_lenguaje(self):
        self.assertEqual(errores("x @ y"), ["Carácter no reconocido: '@'."])


class Comentarios(unittest.TestCase):
    def test_no_se_anidan(self):
        self.assertEqual(tipos("a /* /* */ b"), [("ID", "a"), ("ID", "b")])

    def test_bloque_cuenta_lineas(self):
        toks, _ = analizar_lexico("/* a\nb */ x")
        self.assertEqual(toks[0].linea, 2)

    def test_bloque_sin_cerrar(self):
        self.assertEqual(errores("/* abierto"), ["Comentario de varias líneas sin cerrar."])

    def test_no_empiezan_dentro_de_una_cadena(self):
        self.assertEqual(tipos('"a // b"'), [("CADENA", '"a // b"')])


class Identificadores(unittest.TestCase):
    def test_letras_unicode(self):
        self.assertEqual(tipos("año π _x9"), [("ID", "año"), ("ID", "π"), ("ID", "_x9")])

    def test_caracter_que_no_es_letra_ni_digito(self):
        self.assertIn("'²'", errores("x² := 1")[0])

    def test_empieza_con_digito(self):
        self.assertEqual(errores("2nota"), ["Número mal formado: '2nota'."])


class PalabrasClave(unittest.TestCase):
    CLAVES = ("break case chan const continue default defer else fallthrough for "
              "func go goto if import interface map package range return select "
              "struct switch type var").split()

    def test_las_25(self):
        self.assertEqual(len(self.CLAVES), 25)
        for palabra in self.CLAVES:
            self.assertEqual(tipos(palabra), [(reservadas[palabra], palabra)])

    def test_prefijo_de_clave_es_identificador(self):
        self.assertEqual(tipos("format gopher"), [("ID", "format"), ("ID", "gopher")])


class Operadores(unittest.TestCase):
    def test_todos(self):
        codigo = ("+ - * / % & | ^ << >> &^ += -= *= /= %= &= |= ^= <<= >>= &^= "
                  "&& || <- ++ -- == < > = ! ~ != <= >= := ... ( ) [ ] { } , ; . :")
        self.assertEqual([v for _, v in tipos(codigo)], codigo.split())

    def test_flecha_y_puntos(self):
        self.assertEqual([t for t, _ in tipos("ch <- f(xs...)")],
                         ["ID", "FLECHA", "ID", "PAREN_IZQ", "ID", "PUNTOS_SUSPENSIVOS", "PAREN_DER"])


class LiteralesEnteros(unittest.TestCase):
    def test_bases_y_guiones_bajos(self):
        for lit in ("42", "4_2", "0600", "0_600", "0o600", "0O600", "0xBadFace",
                    "0x_67_7a_2f", "0b1011", "170_141183_460469"):
            self.assertEqual(tipos(lit), [("ENTERO", lit)], lit)

    def test_signo_tras_hexadecimal_no_es_exponente(self):
        self.assertEqual(tipos("0xe-1"), [("ENTERO", "0xe"), ("MENOS", "-"), ("ENTERO", "1")])

    def test_invalidos(self):
        for lit in ("42_", "4__2", "0_x", "0b12", "0o8", "089", "0x"):
            self.assertEqual(errores(lit), [f"Número mal formado: '{lit}'."], lit)


class LiteralesFlotantes(unittest.TestCase):
    def test_validos(self):
        for lit in ("0.", "72.40", "072.40", "2.71828", "1.e+0", "6.67428e-11", "1E6",
                    ".25", ".12345E+5", "1_5.", "0.15e+0_2", "0x1p-2", "0x2.p10",
                    "0x1.Fp+0", "0X.8p-0", "0X_1FFFP-16"):
            self.assertEqual(tipos(lit), [("DECIMAL", lit)], lit)

    def test_invalidos(self):
        for lit in ("0x.p1", "1p-2", "0x1.5", "1_.5", "1._5", "1.5_e1", "1e"):
            self.assertEqual(errores(lit)[0], f"Número mal formado: '{lit.split('-')[0]}'.", lit)


class LiteralesImaginarios(unittest.TestCase):
    def test_validos(self):
        for lit in ("0i", "0123i", "0o123i", "0xabci", "0.i", "2.71828i", "1.e+0i",
                    "6.67428e-11i", "1E6i", ".25i", "0x1p-2i"):
            self.assertEqual(tipos(lit), [("IMAGINARIO", lit)], lit)


class LiteralesDeRuna(unittest.TestCase):
    def test_validas(self):
        for lit in ("'a'", "'ä'", "'本'", r"'\t'", r"'\000'", r"'\007'", r"'\377'",
                    r"'\x07'", r"'\xff'", r"'\u12e4'", r"'\U00101234'", r"'\''"):
            self.assertEqual(tipos(lit), [("RUNA", lit)], lit)

    def test_invalidas(self):
        casos = {
            "'aa'": "un solo carácter",
            "''": "Runa vacía",
            r"'\k'": "escape desconocida",
            r"'\xa'": "incompleto",
            r"'\0'": "incompleto",
            r"'\400'": "fuera de rango",
            r"'\uDFFF'": "suplente",
            r"'\U00110000'": "fuera de Unicode",
            "'\\\"'": "escape desconocida",
            "'a": "Runa sin cerrar",
        }
        for lit, mensaje in casos.items():
            self.assertIn(mensaje, errores(lit)[0], lit)

    def test_comentario_dentro_de_runa_no_cuenta(self):
        self.assertIn("un solo carácter", errores("'a // b'")[0])


class LiteralesDeCadena(unittest.TestCase):
    def test_interpretadas(self):
        for lit in (r'"\n"', r'"\""', '"Hello, world!\\n"', '"日本語"',
                    r'"\u65e5本\U00008a9e"', r'"\xff\u00FF"', r'"\101"'):
            self.assertEqual(tipos(lit), [("CADENA", lit)], lit)

    def test_cruda_de_varias_lineas_descarta_cr(self):
        toks, errs = analizar_lexico("`a\r\nb\\n` x")
        self.assertEqual(errs, [])
        self.assertEqual((toks[0].tipo, toks[0].valor), ("CADENA", "`a\nb\\n`"))
        self.assertEqual(toks[1].linea, 2)

    def test_invalidas(self):
        casos = {
            r'"\uD800"': "suplente",
            r'"\U00110000"': "fuera de Unicode",
            r'"\q"': "escape desconocida",
            "\"\\'\"": "escape desconocida",
            '"abierta': "Cadena de texto sin cerrar",
            "`abierta": "Cadena cruda sin cerrar",
        }
        for lit, mensaje in casos.items():
            self.assertIn(mensaje, errores(lit)[0], lit)


if __name__ == "__main__":
    unittest.main()
