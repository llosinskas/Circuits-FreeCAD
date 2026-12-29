"""Snap leve: o Draft recebe só as arestas que podem valer perto do cursor (core/snap.py, UI/snap_leve.py)."""
import importlib
import sys
import types
import unittest
from unittest import mock

import numpy as np

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import snap as regras


class TestRegras(unittest.TestCase):
    LINHAS = np.array([[0, 0, 0, 1000, 0, 0], [0, 500, 0, 0, 900, 0], [5000, 5000, 0, 6000, 5000, 0]], float)

    def test_reta_infinita_a_ate_o_raio(self):
        self.assertEqual(regras.retas_perto(self.LINHAS, (3000, 40, 0), 50).tolist(), [True, False, False])
        self.assertEqual(regras.retas_perto(self.LINHAS, (3000, 60, 0), 50).tolist(), [False, False, False])

    def test_paralela_pela_ultima_ponta(self):
        serve = regras.paralelas_perto(self.LINHAS, (100, 2000, 0), (120, 4000, 0), 50)
        self.assertEqual(serve.tolist(), [False, True, False])  # só a vertical, passando pela última ponta

    def test_segmento_so_perto_dele_mesmo(self):
        self.assertEqual(regras.segmentos_perto(self.LINHAS, (1030, 0, 0), 50).tolist(), [True, False, False])
        self.assertEqual(regras.segmentos_perto(self.LINHAS, (3000, 0, 0), 50).tolist(), [False, False, False])

    def test_sem_linhas(self):
        self.assertEqual(len(regras.retas_perto(np.zeros((0, 6)), (0, 0, 0), 50)), 0)


class Reta:
    pass


class Vetor:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = x, y, z


def aresta(x1, y1, x2, y2, curva=False):
    return types.SimpleNamespace(Curve=object() if curva else Reta(),
                                 Vertexes=[types.SimpleNamespace(Point=Vetor(x1, y1)),
                                           types.SimpleNamespace(Point=Vetor(x2, y2))])


class Forma:
    def __init__(self, arestas):
        self._arestas, self.leituras, self.Faces = arestas, 0, ["face"]

    @property
    def Edges(self):
        self.leituras += 1
        return list(self._arestas)

    def isSame(self, outra):
        return self is outra


def objeto(nome, arestas):
    return types.SimpleNamespace(Name=nome, Shape=Forma(arestas), isDerivedFrom=lambda t: t == "Part::Feature")


App = None  # o módulo do snapper do Draft tem o FreeCAD nesta variável


class Snapper:
    """Como o do Draft: percorre todas as arestas dos últimos objetos."""

    def __init__(self):
        self.lastObj, self.radius, self.vistas = [], 50.0, {}
        self.ligados = {"Extension", "Parallel", "Intersection"}
        self.snapInfo = None

    def isEnabled(self, nome):
        return nome in self.ligados

    def toWP(self, p):
        return Vetor(p.x, p.y, 0.0)

    def _ler(self):
        for nome in self.lastObj:
            obj = App.ActiveDocument.getObject(nome)
            self.vistas[nome] = [a for a in obj.Shape.Edges]
            self.indice = obj.Shape.Edges[0] if nome == "Wire" else None

    def snapToExtensions(self, point, last, constrain, eline):
        self._ler()
        return point, eline

    def snapToIntersection(self, shape):
        self._ler()
        return []

    def snapToObject(self, lastpoint, active, constrain, eline, point):
        return None


class TestSnapLeve(unittest.TestCase):
    def setUp(self):
        global App
        self.fio = objeto("Wire", [aresta(0, 0, 1000, 0), aresta(0, 500, 0, 900), aresta(0, 0, 9, 9, curva=True)])
        self.planta = objeto("Planta", [aresta(i * 10, 0, i * 10, 100) for i in range(500)])
        self.objetos = {"Wire": self.fio, "Planta": self.planta}
        App = mock.MagicMock(name="FreeCAD")
        App.Vector = Vetor
        App.ActiveDocument.Name = "T"
        App.ActiveDocument.getObject.side_effect = self.objetos.get
        part = mock.MagicMock(Line=Reta, LineSegment=Reta)
        self.patch = mock.patch.dict(sys.modules, {"FreeCAD": App, "FreeCADGui": mock.MagicMock(), "Part": part,
                                                   "Draft": mock.MagicMock()})
        self.patch.start()
        self.nomes = ("freecad.Circuits.UI.snap_leve", "freecad.Circuits.UI.snap_conexao",
                      "freecad.Circuits.services.bandejas", "freecad.Circuits.services.pavimentos",
                      "freecad.Circuits.services.parametros")
        for nome in self.nomes:
            sys.modules.pop(nome, None)
        self.m = importlib.import_module("freecad.Circuits.UI.snap_leve")
        self.m._segmentos_da_vista = lambda obj: (
            np.array([[i * 10, 0, 0, i * 10, 100, 0] for i in range(500)], float), np.arange(500))
        self.snapper = Snapper()
        self.assertTrue(self.m.instalar(self.snapper))
        self.app = App

    def tearDown(self):
        for nome in self.nomes:
            sys.modules.pop(nome, None)
        self.patch.stop()

    def test_extensao_recebe_so_as_retas_que_passam_perto(self):
        self.snapper.lastObj = ["Wire"]
        self.assertEqual(self.snapper.snapToExtensions(Vetor(3000, 10), None, False, None)[1], None)
        self.assertEqual(self.snapper.vistas["Wire"], [self.fio.Shape._arestas[0]])

    def test_as_arestas_sao_lidas_uma_vez_so(self):
        self.snapper.lastObj = ["Wire"]
        for x in range(20):
            self.snapper.snapToExtensions(Vetor(x, 10), None, False, None)
        self.assertEqual(self.fio.Shape.leituras, 1)
        self.fio.Shape = Forma([aresta(0, 20, 1000, 20)])  # mudou: lê de novo
        self.snapper.snapToExtensions(Vetor(5000, 10), None, False, None)
        self.assertEqual(self.snapper.vistas["Wire"], self.fio.Shape._arestas)

    def test_desenho_grande_so_estende_a_linha_por_onde_o_cursor_passou(self):
        self.snapper.lastObj = ["Planta"]
        self.snapper.snapToExtensions(Vetor(200, 300), None, False, None)
        self.assertEqual(self.snapper.vistas["Planta"], [])
        self.snapper.snapInfo = {"Object": "Planta", "Component": "Edge21", "x": 200, "y": 50, "z": 0}
        self.snapper.snapToObject(None, True, False, None, None)
        self.snapper.snapToExtensions(Vetor(200, 300), None, False, None)
        self.assertEqual(self.snapper.vistas["Planta"], [self.planta.Shape._arestas[20]])

    def test_intersecao_do_desenho_grande_so_com_as_linhas_perto_do_cursor(self):
        self.snapper.lastObj = ["Planta", "Wire"]
        self.snapper.snapInfo = {"Object": "Wire", "Component": "Edge1", "x": 200, "y": 0, "z": 0}
        self.snapper.snapToIntersection("linha")
        self.assertIn(self.planta.Shape._arestas[20], self.snapper.vistas["Planta"])
        self.assertLess(len(self.snapper.vistas["Planta"]), 40)
        curva = self.fio.Shape._arestas[2]
        self.assertIn(curva, self.snapper.vistas["Wire"])  # das curvas o Draft é quem sabe
        self.assertIs(self.snapper.indice, self.fio.Shape._arestas[0])  # o índice continua o da forma inteira

    def test_o_freecad_do_modulo_volta_ao_normal_mesmo_com_erro(self):
        self.snapper.lastObj = ["Sumiu"]
        with self.assertRaises(AttributeError):
            self.snapper.snapToExtensions(Vetor(), None, False, None)
        self.assertIs(App, self.app)

    def test_instala_uma_vez(self):
        self.assertFalse(self.m.instalar(self.snapper))


if __name__ == "__main__":
    unittest.main()
