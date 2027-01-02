"""Curso de GoTutor: módulos con retos que califica el analizador.

El contenido vive en modulos/, un archivo por módulo. El navegador recibe solo
publico(): sin soluciones ni pistas.
"""

from __future__ import annotations

import json
from pathlib import Path

from .ayuda import Avance, FaltaIntento, Pases, es_intento, siguiente
from .calificador import calificar as _calificar
from .modelos import Modulo, Reto
from .modulos import MODULOS

__all__ = ["CASOS", "MODULOS", "RETOS", "Avance", "FaltaIntento", "Pases", "calificar", "caso_de", "es_intento", "objetivo",
           "publico", "siguiente", "Reto"]

CATALOGO = Path(__file__).resolve().parents[2] / "frontend" / "src" / "datos" / "catalogo.json"
CASOS = {c["id"]: c for c in json.loads(CATALOGO.read_text(encoding="utf-8"))}
_CASO_POR_CODIGO = {c["codigo"]: c["id"] for c in CASOS.values()}
RETOS: dict[str, Reto] = {r.id: r for m in MODULOS for r in m.retos}


def objetivo(reto: Reto) -> tuple[str, str]:
    """Fase y regla del caso del catálogo en el que se basa el reto."""
    caso = CASOS[reto.caso]
    return caso["fase"], caso["regla"]


def caso_de(codigo: str) -> str | None:
    """Id del caso del catálogo con exactamente ese código, o None."""
    return _CASO_POR_CODIGO.get(codigo)


def calificar(reto: Reto, resultado: dict) -> list[str]:
    """Motivos por los que un programa, ya analizado, no aprueba el reto; vacío si aprueba."""
    return _calificar(reto, resultado, objetivo(reto))


def _reto_publico(reto: Reto) -> dict:
    """Lo que se puede mostrar antes de resolver el reto."""
    fase, regla = objetivo(reto)
    return {
        "id": reto.id, "tipo": reto.tipo, "titulo": reto.titulo, "enunciado": reto.enunciado,
        "inicial": reto.inicial, "pide": [p.texto for p in reto.pide],
        # En los de corregir, encontrar la regla es parte del ejercicio.
        "regla": {"fase": fase, "nombre": regla} if reto.tipo == "provoca" else None,
        "error": reto.error and reto.error.texto,
        "pistas": len(reto.pistas),
    }


def _modulo_publico(modulo: Modulo) -> dict:
    """Un módulo con sus retos y los ids de sus casos del catálogo."""
    return {
        "id": modulo.id, "titulo": modulo.titulo, "explicacion": list(modulo.explicacion),
        "ejemplo": modulo.ejemplo, "nota": modulo.nota,
        "casos": [c["id"] for c in CASOS.values() if c["seccion"] in modulo.secciones],
        "retos": [_reto_publico(r) for r in modulo.retos],
    }


def publico() -> list[dict]:
    """Contenido del curso que puede ver cualquiera."""
    return [_modulo_publico(m) for m in MODULOS]
