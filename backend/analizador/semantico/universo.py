"""El bloque universo (spec §Predeclared identifiers): tipos, constantes, nil y funciones integradas."""

from __future__ import annotations

from . import tipos as T

INTEGRADAS = ("append", "cap", "clear", "close", "complex", "copy", "delete", "imag", "len", "make",
              "max", "min", "new", "panic", "print", "println", "real", "recover")

# `error` es la interfaz con el método Error() string.
ERROR = T.Nombrado("error")
ERROR.fijar(T.Interfaz({"Error": T.Firma([], [T.Var("", T.STRING)])}))
# `comparable` solo sirve como restricción.
COMPARABLE = T.Nombrado("comparable")
COMPARABLE.fijar(T.Interfaz(comparable=True))
ANY = T.Interfaz()


class _Any(T.Interfaz):
    """`any`, alias de interface{}: se muestra con su nombre."""

    def __str__(self) -> str:
        """any."""
        return "any"


ANY = _Any()


def ambito():
    """Crea el ámbito universo con todos los predeclarados (no van a la tabla de símbolos)."""
    from .nucleo import Ambito, Objeto
    u = Ambito("universo")
    for nombre, tipo in T.BASICOS.items():
        u.objetos[nombre] = Objeto(nombre, "tipo", tipo)
    u.objetos["error"] = Objeto("error", "tipo", ERROR)
    u.objetos["comparable"] = Objeto("comparable", "tipo", COMPARABLE)
    u.objetos["any"] = Objeto("any", "tipo", ANY)
    for nombre, valor in (("true", True), ("false", False)):
        obj = Objeto(nombre, "const", T.SIN_TIPO_BOOL)
        obj.valor = valor
        u.objetos[nombre] = obj
    u.objetos["iota"] = Objeto("iota", "const", T.SIN_TIPO_INT)
    u.objetos["nil"] = Objeto("nil", "nil", T.SIN_TIPO_NIL)
    for nombre in INTEGRADAS:
        u.objetos[nombre] = Objeto(nombre, "integrada")
    for obj in u.objetos.values():
        obj.exportado = True
    return u
