"""Corre cada análisis en un proceso hijo desechable, con límites.

El analizador nunca ejecuta el programa del alumno, pero un texto hostil puede
agotar la CPU o la memoria. En un proceso aparte, lo peor que pasa es que ese
proceso muere: el servidor responde con un mensaje y sigue atendiendo.

El hijo (trabajador.py) recibe un entorno casi vacío, sin los secretos del
servidor, y se pone los límites a sí mismo antes de leer el código.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

import ply

import bitacora
from trabajador import SALIDA_GRANDE, SALIDA_MEMORIA

TRABAJADOR = Path(__file__).with_name("trabajador.py")
# El hijo corre con -I (sin PYTHONPATH ni carpeta actual), así que se le dice
# dónde está PLY: en algunos servidores no está en el site-packages normal.
DEPENDENCIAS = Path(ply.__file__).resolve().parent.parent

SEGUNDOS = 10  # tiempo de reloj; el de CPU lo limita el hijo
SIMULTANEOS = 4  # con 512 MB por hijo, el máximo cabe en una instancia de 2 GB
POR_CLIENTE = 2  # para que uno solo no ocupe todos los cupos
# Los que esperan ocupan un hilo del servidor: sin tope, una ráfaga lo dejaría sin responder nada.
MAX_EN_COLA = 8
COLA_POR_CLIENTE = 4
ESPERA_CUPO = 2  # segundos en cola antes de responder "ocupado"

# Lo único que hereda el hijo: Windows y algunos servidores no arrancan Python sin esto.
ENTORNO_PERMITIDO = ("SYSTEMROOT", "LD_LIBRARY_PATH")

_en_curso: Counter[str] = Counter()  # análisis de cada cliente
_en_cola: Counter[str] = Counter()  # los que esperan cupo
_turno = threading.Condition()


class AnalisisInterrumpido(Exception):
    """El análisis pasó un límite; el mensaje es para el alumno."""


class ServidorOcupado(Exception):
    """No hubo cupo para otro análisis."""


def _restar(cuenta: Counter[str], cliente: str) -> None:
    """Resta uno a `cliente` y borra su clave en cero, para no acumular una por cada IP que pasó."""
    cuenta[cliente] -= 1
    if not cuenta[cliente]:
        del cuenta[cliente]


@contextmanager
def _cupo(cliente: str):
    """Reserva un cupo para `cliente` mientras dura el bloque, o lanza ServidorOcupado."""
    def libre() -> bool:
        """Dice si `cliente` puede empezar otro análisis ahora."""
        return _en_curso.total() < SIMULTANEOS and _en_curso[cliente] < POR_CLIENTE

    with _turno:
        if not libre():
            if _en_cola.total() >= MAX_EN_COLA or _en_cola[cliente] >= COLA_POR_CLIENTE:
                raise ServidorOcupado
            _en_cola[cliente] += 1
            try:
                if not _turno.wait_for(libre, timeout=ESPERA_CUPO):
                    raise ServidorOcupado
            finally:
                _restar(_en_cola, cliente)
        _en_curso[cliente] += 1
    try:
        yield
    finally:
        with _turno:
            _restar(_en_curso, cliente)
            _turno.notify_all()


def _entorno(escribir_logs: bool) -> dict[str, str]:
    """Variables de entorno del hijo, sin nada que el servidor deba proteger."""
    entorno = {k: os.environ[k] for k in ENTORNO_PERMITIDO if k in os.environ}
    if escribir_logs:
        # Se resuelve aquí porque el hijo no puede lanzar `git config`.
        entorno["GOTUTOR_USUARIO_GIT"] = bitacora.usuario_git()
    return entorno


def _motivo(codigo_salida: int) -> str:
    """Explica al alumno por qué terminó el hijo sin dar un resultado."""
    if codigo_salida == -getattr(signal, "SIGXCPU", 0):
        return "El análisis tardó demasiado. Prueba con un programa más corto o más simple."
    if codigo_salida == SALIDA_GRANDE:
        return "El resultado del análisis es demasiado grande. Prueba con un programa más corto."
    if codigo_salida == SALIDA_MEMORIA:
        return "El análisis necesitó demasiada memoria. Prueba con un programa más corto o más simple."
    return "El análisis se detuvo de forma inesperada. Prueba con un programa más corto o más simple."


def analizar(codigo: str, archivo: str = "main.go", escribir_logs: bool = False, cliente: str = "") -> bytes:
    """Analiza `codigo` en un proceso nuevo y devuelve el JSON de la respuesta, ya codificado.

    Lanza AnalisisInterrumpido si pasa un límite y ServidorOcupado si no hay cupo.
    """
    # ensure_ascii (por defecto) deja pasar los suplentes sueltos de un archivo mal codificado.
    pedido = json.dumps({"codigo": codigo, "archivo": archivo, "logs": escribir_logs}).encode()
    try:
        with _cupo(cliente):
            hijo = subprocess.run(
                [sys.executable, "-I", "-X", "utf8", str(TRABAJADOR), str(DEPENDENCIAS)],
                input=pedido, stdout=subprocess.PIPE, timeout=SEGUNDOS, env=_entorno(escribir_logs),
            )
    except subprocess.TimeoutExpired:
        # run() ya mató al hijo.
        raise AnalisisInterrumpido(
            "El análisis tardó demasiado. Prueba con un programa más corto o más simple.") from None
    if hijo.returncode != 0:
        raise AnalisisInterrumpido(_motivo(hijo.returncode))
    return hijo.stdout
