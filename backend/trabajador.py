"""Proceso hijo que analiza un solo programa y termina (lo lanza aislamiento.py).

Lee {codigo, archivo, logs} en JSON por la entrada estándar y escribe la
respuesta de la API por la salida. No se usa a mano.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    import resource
except ImportError:  # Windows: allí solo queda el tiempo máximo del servidor.
    resource = None

SEGUNDOS_CPU = 5
MEMORIA = 512 * 1024 * 1024
BYTES_LOG = 50 * 1024 * 1024
MAX_RESPUESTA = 4_000_000  # bytes; Vercel corta las respuestas de más de 4,5 MB

# Códigos de salida que aislamiento.py traduce a un mensaje.
SALIDA_FALLO = 1
SALIDA_GRANDE = 3
SALIDA_MEMORIA = 4


def _limitar(escribir_logs: bool) -> None:
    """Pone al proceso límites que ya no puede subir."""
    if resource is None:
        return
    limites = {
        "RLIMIT_AS": MEMORIA,
        "RLIMIT_CPU": SEGUNDOS_CPU,
        "RLIMIT_NPROC": 0,  # ni procesos ni hilos nuevos
        "RLIMIT_FSIZE": BYTES_LOG if escribir_logs else 0,
        "RLIMIT_CORE": 0,  # un volcado dejaría el código del alumno en disco
    }
    for nombre, valor in limites.items():
        cual = getattr(resource, nombre)
        duro = resource.getrlimit(cual)[1]
        if duro != resource.RLIM_INFINITY:
            valor = min(valor, duro)
        # Con el límite de CPU suave igual al duro llegaría SIGKILL en vez de
        # SIGXCPU, y no se sabría que fue por tiempo.
        maximo = valor + 1 if nombre == "RLIMIT_CPU" and duro == resource.RLIM_INFINITY else valor
        try:
            resource.setrlimit(cual, (valor, maximo))
        except (ValueError, OSError):
            # macOS no acepta todos; en Linux, donde se publica, es un error.
            if sys.platform == "linux":
                raise


def main() -> int:
    """Atiende el único pedido del proceso y devuelve el código de salida."""
    # Al final de la ruta, para que nada tape a la biblioteca estándar.
    sys.path += [str(Path(__file__).resolve().parent), *sys.argv[1:]]
    # Antes de los límites: importar puede escribir __pycache__, y aún no se lee nada del alumno.
    import servicio

    pedido = json.load(sys.stdin.buffer)
    if pedido["logs"]:
        import bitacora  # noqa: F401  (mismo motivo: se importa antes de limitar)
    _limitar(pedido["logs"])
    try:
        respuesta = json.dumps(
            servicio.analizar(pedido["codigo"], pedido["archivo"], pedido["logs"]),
            separators=(",", ":"),
        ).encode()
    except MemoryError:
        return SALIDA_MEMORIA
    except Exception as exc:  # noqa: BLE001
        # Sin el mensaje: puede traer partes del código del alumno.
        print(f"trabajador: {type(exc).__name__}", file=sys.stderr)
        return SALIDA_FALLO
    if len(respuesta) > MAX_RESPUESTA:
        return SALIDA_GRANDE
    sys.stdout.buffer.write(respuesta)
    return 0


if __name__ == "__main__":
    sys.exit(main())
