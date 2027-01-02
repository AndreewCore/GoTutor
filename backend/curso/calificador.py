"""Decide si un programa aprueba un reto, a partir del resultado del analizador.

El programa nunca se ejecuta: se miran las reglas de los errores, los tokens y el
árbol que ya calculó el proceso aislado.
"""

from __future__ import annotations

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


def _coincide(tokens: list[dict], i: int, buscado: tuple[str, ...]) -> bool:
    """Dice si `buscado` empieza en el token `i`."""
    for t, pieza in zip(tokens[i:i + len(buscado)], buscado, strict=True):
        if pieza == ";":
            # Antes de '}' Go no necesita el ';'. Uno automático llega como salto de línea.
            if t["tipo"] not in ("PUNTO_COMA", "LLAVE_DER"):
                return False
        elif t["valor"] != pieza:
            return False
    return True


def _contiene(tokens: list[dict], fragmento: str) -> bool:
    """Dice si los tokens del fragmento aparecen seguidos."""
    buscado = piezas(fragmento)
    return any(_coincide(tokens, i, buscado) for i in range(len(tokens) - len(buscado) + 1))


def _partes(resultado: dict, donde: str) -> list[list[dict]]:
    """Tokens de cada función o método llamado `donde`, o los del programa si va vacío."""
    tokens = resultado["tokens"] or []
    if not donde:
        return [tokens]
    nodos = (resultado["ast"] or {}).get("hijos", [])
    return [tokens[n["desde"]:n["hasta"] + 1] for n in nodos
            if n["tipo"] in ("FuncDecl", "MethodDecl") and n["dato"] == donde and n["desde"] is not None]


def _cumple(resultado: dict, p: Pide) -> bool:
    """Dice si el programa tiene alguna de las formas de `p` en su lugar."""
    return any(_contiene(parte, forma) for parte in _partes(resultado, p.donde) for forma in p.formas)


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
    return []


def calificar(reto: Reto, resultado: dict, objetivo: tuple[str, str]) -> list[str]:
    """Motivos por los que el programa no aprueba; vacío si aprueba.

    `resultado` es la respuesta del analizador y `objetivo`, la (fase, regla) del
    caso en el que se basa el reto.
    """
    motivos = _motivos_de_errores(reto, resultado, objetivo)
    # Sin árbol no se sabe qué hay en cada función: solo se revisa lo que se busca en todo el programa.
    con_arbol = resultado["fases"]["syn"]["estado"] == "ok"
    faltan = [p.texto for p in reto.pide if (con_arbol or not p.donde) and not _cumple(resultado, p)]
    return motivos + [f"Falta algo que el reto pide conservar: {texto}." for texto in faltan]
