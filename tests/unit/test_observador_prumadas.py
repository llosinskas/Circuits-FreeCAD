"""Atualização automática dos símbolos das prumadas e subidas (UI/observador_prumadas.py)."""
import contextlib
import importlib
import sys
import types
import unittest
from unittest import mock

from tests.unit.test_observador_verticais import MODULOS, Temporizador

MODULO = "freecad.Circuits.UI.observador_prumadas"


class TestObservador(unittest.TestCase):
    def setUp(self):
        falsos = {n: mock.MagicMock(name=n) for n in MODULOS}
        falsos["FreeCAD"].ParamGet.return_value.GetBool.return_value = True
        falsos["freecad.Circuits.qt"] = types.SimpleNamespace(
            QtCore=types.SimpleNamespace(QTimer=Temporizador), QtWidgets=mock.MagicMock())
        self.patch = mock.patch.dict(sys.modules, falsos)
        self.patch.start()
        sys.modules.pop(MODULO, None)
        self.m = importlib.import_module(MODULO)
        self.m.transacao = lambda doc, nome: contextlib.nullcontext()
        self.m.prumadas = types.SimpleNamespace(eh_prumada=lambda obj: False)
        self.m.subidas = types.SimpleNamespace(eh_subida=lambda obj: True, ULTIMO_DESENHO=0.0, atualizar=mock.Mock())
        self.obs = self.m.ObservadorPrumadas()
        self.subida = types.SimpleNamespace(State=[], Name="S", Document=types.SimpleNamespace(Name="D"))

    def tearDown(self):
        sys.modules.pop(MODULO, None)
        self.patch.stop()

    def test_com_um_comando_da_bancada_rodando_espera(self):
        """No meio de outro comando, a transação daqui partia a dele em duas."""
        self.obs.slotChangedObject(self.subida, "Placement")
        with self.m.andamento.comando():
            self.obs.temporizador.funcao()
        self.m.subidas.atualizar.assert_not_called()
        self.assertEqual(self.obs.temporizador.iniciado, 2)
        self.obs.temporizador.funcao()
        self.m.subidas.atualizar.assert_called_once()


if __name__ == "__main__":
    unittest.main()
