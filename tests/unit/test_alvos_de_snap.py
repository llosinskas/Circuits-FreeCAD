"""Alvos do snap da inserção (services/alinhamento.py): o que entra e o que fica de fora."""
import importlib
import sys
import types
import unittest
from unittest import mock

import numpy as np

from tests.unit.test_observador_verticais import MODULOS

MODULO = "freecad.Circuits.services.alinhamento"


def ponto(x, y):
    return types.SimpleNamespace(Point=types.SimpleNamespace(x=x, y=y))


def linha(*pontas, nome="L", **mais):
    forma = types.SimpleNamespace(Edges=[types.SimpleNamespace(Vertexes=[ponto(*p) for p in pontas])])
    return types.SimpleNamespace(Name=nome, TypeId="Part::Feature", Shape=forma,
                                 ViewObject=types.SimpleNamespace(Visibility=True), **mais)


class TestAlvos(unittest.TestCase):
    def setUp(self):
        self.patch = mock.patch.dict(sys.modules, {n: mock.MagicMock() for n in MODULOS})
        self.patch.start()
        sys.modules.pop(MODULO, None)
        self.m = importlib.import_module(MODULO)

    def tearDown(self):
        sys.modules.pop(MODULO, None)
        self.patch.stop()

    def alvos(self, *objetos, **k):
        return self.m.alvos_de_snap(types.SimpleNamespace(Objects=objetos), **k)

    def test_a_forma_do_nivel_nao_conta_de_novo(self):
        nivel = linha((0, 0), (50, 0), nome="N", Group=[])
        self.assertEqual(self.alvos(nivel, linha((0, 0), (100, 0)))["segmentos"], [((0.0, 0.0), (100.0, 0.0))])

    def test_camadas_importadas_vao_inteiras_mesmo_depois_do_limite(self):
        self.m._linhas_da_camada = lambda obj: np.ones((3, 4))
        camada = linha((0, 0), (1, 0), nome="C", camada="PAREDES")
        lido = self.alvos(linha((0, 0), (100, 0)), linha((0, 9), (100, 9)), camada, limite_arestas=1)
        self.assertEqual((len(lido["segmentos"]), len(lido["linhas"])), (1, 3))
        self.assertIsNone(self.alvos()["linhas"])


if __name__ == "__main__":
    unittest.main()
