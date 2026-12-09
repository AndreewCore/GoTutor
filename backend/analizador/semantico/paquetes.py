"""Paquetes de la biblioteca estándar: se leen de los resúmenes en paquetes/*.go.

Cada resumen lo genera herramientas/stubs con go/types: las constantes,
variables, funciones, tipos y métodos exportados, sin cuerpos. Se analiza
con el mismo analizador en modo silencioso y se resuelve cada nombre solo
cuando el programa lo usa.
"""

from __future__ import annotations

from pathlib import Path

_CARPETA = Path(__file__).parent / "paquetes"
_cache: dict[str, Paquete | None] = {}


class Paquete:
    """Un paquete importado: su nombre y su ámbito global con lo exportado."""

    def __init__(self, nombre: str, ruta: str, az):
        """Paquete `nombre` (el de su cláusula package) con el analizador que lo resolvió."""
        self.nombre = nombre
        self.ruta = ruta
        self.az = az
        self.ambito = az.global_


def cargar(ruta: str) -> Paquete | None:
    """Paquete de la ruta de import ("fmt", "unicode/utf8"), o None si no hay resumen."""
    if ruta in _cache:
        return _cache[ruta]
    archivo = _CARPETA / (ruta.replace("/", "_") + ".go")
    _cache[ruta] = None  # evita ciclos entre resúmenes que se importan entre sí
    if not archivo.is_file():
        return None
    from ..sintactico import analizar_sintactico
    from . import declaraciones as D
    from .nucleo import Analizador
    codigo = archivo.read_text(encoding="utf-8")
    ast, errores = analizar_sintactico(codigo)
    if ast is None or errores:
        return None
    nombre = next((h.dato for h in ast.hijos if h.tipo == "PackageClause"), ruta.rsplit("/", 1)[-1])
    az = Analizador(codigo, silencioso=True, paquete=nombre)
    paquete = Paquete(nombre, ruta, az)
    _cache[ruta] = paquete
    for h in ast.hijos:
        if h.tipo == "ImportDecl":
            D.importar(az, h)
    D.registrar(az, [h for h in ast.hijos if h.tipo not in ("PackageClause", "ImportDecl")])
    return paquete
