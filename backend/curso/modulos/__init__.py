"""Los módulos del curso, en orden."""

from . import m01_tokens, m02_literales, m03_punto_y_coma, m04_declaraciones

MODULOS = tuple(m.MODULO for m in (m01_tokens, m02_literales, m03_punto_y_coma, m04_declaraciones))
