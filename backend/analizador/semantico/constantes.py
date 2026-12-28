"""Valores constantes de Go (spec §Constants, §Constant expressions).

Las constantes son exactas: enteros de Python, fracciones para los
flotantes y pares de fracciones para los complejos. Aquí se leen los
literales, se opera entre constantes y se revisa si un valor cabe en un tipo.
"""

from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction

from . import tipos as T

# Límites de los flotantes (spec §Numeric types: IEEE 754).
# Un valor cabe si al redondearlo no llega a infinito: tiene que ser menor que el
# punto medio entre el máximo finito y la siguiente potencia de 2.
_MAX_FLOAT32 = Fraction(2) ** 128 - Fraction(2) ** 103
_MAX_FLOAT64 = Fraction(2) ** 1024 - Fraction(2) ** 970

_ESCAPES = {"a": 7, "b": 8, "f": 12, "n": 10, "r": 13, "t": 9, "v": 11, "\\": 92, "'": 39, '"': 34}


class Extremo(Fraction):
    """Flotante de exponente tan grande que no se calcula: solo se sabe su signo y si es enorme o casi cero.

    Vale 2**±30000, más allá de cualquier otro flotante (ver _BITS_FLOTANTE): basta para saber que
    desborda todos los tipos o que se redondea a 0. Operar con él daría un resultado falso
    (1e7002 / 1e7001), así que `binaria` y `comparar` lo rechazan cuando no se puede conocer.
    """

    __slots__ = ()

    def __new__(cls, signo: int, enorme: bool):
        """Un valor enorme o casi cero, con el signo de `signo`."""
        return super().__new__(cls, (-1 if signo < 0 else 1) * Fraction(2) ** (30000 if enorme else -30000))

    def __neg__(self):
        """-x sigue siendo extremo."""
        return Extremo(1 if self < 0 else -1, self.denominator == 1)


def _es_extremo(v) -> bool:
    """¿El valor, o una de sus partes, es un Extremo?"""
    return isinstance(v, Extremo) or (isinstance(v, Complejo) and (_es_extremo(v.real) or _es_extremo(v.imag)))


def _fraccion(v) -> Fraction:
    """`v` como fracción, sin perder que es un Extremo."""
    return v if isinstance(v, Fraction) else Fraction(v)


class Complejo:
    """Valor complejo exacto: parte real e imaginaria como fracciones."""

    def __init__(self, real, imag):
        """Crea real + imag·i."""
        self.real = _fraccion(real)
        self.imag = _fraccion(imag)

    def __eq__(self, otro):
        """Igualdad exacta con otro complejo o un real."""
        o = complejo(otro)
        return self.real == o.real and self.imag == o.imag

    def __hash__(self):
        """Hash para usar el valor como clave (case repetidos)."""
        return hash((self.real, self.imag))

    def __repr__(self):
        """(a + bi)."""
        return f"({_texto_real(self.real)} + {_texto_real(self.imag)}i)"


def complejo(v) -> Complejo:
    """Convierte un valor numérico a complejo."""
    return v if isinstance(v, Complejo) else Complejo(v, 0)


# ---------------------------------------------------------------------------
# Literales
# ---------------------------------------------------------------------------

def valor_literal(lexema: str) -> tuple[T.Basico, object]:
    """Tipo sin tipo y valor exacto de un literal (BasicLit)."""
    if lexema.startswith("`"):
        return T.SIN_TIPO_STRING, _de_bytes(a_bytes(lexema[1:-1]))
    if lexema.startswith('"'):
        return T.SIN_TIPO_STRING, _decodificar(lexema[1:-1])
    if lexema.startswith("'"):
        return T.SIN_TIPO_RUNE, _runa(lexema[1:-1])
    if len(lexema) > _LARGO_NUMERO:
        raise ErrorConstante(f"el número no cabe en una constante (más de {_LARGO_NUMERO} caracteres)")
    if lexema.endswith("i"):
        cuerpo = lexema[:-1]
        # Por compatibilidad, 0123i es decimal (spec §Imaginary literals).
        if re.fullmatch(r"0[0-9_]+", cuerpo):
            cuerpo = cuerpo.lstrip("0_") or "0"
        # La parte imaginaria es un flotante: no tiene el límite de bits de los enteros.
        return T.SIN_TIPO_COMPLEX, Complejo(0, _acotar(_fraccion(_numero(cuerpo.replace("_", "")))))
    v = _numero(lexema.replace("_", ""))
    if isinstance(v, Fraction):
        return T.SIN_TIPO_FLOAT, v
    if v.bit_length() > _BITS_ENTERO:
        raise ErrorConstante(f"el número no cabe en una constante (más de {_BITS_ENTERO} bits)")
    return T.SIN_TIPO_INT, v


def tipo_de_literal(lexema: str) -> T.Basico:
    """Tipo sin tipo de un literal, aunque su valor no quepa en una constante."""
    try:
        return valor_literal(lexema)[0]
    except ErrorConstante:
        if lexema.endswith("i"):
            return T.SIN_TIPO_COMPLEX
        return T.SIN_TIPO_FLOAT if _es_flotante(lexema) else T.SIN_TIPO_INT


def _es_flotante(texto: str) -> bool:
    """¿El literal numérico tiene punto o exponente?"""
    return "." in texto or re.search("[pP]" if texto[:2].lower() == "0x" else "[eE]", texto) is not None


def _numero(texto: str) -> int | Fraction:
    """Valor de un literal entero (int) o flotante (Fraction), ya sin guiones bajos."""
    if _es_flotante(texto):
        return _flotante(texto)
    if len(texto) > 1 and texto[0] == "0":
        return int(texto, 8 if texto[1].isdigit() else 0)
    # Decimal y no int(): Python rechaza convertir textos de más de 4300 dígitos.
    return int(Decimal(texto))


# Como el compilador, los enteros sin tipo tienen a lo más 512 bits: más que eso es desborde.
_BITS_ENTERO = 512
_LARGO_MENSAJE = 200  # caracteres de un string que se muestran en un error
_LARGO_NUMERO = 10000  # caracteres de un literal numérico, como el compilador
# Por encima de estos bits un flotante deja de ser exacto: sin límite, un literal corto
# (0x1p400000000) o multiplicar una constante por sí misma varias veces agotaría la memoria.
_BITS_FLOTANTE = 20000
_LARGO_STRING = 1_000_000  # propio del analizador: Go admite más, pero cada x + x duplica la memoria
_FUERA_DE_LIMITE = "el número no cabe en el límite del analizador (exponente demasiado grande)"
_BITS_PRECISION = 512  # los que se conservan al redondear, como el compilador


def _flotante(texto: str) -> Fraction:
    """Valor de un flotante decimal o hexadecimal; los exponentes enormes dan un Extremo, sin calcularlos."""
    hexadecimal = texto[:2].lower() == "0x"
    mantisa, _, exponente = texto.lower().partition("p" if hexadecimal else "e")
    negativo = exponente.startswith("-")
    exponente = exponente.lstrip("+-").lstrip("0") or "0"
    # Con más de 9 cifras el exponente ya domina a cualquier mantisa.
    exponente = int(exponente[:10]) * (-1 if negativo else 1)
    if hexadecimal:
        entera, _, decimal = mantisa[2:].partition(".")
        m = int((entera + decimal) or "0", 16)
        exponente -= 4 * len(decimal)
        orden, maximo = m.bit_length() + exponente, _BITS_FLOTANTE + 1
    else:
        d = Decimal(mantisa)
        m = Fraction(d)
        orden, maximo = d.adjusted() + exponente, _BITS_FLOTANTE // 3  # 10**x ≈ 2**(3.32x)
    if m == 0:
        return Fraction(0)
    if abs(orden) > maximo:
        return Extremo(1, orden > 0)
    return _acotar(m * Fraction(2 if hexadecimal else 10) ** exponente)


def _acotar(f: Fraction) -> Fraction:
    """Limita el tamaño de un flotante: redondea los de demasiados bits, o da un Extremo si lo enorme es su magnitud."""
    n, d = abs(f.numerator), f.denominator
    if max(n.bit_length(), d.bit_length()) <= _BITS_FLOTANTE:
        return f
    # El mismo umbral exacto para decimales y hexadecimales: así todo Extremo queda más allá
    # de cualquier flotante que sí se calcula, y compararlos es seguro.
    if n >= d << _BITS_FLOTANTE or d >= n << _BITS_FLOTANTE:
        return Extremo(1 if f > 0 else -1, n > d)
    orden = n.bit_length() - d.bit_length()
    corrimiento = _BITS_PRECISION - orden
    cociente = (n << corrimiento) // d if corrimiento >= 0 else n // (d << -corrimiento)
    r = cociente * Fraction(2) ** -corrimiento
    return -r if f < 0 else r


# ---------------------------------------------------------------------------
# Strings: secuencias de bytes (spec §String types)
# ---------------------------------------------------------------------------
# Se guardan como str de Python; los bytes que no son UTF-8 válido quedan como
# suplentes U+DC80–U+DCFF (surrogateescape). Así "\xc3\xa9" y "é" son el mismo valor.

def a_bytes(s: str) -> bytes:
    """Bytes de un string constante."""
    try:
        return s.encode("utf-8", "surrogateescape")
    except UnicodeEncodeError:  # otro suplente suelto, escrito tal cual en el código
        return s.encode("utf-8", "surrogatepass")


def _de_bytes(b: bytes) -> str:
    """String constante con esos bytes."""
    return b.decode("utf-8", "surrogateescape")


def largo_string(s: str) -> int:
    """len(s) en Go: cantidad de bytes."""
    return len(s) if s.isascii() else len(a_bytes(s))


def _es_byte_suelto(c: str) -> bool:
    """¿El carácter representa un byte que no es UTF-8 válido?"""
    return "\udc80" <= c <= "\udcff"


def _concatenar(a: str, b: str) -> str:
    """a + b; dos mitades de un carácter ("\\xc3" + "\\xa9") se juntan en él."""
    if a and b and _es_byte_suelto(a[-1]) and _es_byte_suelto(b[0]):
        return _de_bytes(a_bytes(a) + a_bytes(b))
    return a + b


def runa_a_string(v: int) -> str:
    """string(v): la runa en UTF-8, o U+FFFD si no es un carácter válido."""
    return chr(v) if 0 <= v <= 0x10FFFF and not 0xD800 <= v <= 0xDFFF else "\ufffd"


def _escape(contenido: str, i: int) -> tuple[int, bool, int]:
    """Lee el escape que empieza en `i`: (valor, si es un byte, posición siguiente)."""
    s = contenido[i + 1]
    if s in _ESCAPES:
        return _ESCAPES[s], True, i + 2
    if s in "01234567":
        return int(contenido[i + 1:i + 4], 8), True, i + 4
    n = {"x": 2, "u": 4, "U": 8}[s]
    return int(contenido[i + 2:i + 2 + n], 16), s == "x", i + 2 + n


def _runa(contenido: str) -> int:
    """Valor de un literal de runa (el léxico ya lo validó)."""
    if contenido.startswith("\\"):
        return _escape(contenido, 0)[0]
    return ord(contenido) if len(contenido) == 1 else 0


def _decodificar(contenido: str) -> str:
    """Interpreta los escapes de una cadena (el léxico ya los validó); \\x y los octales son bytes."""
    salida, i = bytearray(), 0
    while i < len(contenido):
        fin = contenido.find("\\", i)
        if fin != i:
            fin = len(contenido) if fin < 0 else fin
            salida += a_bytes(contenido[i:fin])
            i = fin
            continue
        v, es_byte, i = _escape(contenido, i)
        salida += bytes([v]) if es_byte else a_bytes(chr(v))
    return _de_bytes(bytes(salida))


# ---------------------------------------------------------------------------
# Representación (spec §Representability)
# ---------------------------------------------------------------------------

def rango_entero(t: T.Basico) -> tuple[int, int]:
    """Valores mínimo y máximo de un tipo entero."""
    if t.sin_signo:
        return 0, 2 ** t.bits - 1
    return -(2 ** (t.bits - 1)), 2 ** (t.bits - 1) - 1


def representar(valor, t: T.Basico):
    """Intenta guardar `valor` en el tipo básico `t`.

    Devuelve (valor convertido, None) o (None, motivo) con motivo
    "trunca" (un flotante no entero en un entero), "desborda" o "tipo".
    """
    if t.clase == "bool":
        return (valor, None) if isinstance(valor, bool) else (None, "tipo")
    if t.clase == "string":
        return (valor, None) if isinstance(valor, str) else (None, "tipo")
    if isinstance(valor, (bool, str)) or valor is None:
        return None, "tipo"
    if t.sin_tipo:
        return _numerico_sin_tipo(valor, t)
    if t.clase == "int":
        if isinstance(valor, Complejo):
            if valor.imag != 0:
                return None, "trunca"
            valor = valor.real
        if isinstance(valor, Fraction):
            if valor.denominator != 1:
                return None, "trunca"
            valor = int(valor)
        menor, mayor = rango_entero(t)
        return (valor, None) if menor <= valor <= mayor else (None, "desborda")
    if t.clase == "float":
        if isinstance(valor, Complejo):
            if valor.imag != 0:
                return None, "trunca"
            valor = valor.real
        f = Fraction(valor)
        maximo = _MAX_FLOAT32 if t.bits == 32 else _MAX_FLOAT64
        if abs(f) >= maximo:
            return None, "desborda"
        return _redondear(f, t.bits), None
    if t.clase == "complex":
        c = complejo(valor)
        maximo = _MAX_FLOAT32 if t.bits == 64 else _MAX_FLOAT64
        if abs(c.real) >= maximo or abs(c.imag) >= maximo:
            return None, "desborda"
        bits = 32 if t.bits == 64 else 64
        return Complejo(_redondear(c.real, bits), _redondear(c.imag, bits)), None
    return None, "tipo"


def _redondear(f: Fraction, bits: int) -> Fraction:
    """Redondea al float de 32 o 64 bits más cercano: una constante con tipo tiene la precisión de su tipo.

    Así 1e-50 como float32 vale 0 (y dividir entre él es división entre cero), como en Go.
    """
    if bits == 64 or f == 0:
        return Fraction(float(f))
    # Directo a los 24 bits de float32: pasar antes por float64 redondearía dos veces.
    exponente = abs(f.numerator).bit_length() - f.denominator.bit_length()
    if abs(f) < Fraction(2) ** exponente:
        exponente -= 1
    paso = Fraction(2) ** (max(exponente, -126) - 23)
    return round(f / paso) * paso


def _numerico_sin_tipo(valor, t: T.Basico):
    """Convierte entre constantes numéricas sin tipo (un 2.0 sirve como untyped int)."""
    if t in (T.SIN_TIPO_INT, T.SIN_TIPO_RUNE):
        if isinstance(valor, Complejo):
            if valor.imag != 0:
                return None, "trunca"
            valor = valor.real
        if isinstance(valor, Fraction):
            if valor.denominator != 1:
                return None, "trunca"
            return int(valor), None
        return valor, None
    if t is T.SIN_TIPO_FLOAT:
        if isinstance(valor, Complejo):
            if valor.imag != 0:
                return None, "trunca"
            return valor.real, None
        return _fraccion(valor), None
    return complejo(valor), None


# ---------------------------------------------------------------------------
# Operaciones
# ---------------------------------------------------------------------------

class ErrorConstante(Exception):
    """Operación imposible entre constantes: división entre cero, desplazamiento inválido."""


def binaria(op: str, a, b, entera: bool):
    """Aplica `op` a dos constantes; `entera` indica división entera (operandos enteros)."""
    resultado = _binaria(op, a, b, entera)
    if isinstance(resultado, int) and not isinstance(resultado, bool) and resultado.bit_length() > _BITS_ENTERO:
        raise ErrorConstante(f"el resultado no cabe en una constante (más de {_BITS_ENTERO} bits)")
    if isinstance(resultado, Fraction):
        return _acotar(resultado)
    if isinstance(resultado, Complejo):
        return Complejo(_acotar(resultado.real), _acotar(resultado.imag))
    return resultado


def _binaria(op: str, a, b, entera: bool):
    """Implementación de `binaria`."""
    if op in ("==", "!=", "<", "<=", ">", ">="):
        return comparar(op, a, b)
    if op == "&&":
        return a and b
    if op == "||":
        return a or b
    if isinstance(a, str):
        # El único operador de strings.
        if len(a) + len(b) > _LARGO_STRING:
            raise ErrorConstante(f"el texto no cabe en el límite del analizador ({_LARGO_STRING} caracteres)")
        return _concatenar(a, b)
    if op in ("/", "%") and _es_cero(b):
        raise ErrorConstante("división entre cero")
    if _es_extremo(a) or _es_extremo(b):
        raise ErrorConstante(_FUERA_DE_LIMITE)
    if isinstance(a, Complejo) or isinstance(b, Complejo):
        x, y = complejo(a), complejo(b)
        if op == "+":
            return Complejo(x.real + y.real, x.imag + y.imag)
        if op == "-":
            return Complejo(x.real - y.real, x.imag - y.imag)
        if op == "*":
            return Complejo(x.real * y.real - x.imag * y.imag, x.real * y.imag + x.imag * y.real)
        if op == "/":
            d = y.real ** 2 + y.imag ** 2
            return Complejo((x.real * y.real + x.imag * y.imag) / d, (x.imag * y.real - x.real * y.imag) / d)
        raise ErrorConstante(f"'{op}' no se aplica a complejos")
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    if op == "/":
        if entera:
            q = abs(int(a)) // abs(int(b))
            return q if (a >= 0) == (b >= 0) else -q
        return Fraction(a) / Fraction(b)
    if op == "%":
        r = abs(int(a)) % abs(int(b))
        return r if a >= 0 else -r
    a, b = int(a), int(b)
    if op == "&":
        return a & b
    if op == "|":
        return a | b
    if op == "^":
        return a ^ b
    if op == "&^":
        return a & ~b
    if op in ("<<", ">>"):
        if b < 0:
            raise ErrorConstante("desplazamiento negativo")
        if b > 10000:
            raise ErrorConstante("desplazamiento demasiado grande")
        return a << b if op == "<<" else a >> b
    raise ErrorConstante(f"operador '{op}' desconocido")


def _es_cero(v) -> bool:
    """True si el valor numérico es cero."""
    return complejo(v) == Complejo(0, 0) if isinstance(v, Complejo) else v == 0


def comparar(op: str, a, b) -> bool:
    """Compara dos constantes del mismo tipo; lanza ErrorConstante si son dos extremos indistinguibles."""
    x, y = complejo(a) if _es_extremo(a) else a, complejo(b) if _es_extremo(b) else b
    if isinstance(x, Complejo) and isinstance(y, Complejo) and any(
            _es_extremo(p) and _es_extremo(q) and p == q for p, q in ((x.real, y.real), (x.imag, y.imag))):
        raise ErrorConstante(_FUERA_DE_LIMITE)
    if isinstance(a, Complejo) or isinstance(b, Complejo):
        igual = complejo(a) == complejo(b)
        return igual if op == "==" else not igual
    if isinstance(a, str) and op not in ("==", "!="):
        a, b = a_bytes(a), a_bytes(b)  # el orden es por bytes, no por caracteres
    return {"==": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]


def unaria(op: str, a, t: T.Tipo):
    """Aplica + - ^ ! a una constante del tipo `t`."""
    if op == "+":
        return a
    if op == "-":
        return Complejo(-a.real, -a.imag) if isinstance(a, Complejo) else -a
    if op == "!":
        return not a
    if op == "^":
        sub = t.subyacente()
        if isinstance(sub, T.Basico) and not sub.sin_tipo and sub.sin_signo:
            return (2 ** sub.bits - 1) ^ int(a)
        return ~int(a)
    raise ErrorConstante(f"operador '{op}' desconocido")


def _texto_real(v) -> str:
    """Texto corto de un número exacto: 3, 2.5 o 0.333333."""
    if isinstance(v, int) and not isinstance(v, bool):
        v = Fraction(v)
    if isinstance(v, Extremo):
        return ("-" if v < 0 else "") + ("1e+6000 o más" if v.denominator == 1 else "≈0")
    if isinstance(v, Fraction):
        if v.denominator == 1 and abs(v.numerator) < 10 ** 30:
            return str(v.numerator)
        if v != 0 and not 1e-300 < abs(v) < 1e300:
            # Fuera del rango de float: se muestra el orden de magnitud.
            entero = abs(v.numerator) // abs(v.denominator)
            digitos = int(entero.bit_length() * 0.30103) + 1 if entero else 0
            return ("-" if v < 0 else "") + (f"1e+{digitos - 1}" if digitos else "≈0")
        return f"{float(v):.6g}"
    return str(v)


def texto(v) -> str:
    """Valor de una constante para un mensaje: 300, 2.5, "hola", true."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        # Recortado, y sin los bytes sueltos: no se pueden escribir en el JSON ni en los logs.
        corto = "".join(f"\\x{ord(c) - 0xDC00:02x}" if _es_byte_suelto(c) else c for c in v[:_LARGO_MENSAJE])
        return '"' + corto + ("…" if len(v) > _LARGO_MENSAJE else "") + '"'
    if isinstance(v, Complejo):
        return repr(v)
    return _texto_real(v)
