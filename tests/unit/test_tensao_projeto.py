"""Pontos novos com a tensão do projeto (core/parametros.tensao_do_ponto, services/tensao.py)."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import parametros

RECARREGAR = ("freecad.Circuits.services.tensao", "freecad.Circuits.services.parametros")


def _projeto(fn, ff):
    return parametros.ler({"tensao_fn": str(fn), "tensao_ff": str(ff)})


class TestTensaoDoPonto(unittest.TestCase):
    def test_sistemas(self):
        casos = {  # (fn, ff): (F+N, F+F, 3F)
            (127, 220): ((127, "F+N"), (220, "F+F"), (220, "3F")),
            (220, 380): ((220, "F+N"), (220, "F+N"), (380, "3F")),  # chuveiro entre fase e neutro
            (115, 230): ((115, "F+N"), (230, "F+F"), (230, "3F")),
        }
        for (fn, ff), esperado in casos.items():
            obtido = tuple(parametros.tensao_do_ponto(_projeto(fn, ff), l) for l in ("F+N", "F+F", "3F"))
            self.assertEqual(obtido, esperado, (fn, ff))


class Ponto:
    """Objeto com a enumeração do FreeCAD: atribuir uma lista troca as opções; um texto, o valor."""

    def __init__(self, simbolo, tensao, ligacao):
        self.opcoes, self._tensao = ["127V", "220V", "380V"], tensao
        self.Simbolo, self.Ligacao = simbolo, ligacao

    def getEnumerationsOfProperty(self, nome):
        return self.opcoes

    @property
    def Tensao(self):
        return self._tensao

    @Tensao.setter
    def Tensao(self, valor):
        if isinstance(valor, list):
            self.opcoes, self._tensao = valor, valor[0]
        elif valor in self.opcoes:
            self._tensao = valor
        else:
            raise ValueError(valor)


class TestAplicar(unittest.TestCase):
    def setUp(self):
        self.patch = mock.patch.dict(sys.modules, {"Spreadsheet": types.ModuleType("Spreadsheet")})
        self.patch.start()
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.m = importlib.import_module("freecad.Circuits.services.tensao")

    def tearDown(self):
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.patch.stop()

    def _aplicar(self, projeto, *ponto):
        obj = Ponto(*ponto)
        with mock.patch.object(self.m.parametros, "ler", return_value=projeto):
            self.m.aplicar_do_projeto(None, obj)
        return obj

    def test_tomada_e_chuveiro_em_220_380(self):
        tomada = self._aplicar(_projeto(220, 380), "tomada_baixa", "127V", "F+N")
        self.assertEqual((tomada.Tensao, tomada.Ligacao), ("220V", "F+N"))
        chuveiro = self._aplicar(_projeto(220, 380), "chuveiro", "220V", "F+F")
        self.assertEqual((chuveiro.Tensao, chuveiro.Ligacao), ("220V", "F+N"))

    def test_tensao_fora_da_lista_e_acrescentada_com_a_outra(self):
        obj = self._aplicar(_projeto(115, 230), "tomada_baixa", "127V", "F+N")
        self.assertEqual(obj.Tensao, "115V")
        self.assertEqual(obj.opcoes, ["127V", "220V", "380V", "115V", "230V"])

    def test_quem_nao_e_carga_nao_muda(self):
        obj = self._aplicar(_projeto(220, 380), "quadro_distribuicao", "127V", "F+N")
        self.assertEqual(obj.Tensao, "127V")


if __name__ == "__main__":
    unittest.main()
