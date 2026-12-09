"""Inserción automática de ';' (spec §Semicolons).

Go separa las sentencias con ';', pero casi nunca se escribe: el lexer lo
inserta al final de una línea cuyo último token es

  - un identificador (también `int`, `true`... que aquí tienen token propio),
  - un literal entero, flotante, imaginario, de runa o de cadena,
  - una de las palabras clave break, continue, fallthrough o return,
  - uno de los operadores ++ o --, o un cierre ), ] o }.

Un comentario que ocupa varias líneas cuenta como salto de línea, y al final
del archivo también se inserta. La otra regla de la especificación (omitir
';' antes de ')' o '}') la resuelve la gramática.

`LexerConPuntoYComa` envuelve el lexer de PLY, así el léxico y el sintáctico
ven la misma secuencia de tokens.
"""

from __future__ import annotations

import ply.lex as lex

# Tokens tras los cuales un salto de línea cierra la sentencia.
_CIERRAN_LINEA = frozenset({
    "ID", "TIPO_INT", "TIPO_FLOAT", "TIPO_STRING", "TIPO_BOOL", "TRUE", "FALSE",
    "ENTERO", "DECIMAL", "IMAGINARIO", "RUNA", "CADENA",
    "BREAK", "CONTINUE", "FALLTHROUGH", "RETURN",
    "INCREMENTO", "DECREMENTO", "PAREN_DER", "CORCHETE_DER", "LLAVE_DER",
})

# Lexema de un ';' insertado; el escáner oficial de Go usa el mismo para
# distinguirlo de uno escrito.
VALOR_AUTOMATICO = "\\n"


def es_automatico(tok) -> bool:
    """Indica si `tok` es un ';' que insertó el lexer y no el programador."""
    return getattr(tok, "automatico", False)


def _linea_final(tok) -> int:
    """Línea donde termina `tok`; una cadena cruda puede ocupar varias."""
    return tok.lineno + str(tok.value).count("\n")


def _punto_y_coma_tras(tok) -> lex.LexToken:
    """Crea el ';' que va justo después de `tok`, al final de su línea."""
    nuevo = lex.LexToken()
    nuevo.type = "PUNTO_COMA"
    nuevo.value = VALOR_AUTOMATICO
    nuevo.lineno = _linea_final(tok)
    # Una cadena cruda guarda en `fin` dónde termina: su valor perdió los \r.
    nuevo.lexpos = getattr(tok, "fin", tok.lexpos + len(str(tok.value)))
    nuevo.automatico = True
    return nuevo


class LexerConPuntoYComa:
    """Envuelve un lexer de PLY e inserta ';' según la especificación de Go."""

    def __init__(self, lexer):
        """Guarda el lexer real; el resto de atributos se le delega."""
        self.lexer = lexer
        self._ultimo = None
        self._pendiente = None

    def __getattr__(self, nombre):
        """Delega lineno, lexdata, errores... al lexer real."""
        return getattr(self.lexer, nombre)

    def input(self, codigo: str) -> None:
        """Pasa el código al lexer real y olvida el análisis anterior."""
        self.lexer.input(codigo)
        self._ultimo = self._pendiente = None

    def token(self):
        """Devuelve el siguiente token, con los ';' insertados donde corresponde."""
        if self._pendiente is not None:
            tok, self._pendiente = self._pendiente, None
        else:
            tok = self.lexer.token()
            ultimo = self._ultimo
            # Entre dos tokens hubo un salto de línea si el siguiente empieza
            # en una línea posterior a donde terminó el anterior (o no hay más).
            if (ultimo is not None and ultimo.type in _CIERRAN_LINEA
                    and (tok is None or tok.lineno > _linea_final(ultimo))):
                self._pendiente = tok
                tok = _punto_y_coma_tras(ultimo)
        self._ultimo = tok
        return tok
