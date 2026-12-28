"""La vista Documentación dice la verdad: sus citas, sus ejemplos y sus mensajes.

Se lee frontend/src/datos/especificacion.js (con Node). Cada ejemplo válido
pasa las tres fases; cada ejemplo con error se rechaza en la fase y con el
mensaje que muestra la página. Con Go instalado se comprueba además que cada
cita esté tal cual en la especificación, que no falte ninguna sección y que
el compilador acepte y rechace los mismos ejemplos.
"""

import html
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import servicio

DATOS_JS = Path(__file__).resolve().parents[2] / "frontend" / "src" / "datos" / "especificacion.js"

_LECTOR = """
const m = await import(process.argv[1]);
const ejemplos = m.CAPITULOS.flatMap(c => c.secciones).flatMap(s => s.puntos.flatMap((p, i) =>
  ['bien', 'mal'].filter(k => p[k]).map(k => ({id:`${s.id}-${i}-${k}`, valido:k === 'bien', codigo:m.programa(p, k), fase:p.fase, error:p.error}))));
console.log(JSON.stringify({espec:m.ESPEC, capitulos:m.CAPITULOS, ejemplos}));
"""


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
        salida = subprocess.run(["node", "--input-type=module", "-e", _LECTOR, DATOS_JS.as_uri()],
                                capture_output=True, text=True, check=True, timeout=30).stdout
        datos = json.loads(salida)
        cls.espec, cls.ejemplos = datos["espec"], datos["ejemplos"]
        cls.secciones = [s for c in datos["capitulos"] for s in c["secciones"]]

    def test_ejemplos_contra_el_analizador(self):
        self.assertGreater(len(self.ejemplos), 200)
        for ej in self.ejemplos:
            with self.subTest(ej["id"]):
                fases = servicio.analizar(ej["codigo"], "main.go", escribir_logs=False)["fases"]
                errores = [(f, e["mensaje"]) for f in servicio.FASES for e in fases[f]["errores"]]
                if ej["valido"]:
                    self.assertEqual(errores, [])
                else:
                    self.assertEqual(errores[:1], [(ej["fase"], ej["error"])])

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
        """Un paquete por ejemplo y un solo `go build` para todos: el compilador nombra los que fallan."""
        if not shutil.which("go"):
            self.skipTest("se necesita Go para comparar")
        version = subprocess.run(["go", "env", "GOVERSION"], capture_output=True, text=True).stdout.strip()
        if not version.startswith(self.espec["version"]):
            self.skipTest(f"Go instalado ({version}) no es {self.espec['version']}")
        with tempfile.TemporaryDirectory() as carpeta:
            Path(carpeta, "go.mod").write_text(f"module x\n\ngo {self.espec['version'][2:]}\n", encoding="utf-8")
            for i, ej in enumerate(self.ejemplos):
                Path(carpeta, f"e{i}").mkdir()
                Path(carpeta, f"e{i}", "main.go").write_text(ej["codigo"], encoding="utf-8")
            # Los que ni siquiera se pueden cargar (un comentario abierto, un import tardío) detendrían a los demás.
            lista = subprocess.run(["go", "list", "-e", "-buildvcs=false", "-f", "{{.Dir}} {{if .Error}}mal{{else}}bien{{end}}", "./..."],
                                   cwd=carpeta, capture_output=True, text=True).stdout.splitlines()
            estado = {Path(ruta).name: e for ruta, e in (linea.rsplit(" ", 1) for linea in lista)}
            compilables = [f"./{d}" for d, e in estado.items() if e == "bien"]
            r = subprocess.run(["go", "build", "-buildvcs=false", *compilables], cwd=carpeta, capture_output=True, text=True)
        self.assertEqual(len(estado), len(self.ejemplos))
        fallan = {int(d[1:]) for d, e in estado.items() if e == "mal"}
        fallan |= {int(i) for i in re.findall(r"^e(\d+)/main\.go:", r.stderr, re.M)}
        self.assertEqual({self.ejemplos[i]["id"] for i in fallan},
                         {ej["id"] for ej in self.ejemplos if not ej["valido"]}, r.stderr[:1500])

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
