"""Fase 3 — Análisis semántico: revisa el programa contra la especificación de Go.

La API llama a `analizar_semantico(ast, codigo)` solo si las fases léxica y
sintáctica terminaron sin errores.

Contrato (ver modelos.py):
    analizar_semantico(ast: Nodo, codigo: str)
        -> tuple[list[Simbolo], list[ErrorAnalisis]]

Organización (sigue a go/types)
-------------------------------
  - tipos.py: los tipos de Go, identidad, asignabilidad, métodos, genéricos.
  - constantes.py: valores constantes exactos y si caben en un tipo.
  - nucleo.py: reglas, objetos, ámbitos, tabla de símbolos y tipos escritos.
  - universo.py: los identificadores predeclarados.
  - declaraciones.py: imports, const, var, type, funciones y métodos.
  - expresiones.py: operandos, operadores, llamadas, selectores, literales.
  - sentencias.py: asignaciones, control de flujo, etiquetas, return.
  - integradas.py: len, append, make, new y las demás integradas.
  - genericos.py: restricciones, instanciación e inferencia de tipos.
  - paquetes.py: los paquetes de la biblioteca estándar (resúmenes en paquetes/).

Reglas
------
Cada error empieza con "[Regla]". Las seis de la Tabla 11 (Identificadores,
Operaciones permitidas, Conversión, Estructuras de control, Retorno de
funciones, Asignación de tipo) conservan sus mensajes. Después de la
sustentación se agregaron Llamadas a funciones, Constantes y Declaraciones
sin usar, y al seguir toda la especificación, una regla por tema:
Redeclaración, Declaración corta, Asignaciones, Sentencias terminantes,
Etiquetas, Identificador vacío, Funciones main e init, Representación de
constantes, Declaraciones de tipo, Métodos, Selectores, Índices, Literales
compuestos, Funciones integradas, Paquetes, Interfaces, Genéricos, Canales
e Inicialización.

Un operando inválido (un error ya reportado) no se vuelve a revisar, así no
hay mensajes en cascada.
"""

from __future__ import annotations

import sys

from ..modelos import ErrorAnalisis, Nodo, Simbolo
from . import constantes as C
from . import tipos as T


def analizar_semantico(ast: Nodo, codigo: str) -> tuple[list[Simbolo], list[ErrorAnalisis]]:
    """Revisa el significado del programa y devuelve la tabla de símbolos y los errores."""
    from . import declaraciones
    from .nucleo import Analizador
    # El recorrido es recursivo: literales anidados muy hondos ([][][]...T{{{...}}}) lo necesitan.
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 6000))
    az = Analizador(codigo)
    declaraciones.programa(az, ast)
    # Los de "sin usar" se reportan al final del recorrido; se ordenan para leerlos en orden del código.
    az.errores.sort(key=lambda e: (e.linea, e.columna))
    return az.simbolos, az.errores


_NOMBRES = {T.SIN_TIPO_STRING: "string", T.SIN_TIPO_INT: "int", T.SIN_TIPO_FLOAT: "float64"}


def tipo_literal(lexema: str) -> str:
    """Tipo por defecto de un literal: "int", "float64", "string" o "bool" ("error" para runas e imaginarios)."""
    if lexema in ("true", "false"):
        return "bool"
    tipo, _ = C.valor_literal(lexema)
    return _NOMBRES.get(tipo, "error")
