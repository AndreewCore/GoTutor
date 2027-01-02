"""La vista Documentación dice la verdad: sus citas, sus ejemplos y sus mensajes.

Se lee frontend/src/datos/especificacion.js (con Node). Cada ejemplo válido
pasa las tres fases; los que tienen error son casos del catálogo, que revisa
test_catalogo.py, y aquí se comprueba que estén enlazados a su sección. Con Go
instalado se comprueba además que cada
cita esté tal cual en la especificación, que no falte ninguna sección y que
el compilador acepte los ejemplos válidos.
"""

import html
import json
import re
import shutil
import subprocess
import unittest
from functools import lru_cache
from pathlib import Path

import servicio

from .compilador import VERSION, rechazados
from .test_catalogo import CASOS

DATOS_JS = Path(__file__).resolve().parents[2] / "frontend" / "src" / "datos" / "especificacion.js"

_LECTOR = """
const m = await import(process.argv[1]);
const c = await import(new URL('catalogo.js', process.argv[1]));
const puntos = m.CAPITULOS.flatMap(c => c.secciones).flatMap(s => s.puntos.map((p, i) => ({...p, id:`${s.id}-${i}`, seccion:s.id})));
const ejemplos = puntos.filter(p => p.bien).map(p => ({id:p.id, codigo:m.programa(p)}));
const casos = puntos.filter(p => p.caso).map(p => ({seccion:p.seccion, caso:c.buscarCaso(p.caso)}));
console.log(JSON.stringify({espec:m.ESPEC, capitulos:m.CAPITULOS, ejemplos, casos}));
"""


@lru_cache(maxsize=1)
def leer_datos() -> dict:
    """Contenido de especificacion.js; también lo usa test_curso.py."""
    salida = subprocess.run(["node", "--input-type=module", "-e", _LECTOR, DATOS_JS.as_uri()],
                            capture_output=True, text=True, check=True, timeout=30).stdout
    return json.loads(salida)


def _texto(trozo: str) -> str:
    """HTML de la especificación como texto plano con los espacios unificados."""
    sin_etiquetas = re.sub(r"<[^>]+>", "", re.sub(r"<!--.*?-->", "", trozo, flags=re.S))
    return re.sub(r"\s+", " ", html.unescape(sin_etiquetas)).strip()


def _especificacion() -> tuple[str, dict[str, str]] | None:
    """(encabezado, texto de cada sección por id) del go_spec.html instalado, o None si no está."""
    if not shutil.which("go"):
        return None
    raiz = subprocess.run(["go", "env", "GOROOT"], capture_output=True, text=True).stdout.strip()
    archivo = Path(raiz) / "doc" / "go_spec.html"
    if not archivo.is_file():
        return None
    inicio, *trozos = re.split(r'(?=<h[2-4] id=")', archivo.read_text(encoding="utf-8"))
    return inicio, {re.match(r'<h[2-4] id="([^"]+)"', t)[1]: _texto(t) for t in trozos}


@unittest.skipUnless(shutil.which("node"), "se necesita Node para leer especificacion.js")
class PruebasDocumentacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        datos = leer_datos()
        cls.espec, cls.ejemplos, cls.casos = datos["espec"], datos["ejemplos"], datos["casos"]
        cls.secciones = [s for c in datos["capitulos"] for s in c["secciones"]]

    def test_ejemplos_contra_el_analizador(self):
        self.assertGreater(len(self.ejemplos), 100)
        for ej in self.ejemplos:
            with self.subTest(ej["id"]):
                fases = servicio.analizar(ej["codigo"], "main.go", escribir_logs=False)["fases"]
                self.assertEqual([e["mensaje"] for f in fases.values() for e in f["errores"]], [])

    def test_casos_en_su_seccion(self):
        """La página muestra un solo mensaje por caso: tiene que ser el primero que ve quien lo analiza."""
        self.assertGreater(len(self.casos), 100)
        ids = {s["id"] for s in self.secciones}
        for c in CASOS:
            self.assertIn(c["seccion"], ids, c["id"])
        for enlace in self.casos:
            caso = enlace["caso"]
            with self.subTest(caso["id"]):
                self.assertEqual(caso["seccion"], enlace["seccion"])
                fases = servicio.analizar(caso["codigo"], "main.go", escribir_logs=False)["fases"]
                self.assertEqual(fases[caso["fase"]]["errores"][0]["mensaje"], caso["mensaje"])

    def test_citas_textuales_y_secciones_completas(self):
        oficial = _especificacion()
        if oficial is None:
            self.skipTest("no está instalada la especificación de Go")
        inicio, textos = oficial
        if self.espec["version"] not in inicio:
            self.skipTest(f"la especificación instalada no es la de {self.espec['version']}")
        for s in self.secciones:
            for p in s["puntos"]:
                if "cita" in p:
                    with self.subTest(s["id"], cita=p["cita"]):
                        self.assertIn(p["cita"], textos[p.get("de", s["id"])])
        cuerpo = list(textos)[:list(textos).index("Appendix")]
        self.assertEqual({s["id"] for s in self.secciones}, set(cuerpo) - {"Introduction"})

    def test_ejemplos_contra_el_compilador(self):
        self.assertEqual(self.espec["version"], VERSION)
        self.assertEqual(rechazados({ej["id"]: ej["codigo"] for ej in self.ejemplos}), set())

    def test_criba_de_primos_de_la_especificacion(self):
        """El programa de §An example package, leído del documento oficial."""
        oficial = shutil.which("go") and subprocess.run(["go", "env", "GOROOT"], capture_output=True, text=True).stdout.strip()
        archivo = Path(oficial or "/", "doc", "go_spec.html")
        if not archivo.is_file():
            self.skipTest("no está instalada la especificación de Go")
        seccion = archivo.read_text(encoding="utf-8").split('id="An_example_package"', 1)[1]
        codigo = html.unescape(re.search(r"<pre>(.*?)</pre>", seccion, re.S)[1])
        fases = servicio.analizar(codigo, "main.go", escribir_logs=False)["fases"]
        self.assertEqual([e for f in fases.values() for e in f["errores"]], [])


if __name__ == "__main__":
    unittest.main()
