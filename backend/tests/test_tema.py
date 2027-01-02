"""Los dos temas del frontend cumplen contraste AA (WCAG 2.2).

Se leen los tokens de frontend/src/estilos.css. Como ningún otro sitio puede
escribir colores fijos, basta con comprobar las combinaciones de tokens que
usa la interfaz: quien combine dos tokens de otra forma debe sumarlos aquí.
"""

import re
import unittest
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
CSS = (FRONTEND / "src" / "estilos.css").read_text(encoding="utf-8")
BLOQUES = {"claro": ":root{", "oscuro": ':root[data-tema="oscuro"]{'}

_COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\(")
_SINTAXIS = ["sx-kw", "sx-type", "sx-str", "sx-num", "sx-fn", "sx-id", "sx-op", "sx-cm"]

# Texto -> fondos sobre los que aparece. Mínimo 4.5:1.
TEXTO = {
    "ink": ["bg", "surface", "surface-2", "hl", "accent-soft", "sun-soft", "err-soft", "ok-soft"],
    "muted": ["bg", "surface", "surface-2", "hl", "accent-soft", "err-soft"],
    "accent": ["bg", "surface", "surface-2", "accent-soft"],
    "accent-dark": ["bg", "surface", "accent-soft", "sun-soft"],
    "accent-ink": ["accent", "accent-dark"],
    "err": ["bg", "surface", "surface-2", "err-soft", "hl", "select"],
    "err-ink": ["err"],
    "ok": ["bg", "surface", "ok-soft", "accent-soft"],
    "warn": ["sun-soft"],
    "sun-ink": ["sun"],
    "surface": ["ink"],
    **{token: ["surface", "surface-2", "hl", "select"] for token in _SINTAXIS},
}
# Bordes de campos y anillo de foco. Mínimo 3:1.
CONTROLES = {
    "field": ["bg", "surface", "surface-2"],
    "focus": ["bg", "surface", "surface-2", "accent-soft", "sun-soft", "err-soft"],
}


def _bloque(tema: str) -> str:
    """Declaraciones del bloque de tokens de un tema."""
    inicio = CSS.index(BLOQUES[tema]) + len(BLOQUES[tema])
    return CSS[inicio:CSS.index("}", inicio)]


def _tokens(tema: str) -> dict[str, str]:
    """Tokens de color de un tema: nombre -> hexadecimal."""
    return dict(re.findall(r"--([\w-]+):(#[0-9a-fA-F]+)", _bloque(tema)))


def _luminancia(color: str) -> float:
    """Luminancia relativa de un #rrggbb según WCAG."""
    canales = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canales)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a: str, b: str) -> float:
    """Razón de contraste entre dos colores opacos."""
    menor, mayor = sorted((_luminancia(a), _luminancia(b)))
    return (mayor + 0.05) / (menor + 0.05)


class TemaTest(unittest.TestCase):
    """Paletas clara y oscura."""

    def test_contraste_aa(self):
        """Cada combinación de texto o control con su fondo llega al mínimo en ambos temas."""
        for tema in BLOQUES:
            tokens = _tokens(tema)
            for pares, minimo in ((TEXTO, 4.5), (CONTROLES, 3)):
                for frente, fondos in pares.items():
                    for fondo in fondos:
                        with self.subTest(tema=tema, frente=frente, fondo=fondo):
                            self.assertGreaterEqual(contraste(tokens[frente], tokens[fondo]), minimo)

    def test_mismos_tokens(self):
        """Un color que solo exista en el claro se vería sin adaptar en el oscuro."""
        self.assertEqual(_tokens("claro").keys(), _tokens("oscuro").keys())

    def test_sin_colores_fijos(self):
        """Fuera de los tokens no hay colores escritos a mano, salvo el logo de Google."""
        css = CSS
        for tema in BLOQUES:
            css = css.replace(_bloque(tema), "")
        self.assertEqual(_COLOR.findall(css), [])
        for archivo in (FRONTEND / "src").rglob("*.js"):
            if "datos" in archivo.parts:  # programas de Go y textos, no estilos
                continue
            lineas = archivo.read_text(encoding="utf-8").splitlines()
            fijos = [n for n, linea in enumerate(lineas, 1)
                     if not linea.startswith("const GOOGLE") and re.search(r'(?:fill|stroke)="#|style=', linea)]
            self.assertEqual(fijos, [], archivo.name)

    def test_el_tema_se_aplica_antes_de_dibujar(self):
        """tema.js bloquea el dibujo: va en <head>, antes de los estilos y sin defer ni module."""
        cabeza = (FRONTEND / "index.html").read_text(encoding="utf-8").split("</head>")[0]
        self.assertIn('<script src="/tema.js"></script>', cabeza)
        self.assertLess(cabeza.index("/tema.js"), cabeza.index('rel="stylesheet"'))


if __name__ == "__main__":
    unittest.main()
