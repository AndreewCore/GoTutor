"""Forma de los módulos y los retos del curso."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Pide:
    """Algo que el programa del alumno tiene que conservar o incluir.

    `formas` son fragmentos de Go de una línea; basta con que aparezca uno. Se comparan
    token por token, así que no importan los espacios ni los saltos de línea que Go
    permite, y no cuenta lo que esté dentro de un comentario o de una cadena. Los enteros
    se comparan por su valor. Un `;` final exige que la instrucción termine ahí, y `…`
    vale por un token cualquiera.

    `donde` es la función o el método que lo contiene; vacío, cualquier parte.
    """

    donde: str
    formas: tuple[str, ...]
    texto: str


def pide(donde: str, *formas: str, texto: str = "") -> Pide:
    """Crea un Pide. Sin `texto`, al alumno se le muestra la primera forma."""
    visible = formas[0].removesuffix(";").strip()
    return Pide(donde, formas, texto or f"`{visible}`" + (f" en `{donde}`" if donde else ""))


@dataclass(frozen=True)
class Reto:
    """Un ejercicio que califica el analizador.

    corrige: `inicial` tiene errores y hay que dejarlo sin ninguno.
    provoca: `inicial` es válido y hay que causar el error de `caso`, solo ese y en `error`.

    `caso` es el id del catálogo en el que se basa: de él salen la fase y la regla.
    `solucion` y `pistas` no van en el contenido público: se piden de una en una (ayuda.py).
    """

    id: str
    tipo: Literal["corrige", "provoca"]
    titulo: str
    enunciado: str
    caso: str
    inicial: str
    solucion: str
    pide: tuple[Pide, ...]
    pistas: tuple[str, str, str]
    error: Pide | None = None


@dataclass(frozen=True)
class Modulo:
    """Un tema del curso. En los textos, `esto` se muestra como código.

    `secciones` son las de la especificación de Go que abarca: reparten entre los
    módulos los casos del catálogo.
    """

    id: str
    titulo: str
    explicacion: tuple[str, ...]
    ejemplo: str
    nota: str
    secciones: tuple[str, ...]
    retos: tuple[Reto, ...]
