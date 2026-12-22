"""Detalhes típicos (core.detalhes): catálogo, desenhos cotados, arranjo e tabela."""
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import detalhes as d
from freecad.Circuits.core import quadro_3d

QUADRO = {"numero_fases": "3", "neutro": "S", "terra": "S", "corrente_nominal_disjuntor": "63"}


def circuito(n):
    return {"N_circuito": str(n), "Destino": f"C{n}", "Fases": "R", "Disjuntor": "16", "Curva": "C", "DR": "N"}


class TestDesenhos(unittest.TestCase):
    def test_todo_detalhe_desenha(self):
        dados = {"quadro_frontal": {"montagem": quadro_3d.montar(QUADRO, [circuito(i) for i in range(1, 6)]),
                                    "sigla": "QD1"}}
        self.assertEqual(set(d.DESENHOS), set(d.CATALOGO))
        for chave in d.ORDEM:
            desenho = d.desenho(chave, dados.get(chave))
            x0, y0, x1, y1 = d.limites(desenho)
            self.assertGreater(x1 - x0, 0, chave)
            self.assertGreater(y1 - y0, 0, chave)
            if chave == "quadro_frontal":  # desenho próprio: tests/unit/test_detalhe_quadro.py
                self.assertTrue(desenho["rotulos"])
                continue
            self.assertTrue(desenho["textos"], chave)
            escala = d.CATALOGO[chave][2]
            alturas = {round(t[3] / escala, 2) for t in desenho["textos"]}
            self.assertTrue(alturas <= {1.8, 2.0, 2.5, 3.0}, (chave, alturas))  # tamanho no papel

    def test_alturas_do_projeto(self):
        desenho = d.alturas_montagem({"pontos": [("Tomada baixa", 300), ("Interruptor", 1200), ("Tomada baixa", 300),
                                                 ("Arandela", 1200)], "pe_direito": 2700})
        textos = [t[2] for t in desenho["textos"]]
        self.assertEqual(textos.count("Tomada baixa"), 1)
        self.assertIn("Arandela", textos)
        self.assertIn("0,30", textos)
        self.assertIn("1,20", textos)
        self.assertIn("PÉ-DIREITO 2,70", textos)

    def test_medidas_do_projeto(self):
        haste = d.aterramento({"comprimento_haste": 3000, "secao": 70})
        self.assertIn("3000", [t[2] for t in haste["textos"]])
        self.assertTrue(any("70 mm²" in t[2] for t in haste["textos"]))
        calha = d.eletrocalha_suporte({"largura": 300, "aba": 100, "altura": 2600, "tampa": True})
        self.assertIn("300", [t[2] for t in calha["textos"]])
        self.assertTrue(any("2,60 m" in t[2] for t in calha["textos"]))
        quadro = d.quadro_frontal({"montagem": quadro_3d.montar(QUADRO, [circuito(i) for i in range(1, 4)]),
                                   "sigla": "QD2"})
        textos = [r["texto"] for r in quadro["rotulos"]]
        self.assertIn("QUADRO QD2", textos)
        self.assertIn("C1", textos)
        self.assertIn("GERAL", textos)

    def test_terreno_com_vao_da_caixa(self):
        com, sem = d._novo(), d._novo()
        d._terreno(com, 0, 1000, 0, 10, 200, [(400, 600)])
        d._terreno(sem, 0, 1000, 0, 10, 200)
        self.assertLess(len(com["linhas"]), len(sem["linhas"]))
        self.assertFalse(any(410 < (a + c) / 2 < 590 and b < 0 for a, b, c, _ in com["linhas"][1:]))


class TestArranjoETabela(unittest.TestCase):
    def test_arranjo_em_linhas(self):
        posicoes = d.arranjo([(1000, 500), (1000, 800), (1000, 300)], 2500, 100)
        self.assertEqual(posicoes[0], (0.0, -500))
        self.assertEqual(posicoes[1], (1100.0, -800))
        self.assertEqual(posicoes[2], (0.0, -900.0 - 300))  # nova linha embaixo da mais alta

    def test_tabela_e_codigos(self):
        itens = d.numerar([{"titulo": "A", "descricao": "x", "aplicacao": "y", "escala": 25, "ocorrencias": 3},
                           {"titulo": "B", "descricao": "", "aplicacao": "", "escala": 10, "folha": "Folha 05"}])
        linhas = d.tabela(itens)
        self.assertEqual([l[0] for l in linhas], ["DT-01", "DT-02"])
        self.assertEqual(linhas[0][5], "1:25")
        self.assertEqual(linhas[1][8], "Folha 05")
        self.assertEqual(len(linhas[0]), len(d.COLUNAS))


if __name__ == "__main__":
    unittest.main()
