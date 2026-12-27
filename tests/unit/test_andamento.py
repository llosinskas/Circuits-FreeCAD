"""Aviso de que um comando da bancada está rodando (services/andamento.py e commands._base.padronizar)."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.services import andamento


class TestAndamento(unittest.TestCase):
    def test_um_comando_dentro_do_outro(self):
        self.assertFalse(andamento.rodando())
        with andamento.comando():
            with andamento.comando():
                pass
            self.assertTrue(andamento.rodando())
        self.assertFalse(andamento.rodando())

    def test_todo_botao_avisa_enquanto_roda_mesmo_com_erro(self):
        falsos = {"FreeCAD": mock.MagicMock(), "FreeCADGui": mock.MagicMock(),
                  "freecad.Circuits.qt": types.SimpleNamespace(QtWidgets=mock.MagicMock(), QtCore=mock.MagicMock())}
        with mock.patch.dict(sys.modules, falsos):
            sys.modules.pop("freecad.Circuits.commands._base", None)
            base = importlib.import_module("freecad.Circuits.commands._base")
        sys.modules.pop("freecad.Circuits.commands._base", None)
        vistos = []

        class Comando:
            def GetResources(self):
                return {"MenuText": "Teste"}

            def Activated(self):
                vistos.append(andamento.rodando())
                raise ValueError("x")

        base.padronizar(Comando()).Activated()
        self.assertEqual((vistos, andamento.rodando()), ([True], False))


if __name__ == "__main__":
    unittest.main()
