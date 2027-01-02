"""Los módulos del curso, en orden."""

from . import (
    m01_tokens, m02_literales, m03_punto_y_coma, m04_declaraciones, m05_expresiones, m06_control,
    m07_funciones, m08_tipos, m09_colecciones, m10_structs, m11_genericos, m12_concurrencia,
)

MODULOS = tuple(m.MODULO for m in (
    m01_tokens, m02_literales, m03_punto_y_coma, m04_declaraciones, m05_expresiones, m06_control,
    m07_funciones, m08_tipos, m09_colecciones, m10_structs, m11_genericos, m12_concurrencia,
))
