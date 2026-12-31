"""Ejecuta las tres fases en orden y arma la respuesta JSON para el frontend.

Estados de cada fase:
  ok         terminó sin errores
  error      encontró errores del código Go del alumno
  pendiente  no se ejecutó porque una fase anterior no quedó en "ok"
  no_impl    el analizador todavía lanza NotImplementedError
  fallo      el analizador lanzó una excepción (bug en Python)
"""

from __future__ import annotations

import sys
import traceback

from analizador.lexico import analizar_lexico
from analizador.modelos import ErrorAnalisis, Nodo, a_dict
from analizador.reglas import R_INTERNO, R_LIMITE
from analizador.semantico import analizar_semantico
from analizador.sintactico import analizar_sintactico

FASES = ("lex", "syn", "sem")
ARCHIVO_DE_FASE = {"lex": "lexico.py", "syn": "sintactico.py", "sem": "semantico/"}

MAX_TOKENS = 20_000  # unas 2000 líneas
MAX_ANIDAMIENTO = 1000  # niveles del árbol; un programa normal no pasa de 50
MAX_ERRORES = 100  # por fase
# Python cuenta varias llamadas por cada nivel del árbol.
_LLAMADAS = 6000


def _demasiado_anidado(linea: int, columna: int = 1) -> ErrorAnalisis:
    """Error para un programa con más niveles de los que se analizan."""
    return ErrorAnalisis(
        "syn", linea, columna,
        "El programa tiene demasiados niveles anidados para analizarlo.",
        "Divide la expresión en variables o separa los bloques en funciones.", R_LIMITE,
    )


def _linea_muy_honda(ast: Nodo) -> int | None:
    """Línea del primer nodo que pasa MAX_ANIDAMIENTO, o None si el árbol cabe."""
    # Por niveles y no con recursión, que es justo lo que un árbol así agota.
    nivel = [ast]
    for _ in range(MAX_ANIDAMIENTO):
        nivel = [h for n in nivel for h in n.hijos]
        if not nivel:
            return None
    return nivel[0].linea


def _recortar(errores: list[ErrorAnalisis]) -> list[ErrorAnalisis]:
    """Deja los primeros MAX_ERRORES y avisa cuántos faltan."""
    if len(errores) <= MAX_ERRORES:
        return errores
    siguiente = errores[MAX_ERRORES]
    return errores[:MAX_ERRORES] + [ErrorAnalisis(
        siguiente.fase, siguiente.linea, siguiente.columna,
        f"Hay {len(errores) - MAX_ERRORES} errores más que no se muestran.",
        "Corrige los primeros y vuelve a analizar.", R_LIMITE,
    )]


def _ejecutar(fase: str, funcion, *args):
    """Llama a la función de la fase y traduce excepciones a un estado de fase.

    Devuelve (estado, resultado, errores). `resultado` es None si no hubo salida.
    """
    try:
        resultado, errores = funcion(*args)
    except NotImplementedError:
        return "no_impl", None, []
    except MemoryError:
        raise  # el proceso ya no es de fiar: lo termina trabajador.py
    except RecursionError:
        return "error", None, [_demasiado_anidado(1)]
    except Exception as exc:  # noqa: BLE001
        # Un bug en el analizador no debe tumbar la API: se muestra como un
        # error más para que se vea en la interfaz y en la consola.
        # Sin el mensaje de la excepción, que puede traer partes del código del alumno.
        traceback.print_tb(exc.__traceback__)
        print(type(exc).__name__, file=sys.stderr)
        aviso = ErrorAnalisis(
            fase=fase,
            linea=1,
            columna=1,
            mensaje=f"Error interno en {ARCHIVO_DE_FASE[fase]}: {type(exc).__name__}: {exc}",
            sugerencia="Revisa la consola del servidor Flask para ver el traceback completo.",
            regla=R_INTERNO,
        )
        return "fallo", None, [aviso]
    return ("error" if errores else "ok"), resultado, list(errores)


def analizar(codigo: str, archivo: str = "main.go", escribir_logs: bool = True) -> dict:
    """Corre léxico → sintáctico → semántico sobre `codigo` y devuelve el JSON de respuesta.

    No admite dos análisis a la vez en el mismo proceso: los analizadores
    guardan estado en sus módulos. La API lo llama a través de aislamiento.py.
    """
    sys.setrecursionlimit(max(sys.getrecursionlimit(), _LLAMADAS))
    fases = {f: {"estado": "pendiente", "errores": []} for f in FASES}
    tokens = ast = simbolos = None

    estado, tokens, errores = _ejecutar("lex", analizar_lexico, codigo)
    if tokens is not None and len(tokens) > MAX_TOKENS:
        sobra = tokens[MAX_TOKENS]
        tokens, estado = tokens[:MAX_TOKENS], "error"
        errores.append(ErrorAnalisis(
            "lex", sobra.linea, sobra.columna,
            f"El programa tiene más de {MAX_TOKENS} tokens, el máximo que se analiza.",
            "Analiza el programa por partes.", R_LIMITE,
        ))
    fases["lex"] = {"estado": estado, "errores": errores}

    if estado == "ok":
        estado, ast, errores = _ejecutar("syn", analizar_sintactico, codigo)
        if ast is not None and (linea := _linea_muy_honda(ast)) is not None:
            ast, estado = None, "error"
            errores.append(_demasiado_anidado(max(linea, 1)))
        fases["syn"] = {"estado": estado, "errores": errores}

        # El semántico necesita un árbol completo; con errores sintácticos el AST es parcial.
        if estado == "ok" and ast is not None:
            estado, simbolos, errores = _ejecutar("sem", analizar_semantico, ast, codigo)
            fases["sem"] = {"estado": estado, "errores": errores}

    for datos in fases.values():
        datos["errores"] = _recortar(datos["errores"])

    logs = []
    if escribir_logs:
        # Solo aquí: usa `subprocess` y el disco, y sin logs el proceso hijo no debe ni cargarla.
        import bitacora
        try:
            logs = bitacora.escribir(archivo, fases, tokens, ast, simbolos)
        except OSError as exc:  # disco lleno o sin permisos: el análisis sigue siendo válido
            print(f"No se pudieron escribir los logs: {exc}", file=sys.stderr)

    return {
        "archivo": archivo,
        "fases": {
            f: {"estado": d["estado"], "errores": [a_dict(e) for e in d["errores"]]}
            for f, d in fases.items()
        },
        "tokens": [a_dict(t) for t in tokens] if tokens is not None else None,
        "ast": a_dict(ast) if ast is not None else None,
        "simbolos": [a_dict(s) for s in simbolos] if simbolos is not None else None,
        "logs": logs,
    }
