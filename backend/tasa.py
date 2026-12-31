"""Límite de peticiones por cliente, en memoria.

Cada proceso del servidor lleva su propia cuenta: frena a un cliente abusivo,
pero no es un límite global si hay varias instancias.
"""

from __future__ import annotations

import ipaddress
import threading
import time

MAX_CLIENTES = 10_000


class LimiteDeTasa:
    """Cubo de fichas por clave: `por_minuto` peticiones, que se recargan de forma continua."""

    def __init__(self, por_minuto: int, reloj=time.monotonic):
        """`reloj` se puede cambiar en las pruebas."""
        if por_minuto < 1:
            raise ValueError("El límite de peticiones por minuto debe ser al menos 1.")
        self.por_minuto = por_minuto
        self._reloj = reloj
        self._cubos: dict[str, tuple[float, float]] = {}  # clave -> (fichas, última vez)
        self._candado = threading.Lock()

    def espera(self, clave: str) -> float:
        """Gasta una ficha de `clave`. Devuelve 0 si puede pasar, o los segundos que debe esperar."""
        ritmo = self.por_minuto / 60
        with self._candado:
            ahora = self._reloj()
            fichas, antes = self._cubos.pop(clave, (self.por_minuto, ahora))
            fichas = min(self.por_minuto, fichas + (ahora - antes) * ritmo)
            pasa = fichas >= 1
            # Se reinserta al final: el primero del dict es siempre el menos reciente.
            self._cubos[clave] = (fichas - 1 if pasa else fichas, ahora)
            if len(self._cubos) > MAX_CLIENTES:
                del self._cubos[next(iter(self._cubos))]
        return 0 if pasa else (1 - fichas) / ritmo

    def reiniciar(self) -> None:
        """Olvida a todos los clientes."""
        with self._candado:
            self._cubos.clear()


def clave_de_ip(ip: str | None) -> str:
    """Clave del cliente. En IPv6 agrupa la red /64, que suele ser de un solo usuario."""
    try:
        direccion = ipaddress.ip_address((ip or "").split("%")[0])
    except ValueError:
        return "desconocida"
    if direccion.version == 6:
        if direccion.ipv4_mapped:
            return str(direccion.ipv4_mapped)
        return str(ipaddress.ip_network((direccion, 64), strict=False))
    return str(direccion)
