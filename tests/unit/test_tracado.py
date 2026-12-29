"""Traçado automático dos eletrodutos (core.tracado)."""
import math
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import tracado as t


def caixa(id_, x, y, tipo="ponto", altura=300.0, tipo_circuito="TUG", comando="", quadro=""):
    return {"id": id_, "x": x, "y": y, "tipo": tipo, "altura": altura, "tipo_circuito": tipo_circuito,
            "comando": comando, "quadro": quadro}


def quadro(id_="QD", x=0.0, y=0.0, refs=("QD1",)):
    return {"id": id_, "x": x, "y": y, "tipo": "quadro", "refs": set(refs), "altura": 1500.0}


def luz(id_, x, y, comando=""):
    return caixa(id_, x, y, altura=2700.0, tipo_circuito="ILUM", comando=comando)


def interruptor(id_, x, y, comando=""):
    return caixa(id_, x, y, tipo="interruptor", altura=1100.0, comando=comando)


def ligacoes(trechos):
    return {(tr["de"], tr["ate"]) for tr in trechos}


class TestPapeis(unittest.TestCase):
    def test_papel_pela_altura_e_pelo_tipo(self):
        self.assertEqual([t.papel(c) for c in (luz("L", 0, 0), caixa("T", 0, 0), caixa("M", 0, 0, altura=1100),
                                               interruptor("S", 0, 0), caixa("P", 0, 0, tipo="passagem"),
                                               caixa("A", 0, 0, altura=2200, tipo_circuito="TUE"))],
                         [t.LUZ, t.TOMADA_BAIXA, t.PONTA, t.INTERRUPTOR, t.PASSAGEM, t.LUZ])

    def test_quem_alimenta_quem(self):
        self.assertTrue(t.pode_alimentar(t.LUZ, t.INTERRUPTOR))
        self.assertTrue(t.pode_alimentar(t.TOMADA_BAIXA, t.TOMADA_BAIXA))
        self.assertFalse(t.pode_alimentar(t.TOMADA_BAIXA, t.LUZ))
        self.assertFalse(t.pode_alimentar(t.INTERRUPTOR, t.LUZ))
        self.assertFalse(t.pode_alimentar(t.PONTA, t.TOMADA_BAIXA))
        self.assertEqual(t.instalacao(t.TOMADA_BAIXA, t.TOMADA_BAIXA), t.PISO)
        self.assertEqual(t.instalacao(t.LUZ, t.TOMADA_BAIXA), t.TETO)


class TestArvore(unittest.TestCase):
    def test_todas_as_caixas_ligadas_ao_quadro_numa_arvore(self):
        caixas = [quadro(), luz("L1", 2000, 1500, "a"), luz("L2", 6000, 1500, "b"), interruptor("S1", 1000, 0, "a"),
                  interruptor("S2", 5000, 0, "b"), caixa("T1", 0, 3000), caixa("T2", 3000, 3000),
                  caixa("T3", 7000, 3000)]
        r = t.tracar(caixas)
        trechos = r["trechos"]
        self.assertEqual(len(trechos), len(caixas) - 1)  # árvore: n - 1 eletrodutos
        alcancados, pendentes = {"QD"}, list(trechos)
        while pendentes:
            antes = len(pendentes)
            for tr in list(pendentes):
                if tr["de"] in alcancados:
                    alcancados.add(tr["ate"])
                    pendentes.remove(tr)
            self.assertLess(len(pendentes), antes)
        self.assertEqual(alcancados, {c["id"] for c in caixas})
        # interruptores e tomadas não alimentam luzes; interruptor nunca alimenta ninguém
        papel = {c["id"]: t.papel(c) for c in caixas}
        for tr in trechos:
            self.assertNotEqual(papel[tr["de"]], t.INTERRUPTOR)
            self.assertTrue(t.pode_alimentar(papel[tr["de"]], papel[tr["ate"]]))
            self.assertEqual(tr["quadro"], "QD")

    def test_interruptor_ligado_a_luz_que_comanda(self):
        # S1 está mais perto de L2, mas comanda L1
        caixas = [quadro(), luz("L1", 3000, 3000, "a"), luz("L2", 3000, 0, "b"), interruptor("S1", 3000, 1200, "a")]
        self.assertIn(("L1", "S1"), ligacoes(t.tracar(caixas)["trechos"]))
        # sem luz do comando dele, vai para o que estiver mais perto
        caixas[-1] = interruptor("S1", 3000, 1200, "z")
        self.assertIn(("L2", "S1"), ligacoes(t.tracar(caixas)["trechos"]))

    def test_tomadas_baixas_pelo_piso_a_partir_da_primeira(self):
        caixas = [quadro(), luz("L1", 2000, 2000), caixa("T1", 4000, 0), caixa("T2", 6000, 0), caixa("T3", 8000, 0)]
        trechos = t.tracar(caixas)["trechos"]
        piso = [tr for tr in trechos if tr["instalacao"] == t.PISO]
        self.assertEqual(ligacoes(piso), {("T1", "T2"), ("T2", "T3")})
        resumo = t.resumo(trechos)
        self.assertEqual(resumo[t.PISO][0], 2)
        self.assertAlmostEqual(resumo[t.PISO][1], 4.0)

    def test_eletrodutos_retos_de_caixa_a_caixa(self):
        trechos = t.tracar([quadro(), luz("L1", 3000, 4000)])["trechos"]
        self.assertEqual(trechos[0]["pontos"], [(0.0, 0.0), (3000, 4000)])
        self.assertAlmostEqual(trechos[0]["comprimento"], 5000.0)

    def test_sem_quadro_avisa(self):
        r = t.tracar([luz("L1", 0, 0)])
        self.assertEqual(r["trechos"], [])
        self.assertTrue(r["avisos"])
        self.assertEqual(t.tracar([])["avisos"], [])

    def test_cada_caixa_no_seu_quadro(self):
        caixas = [quadro("QA", 0, 0, refs=("QD1",)), quadro("QB", 10000, 0, refs=("QD2",)),
                  luz("L1", 1000, 0), luz("L2", 9000, 0), caixa("T1", 8000, 0, quadro="QD1")]
        trechos = t.tracar(caixas)["trechos"]
        do = {tr["ate"]: tr["quadro"] for tr in trechos}
        self.assertEqual(do, {"L1": "QA", "L2": "QB", "T1": "QA"})

    def test_interruptor_vai_para_o_quadro_da_luz_que_comanda(self):
        caixas = [quadro("QA", 0, 0, ("QD1",)), quadro("QB", 9000, 0, ("QD2",)),
                  dict(luz("L1", 6000, 0, "b"), quadro="QD2"), interruptor("S1", 1000, 0, "b")]  # perto do QD1
        self.assertEqual(ligacoes(t.tracar(caixas)["trechos"]), {("QB", "L1"), ("L1", "S1")})


class TestRedeDesenhada(unittest.TestCase):
    def test_usa_a_rede_que_chega_ao_quadro(self):
        # eletroduto desenhado do quadro até (4000, 0), passando pela luz L1 em (2000, 0)
        linhas = [[(0, 0), (2000, 0), (4000, 0)]]
        caixas = [quadro(), luz("L1", 2000, 0), luz("L2", 4000, 1000)]
        r = t.tracar(caixas, linhas)
        self.assertEqual(r["ja_ligadas"], ["L1"])
        trecho, = r["trechos"]
        self.assertEqual((trecho["de"], trecho["ate"]), (None, "L2"))  # deriva da ponta do eletroduto
        self.assertEqual(trecho["pontos"][0], (4000, 0))

    def test_rede_solta_nao_conta(self):
        linhas = [[(5000, 5000), (6000, 5000)]]  # não chega ao quadro
        self.assertEqual(t.rede_do_quadro(quadro(), linhas), [])
        r = t.tracar([quadro(), luz("L1", 5000, 5000)], linhas)
        self.assertEqual((r["ja_ligadas"], len(r["trechos"])), ([], 1))

    def test_rede_ligada_por_vertices_proximos(self):
        linhas = [[(0, 0), (1000, 0)], [(1030, 0), (1030, 2000)]]  # 30 mm: o mesmo nó
        self.assertEqual(len(t.rede_do_quadro(quadro(), linhas)), 3)


class TestRotuloDoDiametro(unittest.TestCase):
    def test_diametro_legivel_e_do_lado_oposto_aos_fios_em_qualquer_sentido(self):
        from freecad.Circuits.core import pecas_eletroduto as pe
        for pontos in ([(0, 0), (0, 3000)], [(0, 3000), (0, 0)]):  # desenhado para cima ou para baixo
            (x, y, angulo, texto), = pe.rotulos([{"pontos": pontos, "diametro": "3/4"}])
            self.assertAlmostEqual(angulo, 90.0)  # de baixo para cima, nunca de cabeça para baixo
            self.assertLess(x, 0)  # à esquerda; os fios (core.ocupacao) vão para x > 0
        for pontos in ([(0, 0), (3000, 0)], [(3000, 0), (0, 0)]):
            (x, y, angulo, _), = pe.rotulos([{"pontos": pontos, "diametro": "3/4"}])
            self.assertAlmostEqual(angulo, 0.0)
            self.assertGreater(y, 0)


class TestPrim(unittest.TestCase):
    def test_menor_comprimento_total(self):
        # quatro luzes em fila: a árvore mínima é a fila, não uma estrela a partir do quadro
        caixas = [quadro()] + [luz(f"L{i}", 2000.0 * i, 0) for i in range(1, 5)]
        trechos = t.tracar(caixas)["trechos"]
        self.assertAlmostEqual(sum(tr["comprimento"] for tr in trechos), 8000.0)
        self.assertTrue(all(math.isclose(tr["comprimento"], 2000.0) for tr in trechos))


if __name__ == "__main__":
    unittest.main()
