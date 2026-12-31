"""Fase 1 — Análisis léxico de Go con PLY (ply.lex).

Sigue la sección «Lexical elements» de la especificación de Go
(https://go.dev/ref/spec#Lexical_elements): comentarios, identificadores
Unicode, las 25 palabras clave, todos los operadores y los literales enteros,
flotantes, imaginarios, de runa y de cadena (interpretadas y crudas), con un
error explicado para cada forma inválida.

La inserción automática de ';' está en punto_y_coma.py, que envuelve al
lexer de PLY: aquí los saltos de línea solo cuentan líneas.

Contrato (ver modelos.py):
    analizar_lexico(codigo: str) -> tuple[list[Token], list[ErrorAnalisis]]

Orden en PLY: las reglas con función (def t_X) se prueban en el orden en que
aparecen en el archivo; las de cadena (t_X = r'...') van después, de la más
larga a la más corta, así que el operador más largo siempre gana (`<<=` antes
que `<<` y `<`). PLY compila con re.VERBOSE: los patrones no llevan espacios
ni '#'.
"""

import re
import sys
import unicodedata

import ply.lex as lex

from .modelos import ErrorAnalisis, Token, columna
from .reglas import R_CADENA, R_CARACTER, R_COMENT, R_NUMERO, R_RUNA
from .punto_y_coma import LexerConPuntoYComa

# ===========================================================================
# Palabras clave
# ===========================================================================

# Las 25 palabras clave de Go (spec §Keywords).
_PALABRAS_CLAVE: dict[str, str] = {
    "break": "BREAK", "case": "CASE", "chan": "CHAN", "const": "CONST",
    "continue": "CONTINUE", "default": "DEFAULT", "defer": "DEFER",
    "else": "ELSE", "fallthrough": "FALLTHROUGH", "for": "FOR", "func": "FUNC",
    "go": "GO", "goto": "GOTO", "if": "IF", "import": "IMPORT",
    "interface": "INTERFACE", "map": "MAP", "package": "PACKAGE",
    "range": "RANGE", "return": "RETURN", "select": "SELECT",
    "struct": "STRUCT", "switch": "SWITCH", "type": "TYPE", "var": "VAR",
}

# `int`, `string`, `true`, `nil`, `len`... no son palabras clave sino
# identificadores predeclarados (spec §Predeclared identifiers): son ID y se
# pueden redeclarar (`int := 3`, `func (b B) string() string`). El semántico
# los resuelve en el ámbito del universo.
reservadas: dict[str, str] = dict(_PALABRAS_CLAVE)

tokens: list[str] = [
    # Identificadores y literales
    "ID", "ENTERO", "DECIMAL", "IMAGINARIO", "RUNA", "CADENA",
    # Delimitadores
    "LLAVE_IZQ", "LLAVE_DER", "PAREN_IZQ", "PAREN_DER",
    "CORCHETE_IZQ", "CORCHETE_DER", "COMA", "PUNTO_COMA", "DOS_PUNTOS",
    "PUNTO", "PUNTOS_SUSPENSIVOS",
    # Aritméticos y de bits
    "MAS", "MENOS", "POR", "DIVIDIDO", "MODULO",
    "AMPERSAND", "O_BITS", "XOR", "Y_NO", "DESPL_IZQ", "DESPL_DER",
    # Asignación
    "ASIGNA", "ASIGNA_CORTA",
    "MAS_ASIGNA", "MENOS_ASIGNA", "POR_ASIGNA", "DIV_ASIGNA", "MOD_ASIGNA",
    "Y_ASIGNA", "O_ASIGNA", "XOR_ASIGNA", "DESPL_IZQ_ASIGNA",
    "DESPL_DER_ASIGNA", "Y_NO_ASIGNA",
    "INCREMENTO", "DECREMENTO",
    # Comparación y lógicos
    "IGUAL", "DISTINTO", "MENOR", "MENOR_IGUAL", "MAYOR", "MAYOR_IGUAL",
    "AND", "OR", "NOT",
    # Canales y restricciones de tipo
    "FLECHA", "TILDE",
    *reservadas.values(),
]


def _error(t, regla: str, mensaje: str, sugerencia: str, pos: int | None = None) -> None:
    """Registra un error léxico sin detener el análisis.

    Por defecto va en la posición de `t`; `pos` (absoluta, dentro del lexema
    de `t`) lo ubica en un carácter concreto, como un NUL dentro de una cadena.
    """
    pos = t.lexpos if pos is None else pos
    datos = t.lexer.lexdata
    t.lexer.errores.append(ErrorAnalisis(
        fase="lex",
        linea=t.lexer.lineno + datos.count("\n", t.lexpos, pos),
        columna=columna(datos, pos),
        mensaje=mensaje,
        sugerencia=sugerencia,
        regla=regla,
    ))


# Caracteres que Go rechaza en cualquier lugar, aun dentro de un comentario o
# de una cadena: el NUL, el BOM fuera del inicio y los bytes que no son UTF-8
# válido (Python los representa como suplentes sueltos, categoría Cs).
_RE_ILEGAL = re.compile("[\x00\ufeff\ud800-\udfff]")


def _diagnosticar_caracter(caracter: str) -> tuple[str, str]:
    """Mensaje y sugerencia para un carácter que Go no admite en ninguna parte."""
    if caracter == "\x00":
        return "Carácter NUL (U+0000) en el código.", "Go no admite el carácter nulo: bórralo."
    if caracter == "\ufeff":
        return ("Marca de orden de bytes (BOM, U+FEFF) en medio del código.",
                "El BOM solo puede ir al inicio del archivo: bórralo.")
    return ("Carácter con codificación UTF-8 inválida.",
            "Guarda el archivo como UTF-8 y vuelve a escribir ese carácter.")


def _revisar_ilegales(t) -> None:
    """Reporta cada NUL, BOM o byte inválido dentro del lexema de `t`.

    Las reglas de comentarios y literales consumen esos caracteres sin pasar
    por t_error, así que se revisan aparte.
    """
    for m in _RE_ILEGAL.finditer(t.value):
        _error(t, R_CARACTER, *_diagnosticar_caracter(m.group()), pos=t.lexpos + m.start())


# ===========================================================================
# Espacios, saltos de línea y BOM
# ===========================================================================
# Los espacios en blanco de Go: espacio, tabulador, retorno de carro y salto
# de línea (este último aparte, para contar líneas).
t_ignore = " \t\r"


def t_NUEVA_LINEA(t):
    r"\n+"
    t.lexer.lineno += len(t.value)


def t_BOM(t):
    "﻿"
    # Los editores de Windows suelen poner un BOM al inicio; Go lo ignora
    # solo ahí.
    if t.lexpos != 0:
        _error(t, R_CARACTER, *_diagnosticar_caracter(t.value))


# ===========================================================================
# Comentarios
# ===========================================================================
# No se anidan: `/* a /* b */` termina en el primer `*/`. Un `//` o `/*`
# dentro de una cadena o runa no abre comentario porque esos literales se
# reconocen desde su comilla.

def t_COMENTARIO_BLOQUE(t):
    r"/\*[\s\S]*?\*/"
    _revisar_ilegales(t)
    t.lexer.lineno += t.value.count("\n")


def t_COMENTARIO_SIN_CERRAR(t):
    r"/\*[\s\S]*"
    # Solo llega aquí si no hubo '*/': se come hasta el final del archivo.
    _error(t, R_COMENT, "Comentario de varias líneas sin cerrar.",
           "Cierra el comentario con */ o usa // si es de una sola línea.")
    _revisar_ilegales(t)
    t.lexer.lineno += t.value.count("\n")


def t_COMENTARIO_LINEA(t):
    r"//[^\n]*"
    _revisar_ilegales(t)


# ===========================================================================
# Literales numéricos (spec §Integer, §Floating-point, §Imaginary literals)
# ===========================================================================
# Un '_' solo puede ir entre dígitos o justo después del prefijo de base.
_DEC = r"[0-9](?:_?[0-9])*"
_HEX = r"[0-9a-fA-F](?:_?[0-9a-fA-F])*"
_ENTERO = (r"0[xX]_?" + _HEX + r"|0[bB](?:_?[01])+|0[oO]?(?:_?[0-7])+"
           r"|0|[1-9](?:_?[0-9])*")
_EXP_DEC = r"[eE][+-]?" + _DEC
_FLOTANTE = (r"0[xX](?:_?" + _HEX + r"(?:\.(?:" + _HEX + r")?)?|\." + _HEX + r")[pP][+-]?" + _DEC
             + r"|" + _DEC + r"\.(?:" + _DEC + r")?(?:" + _EXP_DEC + r")?"
             + r"|" + _DEC + _EXP_DEC
             + r"|\." + _DEC + r"(?:" + _EXP_DEC + r")?")
# Por compatibilidad, `0123i` es decimal: de ahí la alternativa _DEC.
_IMAGINARIO = r"(?:" + _FLOTANTE + r"|" + _ENTERO + r"|" + _DEC + r")i"

_RE_ENTERO = re.compile(_ENTERO)
_RE_FLOTANTE = re.compile(_FLOTANTE)
_RE_IMAGINARIO = re.compile(_IMAGINARIO)


def _diagnosticar_numero(v: str) -> tuple[str, str]:
    """Explica por qué `v` no es un número de Go; devuelve (mensaje, sugerencia)."""
    mensaje = f"Número mal formado: '{v}'."
    base = v[:2].lower()
    if "__" in v or v.endswith("_") or re.search(r"_[.eEpPi]|[.eEpP]_", v):
        return mensaje, ("Un '_' solo puede ir entre dígitos o después de 0x, 0b u 0o: "
                         "1_000 y 0x_FF son válidos; 1__000, 1000_ y 1_.5 no.")
    if base == "0b":
        return mensaje, "Un binario (0b) solo usa los dígitos 0 y 1."
    if base == "0o":
        return mensaje, "Un octal (0o) solo usa los dígitos del 0 al 7."
    if base == "0x":
        if "." in v and not re.search(r"[pP]", v):
            return mensaje, "Un flotante hexadecimal necesita el exponente p: 0x1.8p1."
        if re.fullmatch(r"0[xX][0-9a-fA-F_.]+[pP]", v):
            return mensaje, "Al exponente p le faltan dígitos: 0x1p-2."
        return mensaje, ("Un hexadecimal (0x) usa los dígitos 0-9 y a-f, al menos uno "
                         "antes o después del punto: 0x1F, 0x1p-2.")
    if re.fullmatch(r"0[0-9_]+", v):
        return mensaje, ("Un entero que empieza con 0 se lee en octal y solo admite 0-7: "
                         f"quita el 0 inicial ({v.lstrip('0_') or '0'}) o usa 0o.")
    if re.fullmatch(r"[0-9_.]+[pP][0-9_]*", v):
        return mensaje, "El exponente p solo va en hexadecimales; en decimal usa e: 1e-2."
    if re.fullmatch(r"[0-9_.]+[eE]", v):
        return mensaje, "Al exponente le faltan dígitos: 1e3, 2.5e-4."
    resto = v.lstrip("0123456789")
    if resto[:1].isalpha():
        # `2nota`: probablemente una variable con el número adelante.
        digitos = v[: len(v) - len(resto)]
        return mensaje, (f"Un identificador no puede empezar con un dígito. "
                         f"Si es una variable, prueba con '{resto}{digitos}'.")
    return mensaje, "Un número no puede llevar letras ni símbolos pegados: deja solo el valor."


# La parte válida más larga y lo que quede pegado (letras, dígitos, '_' o
# '.') en un solo token: así `12abc` o `4__2` dan un error y no varios tokens.
# `0xe-1` sigue siendo 0xe, -, 1 porque el signo no se pega.
@lex.TOKEN(r"(?:" + _IMAGINARIO + r"|" + _FLOTANTE + r"|" + _ENTERO + r"|\.?[0-9])[\w.]*")
def t_ENTERO(t):
    if _RE_IMAGINARIO.fullmatch(t.value):
        t.type = "IMAGINARIO"
    elif _RE_FLOTANTE.fullmatch(t.value):
        t.type = "DECIMAL"
    elif not _RE_ENTERO.fullmatch(t.value):
        # Como go/scanner, el número mal formado sigue siendo un token: así
        # se inserta el ';' tras él y el sintáctico no da errores de más.
        _error(t, R_NUMERO, *_diagnosticar_numero(t.value))
    return t


# ===========================================================================
# Runas y cadenas (spec §Rune literals, §String literals)
# ===========================================================================
_ESCAPES_SIMPLES = "abfnrtv\\"


def _revisar_escapes(contenido: str, comilla: str) -> tuple[int, tuple[str, str] | None]:
    """Recorre el contenido de una runa o cadena interpretada.

    Devuelve cuántos caracteres o escapes contiene y el primer error como
    (mensaje, sugerencia), o None si todos los escapes son válidos.
    `comilla` es la que se puede escapar: ' en runas y " en cadenas.
    """
    unidades, i = 0, 0
    while i < len(contenido):
        if contenido[i] != "\\":
            unidades, i = unidades + 1, i + 1
            continue
        c = contenido[i + 1]
        if c in _ESCAPES_SIMPLES or c == comilla:
            i += 2
        elif c in "01234567":
            digitos = contenido[i + 1:i + 4]
            if not re.fullmatch(r"[0-7]{3}", digitos):
                return unidades, (f"Escape octal incompleto: '\\{digitos}'.",
                                  "Un escape octal lleva exactamente 3 dígitos del 0 al 7: \\101.")
            if int(digitos, 8) > 255:
                return unidades, (f"Escape octal fuera de rango: '\\{digitos}'.",
                                  "Un escape octal vale como máximo 255: \\377.")
            i += 4
        elif c in "xuU":
            n = {"x": 2, "u": 4, "U": 8}[c]
            digitos = contenido[i + 2:i + 2 + n]
            if not re.fullmatch(f"[0-9a-fA-F]{{{n}}}", digitos):
                return unidades, (f"Escape \\{c} incompleto: '\\{c}{digitos}'.",
                                  f"\\{c} lleva exactamente {n} dígitos hexadecimales.")
            valor = int(digitos, 16)
            if c != "x" and 0xD800 <= valor <= 0xDFFF:
                return unidades, (f"Escape '\\{c}{digitos}' es una mitad de par suplente.",
                                  "Los valores entre D800 y DFFF no son caracteres válidos.")
            if valor > 0x10FFFF:
                return unidades, (f"Escape '\\{c}{digitos}' fuera de Unicode.",
                                  "El valor máximo de un carácter es \\U0010FFFF.")
            i += 2 + n
        else:
            if c in "'\"":
                sugerencia = (f"Dentro de {'una runa' if comilla == chr(39) else 'una cadena'} "
                              f"la comilla {c} va sin barra invertida.")
            else:
                sugerencia = ("Escapes válidos: \\n \\t \\r \\\\ \\a \\b \\f \\v, \\x41, \\101, "
                              "\\u00e9 y \\U0001F600. Para una barra literal escribe \\\\.")
            return unidades, (f"Secuencia de escape desconocida: '\\{c}'.", sugerencia)
        unidades += 1
    return unidades, None


def t_RUNA(t):
    r"'(?:[^'\\\n]|\\[^\n])*'"
    _revisar_ilegales(t)
    unidades, error = _revisar_escapes(t.value[1:-1], "'")
    if error:
        _error(t, R_RUNA, *error)
    elif unidades == 0:
        _error(t, R_RUNA, "Runa vacía: ''.",
               'Una runa lleva exactamente un carácter (\'a\'); para texto vacío usa "".')
    elif unidades > 1:
        _error(t, R_RUNA, f"Una runa lleva un solo carácter: {t.value}.",
               f'Para texto usa comillas dobles: "{t.value[1:-1]}".')
    return t


def t_RUNA_SIN_CERRAR(t):
    r"'(?:[^'\\\n]|\\[^\n])*\\?"
    # El \\? final absorbe una barra suelta al final de la línea, como en las cadenas.
    _error(t, R_RUNA, "Runa sin cerrar.", "Agrega una comilla simple (') después del carácter: 'a'.")
    _revisar_ilegales(t)
    t.type = "RUNA"
    return t


def t_CADENA(t):
    r'"(?:[^"\\\n]|\\[^\n])*"'
    _revisar_ilegales(t)
    _, error = _revisar_escapes(t.value[1:-1], '"')
    if error:
        _error(t, R_CADENA, *error)
    return t


def t_CADENA_SIN_CERRAR(t):
    r'"(?:[^"\\\n]|\\[^\n])*\\?'
    # El \\? final absorbe una barra suelta al final de la línea; sin él, `"fin\`
    # daría además un segundo error por el carácter '\'.
    _error(t, R_CADENA, "Cadena de texto sin cerrar.",
           'Agrega una comilla doble (") al final del texto, en la misma línea.')
    _revisar_ilegales(t)
    t.type = "CADENA"
    return t


def t_CADENA_CRUDA(t):
    r"`[^`]*`"
    # Para el sintáctico es una cadena más; Go descarta los \r del contenido.
    _revisar_ilegales(t)
    t.lexer.lineno += t.value.count("\n")
    t.type = "CADENA"
    # punto_y_coma.py ubica el ';' insertado con `fin`, porque el valor ya
    # no mide lo mismo que el texto original.
    t.fin = t.lexpos + len(t.value)
    t.value = t.value.replace("\r", "")
    return t


def t_CADENA_CRUDA_SIN_CERRAR(t):
    r"`[^`]*"
    _error(t, R_CADENA, "Cadena cruda sin cerrar.", "Cierra la cadena con otro acento grave (`).")
    _revisar_ilegales(t)
    t.lexer.lineno += t.value.count("\n")
    t.type = "CADENA"
    return t


# ===========================================================================
# Identificadores (spec §Identifiers)
# ===========================================================================
_CATEGORIAS_LETRA = {"Lu", "Ll", "Lt", "Lm", "Lo"}


@lex.TOKEN(r"[^\W\d]\w*")
def t_ID(t):
    # \w de Python también acepta números como '²' o 'Ⅻ', que Go no admite
    # en un nombre; se revisa cada carácter contra las categorías Unicode de
    # la especificación (letra, '_' o dígito decimal).
    for caracter in t.value:
        categoria = unicodedata.category(caracter)
        if caracter != "_" and categoria not in _CATEGORIAS_LETRA and categoria != "Nd":
            _error(t, R_CARACTER, f"El carácter '{caracter}' no puede ir en un nombre.",
                   "Un nombre solo lleva letras, dígitos y '_'.")
            break
    # Se captura la palabra completa y luego se consulta el diccionario: así
    # `format` es ID y no FOR seguido de `mat`.
    t.type = reservadas.get(t.value, "ID")
    return t


# ===========================================================================
# Operadores y puntuación (spec §Operators and punctuation)
# ===========================================================================
t_LLAVE_IZQ = r"\{"
t_LLAVE_DER = r"\}"
t_PAREN_IZQ = r"\("
t_PAREN_DER = r"\)"
t_CORCHETE_IZQ = r"\["
t_CORCHETE_DER = r"\]"
t_COMA = r","
t_PUNTO_COMA = r";"
t_DOS_PUNTOS = r":"
t_PUNTO = r"\."
t_PUNTOS_SUSPENSIVOS = r"\.\.\."

t_MAS = r"\+"
t_MENOS = r"-"
t_POR = r"\*"
t_DIVIDIDO = r"/"
t_MODULO = r"%"
t_AMPERSAND = r"&"
t_O_BITS = r"\|"
t_XOR = r"\^"
t_Y_NO = r"&\^"
t_DESPL_IZQ = r"<<"
t_DESPL_DER = r">>"

t_ASIGNA = r"="
t_ASIGNA_CORTA = r":="
t_MAS_ASIGNA = r"\+="
t_MENOS_ASIGNA = r"-="
t_POR_ASIGNA = r"\*="
t_DIV_ASIGNA = r"/="
t_MOD_ASIGNA = r"%="
t_Y_ASIGNA = r"&="
t_O_ASIGNA = r"\|="
t_XOR_ASIGNA = r"\^="
t_DESPL_IZQ_ASIGNA = r"<<="
t_DESPL_DER_ASIGNA = r">>="
t_Y_NO_ASIGNA = r"&\^="
t_INCREMENTO = r"\+\+"
t_DECREMENTO = r"--"

t_IGUAL = r"=="
t_DISTINTO = r"!="
t_MENOR = r"<"
t_MENOR_IGUAL = r"<="
t_MAYOR = r">"
t_MAYOR_IGUAL = r">="
t_AND = r"&&"
t_OR = r"\|\|"
t_NOT = r"!"

t_FLECHA = r"<-"
t_TILDE = r"~"


# ===========================================================================
# Caracteres que no forman ningún token
# ===========================================================================
_SUGERENCIAS_CARACTER: dict[str, str] = {
    "@": "Go no usa '@'. Si querías multiplicar, usa '*'.",
    "#": "Los comentarios en Go empiezan con // o van entre /* y */.",
    "$": "Los nombres en Go no llevan '$': usa solo letras, dígitos y '_'.",
    "?": "Go no tiene operador ternario '?:'. Usa un if / else.",
    "\\": "La barra invertida solo va dentro de una cadena o una runa, como escape.",
}


def t_error(t):
    caracter = t.value[0]
    categoria = unicodedata.category(caracter)
    if caracter == "\x00" or categoria == "Cs":
        mensaje, sugerencia = _diagnosticar_caracter(caracter)
    elif categoria.startswith("M"):
        # Una tilde suelta (e + ´) en lugar de la letra ya acentuada (é).
        mensaje = f"Marca '{caracter}' separada de su letra."
        sugerencia = "Escribe la letra con su tilde como un solo carácter, por ejemplo é."
    else:
        mensaje = f"Carácter no reconocido: '{caracter}'."
        sugerencia = _SUGERENCIAS_CARACTER.get(caracter, "Bórralo o reemplázalo por un símbolo válido de Go.")
    _error(t, R_CARACTER, mensaje, sugerencia)
    t.lexer.skip(1)


# ===========================================================================
# API
# ===========================================================================

def construir_lexer() -> LexerConPuntoYComa:
    """Crea un lexer nuevo, con inserción de ';' y la lista de errores vacía.

    sintactico.py también lo usa, así ambas fases tokenizan igual.
    """
    lexer = lex.lex(module=sys.modules[__name__])
    # En el lexer real: las reglas escriben en t.lexer.errores.
    lexer.errores = []
    return LexerConPuntoYComa(lexer)


def analizar_lexico(codigo: str) -> tuple[list[Token], list[ErrorAnalisis]]:
    """Tokeniza `codigo` y devuelve los tokens y los errores léxicos."""
    lexer = construir_lexer()
    lexer.input(codigo)
    salida = [
        Token(tipo=t.type, valor=str(t.value), linea=t.lineno, columna=columna(codigo, t.lexpos))
        for t in iter(lexer.token, None)
    ]
    return salida, lexer.errores
