"""Legenda: pontos do catálogo e interruptores usados na planta."""
import importlib
import sys
import types
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)

MODULOS_FREECAD = ("FreeCAD", "FreeCADGui", "Part", "Draft", "Sketcher", "Spreadsheet")
RECARREGAR = ("freecad.Circuits.services.legenda", "freecad.Circuits.objects.ponto")


class TestLegenda(unittest.TestCase):
    def setUp(self):
        falsos = {nome: mock.MagicMock(name=nome) for nome in MODULOS_FREECAD}
        self.patch = mock.patch.dict(sys.modules, falsos)
        self.patch.start()
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.legenda = importlib.import_module("freecad.Circuits.services.legenda")

    def tearDown(self):
        for nome in RECARREGAR:
            sys.modules.pop(nome, None)
        self.patch.stop()

    def test_interruptores_entram_depois_dos_pontos_sem_repetir(self):
        def obj(tipo, **props):
            return types.SimpleNamespace(Proxy=types.SimpleNamespace(Type=tipo), **props)

        doc = types.SimpleNamespace(Objects=[
            obj("Switch", Tipo="Paralelo"), obj("Ponto", Simbolo="luz_teto"), obj("Switch", Tipo="Simples"),
            obj("Switch", Tipo="Paralelo"), obj("Ponto", Simbolo="tomada_baixa"),
        ])
        itens = self.legenda.itens_da_legenda(doc)
        self.assertEqual([chave for chave, *_ in itens],
                         ["tomada_baixa", "luz_teto", "interruptor_simples", "interruptor_paralelo"])
        self.assertTrue(itens[3][2].startswith("Interruptor paralelo - "))
        self.assertEqual(len(itens[3][1]), 3 + 6)  # círculo, duas linhas e a sigla P

    def test_cor_de_cada_tensao_usada(self):
        def ponto(simbolo, tensao, cor=True):
            return types.SimpleNamespace(Proxy=types.SimpleNamespace(Type="Ponto"), Simbolo=simbolo, Tensao=tensao,
                                         CorPorTensao=cor)
        doc = types.SimpleNamespace(Objects=[ponto("chuveiro", "220V"), ponto("tomada_baixa", "127V"),
                                             ponto("tomada_baixa", "380V", cor=False),
                                             ponto("quadro_distribuicao", "380V")])
        itens = self.legenda.itens_da_legenda(doc)
        self.assertEqual([(c, t) for c, _, t, _ in itens if c.startswith("tensao_")],
                         [("tensao_127", "Símbolo em azul - Ponto em 127 V"),
                          ("tensao_220", "Símbolo em vermelho - Ponto em 220 V")])

    def test_simbolos_na_cor_da_planta(self):
        def obj(tipo, cor, **props):
            return types.SimpleNamespace(Proxy=types.SimpleNamespace(Type=tipo),
                                         ViewObject=types.SimpleNamespace(LineColor=(*cor, 0.0)), **props)
        azul, vermelho, verde = (0.05, 0.28, 0.75), (0.83, 0.07, 0.07), (0.0, 0.6, 0.0)
        doc = types.SimpleNamespace(Objects=[
            obj("Ponto", vermelho, Simbolo="tomada_baixa", Tensao="220V", CorPorTensao=True),
            obj("Ponto", azul, Simbolo="tomada_baixa", Tensao="127V", CorPorTensao=True),
            obj("Ponto", azul, Simbolo="tomada_baixa", Tensao="127V", CorPorTensao=True),
            obj("Ponto", verde, Simbolo="chuveiro", Tensao="220V", CorPorTensao=False),
            obj("Switch", verde, Tipo="Simples"),
        ])
        itens = [(c, t[-7:], cor) for c, _, t, cor in self.legenda.itens_da_legenda(doc)]
        self.assertEqual([(c, cor) for c, _, cor in itens],
                         [("tomada_baixa", azul), ("tomada_baixa", vermelho), ("chuveiro", verde),
                          ("interruptor_simples", verde), ("tensao_127", azul), ("tensao_220", vermelho)])
        self.assertEqual([t for _, t, _ in itens[:2]], ["(127 V)", "(220 V)"])
        self.assertNotIn("(220 V)", itens[2][1])  # uma cor só: o texto não muda

    def test_marcas_da_fiacao_nos_eletrodutos(self):
        doc = types.SimpleNamespace(Objects=[types.SimpleNamespace(fios_trecho="E1", Condutores="2F+T"),
                                             types.SimpleNamespace(fios_trecho="E1", Text=["C1", "#2,5"])])
        itens = self.legenda.itens_da_legenda(doc)
        self.assertEqual([c for c, *_ in itens], ["fiacao_F", "fiacao_T", "fiacao_eletroduto"])
        self.assertIn("C1", itens[-1][2])  # diz o que são o número e a seção
        self.assertLess(max(p[3] for p in itens[-1][1]), 1.6 * self.legenda.TAMANHO_PADRAO)  # não encosta no texto
        self.assertEqual({cor for *_, cor in itens}, {(0.0, 0.0, 0.0)})

    def test_so_interruptores(self):
        doc = types.SimpleNamespace(Objects=[types.SimpleNamespace(Proxy=types.SimpleNamespace(Type="Switch"),
                                                                   Tipo="Intermediário")])
        self.assertEqual([c for c, *_ in self.legenda.itens_da_legenda(doc)], ["interruptor_intermediario"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
