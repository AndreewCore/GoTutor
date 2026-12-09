"""Valores constantes de Go (spec §Constants, §Constant expressions).

Las constantes son exactas: enteros de Python, fracciones para los
flotantes y pares de fracciones para los complejos. Aquí se leen los
literales, se opera entre constantes y se revisa si un valor cabe en un tipo.
"""

from __future__ import annotations

import re
import struct
from fractions import Fraction

from . import tipos as T

# Límites de los flotantes (spec §Numeric types: IEEE 754).
# Un valor cabe si al redondearlo no llega a infinito: tiene que ser menor que el
# punto medio entre el máximo finito y la siguiente potencia de 2.
_MAX_FLOAT32 = Fraction(2) ** 128 - Fraction(2) ** 103
_MAX_FLOAT64 = Fraction(2) ** 1024 - Fraction(2) ** 970

_ESCAPES = {"a": 7, "b": 8, "f": 12, "n": 10, "r": 13, "t": 9, "v": 11, "\\": 92, "'": 39, '"': 34}


class Complejo:
    """Valor complejo exacto: parte real e imaginaria como fracciones."""

    def __init__(self, real, imag):
        """Crea real + imag·i."""
        self.real = Fraction(real)
        self.imag = Fraction(imag)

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
        return T.SIN_TIPO_STRING, lexema[1:-1]
    if lexema.startswith('"'):
        return T.SIN_TIPO_STRING, _decodificar(lexema[1:-1])
    if lexema.startswith("'"):
        texto = _decodificar(lexema[1:-1], runa=True)
        return T.SIN_TIPO_RUNE, ord(texto) if len(texto) == 1 else 0
    if lexema.endswith("i"):
        cuerpo = lexema[:-1]
        # Por compatibilidad, 0123i es decimal (spec §Imaginary literals).
        if re.fullmatch(r"0[0-9_]+", cuerpo):
            cuerpo = cuerpo.lstrip("0_") or "0"
        _, v = valor_literal(cuerpo)
        return T.SIN_TIPO_COMPLEX, Complejo(0, v)
    texto = lexema.replace("_", "")
    hexadecimal = texto[:2].lower() == "0x"
    if "." in texto or re.search("[pP]" if hexadecimal else "[eE]", texto):
        return T.SIN_TIPO_FLOAT, _flotante(texto)
    if len(texto) > 1 and texto[0] == "0" and texto[1].isdigit():
        return T.SIN_TIPO_INT, int(texto, 8)
    return T.SIN_TIPO_INT, int(texto, 0)


_FLOAT32_FINITO = float(Fraction(2) ** 128 - Fraction(2) ** 104)  # el mayor float32 finito
# Como el compilador, los enteros sin tipo tienen a lo más 512 bits: más que eso es desborde.
_BITS_ENTERO = 512
_EXPONENTE_MAXIMO = 5000  # muy por encima del rango de float64 (≈ 1e308)


def _flotante(texto: str) -> Fraction:
    """Valor exacto de un flotante decimal o hexadecimal."""
    if texto[:2].lower() != "0x":
        m = re.fullmatch(r"([0-9.]*)[eE]([+-]?[0-9]+)", texto)
        if m and abs(int(m.group(2))) > _EXPONENTE_MAXIMO:
            # Como el compilador, los exponentes enormes se redondean: a 0 si son negativos y a un
            # valor que no cabe en ningún tipo si son positivos (sin calcular 10**646456992).
            if int(m.group(2)) < 0 or Fraction(m.group(1) or "0") == 0:
                return Fraction(0)
            return Fraction(10) ** _EXPONENTE_MAXIMO
        return Fraction(texto)
    m = re.fullmatch(r"0[xX]([0-9a-fA-F]*)\.?([0-9a-fA-F]*)[pP]([+-]?[0-9]+)", texto)
    entera, decimal, exponente = m.groups()
    mantisa = int((entera + decimal) or "0", 16)
    return Fraction(mantisa) / Fraction(16) ** len(decimal) * Fraction(2) ** int(exponente)


def _decodificar(contenido: str, runa: bool = False) -> str:
    """Interpreta los escapes de una cadena o runa (el léxico ya los validó).

    En una cadena, \\x y los octales son bytes; se guardan como el carácter
    con ese código, suficiente para comparar constantes y medir su largo.
    """
    salida, i = [], 0
    while i < len(contenido):
        c = contenido[i]
        if c != "\\":
            salida.append(c)
            i += 1
            continue
        s = contenido[i + 1]
        if s in _ESCAPES:
            salida.append(chr(_ESCAPES[s]))
            i += 2
        elif s in "01234567":
            salida.append(chr(int(contenido[i + 1:i + 4], 8)))
            i += 4
        else:
            n = {"x": 2, "u": 4, "U": 8}[s]
            salida.append(chr(int(contenido[i + 2:i + 2 + n], 16)))
            i += 2 + n
    return "".join(salida)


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
    doble = float(f)
    if bits == 32:
        # Entre el máximo de float32 y el umbral de desborde se redondea al máximo.
        doble = max(-_FLOAT32_FINITO, min(_FLOAT32_FINITO, doble))
        doble = struct.unpack("f", struct.pack("f", doble))[0]
    return Fraction(doble)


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
        return Fraction(valor), None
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
        return a + b  # el único operador de strings
    if op in ("/", "%") and _es_cero(b):
        raise ErrorConstante("división entre cero")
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
    """Compara dos constantes del mismo tipo."""
    if isinstance(a, Complejo) or isinstance(b, Complejo):
        igual = complejo(a) == complejo(b)
        return igual if op == "==" else not igual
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
        return '"' + v + '"'
    if isinstance(v, Complejo):
        return repr(v)
    return _texto_real(v)
