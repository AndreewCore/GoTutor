"""Pistas de un reto, en orden, y su solución al final.

El servidor no guarda qué pistas vio cada quien, que puede ser un invitado: se lo da al
navegador en un pase firmado, y el navegador lo devuelve con cada petición. Así la
solución no se puede pedir sin pasar por las pistas y sin haber intentado el reto.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass

from .modelos import Reto


class FaltaIntento(Exception):
    """Solo queda la solución, y todavía no hay un intento propio."""


@dataclass(frozen=True)
class Avance:
    """Cuántas pistas se vieron y si ya hubo un intento fallido."""

    pistas: int = 0
    intento: bool = False


class Pases:
    """Firma y lee el avance de cada reto."""

    def __init__(self, secreto: str = ""):
        """Sin `secreto`, los pases valen solo para este proceso y hasta que se reinicie."""
        # Una credencial de solo espacios no es un secreto: daría una firma que cualquiera puede repetir.
        semilla = secreto.strip().encode() or secrets.token_bytes(32)
        # Derivada, para que de un pase no se pueda sacar nada sobre el secreto original.
        self._clave = hmac.digest(semilla, b"gotutor: pases de ayuda", hashlib.sha256)

    def _firma(self, reto: Reto, datos: str) -> str:
        """Firma de `datos` para ese reto: no sirve en otro."""
        return hmac.new(self._clave, f"{reto.id}|{datos}".encode(), hashlib.sha256).hexdigest()

    def dar(self, reto: Reto, avance: Avance) -> str:
        """Pase con el avance."""
        datos = f"{avance.pistas}{'i' if avance.intento else '-'}"
        return f"{datos}.{self._firma(reto, datos)}"

    def leer(self, reto: Reto, pase: object) -> Avance:
        """Avance de un pase. Uno ausente, alterado o de otro servidor cuenta como empezar de cero."""
        if not isinstance(pase, str) or not pase.isascii():
            return Avance()
        datos, _, firma = pase.partition(".")
        if not hmac.compare_digest(firma, self._firma(reto, datos)):
            return Avance()
        return Avance(int(datos[0]), datos[1] == "i")


def es_intento(reto: Reto, codigo: str) -> bool:
    """Dice si el código es un intento propio, y no el inicial ni uno vacío."""
    return bool(codigo.strip()) and codigo.split() != reto.inicial.split()


def siguiente(reto: Reto, avance: Avance) -> tuple[dict, Avance]:
    """La ayuda que sigue y el avance después de verla. Lanza FaltaIntento."""
    if avance.pistas < len(reto.pistas):
        n = avance.pistas + 1
        return {"tipo": "pista", "numero": n, "texto": reto.pistas[n - 1]}, Avance(n, avance.intento)
    if not avance.intento:
        raise FaltaIntento
    return {"tipo": "solucion", "texto": reto.solucion}, avance
