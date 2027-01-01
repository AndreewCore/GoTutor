"""Reconoce la cuenta que hace una petición, por su token de sesión de Firebase.

El navegador manda el token en `Authorization: Bearer ...`. Para comprobarlo solo
hacen falta el id del proyecto y las claves públicas de Google: el servidor no
guarda ninguna clave de Firebase.
"""

from __future__ import annotations

import os
import threading

# Google corta los suyos mucho antes; evita procesar textos enormes.
MAX_TOKEN = 8_000
# Diferencia tolerada entre el reloj de Google y el de este servidor.
SEGUNDOS_DE_RELOJ = 10
SEGUNDOS_DE_RED = 5


class SesionInvalida(Exception):
    """El token no sirve: está vencido, alterado o es de otro proyecto."""


class SinVerificar(Exception):
    """No se pudieron descargar las claves de Google, así que no se sabe si el token sirve."""


class Verificador:
    """Comprueba tokens de sesión del proyecto de Firebase indicado."""

    def __init__(self, proyecto: str):
        """Falla si el emulador está activo con un proyecto real: aceptaría tokens sin firma."""
        if os.environ.get("FIREBASE_AUTH_EMULATOR_HOST") and not proyecto.startswith("demo-"):
            raise ValueError("FIREBASE_AUTH_EMULATOR_HOST solo se puede usar con un proyecto demo-*.")
        self._proyecto = proyecto
        self._app = None
        self._candado = threading.Lock()

    def _conectar(self):
        """Carga firebase-admin en el primer uso: en modo invitado no hace falta."""
        import firebase_admin
        from firebase_admin import credentials
        from google.auth.credentials import AnonymousCredentials

        class SinCredencial(credentials.Base):
            """firebase-admin exige una credencial aunque verificar un token no la use."""

            def get_credential(self):
                """Credencial vacía."""
                return AnonymousCredentials()

        with self._candado:
            if self._app is None:
                self._app = firebase_admin.initialize_app(
                    SinCredencial(), {"projectId": self._proyecto, "httpTimeout": SEGUNDOS_DE_RED},
                    name=f"gotutor-{id(self)}")
        return self._app

    def uid(self, token: str) -> str:
        """Devuelve el uid de la cuenta. Lanza SesionInvalida o SinVerificar.

        No consulta si la sesión se revocó, porque eso pide una clave de servicio:
        un token sigue sirviendo hasta que vence, una hora como máximo.
        """
        if not token or len(token) > MAX_TOKEN:
            raise SesionInvalida
        app = self._conectar()
        from firebase_admin import auth

        try:
            return auth.verify_id_token(token, app, clock_skew_seconds=SEGUNDOS_DE_RELOJ)["uid"]
        except auth.CertificateFetchError as exc:
            raise SinVerificar from exc
        except (auth.InvalidIdTokenError, ValueError, RecursionError) as exc:  # un JSON muy anidado
            raise SesionInvalida from exc


def token_de(cabecera: str | None) -> str | None:
    """Token de una cabecera Authorization; None si no hay, "" si no tiene la forma esperada."""
    if cabecera is None:
        return None
    esquema, _, token = cabecera.partition(" ")
    return token.strip() if esquema.lower() == "bearer" else ""
