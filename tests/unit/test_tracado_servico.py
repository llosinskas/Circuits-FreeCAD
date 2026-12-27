"""Fiação automática no documento (services/tracado.py): cada desenho é feito uma vez só."""
import contextlib
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)

MODULOS = ("FreeCAD", "FreeCADGui", "Part", "Draft", "Spreadsheet", "Sketcher")


class TestUmDesenhoSo(unittest.TestCase):
    def setUp(self):
        self.patch = mock.patch.dict(sys.modules, {n: mock.MagicMock(name=n) for n in MODULOS})
        self.patch.start()
        self._limpar()
        self.s = importlib.import_module("freecad.Circuits.services.tracado")

    def tearDown(self):
        self._limpar()
        self.patch.stop()

    @staticmethod
    def _limpar():
        for nome in [n for n in sys.modules if n.startswith("freecad.Circuits.services")]:
            sys.modules.pop(nome, None)

    def tracar(self, descidas=(), desenhado=(False, False)):
        s, doc = self.s, mock.MagicMock()
        caixas = [dict(id="Q", nome="Q", x=0, y=0, altura=1500, tipo="quadro", refs=set(), pavimento="T"),
                  dict(id="L", nome="L", x=2000, y=0, altura=2800, tipo="ponto", tipo_circuito="ILUM", circuito="1",
                       comando="", quadro="", pavimento="T")]
        self.dentro = []

        def criar(*args):
            self.dentro.append(s.eletrodutos_planta.ATUALIZANDO)
            return types.SimpleNamespace(Name="Wire")

        with contextlib.ExitStack() as pilha:
            trocar = lambda alvo, nome, **k: pilha.enter_context(mock.patch.object(alvo, nome, **k))  # noqa: E731
            trocar(s.rede, "listar_caixas", return_value=caixas)
            trocar(s.rede, "listar_eletrodutos", return_value=[])
            trocar(s, "remover", return_value=0)
            trocar(s, "_criar_eletroduto", side_effect=criar)
            trocar(s.pavimentos, "por_nome", return_value=object())
            trocar(s.pavimentos, "elevacao", return_value=0.0)
            for nome, valor in (("analisar", {}), ("criar_caixas", 0), ("descidas", list(descidas)),
                                ("ja_desenhados", desenhado)):
                trocar(s.eletrodutos_planta, nome, return_value=valor)
            self.anotar = trocar(s.eletrodutos_planta, "anotar", return_value=4)
            self.atualizar = trocar(s.eletrodutos_planta, "atualizar_depois_de_editar")
            trocar(s.roteamento, "remover_fios")
            trocar(s.roteamento, "ocupacao", return_value={"eletrodutos": []})
            trocar(s.roteamento, "aplicar_diametros", return_value=[])
            self.fios = trocar(s.roteamento, "identificar_fios", return_value=3)
            return s.tracar(doc)

    def test_rotulos_e_fiacao_uma_vez(self):
        for descidas in ([], [("T", {})]):
            r = self.tracar(descidas)
            self.assertEqual((r["textos"], r["fios"]), (4, 3))
            self.anotar.assert_called_once()
            self.fios.assert_called_once()
        self.atualizar.assert_called_once_with(mock.ANY, sempre=True, planta=False)

    def test_o_observador_espera_e_nao_repete(self):
        self.tracar()
        self.assertEqual(self.dentro, [True])
        self.assertFalse(self.s.eletrodutos_planta.ATUALIZANDO)
        self.assertGreater(self.s.eletrodutos_planta.ULTIMA_ATUALIZACAO, 0.0)

    def test_3d_ou_simbolos_que_ja_existiam_sao_refeitos(self):
        for desenhado in ((True, False), (False, True)):
            self.tracar(desenhado=desenhado)
            self.atualizar.assert_called_once_with(mock.ANY, sempre=False, planta=False)
        self.tracar()
        self.atualizar.assert_not_called()


if __name__ == "__main__":
    unittest.main()
