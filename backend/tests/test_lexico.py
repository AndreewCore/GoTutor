"""El lexer frente a la sección «Lexical elements» de la especificación de Go.

Cada clase corresponde a un apartado de https://go.dev/ref/spec y prueba una
forma válida y el error de cada forma inválida. Las clases `Limites*` aplican
análisis de valores límite robusto (RBVA): para cada rango (dígitos de una
base, valor de un escape, cantidad de caracteres) se prueba justo por debajo,
en, y justo por encima de cada extremo.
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


def sugerencia(codigo: str) -> str:
    """Sugerencia del primer error léxico de `codigo`."""
    return analizar_lexico(codigo)[1][0].sugerencia


class RepresentacionDelCodigo(unittest.TestCase):
    def test_bom_al_inicio_se_ignora(self):
        self.assertEqual(tipos("\ufeffpackage main"), [("PACKAGE", "package"), ("ID", "main")])

    def test_bom_en_medio_es_error(self):
        self.assertIn("BOM", errores("x \ufeff y")[0])

    def test_nul_es_error(self):
        self.assertIn("NUL", errores("a\x00b")[0])

    def test_caracteres_ilegales_dentro_de_literales_y_comentarios(self):
        # Go los rechaza en cualquier lugar, no solo entre tokens.
        for codigo in ('"a\x00b"', "'\x00'", "`a\x00`", "// a\x00", "/* \x00 */"):
            with self.subTest(codigo=codigo):
                self.assertEqual(errores(codigo), ["Carácter NUL (U+0000) en el código."])
        for codigo in ('"a\ufeffb"', "// c\ufeff", "/* \ufeff */"):
            with self.subTest(codigo=codigo):
                self.assertIn("BOM", errores(codigo)[0])
        for codigo in ('"a\udcffb"', "// \udcff", '"\udcff x" + y'):
            with self.subTest(codigo=codigo):
                self.assertIn("UTF-8", errores(codigo)[0])

    def test_posicion_del_caracter_ilegal(self):
        e = analizar_lexico('x := 1\n/* a\nb\x00 */')[1][0]
        self.assertEqual((e.linea, e.columna), (3, 2))

    def test_byte_invalido_no_rompe_las_columnas(self):
        toks, _ = analizar_lexico('"\udcff" + y')
        self.assertEqual([t.columna for t in toks][:3], [1, 5, 7])

    def test_retorno_de_carro_suelto_es_espacio(self):
        self.assertEqual(tipos("x\r+y"), [("ID", "x"), ("MAS", "+"), ("ID", "y")])


class TokensMalFormados(unittest.TestCase):
    # Como go/scanner, un literal mal formado sigue siendo un token: el ';'
    # se inserta tras él y el sintáctico no ve una línea incompleta.
    def test_siguen_siendo_tokens(self):
        for codigo, tipo in (("1e", "ENTERO"), ('"abc', "CADENA"), ("'a", "RUNA"), ("`abc", "CADENA")):
            with self.subTest(codigo=codigo):
                toks, errs = analizar_lexico(codigo)
                self.assertEqual(len(errs), 1)
                self.assertEqual([t.tipo for t in toks], [tipo, "PUNTO_COMA"])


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


class LimitesDeEscapes(unittest.TestCase):
    """RBVA sobre el valor y la cantidad de dígitos de cada escape (runas)."""

    def assertValida(self, lit):
        """`lit` es una runa sin errores."""
        self.assertEqual(tipos(lit), [("RUNA", lit)], lit)

    def assertError(self, lit, mensaje):
        """El primer error de `lit` contiene `mensaje`."""
        self.assertIn(mensaje, (errores(lit) or [""])[0], lit)

    def test_octal_valor(self):
        for lit in (r"'\000'", r"'\001'", r"'\376'", r"'\377'"):
            self.assertValida(lit)
        self.assertError(r"'\400'", "fuera de rango")

    def test_octal_cantidad_de_digitos(self):
        self.assertError(r"'\0'", "incompleto")
        self.assertError(r"'\00'", "incompleto")
        self.assertValida(r"'\000'")
        self.assertError(r"'\0000'", "un solo carácter")
        # En una cadena el cuarto dígito es un carácter más.
        self.assertEqual(tipos(r'"\0000"'), [("CADENA", r'"\0000"')])

    def test_hex_cantidad_de_digitos(self):
        self.assertError(r"'\xf'", "incompleto")
        self.assertValida(r"'\xff'")
        self.assertError(r"'\xfff'", "un solo carácter")

    def test_u_cantidad_de_digitos(self):
        self.assertError(r"'\u0FF'", "incompleto")
        self.assertValida(r"'\u00FF'")
        self.assertError(r"'\U0010FFF'", "incompleto")
        self.assertValida(r"'\U0010FFFF'")

    def test_u_alrededor_de_los_suplentes(self):
        self.assertValida(r"'\uD7FF'")
        for lit in (r"'\uD800'", r"'\uDBFF'", r"'\uDC00'", r"'\uDFFF'"):
            self.assertError(lit, "suplente")
        self.assertValida(r"'\uE000'")

    def test_U_maximo_unicode(self):
        self.assertValida(r"'\U00000000'")
        self.assertValida(r"'\U0010FFFE'")
        self.assertValida(r"'\U0010FFFF'")
        self.assertError(r"'\U00110000'", "fuera de Unicode")
        self.assertError(r"'\UFFFFFFFF'", "fuera de Unicode")

    def test_x_no_tiene_limite_de_suplentes(self):
        # \x escribe un byte, no un carácter: \xd8 es válido.
        self.assertValida(r"'\xd8'")

    def test_cantidad_de_caracteres_en_una_runa(self):
        self.assertError("''", "Runa vacía")
        self.assertValida("'a'")
        self.assertError("'ab'", "un solo carácter")


class LimitesNumericos(unittest.TestCase):
    """RBVA sobre los dígitos de cada base, el exponente y el '_'."""

    def test_digitos_por_base(self):
        # (prefijo, último dígito válido, primer dígito inválido)
        for prefijo, ultimo, invalido in (("0b", "1", "2"), ("0o", "7", "8"), ("0", "7", "8")):
            self.assertEqual(tipos(prefijo + "0"), [("ENTERO", prefijo + "0")])
            self.assertEqual(tipos(prefijo + ultimo), [("ENTERO", prefijo + ultimo)])
            self.assertEqual(errores(prefijo + invalido), [f"Número mal formado: '{prefijo + invalido}'."])
        for lit in ("0x0", "0x9", "0xa", "0xf", "0xA", "0xF"):
            self.assertEqual(tipos(lit), [("ENTERO", lit)], lit)
        self.assertEqual(errores("0xg"), ["Número mal formado: '0xg'."])

    def test_prefijo_sin_digitos(self):
        for lit in ("0b", "0o", "0x", "0B", "0O", "0X"):
            self.assertEqual(errores(lit), [f"Número mal formado: '{lit}'."], lit)

    def test_cero_y_un_digito(self):
        for lit in ("0", "1", "9", "00", "10"):
            self.assertEqual(tipos(lit), [("ENTERO", lit)], lit)

    def test_sin_limite_de_tamano(self):
        # El tamaño solo importa al asignar un tipo; el léxico acepta 2^64.
        self.assertEqual(tipos("18446744073709551616"), [("ENTERO", "18446744073709551616")])

    def test_guion_bajo_por_posicion(self):
        self.assertEqual(tipos("_1"), [("ID", "_1")])  # al inicio es un nombre
        for lit in ("1_0", "0x_1", "0b_1", "0o_7", "0_7"):
            self.assertEqual(tipos(lit), [("ENTERO", lit)], lit)
        for lit in ("1__0", "1_", "0x__1", "0x1_", "0_x1"):
            self.assertEqual(errores(lit), [f"Número mal formado: '{lit}'."], lit)

    def test_digitos_del_exponente(self):
        for lit in ("1e0", "1e+0", "1e-0", "0x1p0", "0x1p+0", "0x1p-0"):
            self.assertEqual(tipos(lit), [("DECIMAL", lit)], lit)
        self.assertEqual(errores("1e"), ["Número mal formado: '1e'."])
        self.assertEqual(errores("1e+"), ["Número mal formado: '1e'."])
        self.assertEqual(errores("0x1p"), ["Número mal formado: '0x1p'."])

    def test_puntos(self):
        self.assertEqual([t for t, _ in tipos(". .. ... ....")],
                         ["PUNTO", "PUNTO", "PUNTO", "PUNTOS_SUSPENSIVOS", "PUNTOS_SUSPENSIVOS", "PUNTO"])
        self.assertEqual(errores("1.2.3"), ["Número mal formado: '1.2.3'."])


class LimitesIdentificadores(unittest.TestCase):
    """Particiones por categoría Unicode (spec: letter = Lu|Ll|Lt|Lm|Lo|'_', digit = Nd)."""

    def test_categorias_validas(self):
        # Lu, Ll, Lt, Lm, Lo, '_' solo y dígito Nd no latino.
        self.assertEqual([v for _, v in tipos("Ñ ñ ǅ ʰ 本 _ x٣")],
                         ["Ñ", "ñ", "ǅ", "ʰ", "本", "_", "x٣"])

    def test_numeros_que_no_son_nd(self):
        for nombre, caracter in (("x²", "²"), ("Ⅻ", "Ⅻ"), ("x½", "½")):
            self.assertIn(f"'{caracter}'", errores(nombre)[0], nombre)

    def test_digito_nd_al_inicio_no_es_nombre(self):
        self.assertTrue(errores("٣x"))

    def test_marca_combinada_suelta(self):
        self.assertIn("separada de su letra", errores("e\u0301")[0])

    def test_suplente_suelto(self):
        self.assertIn("UTF-8 inválida", errores("\ud800")[0])


class LimitesDeComentariosYCadenas(unittest.TestCase):
    def test_vacios(self):
        self.assertEqual(tipos("/**/x"), [("ID", "x")])
        self.assertEqual(tipos('"" ``'), [("CADENA", '""'), ("CADENA", "``")])

    def test_comentario_de_linea_al_final_sin_salto(self):
        self.assertEqual(tipos("x//"), [("ID", "x")])

    def test_cierre_suelto_no_es_comentario(self):
        self.assertEqual(tipos("*/"), [("POR", "*"), ("DIVIDIDO", "/")])

    def test_cruda_no_interpreta_escapes(self):
        self.assertEqual(tipos('`\\q "`'), [("CADENA", '`\\q "`')])

    def test_barra_al_final_de_una_cadena_abierta(self):
        self.assertEqual(errores('"fin\\\n'), ["Cadena de texto sin cerrar."])

    def test_bom_solo_en_la_posicion_cero(self):
        self.assertEqual(errores("\ufeff"), [])
        self.assertEqual(len(errores("\ufeff\ufeff")), 1)


class Diagnosticos(unittest.TestCase):
    """Una sugerencia distinta por cada causa de número mal formado (particiones)."""

    def test_sugerencia_por_causa(self):
        casos = {
            "1__0": "'_' solo puede ir entre dígitos",
            "0b2": "binario",
            "0o8": "octal (0o)",
            "0x1.5": "necesita el exponente p",
            "0x1p": "exponente p le faltan dígitos",
            "0xg": "hexadecimal (0x) usa",
            "089": "se lee en octal",
            "1p2": "solo va en hexadecimales",
            "1e": "Al exponente le faltan",
            "2nota": "'nota2'",
            "1.2.3": "no puede llevar letras ni símbolos",
        }
        for lit, texto in casos.items():
            self.assertIn(texto, sugerencia(lit), lit)

    def test_sugerencia_por_caracter(self):
        for caracter, texto in (("@", "'*'"), ("#", "//"), ("$", "'$'"), ("?", "ternario"),
                                ("\\", "escape"), ("¿", "Bórralo")):
            self.assertIn(texto, sugerencia(caracter), caracter)

    def test_comilla_escapada_del_otro_tipo(self):
        self.assertIn("sin barra invertida", sugerencia("'\\\"'"))
        self.assertIn("sin barra invertida", sugerencia('"\\\'"'))


class PosicionesYRecuperacion(unittest.TestCase):
    def test_sigue_despues_de_un_error(self):
        toks, errs = analizar_lexico("@ x # y")
        self.assertEqual([e.mensaje[:23] for e in errs], ["Carácter no reconocido:"] * 2)
        self.assertEqual([t.valor for t in toks if t.valor != VALOR_AUTOMATICO], ["x", "y"])

    def test_linea_y_columna_de_tokens(self):
        toks, _ = analizar_lexico("a\n\tb /* x\n */ c\n`r\n`d")
        ubicados = [(t.valor, t.linea, t.columna) for t in toks if t.valor != VALOR_AUTOMATICO]
        self.assertEqual(ubicados, [("a", 1, 1), ("b", 2, 2), ("c", 3, 5), ("`r\n`", 4, 1), ("d", 5, 2)])

    def test_linea_y_columna_de_errores(self):
        errs = analizar_lexico("x\n  @\n\t\t#")[1]
        self.assertEqual([(e.linea, e.columna) for e in errs], [(2, 3), (3, 3)])

    def test_cada_analisis_empieza_limpio(self):
        analizar_lexico("@\n\n\n")
        toks, errs = analizar_lexico("x")
        self.assertEqual((errs, toks[0].linea), ([], 1))


if __name__ == "__main__":
    unittest.main()
