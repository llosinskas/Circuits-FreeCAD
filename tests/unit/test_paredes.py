"""Paredes por sketch: o que conta como Sketch de paredes (services/paredes.py)."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)

MODULOS = ("freecad.Circuits.services.paredes", "freecad.Circuits.services.pavimentos")


def _sketch(**props):
    return types.SimpleNamespace(TypeId="Sketcher::SketchObject", **props)


class TestParedes(unittest.TestCase):
    def setUp(self):
        self.patch = mock.patch.dict(sys.modules, {"FreeCAD": mock.MagicMock(), "Arch": mock.MagicMock()})
        self.patch.start()
        for nome in MODULOS:
            sys.modules.pop(nome, None)
        self.m = importlib.import_module("freecad.Circuits.services.paredes")

    def tearDown(self):
        for nome in MODULOS:
            sys.modules.pop(nome, None)
        self.patch.stop()

    def test_sketch_da_selecao(self):
        sketch = _sketch()
        parede = types.SimpleNamespace(TypeId="Part::FeaturePython", Base=sketch, Align="Center", Width=150)
        self.assertIs(self.m.sketch_da_selecao([sketch]), sketch)
        self.assertIs(self.m.sketch_da_selecao([parede]), sketch)
        self.assertIsNone(self.m.sketch_da_selecao([_sketch(tipo="tomada"), _sketch(fiacao_de="Ponto")]))
        self.assertIsNone(self.m.sketch_da_selecao([]))

    def test_paredes_do_sketch(self):
        sketch = _sketch()
        parede = types.SimpleNamespace(Base=sketch, Align="Center", Width=150)
        sketch.Document = types.SimpleNamespace(Objects=[sketch, parede, types.SimpleNamespace(Base=sketch)])
        self.assertEqual(self.m.paredes_do_sketch(sketch), [parede])

    def test_so_linhas_de_construcao_nao_vira_parede(self):
        sketch = _sketch(GeometryCount=2, getConstruction=lambda i: True)
        self.assertFalse(self.m.tem_linhas(sketch))
        with self.assertRaises(ValueError):
            self.m.criar_paredes(None, sketch, None, 150, 3000)
        sketch.getConstruction = lambda i: i == 0
        self.assertTrue(self.m.tem_linhas(sketch))


if __name__ == "__main__":
    unittest.main()
