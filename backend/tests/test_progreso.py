"""El progreso del curso: quién lo guarda, con qué credencial y qué pasa si no se puede.

El recorrido real contra los emuladores está en frontend/pruebas/nube/curso.test.js.
"""

import datetime
import json
import os
import unittest
from unittest import mock

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

import aislamiento
import app as modulo_app
import curso
import progreso
from app import app, limite, limite_cuenta
from identidad import SinVerificar

PROYECTO = "gotutor-prueba"
RETO = curso.RETOS["declaraciones-saldo"]
CUENTA = f"projects/{PROYECTO}/databases/(default)/documents/usuarios/ana"


def clave_json(**cambios) -> str:
    """Clave de una cuenta de servicio inventada."""
    privada = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    return json.dumps({"type": "service_account", "project_id": PROYECTO, "private_key": privada, "private_key_id": "k1",
                       "client_email": f"gotutor@{PROYECTO}.iam.gserviceaccount.com",
                       "token_uri": "https://oauth2.googleapis.com/token", **cambios})


class Firestore:
    """Sesión HTTP falsa: da las respuestas en orden y guarda lo que se le pide."""

    def __init__(self, *respuestas):
        """Cada respuesta es (estado, cuerpo) o una excepción."""
        self.respuestas = list(respuestas)
        self.pedidos = []

    def post(self, url, json, timeout):
        """Responde como requests.Session.post."""
        self.pedidos.append((url.rsplit(":", 1)[1], json, timeout))
        siguiente = self.respuestas.pop(0)
        if isinstance(siguiente, Exception):
            raise siguiente
        r = mock.Mock(status_code=siguiente[0])
        r.json.return_value = siguiente[1]
        return r

    def escrituras(self):
        """Lo que se escribió en el último commit."""
        metodo, cuerpo, _ = self.pedidos[-1]
        assert metodo == "commit"
        return cuerpo["writes"]


def lectura(*docs, transaccion="t1"):
    """Respuesta de batchGet con los documentos dados como (ruta, campos)."""
    return 200, [{"transaction": transaccion}, *({"found": {"name": f"{CUENTA}/{ruta}", "fields": campos}} for ruta, campos in docs)]


def marca(horas: float):
    """Marca de eliminación puesta hace `horas`."""
    desde = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=horas)
    return "estado/eliminacion", {"desde": {"timestampValue": desde.strftime("%Y-%m-%dT%H:%M:%S.%fZ")}}


COMMIT = (200, {})
CONFLICTO = (409, {})


class PruebasEscritura(unittest.TestCase):
    def aprobar(self, *respuestas, uid="ana"):
        """Aprueba un reto contra un Firestore falso, y lo devuelve."""
        falso = Firestore(*respuestas)
        self.falso = falso
        progreso.Progreso(PROYECTO, "http://x", lambda: falso).aprobar(uid, RETO.id)
        return falso

    def test_reto_nuevo(self):
        falso = self.aprobar(lectura(), COMMIT)
        self.assertEqual(falso.escrituras(), [{"transform": {
            "document": f"{CUENTA}/curso/progreso",
            "fieldTransforms": [{"fieldPath": f"retos.`{RETO.id}`", "setToServerValue": "REQUEST_TIME"}]}}])
        self.assertEqual({t for *_, t in falso.pedidos}, {progreso.SEGUNDOS})

    def test_reto_repetido_no_escribe(self):
        """Ahorra cuota y conserva la primera fecha, pero cierra la transacción."""
        hecho = {"retos": {"mapValue": {"fields": {RETO.id: {"timestampValue": "2027-01-01T00:00:00Z"}}}}}
        self.assertEqual(self.aprobar(lectura(("curso/progreso", hecho)), COMMIT).escrituras(), [])

    def test_caso_visto(self):
        falso = Firestore(lectura(), COMMIT)
        progreso.Progreso(PROYECTO, "http://x", lambda: falso).ver("ana", "characters-1")
        self.assertEqual(falso.escrituras()[0]["transform"]["fieldTransforms"][0]["fieldPath"], "casos.`characters-1`")

    def test_cuenta_que_se_elimina(self):
        for horas in (0, 1, 1.99):
            with self.subTest(horas=horas), self.assertRaises(progreso.CuentaEliminada):
                self.aprobar(lectura(marca(horas)), COMMIT)
            self.assertEqual(self.falso.escrituras(), [])
        # Que el navegador diga que la cuenta se reabrió no cambia nada.
        ruta, campos = marca(1)
        with self.assertRaises(progreso.CuentaEliminada):
            self.aprobar(lectura((ruta, {**campos, "reabierta": {"booleanValue": True}})), COMMIT)
        # Una marca que no se entiende también protege.
        with self.assertRaises(progreso.CuentaEliminada):
            self.aprobar(lectura(("estado/eliminacion", {})), COMMIT)

    def test_una_eliminacion_interrumpida_deja_de_contar(self):
        self.assertEqual(len(self.aprobar(lectura(marca(2.01)), COMMIT).escrituras()), 1)

    @mock.patch.object(progreso.time, "sleep")
    def test_conflicto_repite_la_transaccion(self, _espera):
        falso = self.aprobar(lectura(), CONFLICTO, lectura(transaccion="t2"), COMMIT)
        self.assertEqual(falso.pedidos[2][1]["newTransaction"], {"readWrite": {"retryTransaction": "t1"}})
        self.assertEqual(falso.pedidos[3][1]["transaction"], "t2")
        with self.assertRaises(progreso.SinGuardar):
            self.aprobar(*[lectura(), CONFLICTO] * progreso.INTENTOS)

    def test_los_fallos_no_cuentan_de_quien_son(self):
        for falla in ((429, {}), (403, {}), (500, {}), (200, []), (200, [{}]), requests.ConnectionError("…/usuarios/ana"), requests.Timeout("ana")):
            with self.subTest(falla=falla), self.assertRaises(progreso.SinGuardar) as e:
                self.aprobar(falla)
            self.assertNotIn("ana", str(e.exception))

    def test_un_uid_no_cambia_de_ruta(self):
        for uid in ("ana/curso/progreso/x/y", "..", "."):
            with self.subTest(uid), self.assertRaises(progreso.SinGuardar):
                self.aprobar(uid=uid)


class PruebasCredencial(unittest.TestCase):
    def abrir(self, proyecto=PROYECTO, **entorno):
        """Abre el progreso con esas variables de entorno y ninguna otra."""
        with mock.patch.dict(os.environ, entorno, clear=True):
            return progreso.abrir(proyecto)

    def test_sin_clave_no_se_guarda(self):
        self.assertIsNone(self.abrir())
        self.assertIsNone(self.abrir(GOTUTOR_FIREBASE_CREDENCIAL=" \n"))
        self.assertIsNone(self.abrir(proyecto="", GOTUTOR_FIREBASE_CREDENCIAL=clave_json()))

    def test_con_clave(self):
        self.assertIsNotNone(self.abrir(GOTUTOR_FIREBASE_CREDENCIAL=clave_json()))

    def test_una_clave_mala_avisa_sin_mostrarla(self):
        for clave in ("SECRETO", '"SECRETO"', '["SECRETO"]', '{"private_key": "SECRETO"}', clave_json(private_key="SECRETO"),
                      clave_json(project_id="otro-SECRETO")):
            with self.subTest(clave=clave[:40]), self.assertRaises(ValueError) as e:
                self.abrir(GOTUTOR_FIREBASE_CREDENCIAL=clave)
            self.assertNotIn("SECRETO", str(e.exception))
            self.assertIn("GOTUTOR_FIREBASE_CREDENCIAL", str(e.exception))

    def test_el_emulador_solo_con_un_proyecto_demo(self):
        with self.assertRaises(ValueError):
            self.abrir(FIRESTORE_EMULATOR_HOST="127.0.0.1:8080")
        self.assertIsNotNone(self.abrir(proyecto="demo-gotutor", FIRESTORE_EMULATOR_HOST="127.0.0.1:8080"))

    def test_el_proceso_que_analiza_no_recibe_la_clave(self):
        with mock.patch.dict(os.environ, GOTUTOR_FIREBASE_CREDENCIAL="SECRETO"):
            self.assertNotIn("SECRETO", json.dumps(aislamiento._entorno(False)))


class PruebasApi(unittest.TestCase):
    def setUp(self):
        limite.reiniciar()
        limite_cuenta.reiniciar()
        self.nube = mock.Mock()
        for objeto, nombre, valor in ((modulo_app, "verificador", mock.Mock()), (modulo_app, "nube", self.nube)):
            parche = mock.patch.object(objeto, nombre, valor)
            parche.start()
            self.addCleanup(parche.stop)
        modulo_app.verificador.uid.side_effect = lambda token: token

    def calificar(self, codigo, **cabeceras):
        """Envía un intento y devuelve la respuesta."""
        return app.test_client().post(f"/api/curso/retos/{RETO.id}", json={"codigo": codigo}, headers=cabeceras)

    def test_solo_se_guarda_lo_aprobado(self):
        r = self.calificar(RETO.inicial, Authorization="Bearer ana")
        self.assertEqual((r.json["aprobado"], r.json["progreso"]), (False, None))
        self.nube.aprobar.assert_not_called()
        r = self.calificar(RETO.solucion, Authorization="Bearer ana")
        self.assertEqual((r.json["aprobado"], r.json["progreso"]), (True, "guardado"))
        self.nube.aprobar.assert_called_once_with("ana", RETO.id)

    def test_la_peticion_no_puede_decir_que_aprobo(self):
        """El cuerpo solo aporta el código, y la cuenta sale del token."""
        r = app.test_client().post(f"/api/curso/retos/{RETO.id}", headers={"Authorization": "Bearer ana"},
                                   json={"codigo": RETO.inicial, "aprobado": True, "uid": "beto", "motivos": []})
        self.assertFalse(r.json["aprobado"])
        self.nube.aprobar.assert_not_called()

    def analizar(self, codigo, **cabeceras):
        """Analiza un programa y devuelve la respuesta."""
        return app.test_client().post("/api/analizar", json={"codigo": codigo}, headers=cabeceras)

    def test_caso_visto(self):
        for id_, caso in list(curso.CASOS.items())[:3]:
            for codigo in (caso["codigo"], caso["codigo"].replace("\n", "\r\n")):
                r = self.analizar(codigo, Authorization="Bearer ana")
                self.assertEqual((r.status_code, r.headers["X-GoTutor-Caso"]), (200, id_))
                self.nube.ver.assert_called_with("ana", id_)
        self.nube.aprobar.assert_not_called()

    def test_lo_que_no_cuenta_como_visto(self):
        caso = curso.CASOS["characters-1"]
        respuestas = [self.analizar(caso["codigo"]), *(self.analizar(c, Authorization="Bearer ana") for c in (
            "", caso["corregido"], caso["codigo"] + " ", caso["codigo"].replace("precio", "costo")))]
        self.nube.ver.assert_not_called()
        # Tampoco si el análisis no llegó a terminar.
        with mock.patch.object(aislamiento, "analizar", side_effect=aislamiento.AnalisisInterrumpido("x")):
            self.assertEqual(self.analizar(caso["codigo"], Authorization="Bearer ana").status_code, 422)
        self.nube.ver.assert_not_called()
        # Ni se anuncia si no se guardó; el análisis llega igual.
        self.nube.ver.side_effect = progreso.SinGuardar("x")
        respuestas.append(self.analizar(caso["codigo"], Authorization="Bearer ana"))
        for r in respuestas:
            self.assertEqual(r.status_code, 200)
            self.assertNotIn("X-GoTutor-Caso", r.headers)

    def test_invitado(self):
        self.assertEqual(self.calificar(RETO.solucion).json["progreso"], "invitado")
        self.nube.aprobar.assert_not_called()

    def test_se_califica_aunque_no_se_pueda_guardar(self):
        for falla, esperado in ((progreso.SinGuardar("x"), "fallo"), (progreso.CuentaEliminada(), "eliminada")):
            self.nube.aprobar.side_effect = falla
            r = self.calificar(RETO.solucion, Authorization="Bearer ana")
            self.assertEqual((r.status_code, r.json["aprobado"], r.json["progreso"]), (200, True, esperado))

    def test_sin_clave(self):
        with mock.patch.object(modulo_app, "nube", None):
            self.assertFalse(app.test_client().get("/api/curso").json["guarda"])
            for cabeceras in ({}, {"Authorization": "Bearer ana"}):
                self.assertEqual(self.calificar(RETO.solucion, **cabeceras).json["progreso"], "no_disponible")
        self.assertTrue(app.test_client().get("/api/curso").json["guarda"])

    def test_una_sesion_sin_verificar_no_pasa_por_invitado(self):
        modulo_app.verificador.uid.side_effect = SinVerificar
        self.assertEqual(self.calificar(RETO.solucion, Authorization="Bearer ana").json["progreso"], "fallo")


if __name__ == "__main__":
    unittest.main()
