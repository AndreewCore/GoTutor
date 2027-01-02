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
  GOTUTOR_FIREBASE_CREDENCIAL  clave JSON de la cuenta de servicio que guarda el progreso del curso.
                               Es un secreto: nunca va en el repositorio. Vacía, los retos se
                               califican pero no se guardan
"""

from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path

from flask import Flask, Response, abort, jsonify, make_response, request, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

import aislamiento
import curso
import progreso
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
nube = progreso.abrir(PROYECTO)
# La clave de servicio es el único secreto que comparten todas las instancias del servidor.
pases = curso.Pases(os.environ.get("GOTUTOR_FIREBASE_CREDENCIAL", ""))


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


def _rechazar(mensaje: str, estado: int, segundos: float = 0):
    """Termina la petición con un error; `segundos` indica cuándo volver a intentarlo."""
    respuesta = make_response(jsonify(error=mensaje), estado)
    if segundos:
        respuesta.headers["Retry-After"] = str(math.ceil(segundos))
    abort(respuesta)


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


def _cliente() -> tuple[str, str | None]:
    """Aplica los límites de tasa. Devuelve la clave con la que se reparten los cupos y la cuenta, si hay."""
    cliente = clave_de_ip(request.remote_addr)
    espera = limite.espera(cliente)
    # El límite por IP va primero: también frena a quien manda tokens inventados.
    uid = None if espera else cuenta_actual()
    if uid:
        # Los cupos simultáneos pasan a contarse por cuenta: en un aula, muchas comparten la IP.
        cliente = f"cuenta:{uid}"
        espera = limite_cuenta.espera(cliente)
    if espera:
        _rechazar("Hiciste muchos análisis seguidos. Espera unos segundos e inténtalo de nuevo.", 429, espera)
    return cliente, uid


def _datos() -> dict:
    """Cuerpo JSON de la petición; vacío si no es un objeto."""
    try:
        datos = request.get_json(silent=True)
    except RecursionError:  # un JSON con miles de listas anidadas
        datos = None
    # Un JSON válido que no es objeto ([1], "x", 5) no trae campos: es un 400, no un 500.
    return datos if isinstance(datos, dict) else {}


def _analizar(datos: dict, archivo: str, escribir_logs: bool, cliente: str) -> bytes:
    """Analiza el campo `codigo` en un proceso aislado y devuelve el JSON del resultado."""
    codigo = datos.get("codigo")
    if not isinstance(codigo, str):
        _rechazar("Falta el campo 'codigo' (texto).", 400)
    if len(codigo) > MAX_CODIGO:
        _rechazar("El archivo es demasiado grande para analizarlo.", 413)
    # Los editores de Windows guardan CRLF; el \r antes del salto no cambia
    # nada en Go. Un \r suelto se deja: Go lo toma como espacio en blanco.
    codigo = codigo.replace("\r\n", "\n")
    try:
        return aislamiento.analizar(codigo, archivo, escribir_logs, cliente)
    except aislamiento.AnalisisInterrumpido as exc:
        _rechazar(str(exc), 422)
    except aislamiento.ServidorOcupado:
        _rechazar("El servidor está ocupado. Inténtalo de nuevo en unos segundos.", 503, 5)


@app.post("/api/analizar")
def analizar():
    """Recibe {codigo, archivo} y devuelve el resultado de las tres fases.

    Un caso del catálogo, analizado tal cual y con sesión, queda como visto en la cuenta.
    """
    cliente, uid = _cliente()
    datos = _datos()
    archivo = str(datos.get("archivo") or "main.go")[:120]
    respuesta = Response(_analizar(datos, archivo, app.config["LOGS"], cliente), mimetype="application/json")
    caso = uid and nube and curso.caso_de(datos["codigo"].replace("\r\n", "\n"))
    if caso and _guardar(uid, caso, "ver") == "guardado":
        # En una cabecera: el cuerpo llega ya armado del proceso que analiza.
        respuesta.headers["X-GoTutor-Caso"] = caso
    return respuesta


@app.get("/api/curso")
def ver_curso():
    """Módulos y retos del curso, sin soluciones, y si este servidor puede guardar el progreso."""
    return jsonify(modulos=curso.publico(), guarda=nube is not None)


def _guardar(uid: str | None, id_: str, accion: str) -> str:
    """Anota un reto (`aprobar`) o un caso (`ver`) y dice qué pasó: invitado, no_disponible, guardado, eliminada o fallo."""
    if nube is None:
        # Antes que lo demás: a un invitado no hay que pedirle una sesión que no serviría.
        return "no_disponible"
    if uid is None:
        # Una sesión que no se pudo verificar no es un invitado: el alumno espera que se guarde.
        return "fallo" if verificador and "Authorization" in request.headers else "invitado"
    try:
        getattr(nube, accion)(uid, id_)
    except progreso.CuentaEliminada:
        return "eliminada"
    except progreso.SinGuardar as exc:
        app.logger.warning("No se pudo guardar el progreso: %s", exc)
        return "fallo"
    return "guardado"


def _reto(id_reto: str) -> curso.Reto:
    """Reto por id; termina la petición con un 404 si no existe."""
    if id_reto not in curso.RETOS:
        _rechazar("Ese reto no existe.", 404)
    return curso.RETOS[id_reto]


@app.post("/api/curso/retos/<id_reto>")
def calificar(id_reto: str):
    """Recibe {codigo, pase} y dice si aprueba el reto, con los motivos y los errores de cada fase.

    Es el único lugar que marca un reto como aprobado. `progreso` dice si quedó guardado.
    Al aprobar llega también la solución de referencia, para compararla.
    """
    reto = _reto(id_reto)
    cliente, uid = _cliente()
    # Sin logs, ni siquiera en local: el código de un reto no se guarda en ningún sitio.
    try:
        datos = _datos()
        resultado = json.loads(_analizar(datos, "main.go", False, cliente))
    except RecursionError:  # el análisis admite más niveles que el lector de JSON
        _rechazar("El programa tiene demasiados niveles anidados para calificarlo.", 422)
    motivos = curso.calificar(reto, resultado)
    respuesta = {"aprobado": not motivos, "motivos": motivos, "fases": resultado["fases"], "progreso": None}
    if not motivos:
        return jsonify(respuesta | {"progreso": _guardar(uid, reto.id, "aprobar"), "solucion": reto.solucion})
    avance = pases.leer(reto, datos.get("pase"))
    intento = avance.intento or curso.es_intento(reto, datos["codigo"])
    return jsonify(respuesta | {"pase": pases.dar(reto, curso.Avance(avance.pistas, intento))})


@app.post("/api/curso/retos/<id_reto>/ayuda")
def ayudar(id_reto: str):
    """Recibe {pase} y da la pista que sigue o, al final, la solución, con el pase nuevo."""
    reto = _reto(id_reto)
    if espera := limite.espera(clave_de_ip(request.remote_addr)):
        _rechazar("Hiciste muchas peticiones seguidas. Espera unos segundos e inténtalo de nuevo.", 429, espera)
    try:
        ayuda, avance = curso.siguiente(reto, pases.leer(reto, _datos().get("pase")))
    except curso.FaltaIntento:
        _rechazar("Antes de ver la solución, comprueba al menos un intento tuyo.", 409)
    return jsonify(ayuda | {"pase": pases.dar(reto, avance)})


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
