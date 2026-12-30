"""Ajustar fiação com o mouse: pegar, soltar, girar e ESC (UI/ajuste_fiacao.py), com o FreeCAD simulado."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests.unit.test_insercao import FALSOS, RECARREGAR, Vetor, Vista

MODULO = "freecad.Circuits.UI.ajuste_fiacao"
SERVICOS = ("fiacao_planta", "roteamento")


class Lugar:
    def __init__(self, base, rotacao=None):
        self.Base, self.Rotation = base, rotacao


class Fiacao:
    def __init__(self, nome, x, y):
        self.Name, self.Shape = nome, mock.MagicMock()
        self.Placement = Lugar(Vetor(x, y))

    @property
    def Placement(self):  # como no FreeCAD, uma cópia
        return Lugar(Vetor(*self._lugar[:3]), self._lugar[3])

    @Placement.setter
    def Placement(self, lugar):
        self._lugar = (lugar.Base.x, lugar.Base.y, lugar.Base.z, lugar.Rotation)

    def touch(self):
        pass

    def purgeTouched(self):
        pass


class TestAjuste(unittest.TestCase):
    def setUp(self):
        self.vista = Vista()
        falsos = {nome: mock.MagicMock(name=nome) for nome in (*FALSOS, "Draft", "Part", "Spreadsheet", "Sketcher")}
        falsos["FreeCADGui"].ActiveDocument.ActiveView = self.vista
        falsos["FreeCAD"].ParamGet.return_value.GetInt.return_value = 10
        falsos["freecad.Circuits.qt"].QtCore.QTimer.singleShot.side_effect = lambda _ms, funcao: funcao()
        self.patch = mock.patch.dict(sys.modules, falsos)
        self.patch.start()
        pacote = importlib.import_module("freecad.Circuits.services")
        # o que for importado aqui, com o FreeCAD simulado, não pode ficar para os outros testes
        self.pacotes = [(p, dict(vars(p))) for p in (sys.modules["freecad.Circuits"], pacote)]
        self.servicos = [mock.patch.object(pacote, nome, mock.MagicMock(name=nome), create=True) for nome in SERVICOS]
        for p in self.servicos:
            p.start()
        for nome in (MODULO, *RECARREGAR):
            sys.modules.pop(nome, None)
        self.m = importlib.import_module(MODULO)
        self.a, self.b = Fiacao("A", 100.0, 100.0), Fiacao("B", 900.0, 100.0)
        self.fp, self.m.transacao = self.m.fiacao_planta, mock.MagicMock()
        self.fp.dados.return_value = {"de": [0, 100], "ate": [2000, 100]}
        self.fp.angulo_na_planta.return_value = 0.0
        self.fp.no_ponto.side_effect = lambda doc, x, y, tolerancia: next(
            (o for o in (self.a, self.b) if abs(o.Placement.Base.x - x) < 50 and abs(o.Placement.Base.y - y) < 50), None)
        self.doc = types.SimpleNamespace(Objects=[self.a, self.b])

    def tearDown(self):
        for nome in (MODULO, *RECARREGAR):
            sys.modules.pop(nome, None)
        for p in self.servicos:
            p.stop()
        for pacote, antes in self.pacotes:
            for nome in set(vars(pacote)) - set(antes):
                delattr(pacote, nome)
        self.patch.stop()

    def clicar(self, x, y):
        self.vista.callbacks["SoLocation2Event"]({"Position": (x / 2, y / 2)})
        self.vista.callbacks["SoMouseButtonEvent"]({"State": "DOWN", "Button": "BUTTON1", "Position": (x / 2, y / 2)})

    def tecla(self, nome):
        self.vista.callbacks["SoKeyboardEvent"]({"State": "DOWN", "Key": nome})

    def modo(self, obj=None):
        modo = self.m.ModoAjusteFiacao(self.doc, obj)
        modo.start()
        return modo

    def test_um_clique_pega_o_outro_solta_e_continua(self):
        modo = self.modo()
        self.clicar(100, 100)
        self.assertIs(modo.obj, self.a)
        self.clicar(400, 700)
        self.assertIsNone(modo.obj)
        self.fp.por_no_lugar.assert_called_once_with(self.a, 400.0, 700.0, 0.0)
        self.clicar(900, 100)
        self.assertIs(modo.obj, self.b)

    def test_clique_no_vazio_nao_pega_nada(self):
        modo = self.modo()
        self.clicar(400, 700)
        self.assertIsNone(modo.obj)
        self.assertTrue(modo.is_active)

    def test_comeca_com_a_selecionada(self):
        self.assertIs(self.modo(self.b).obj, self.b)

    def test_esc_devolve_e_o_segundo_termina(self):
        modo = self.modo(self.a)
        self.vista.callbacks["SoLocation2Event"]({"Position": (300, 300)})
        modo.obj.Placement = Lugar(Vetor(600.0, 600.0))
        self.tecla("ESCAPE")
        self.assertEqual((modo.obj, modo.is_active), (None, True))
        self.assertEqual((self.a.Placement.Base.x, self.a.Placement.Base.y), (100.0, 100.0))
        self.tecla("ESCAPE")
        self.assertFalse(modo.is_active)
        self.assertEqual(self.vista.callbacks, {})
        self.fp.por_no_lugar.assert_not_called()

    def test_solta_em_cima_do_eletroduto_dela(self):
        self.modo(self.a)
        self.clicar(700, 110)  # a 10 mm da linha do eletroduto: prende nela
        self.fp.por_no_lugar.assert_called_once_with(self.a, 700.0, 100.0, 0.0)

    def test_v_volta_ao_automatico(self):
        self.modo(self.a)
        self.tecla("V")
        self.fp.soltar.assert_called_once_with(self.a)
        self.m.roteamento.identificar_fios.assert_called_once_with(self.doc)

    def test_outra_insercao_nao_apaga_a_fiacao_do_cursor(self):
        modo = self.modo(self.a)
        modo.cancelar()
        self.assertEqual(self.a.Placement.Base.x, 100.0)
        self.fp.por_no_lugar.assert_not_called()


if __name__ == "__main__":
    unittest.main()
