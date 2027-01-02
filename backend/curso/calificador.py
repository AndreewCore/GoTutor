"""Decide si un programa aprueba un reto, a partir del resultado del analizador.

El programa nunca se ejecuta: se miran las reglas de los errores, los tokens y el
árbol que ya calculó el proceso aislado.
"""

from __future__ import annotations

import math
import re
from functools import lru_cache

from .modelos import Pide, Reto

FASES = ("lex", "syn", "sem")

# Solo para los fragmentos de los retos, que son código propio; test_curso.py comprueba
# que los parta igual que el analizador.
_PIEZA = re.compile(r"""
    "[^"]*" | `[^`]*` | '[^']*'                            # cadenas y runas
  | \w+(?:\.\d+)?                                         # nombres y números
  | <<= | >>= | &\^= | \.\.\. | && | \|\| | <- | \+\+ | -- | == | != | <= | >= | :=
  | << | >> | &\^ | [-+*/%&|^]= | \S
""", re.X)


@lru_cache(maxsize=None)
def piezas(fragmento: str) -> tuple[str, ...]:
    """Tokens de un fragmento de Go."""
    return tuple(_PIEZA.findall(fragmento))


def _entero(texto: str) -> int | None:
    """Valor de un literal entero de Go, o None si no lo es."""
    if not texto[:1].isdecimal():
        return None
    texto = texto.replace("_", "")
    try:
        # En Go, 017 es octal; int(…, 0) solo entiende 0o17.
        return int(texto, 8 if re.fullmatch(r"0[0-7]+", texto) else 0)
    except ValueError:
        return None


def _igual(token: dict, pieza: str) -> bool:
    """Dice si el token es la pieza buscada."""
    if pieza == ";":
        return token["tipo"] == "PUNTO_COMA"  # el valor de uno automático es un salto de línea
    if pieza == "…" or token["valor"] == pieza:
        return True
    valor = _entero(pieza)
    return valor is not None and token["tipo"] == "ENTERO" and _entero(token["valor"]) == valor


def _fin(tokens: list[dict], i: int, buscado: tuple[str, ...]) -> int | None:
    """Índice siguiente al último token de `buscado`, si empieza en `i`; None si no está ahí."""
    for pieza in buscado:
        if i == len(tokens):
            return None
        if pieza == ";" and tokens[i]["tipo"] == "LLAVE_DER":
            continue  # antes de '}' Go no necesita el ';'
        if not _igual(tokens[i], pieza):
            return None
        i += 1
    return i


def _partes(resultado: dict, donde: str) -> list[list[dict]]:
    """Tokens de cada función o método llamado `donde`, o los del programa si va vacío."""
    tokens = resultado["tokens"] or []
    if not donde:
        return [tokens]
    nodos = (resultado["ast"] or {}).get("hijos", [])
    return [tokens[n["desde"]:n["hasta"] + 1] for n in nodos
            if n["tipo"] in ("FuncDecl", "MethodDecl") and n["dato"] == donde and n["desde"] is not None]


def _posicion(x: dict) -> tuple[int, int]:
    """Línea y columna de un token o de un error."""
    return x["linea"], x["columna"]


def _tramos(resultado: dict, p: Pide) -> list[tuple[tuple, tuple]]:
    """Dónde están las formas de `p` en el programa: cada una, desde su inicio hasta el token siguiente."""
    tramos = []
    for parte in _partes(resultado, p.donde):
        for forma in map(piezas, p.formas):
            for i in range(len(parte)):
                if fin := _fin(parte, i, forma):
                    hasta = _posicion(parte[fin]) if fin < len(parte) else (math.inf, 0)
                    tramos.append((_posicion(parte[i]), hasta))
    return tramos


def _errores(resultado: dict) -> list[dict]:
    """Errores de todas las fases."""
    return [e for fase in FASES for e in resultado["fases"][fase]["errores"]]


def _motivos_de_errores(reto: Reto, resultado: dict, objetivo: tuple[str, str]) -> list[str]:
    """Lo que falla según los errores que encontró el analizador."""
    errores = _errores(resultado)
    if reto.tipo == "corrige":
        if errores:
            return ["El programa todavía tiene errores."]
        # Un fallo del propio analizador no deja errores en todas las fases, pero tampoco un "ok".
        ok = all(resultado["fases"][fase]["estado"] == "ok" for fase in FASES)
        return [] if ok else ["El análisis no llegó hasta el final."]
    regla = objetivo[1]
    if not errores:
        return [f"El programa no tiene errores: falta provocar el de la regla «{regla}»."]
    halladas = {(e["fase"], e["regla"]) for e in errores}
    if objetivo not in halladas:
        otras = ", ".join(f"«{r}»" for r in sorted({r for _, r in halladas}))
        return [f"GoTutor detectó {otras}, pero el reto pide «{regla}»."]
    sobran = sorted({r for f, r in halladas if (f, r) != objetivo})
    if sobran:
        return [f"Provocaste «{regla}», pero también {', '.join(f'«{r}»' for r in sobran)}. Deja solo el error pedido."]
    tramos = _tramos(resultado, reto.error)
    if not all(any(desde <= _posicion(e) < hasta for desde, hasta in tramos) for e in errores):
        return [f"Provocaste «{regla}», pero en otro lugar. El único error debe estar en {reto.error.texto}."]
    return []


def calificar(reto: Reto, resultado: dict, objetivo: tuple[str, str]) -> list[str]:
    """Motivos por los que el programa no aprueba; vacío si aprueba.

    `resultado` es la respuesta del analizador y `objetivo`, la (fase, regla) del
    caso en el que se basa el reto.
    """
    motivos = _motivos_de_errores(reto, resultado, objetivo)
    # Sin árbol no se sabe qué hay en cada función: solo se revisa lo que se busca en todo el programa.
    con_arbol = resultado["fases"]["syn"]["estado"] == "ok"
    faltan = [p.texto for p in reto.pide if (con_arbol or not p.donde) and not _tramos(resultado, p)]
    return motivos + [f"Falta algo que el reto pide conservar: {texto}." for texto in faltan]
