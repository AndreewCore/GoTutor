"""Guarda en Firestore el progreso del curso, lo único que el servidor escribe de una cuenta.

Un documento por cuenta, usuarios/{uid}/curso/progreso = {retos: {id: fecha}, casos:
{id: fecha}}: los retos aprobados y los casos del catálogo analizados. El navegador lo
lee directamente, pero firestore.rules le prohíbe escribirlo.

Se usa la API REST y no el cliente de Firestore: leer la marca de eliminación y el
progreso, y abrir la transacción, caben en una sola petición, con un tiempo máximo.
"""

from __future__ import annotations

import json
import os
import random
import threading
import time

SEGUNDOS = 4  # por petición; el alumno espera la respuesta
INTENTOS = 5  # si otra escritura se cruza con la transacción
# Lo mismo que espera firestore.rules (seElimina), y más de lo que vive un token.
SEGUNDOS_DE_ELIMINACION = 2 * 60 * 60
PERMISO = "https://www.googleapis.com/auth/datastore"


class SinGuardar(Exception):
    """No se pudo guardar el progreso. No lleva detalles de la cuenta."""


class CuentaEliminada(Exception):
    """La cuenta se está eliminando o ya se eliminó: no se escribe nada en ella."""


def _credencial(clave: str, proyecto: str):
    """Credencial de Google a partir del JSON de una cuenta de servicio.

    Es el único lugar que sabe de dónde sale el permiso: para usar la federación de
    identidades de Vercel, sin clave, basta con cambiar esta función.
    """
    from google.oauth2 import service_account

    try:
        datos = json.loads(clave)
        credencial = service_account.Credentials.from_service_account_info(datos, scopes=[PERMISO])
    except (ValueError, TypeError, AttributeError):
        # Sin encadenar la excepción original, que podría citar parte de la clave.
        raise ValueError("GOTUTOR_FIREBASE_CREDENCIAL no es la clave JSON de una cuenta de servicio.") from None
    if credencial.project_id != proyecto:
        raise ValueError("GOTUTOR_FIREBASE_CREDENCIAL es de un proyecto distinto de GOTUTOR_FIREBASE_PROYECTO.")
    return credencial


def abrir(proyecto: str) -> Progreso | None:
    """Progreso en la nube según las variables de entorno, o None si el servidor no puede guardarlo."""
    emulador = os.environ.get("FIRESTORE_EMULATOR_HOST")
    if emulador:
        if not proyecto.startswith("demo-"):
            raise ValueError("FIRESTORE_EMULATOR_HOST solo se puede usar con un proyecto demo-*.")
        return Progreso(proyecto, f"http://{emulador}", _sesion_de_emulador)
    clave = os.environ.get("GOTUTOR_FIREBASE_CREDENCIAL", "").strip()
    if not clave or not proyecto:
        return None
    credencial = _credencial(clave, proyecto)
    return Progreso(proyecto, "https://firestore.googleapis.com", lambda: _sesion_de_google(credencial))


def _sesion_de_emulador():
    """Sesión HTTP con el permiso de administrador del emulador."""
    import requests

    sesion = requests.Session()
    sesion.headers["Authorization"] = "Bearer owner"
    return sesion


def _sesion_de_google(credencial):
    """Sesión HTTP que pide y renueva sola el token de acceso de la cuenta de servicio."""
    from google.auth.transport.requests import AuthorizedSession

    return AuthorizedSession(credencial, refresh_timeout=SEGUNDOS)


class Progreso:
    """Escribe el progreso de las cuentas de un proyecto."""

    def __init__(self, proyecto: str, servidor: str, abrir_sesion):
        """`abrir_sesion` da un objeto con `post`, como requests.Session."""
        self._base = f"projects/{proyecto}/databases/(default)/documents"
        self._url = f"{servidor}/v1/{self._base}"
        self._abrir_sesion = abrir_sesion
        # Una sesión por hilo: requests no garantiza que se pueda compartir.
        self._local = threading.local()

    def aprobar(self, uid: str, reto: str) -> None:
        """Marca un reto como aprobado, con la fecha del servidor. Repetirlo conserva la primera.

        Lanza CuentaEliminada o SinGuardar.
        """
        self._marcar(uid, "retos", reto)

    def ver(self, uid: str, caso: str) -> None:
        """Marca un caso del catálogo como visto. Mismas reglas que aprobar()."""
        self._marcar(uid, "casos", caso)

    def _marcar(self, uid: str, campo: str, id_: str) -> None:
        """Agrega `id_` al mapa `campo` del progreso, si no estaba."""
        # El uid sale de un token verificado, pero termina en una ruta.
        if "/" in uid or uid in (".", ".."):
            raise SinGuardar("identificador no válido")
        cuenta = f"{self._base}/usuarios/{uid}"
        marca, progreso = f"{cuenta}/estado/eliminacion", f"{cuenta}/curso/progreso"
        anterior = None
        for intento in range(INTENTOS):
            if intento:
                # Dos a la vez volverían a chocar si repitieran al mismo ritmo.
                time.sleep(random.uniform(0.05, 0.3) * intento)
            opciones = {"retryTransaction": anterior} if anterior else {}
            # En la misma transacción: si la cuenta empieza a eliminarse mientras tanto, no se escribe.
            partes = self._pedir("batchGet", {"documents": [marca, progreso], "newTransaction": {"readWrite": opciones}})
            if partes is None:
                continue
            anterior = next((p["transaction"] for p in partes if p.get("transaction")), None)
            if not anterior:
                raise SinGuardar("respuesta sin transacción")
            docs = {p["found"]["name"]: p["found"] for p in partes if "found" in p}
            eliminada = marca in docs and _vigente(docs[marca])
            hechos = docs.get(progreso, {}).get("fields", {}).get(campo, {}).get("mapValue", {}).get("fields", {})
            escribir = not eliminada and id_ not in hechos
            # Sin escrituras también hay que terminarla: dejarla abierta bloquearía esos documentos.
            escrituras = [{"transform": {"document": progreso, "fieldTransforms": [
                {"fieldPath": f"{campo}.`{id_}`", "setToServerValue": "REQUEST_TIME"}]}}] if escribir else []
            if self._pedir("commit", {"transaction": anterior, "writes": escrituras}) is not None:
                if eliminada:
                    raise CuentaEliminada
                return
        raise SinGuardar("conflicto")

    def _pedir(self, metodo: str, cuerpo: dict):
        """Llama a un método de Firestore. Da None si hay que repetir la transacción."""
        from google.auth.exceptions import GoogleAuthError
        from requests import RequestException

        if not hasattr(self._local, "sesion"):
            self._local.sesion = self._abrir_sesion()
        try:
            r = self._local.sesion.post(f"{self._url}:{metodo}", json=cuerpo, timeout=SEGUNDOS)
            if r.status_code == 409:
                return None
            if r.status_code != 200:
                raise SinGuardar(f"Firestore respondió {r.status_code}")
            return r.json()
        except (RequestException, GoogleAuthError, ValueError) as exc:
            # Solo el tipo: el texto puede traer la ruta, con el identificador de la cuenta.
            raise SinGuardar(type(exc).__name__) from None


def _vigente(marca: dict) -> bool:
    """Dice si la marca de eliminación todavía cuenta. Una ilegible se toma como vigente.

    No se mira si la cuenta se reabrió: eso lo escribe el navegador, y podría hacerlo con
    el token de una cuenta que ya no existe.
    """
    from google.api_core.datetime_helpers import from_rfc3339

    try:
        desde = from_rfc3339(marca["fields"]["desde"]["timestampValue"]).timestamp()
    except (KeyError, ValueError):
        return True
    return time.time() < desde + SEGUNDOS_DE_ELIMINACION
