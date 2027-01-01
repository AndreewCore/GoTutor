"""Verificación del token de sesión (identidad.py) con la biblioteca real y una clave de prueba."""

import base64
import datetime
import json
import os
import time
import unittest
from unittest import mock

import google.auth.exceptions
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from google.auth import crypt, jwt
from google.oauth2 import id_token

from identidad import MAX_TOKEN, SesionInvalida, SinVerificar, Verificador, token_de

PROYECTO = "gotutor-prueba"


def _clave():
    """Par de prueba: firmante y certificado público, como los que publica Google."""
    clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nombre = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "prueba")])
    ahora = datetime.datetime.now(datetime.timezone.utc)
    dia = datetime.timedelta(days=1)
    certificado = (x509.CertificateBuilder().subject_name(nombre).issuer_name(nombre).public_key(clave.public_key())
                   .serial_number(1).not_valid_before(ahora - dia).not_valid_after(ahora + dia)
                   .sign(clave, hashes.SHA256()))
    pem = clave.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption())
    return crypt.RSASigner.from_string(pem, "k1"), certificado.public_bytes(serialization.Encoding.PEM).decode()


def _sin_firma(cabecera, datos):
    """JWT con la firma vacía."""
    partes = (base64.urlsafe_b64encode(json.dumps(p).encode()).decode().rstrip("=") for p in (cabecera, datos))
    return ".".join([*partes, ""])


class PruebasVerificador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Generar claves tarda: se comparten."""
        cls.firmante, cls.certificado = _clave()
        cls.otro_firmante, _ = _clave()

    def setUp(self):
        """Google "publica" el certificado de prueba, y el emulador está apagado."""
        self.claves = mock.patch.object(id_token, "_fetch_certs", return_value={"k1": self.certificado})
        self.fetch = self.claves.start()
        self.addCleanup(self.claves.stop)
        entorno = mock.patch.dict(os.environ)
        entorno.start()
        self.addCleanup(entorno.stop)
        os.environ.pop("FIREBASE_AUTH_EMULATOR_HOST", None)
        self.verificador = Verificador(PROYECTO)

    def datos(self, **cambios):
        """Contenido de un token válido, con los cambios dados."""
        ahora = int(time.time())
        return {"aud": PROYECTO, "iss": f"https://securetoken.google.com/{PROYECTO}", "sub": "ana",
                "iat": ahora - 60, "exp": ahora + 3600, **cambios}

    def token(self, firmante=None, **cambios):
        """Token firmado."""
        return jwt.encode(firmante or self.firmante, self.datos(**cambios)).decode()

    def test_token_valido(self):
        self.assertEqual(self.verificador.uid(self.token()), "ana")

    def test_valores_limite_del_vencimiento(self):
        """Se toleran 10 segundos de diferencia de reloj."""
        ahora = int(time.time())
        self.assertEqual(self.verificador.uid(self.token(iat=ahora - 3600, exp=ahora - 5)), "ana")
        with self.assertRaises(SesionInvalida):
            self.verificador.uid(self.token(iat=ahora - 3600, exp=ahora - 15))

    def test_tokens_rechazados(self):
        cabecera, cuerpo, firma = self.token().split(".")
        otro = base64.urlsafe_b64encode(json.dumps(self.datos(sub="beto")).encode()).decode().rstrip("=")
        casos = {
            "vacío": "", "texto": "x", "tres partes sin sentido": "a.b.c", "no ASCII": "ñ.ñ.ñ",
            "otro proyecto": self.token(aud="otro"),
            "otro emisor": self.token(iss="https://securetoken.google.com/otro"),
            "sin cuenta": self.token(sub=""), "cuenta que no es texto": self.token(sub=5),
            "del futuro": self.token(iat=int(time.time()) + 600),
            "otra clave": self.token(firmante=self.otro_firmante),
            "contenido cambiado": f"{cabecera}.{otro}.{firma}",
            "sin firma": _sin_firma({"alg": "none", "kid": "k1"}, self.datos()),
            "RS256 con firma vacía": _sin_firma({"alg": "RS256", "kid": "k1"}, self.datos()),
            "contenido que no es objeto": _sin_firma({"alg": "RS256", "kid": "k1"}, [1]),
            "cabecera que no es objeto": _sin_firma([1], self.datos()),
            "JSON muy anidado": ".".join([base64.urlsafe_b64encode(b"[" * 2900).decode()] * 2 + ["x"]),
            "enorme": "a" * (MAX_TOKEN + 1),
        }
        for nombre, token in casos.items():
            with self.subTest(nombre), self.assertRaises(SesionInvalida):
                self.verificador.uid(token)

    def test_sin_conexion_con_google(self):
        """No poder comprobarlo no es lo mismo que un token inválido."""
        self.fetch.side_effect = google.auth.exceptions.TransportError("sin red")
        with self.assertRaises(SinVerificar):
            self.verificador.uid(self.token())

    def test_emulador_solo_con_proyecto_demo(self):
        """El emulador acepta tokens sin firma: nunca con un proyecto real."""
        os.environ["FIREBASE_AUTH_EMULATOR_HOST"] = "127.0.0.1:9099"
        with self.assertRaises(ValueError):
            Verificador(PROYECTO)
        Verificador("demo-gotutor")


class PruebasCabecera(unittest.TestCase):
    def test_token_de(self):
        for cabecera, esperado in ((None, None), ("Bearer abc", "abc"), ("bearer  abc ", "abc"),
                                   ("", ""), ("Bearer", ""), ("Basic abc", "")):
            with self.subTest(cabecera=cabecera):
                self.assertEqual(token_de(cabecera), esperado)


if __name__ == "__main__":
    unittest.main()
