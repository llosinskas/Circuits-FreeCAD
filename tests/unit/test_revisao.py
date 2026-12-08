"""Revisão de componentes (core.revisao) e planilha de quantitativos (core.quantitativos.blocos_da_planilha)."""
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import quantitativos
from freecad.Circuits.core import revisao as r


def ponto(nome, pavimento="Térreo", **extra):
    base = {"nome": nome, "pavimento": pavimento, "grupo": "Tomadas", "tipo": "Tomada baixa", "descricao": "Tomada",
            "quadro": "", "circuito": "1", "comando": "", "potencia": 100.0, "tensao": "127V", "ligacao": "F+N",
            "altura": 300.0, "x": 1.0, "y": 2.0, "ponto": (1000.0, 2000.0), "carga": True,
            "editaveis": tuple(r.EDITAVEIS), "opcoes": {"tensao": ["127V", "220V"], "ligacao": ["F+N", "F+F", "3F"]}}
    base.update(extra)
    return base


class TestVerificacao(unittest.TestCase):
    def test_avisos(self):
        lista = r.verificar([
            ponto("T1"),
            ponto("T2", circuito="", potencia=0.0, ponto=(5000.0, 0.0)),
            ponto("L1", grupo="Iluminação", luz=True, comando="a", ponto=(0.0, 9000.0)),
            ponto("L2", grupo="Iluminação", luz=True, comando="", ponto=(0.0, 8000.0)),
            ponto("S1", grupo="Interruptores", interruptor=True, comando="a", carga=False, ponto=(1.0, 1.0)),
            ponto("S2", grupo="Interruptores", interruptor=True, comando="b", carga=False, ponto=(3.0, 3.0)),
            ponto("Q1", grupo="Quadros", carga=False, quadro_sem_planilha=True, ponto=(9000.0, 9000.0)),
            ponto("X", pavimento="", ponto=(7000.0, 7000.0)),
            ponto("T3", ponto=(1000.4, 2000.0)),
        ])
        v = {c["nome"]: c["verificacao"] for c in lista}
        self.assertEqual(v["L1"], "")
        self.assertEqual(v["T2"], "sem circuito; potência zero")
        self.assertEqual(v["L2"], "luz sem comando")
        self.assertEqual(v["S2"], "comando b sem luz no pavimento")
        self.assertIn("sem planilha", v["Q1"])
        self.assertEqual(v["X"], "fora de pavimento")
        self.assertEqual(v["T1"], "no mesmo ponto que T3")
        self.assertEqual(r.resumo(lista)[:2], (9, 7))  # L1 e S1 sem aviso

    def test_ordem_e_texto(self):
        lista = r.ordenar([ponto("A", pavimento="1º", circuito="10"), ponto("B", circuito="2"),
                           ponto("C", circuito="10"), ponto("D", pavimento="", circuito="1"),
                           ponto("E", grupo="Quadros", circuito="")], ["Térreo", "1º"])
        self.assertEqual([c["nome"] for c in lista], ["E", "B", "C", "A", "D"])
        linha = r.linhas([dict(ponto("F", pavimento=""), verificacao="")])[0]
        self.assertEqual(linha[r.CHAVES.index("pavimento")], r.SEM_PAVIMENTO)
        self.assertEqual(linha[r.CHAVES.index("potencia")], "100")
        self.assertEqual(linha[r.CHAVES.index("x")], "1.00")
        self.assertEqual(r.letra("verificacao"), "P")


class TestAlteracoes(unittest.TestCase):
    def test_mudancas_e_erros(self):
        atuais = [ponto("T1"), ponto("S1", editaveis=("circuito", "comando", "altura")), ponto("T2")]
        lidas = [
            {"nome": "T1", "circuito": "3", "potencia": "600", "tensao": "220V", "altura": "300", "descricao": "Tomada"},
            {"nome": "S1", "circuito": "1", "potencia": "999", "comando": "b"},  # potência não é editável no S1
            {"nome": "T2", "potencia": "abc", "tensao": "380V", "altura": "1300,0"},
            {"nome": "sumiu", "circuito": "9"},
        ]
        mudancas, erros = r.alteracoes(atuais, lidas)
        self.assertEqual(mudancas, [("T1", "circuito", "3"), ("T1", "potencia", 600.0), ("T1", "tensao", "220V"),
                                    ("S1", "comando", "b"), ("T2", "altura", 1300.0)])
        self.assertEqual(len(erros), 2)
        self.assertIn("não é número", erros[0])
        self.assertIn("380V", erros[1])
        self.assertEqual(r.alteracoes(atuais, [{"nome": "T1", **{k: r.texto(k, v) for k, v in ponto("T1").items()
                                                               if k in r.CHAVES}}]), ([], []))


class TestPlanilhaQuantitativos(unittest.TestCase):
    def test_blocos(self):
        linhas = [{"grupo": "Pontos", "item": "Tomada", "especificacao": "127V", "unidade": "un", "quantidade": 3},
                  {"grupo": "Eletrodutos", "item": "Eletroduto", "especificacao": "3/4\"", "unidade": "m",
                   "quantidade": 12.345}]
        blocos = quantitativos.blocos_da_planilha(linhas, [("Térreo", linhas[:1]), ("", linhas[1:]), ("Vazio", [])])
        tipos = [t for t, _ in blocos]
        self.assertEqual(tipos, ["secao", "cabecalho", "grupo", "item", "grupo", "item", "vazio", "secao",
                                 "pavimento", "cabecalho", "grupo", "item", "pavimento", "cabecalho", "grupo", "item"])
        self.assertEqual(blocos[12][1], [quantitativos.SEM_PAVIMENTO])
        self.assertEqual(quantitativos.quantidade_em_texto("un", 3), "3")
        self.assertEqual(quantitativos.quantidade_em_texto("m", 12.345), "12.35")
        self.assertEqual([t for t, _ in quantitativos.blocos_da_planilha([])], ["secao", "cabecalho"])


if __name__ == "__main__":
    unittest.main()
