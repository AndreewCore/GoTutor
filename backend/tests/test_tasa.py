"""Límite de peticiones por cliente (tasa.py), con un reloj falso."""

import unittest
from unittest import mock

import tasa
from tasa import LimiteDeTasa, clave_de_ip


class PruebasLimite(unittest.TestCase):
    def setUp(self):
        """Reloj que solo avanza cuando la prueba lo pide."""
        self.ahora = 0.0
        self.limite = LimiteDeTasa(3, reloj=lambda: self.ahora)

    def test_valores_limite(self):
        self.assertEqual([self.limite.espera("a") for _ in range(3)], [0, 0, 0])
        self.assertAlmostEqual(self.limite.espera("a"), 20)

    def test_limite_invalido(self):
        """Un límite de 0 se nota al arrancar, no en cada petición."""
        for valor in (0, -1):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                LimiteDeTasa(valor)

    def test_se_recarga_con_el_tiempo(self):
        for _ in range(3):
            self.limite.espera("a")
        self.ahora = 19.9
        self.assertGreater(self.limite.espera("a"), 0)
        self.ahora = 20.1
        self.assertEqual(self.limite.espera("a"), 0)
        self.assertGreater(self.limite.espera("a"), 0)

    def test_no_acumula_mas_del_maximo(self):
        self.limite.espera("a")
        self.ahora = 3600
        self.assertEqual([self.limite.espera("a") == 0 for _ in range(4)], [True] * 3 + [False])

    def test_memoria_acotada(self):
        """Muchas IP distintas no hacen crecer el registro sin fin; sale la menos reciente."""
        with mock.patch.object(tasa, "MAX_CLIENTES", 2):
            for clave in ("a", "b", "a", "c"):
                self.limite.espera(clave)
        self.assertEqual(list(self.limite._cubos), ["a", "c"])


class PruebasClave(unittest.TestCase):
    def test_claves(self):
        for ip, esperada in (("1.2.3.4", "1.2.3.4"), ("::ffff:1.2.3.4", "1.2.3.4"),
                             ("2001:db8:1:2:3::4", "2001:db8:1:2::/64"), ("fe80::1%eth0", "fe80::/64"),
                             (None, "desconocida"), ("x", "desconocida")):
            with self.subTest(ip=ip):
                self.assertEqual(clave_de_ip(ip), esperada)


if __name__ == "__main__":
    unittest.main()
