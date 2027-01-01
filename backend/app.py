"""Servidor Flask de GoTutor: expone el analizador y sirve el frontend compilado.

Local:     python app.py   (el frontend de Vite redirige /api a este puerto)
Publicado: cualquier servidor WSGI con `app:app`

Variables de entorno:
  PORT                         puerto de `python app.py` (8000)
  GOTUTOR_LOGS                 "1" escribe backend/logs/. Solo `python app.py` lo activa
                               por su cuenta: en la web guardaría el código de otras personas
  GOTUTOR_PROXIES              cuántos proxies de confianza hay delante (0)
  GOTUTOR_ANALISIS_POR_MINUTO  análisis por minuto y por IP (60)
  GOTUTOR_ANALISIS_POR_CUENTA  análisis por minuto y por cuenta, además del límite por IP (60)
  GOTUTOR_FIREBASE_PROYECTO    id del proyecto de Firebase. Permite en las cabeceras lo que
                               necesita el inicio de sesión y verifica los tokens; vacío, solo
                               hay modo invitado
"""

from __future__ import annotations

import math
import os
import re
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

import aislamiento
from identidad import SesionInvalida, SinVerificar, Verificador, token_de
from tasa import LimiteDeTasa, clave_de_ip

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
MAX_CODIGO = 100_000  # caracteres; un programa de práctica nunca se acerca a esto
MAX_CUERPO = 1_000_000  # bytes; holgado para MAX_CODIGO con caracteres escapados


def cabeceras(proyecto: str) -> dict[str, str]:
    """Cabeceras de seguridad; con un proyecto de Firebase, solo agregan lo que usa su SDK."""
    guiones, conexiones, marcos, ventanas = "", "", "'none'", "same-origin"
    if proyecto:
        guiones = " https://apis.google.com"
        conexiones = "".join(f" https://{api}.googleapis.com" for api in ("identitytoolkit", "securetoken", "firestore"))
        marcos = f"https://{proyecto}.firebaseapp.com"
        # Con same-origin, la página pierde el contacto con la ventana de Google que abre.
        ventanas = "same-origin-allow-popups"
    return {
        # Sin 'unsafe-inline': si algún día se cuela HTML del alumno en la página, no se ejecuta.
        "Content-Security-Policy": "; ".join([
            "default-src 'none'",
            f"script-src 'self'{guiones}",
            "style-src 'self' https://fonts.googleapis.com",
            "font-src https://fonts.gstatic.com",
            "img-src 'self'",
            f"connect-src 'self'{conexiones}",
            f"frame-src {marcos}",
            "base-uri 'none'",
            "form-action 'none'",
            "frame-ancestors 'none'",
        ]),
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cross-Origin-Opener-Policy": ventanas,
    }


def proyecto_de_firebase(valor: str) -> str:
    """Valida el id del proyecto: termina dentro de la CSP, donde un ';' agregaría directivas."""
    if valor and not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", valor):
        raise ValueError("GOTUTOR_FIREBASE_PROYECTO no es un id de proyecto de Firebase válido.")
    return valor


PROYECTO = proyecto_de_firebase(os.environ.get("GOTUTOR_FIREBASE_PROYECTO", ""))
CABECERAS = cabeceras(PROYECTO)

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = MAX_CUERPO
app.config["LOGS"] = os.environ.get("GOTUTOR_LOGS") == "1"

# X-Forwarded-For lo puede inventar cualquiera: solo se cree si se declara el proxy.
if _proxies := int(os.environ.get("GOTUTOR_PROXIES", 0)):
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=_proxies)

limite = LimiteDeTasa(int(os.environ.get("GOTUTOR_ANALISIS_POR_MINUTO", 60)))
limite_cuenta = LimiteDeTasa(int(os.environ.get("GOTUTOR_ANALISIS_POR_CUENTA", 60)))
verificador = Verificador(PROYECTO) if PROYECTO else None


@app.after_request
def poner_cabeceras(respuesta):
    """Agrega las cabeceras de seguridad, y evita que se guarden respuestas de la API."""
    respuesta.headers.update(CABECERAS)
    if request.path.startswith("/api/"):
        respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


@app.errorhandler(413)
def cuerpo_demasiado_grande(_error):
    """Mismo aviso que un código largo, cuando ni siquiera se lee el cuerpo."""
    return jsonify(error="El archivo es demasiado grande para analizarlo."), 413


def _reintentar(mensaje: str, estado: int, segundos: float):
    """Respuesta de error que indica cuándo volver a intentarlo."""
    respuesta = jsonify(error=mensaje)
    respuesta.headers["Retry-After"] = str(math.ceil(segundos))
    return respuesta, estado


def cuenta_actual() -> str | None:
    """Uid de la cuenta que hace la petición, o None si es un invitado. Lanza SesionInvalida."""
    token = token_de(request.headers.get("Authorization")) if verificador else None
    if token is None:
        return None
    try:
        return verificador.uid(token)
    except SinVerificar:
        # Analizar no exige una cuenta: sin las claves de Google sigue valiendo el límite por IP.
        app.logger.warning("No se pudieron descargar las claves de Google para verificar la sesión.")
        return None


@app.errorhandler(SesionInvalida)
def sesion_invalida(_error):
    """Un token que no sirve se rechaza; tratarlo como invitado ocultaría el problema."""
    respuesta = jsonify(error="Tu sesión venció. Vuelve a iniciar sesión.")
    respuesta.headers["WWW-Authenticate"] = "Bearer"
    return respuesta, 401


@app.get("/api/salud")
def salud():
    """Confirma que la API está viva (la usa el frontend para avisar si no hay servidor)."""
    return jsonify(ok=True)


@app.post("/api/analizar")
def analizar():
    """Recibe {codigo, archivo} y devuelve el resultado de las tres fases."""
    cliente = clave_de_ip(request.remote_addr)
    espera = limite.espera(cliente)
    # El límite por IP va primero: también frena a quien manda tokens inventados.
    if not espera and (uid := cuenta_actual()):
        # Los cupos simultáneos pasan a contarse por cuenta: en un aula, muchas comparten la IP.
        cliente = f"cuenta:{uid}"
        espera = limite_cuenta.espera(cliente)
    if espera:
        return _reintentar("Hiciste muchos análisis seguidos. Espera unos segundos e inténtalo de nuevo.",
                           429, espera)
    try:
        datos = request.get_json(silent=True)
    except RecursionError:  # un JSON con miles de listas anidadas
        datos = None
    # Un JSON válido que no es objeto ([1], "x", 5) no trae campos: es un 400, no un 500.
    if not isinstance(datos, dict):
        datos = {}
    codigo = datos.get("codigo")
    archivo = str(datos.get("archivo") or "main.go")[:120]
    if not isinstance(codigo, str):
        return jsonify(error="Falta el campo 'codigo' (texto)."), 400
    if len(codigo) > MAX_CODIGO:
        return jsonify(error="El archivo es demasiado grande para analizarlo."), 413
    # Los editores de Windows guardan CRLF; el \r antes del salto no cambia
    # nada en Go. Un \r suelto se deja: Go lo toma como espacio en blanco.
    codigo = codigo.replace("\r\n", "\n")
    try:
        resultado = aislamiento.analizar(codigo, archivo, app.config["LOGS"], cliente)
    except aislamiento.AnalisisInterrumpido as exc:
        return jsonify(error=str(exc)), 422
    except aislamiento.ServidorOcupado:
        return _reintentar("El servidor está ocupado. Inténtalo de nuevo en unos segundos.", 503, 5)
    return Response(resultado, mimetype="application/json")


@app.get("/", defaults={"ruta": ""})
@app.get("/<path:ruta>")
def frontend(ruta: str):
    """Sirve el build de Vite (pnpm build) para tener todo en un solo proceso."""
    if not DIST.exists():
        return "Frontend sin compilar. En desarrollo usa: cd frontend && pnpm dev", 404
    if ruta and (DIST / ruta).is_file():
        return send_from_directory(DIST, ruta)
    return send_from_directory(DIST, "index.html")


if __name__ == "__main__":
    from waitress import serve

    app.config["LOGS"] = os.environ.get("GOTUTOR_LOGS", "1") == "1"
    puerto = int(os.environ.get("PORT", 8000))
    print(f"GoTutor en http://127.0.0.1:{puerto}")
    # Más hilos que análisis en curso y en cola, para que /api/salud y el frontend respondan siempre.
    serve(app, host="127.0.0.1", port=puerto, threads=aislamiento.SIMULTANEOS + aislamiento.MAX_EN_COLA + 4,
          max_request_body_size=MAX_CUERPO)
