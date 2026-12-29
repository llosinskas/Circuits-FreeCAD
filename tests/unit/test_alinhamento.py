"""Alinhamento de símbolos: travas, atração automática, alinhar e distribuir."""
import unittest

import numpy as np

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import alinhamento, alinhamento as a


class TestTravas(unittest.TestCase):
    def test_mais_proximo(self):
        self.assertIsNone(alinhamento.mais_proximo((0, 0), []))
        self.assertEqual(alinhamento.mais_proximo((90, 10), [(0, 0), (100, 0)]), (100, 0))

    def test_primeira_trava_e_a_do_eixo_mais_perto(self):
        # O cursor está quase na mesma vertical do vizinho: trava X primeiro, depois Y.
        self.assertEqual(alinhamento.travas_possiveis((1010, 500), [(1000, 0)]), [("x", 1000), ("y", 0)])
        # Quase na mesma horizontal: trava Y primeiro.
        self.assertEqual(alinhamento.travas_possiveis((500, 20), [(1000, 0)]), [("y", 0), ("x", 1000)])

    def test_sem_vizinhos_nao_ha_trava(self):
        self.assertEqual(alinhamento.travas_possiveis((0, 0), []), [])

    def test_aplicar_trava(self):
        self.assertEqual(alinhamento.aplicar_trava((12, 34), None), (12, 34))
        self.assertEqual(alinhamento.aplicar_trava((12, 34), ("x", 100)), (100, 34))
        self.assertEqual(alinhamento.aplicar_trava((12, 34), ("y", 100)), (12, 100))


class TestAtrair(unittest.TestCase):
    def test_dentro_da_tolerancia_alinha(self):
        self.assertEqual(alinhamento.atrair((1008, 500), [(1000, 0)], 10), (1000, 500, True, False))

    def test_fora_da_tolerancia_nao_mexe(self):
        self.assertEqual(alinhamento.atrair((1020, 500), [(1000, 0)], 10), (1020, 500, False, False))

    def test_cada_eixo_pode_alinhar_com_um_vizinho_diferente(self):
        vizinhos = [(1000, 0), (0, 2000)]
        self.assertEqual(alinhamento.atrair((995, 2004), vizinhos, 10), (1000, 2000, True, True))

    def test_sem_vizinhos_ou_sem_tolerancia(self):
        self.assertEqual(alinhamento.atrair((5, 5), [], 10), (5, 5, False, False))
        self.assertEqual(alinhamento.atrair((5, 5), [(0, 0)], 0), (5, 5, False, False))


class TestAlinharEDistribuir(unittest.TestCase):
    def test_fileira_horizontal_alinha_no_y_do_primeiro(self):
        pontos = [(0, 100), (1000, 130), (2000, 80)]
        self.assertEqual(alinhamento.alinhar(pontos), [(0, 100), (1000, 100), (2000, 100)])

    def test_fileira_vertical_alinha_no_x_do_primeiro(self):
        pontos = [(50, 0), (70, 1000), (20, 2500)]
        self.assertEqual(alinhamento.alinhar(pontos), [(50, 0), (50, 1000), (50, 2500)])

    def test_um_ponto_so_nao_muda(self):
        self.assertEqual(alinhamento.alinhar([(3, 4)]), [(3, 4)])

    def test_distribuir_mantem_os_extremos_e_a_ordem_da_lista(self):
        pontos = [(3000, 10), (0, 20), (500, 30), (900, 40)]
        self.assertEqual(alinhamento.distribuir(pontos), [(3000, 10), (0, 20), (1000, 30), (2000, 40)])

    def test_distribuir_na_vertical(self):
        self.assertEqual(alinhamento.distribuir([(0, 0), (5, 100), (9, 1000)]), [(0, 0), (5, 500), (9, 1000)])

    def test_distribuir_precisa_de_tres_pontos(self):
        self.assertEqual(alinhamento.distribuir([(0, 0), (10, 0)]), [(0, 0), (10, 0)])


class TestSnapGeometrico(unittest.TestCase):
    def test_projetar_no_segmento_com_angulo(self):
        px, py, dist, ang = alinhamento.projetar_no_segmento((500.0, 15.0), (0.0, 0.0), (1000.0, 0.0))
        self.assertEqual((px, py, dist, ang), (500.0, 0.0, 15.0, 0.0))
        px2, py2, dist2, _ = alinhamento.projetar_no_segmento((1500.0, 0.0), (0.0, 0.0), (1000.0, 0.0))
        self.assertEqual((px2, py2, dist2), (1000.0, 0.0, 500.0))

    def test_prioridade_vertice_meio_aresta_alinhado_grade(self):
        verts = [(0.0, 0.0), (1000.0, 0.0)]
        meios = [(500.0, 0.0)]
        segs = [((0.0, 0.0), (1000.0, 0.0))]
        refs = [(250.0, 300.0)]

        # Vértice tem prioridade sobre tudo
        s1 = alinhamento.snap_ponto((8.0, 8.0), 20.0, verts, meios, segs, refs, passo_grade=100.0)
        self.assertEqual((s1["tipo"], s1["ponto"]), ("vertice", (0.0, 0.0)))

        # Ponto médio
        s2 = alinhamento.snap_ponto((505.0, 10.0), 20.0, verts, meios, segs, refs, passo_grade=100.0)
        self.assertEqual((s2["tipo"], s2["ponto"]), ("meio", (500.0, 0.0)))

        # Aresta com ângulo
        s3 = alinhamento.snap_ponto((200.0, 12.0), 20.0, verts, meios, segs, refs, passo_grade=100.0)
        self.assertEqual((s3["tipo"], s3["ponto"], s3["angulo"]), ("aresta", (200.0, 0.0), 0.0))

        # Alinhado a outro símbolo
        s4 = alinhamento.snap_ponto((260.0, 120.0), 20.0, verts, meios, segs, refs, passo_grade=100.0)
        self.assertEqual((s4["tipo"], s4["ponto"]), ("alinhado", (250.0, 120.0)))

        # Grade quando nenhum alvo está no raio
        s5 = alinhamento.snap_ponto((830.0, 440.0), 20.0, verts, meios, segs, refs, passo_grade=100.0)
        self.assertEqual((s5["tipo"], s5["ponto"]), ("grade", (800.0, 400.0)))


class TestLinhasDoDesenho(unittest.TestCase):
    """Muitas linhas (planta em DWG ou DXF) numa tabela: só as perto do cursor entram na conta."""

    LINHAS = np.array([(0, 0, 1000, 0), (1000, 0, 1000, 800), (5000, 5000, 6000, 5000)], float)

    def snap(self, x, y, **k):
        return a.snap_ponto((x, y), 20.0, linhas=self.LINHAS, **k)

    def test_vertice_meio_e_aresta(self):
        self.assertEqual((self.snap(990, 5)["tipo"], self.snap(990, 5)["ponto"]), ("vertice", (1000.0, 0.0)))
        self.assertEqual((self.snap(505, 8)["tipo"], self.snap(505, 8)["ponto"]), ("meio", (500.0, 0.0)))
        self.assertEqual((self.snap(200, 8)["tipo"], self.snap(200, 8)["ponto"]), ("aresta", (200.0, 0.0)))
        self.assertIsNone(self.snap(200, 90)["tipo"])

    def test_junto_com_os_outros_alvos(self):
        self.assertEqual(self.snap(200, 8, vertices=[(203, 9)])["ponto"], (203, 9))

    def test_desligado_com_a_geometria(self):
        self.assertIsNone(self.snap(990, 5, usar_geometria=False)["tipo"])

    def test_arestas_dos_segmentos_lidos_da_vista(self):
        pontos = np.array([(0, 0, 3), (10, 0, 3), (10, 5, 3), (12, 7, 3), (10, 9, 3)], float)
        segmentos = np.array([(0, 1), (2, 3), (3, 4)])
        retas, pontas = a.linhas_da_vista(pontos, segmentos, np.array([0, 1, 1]))  # a aresta 1 é uma curva
        self.assertEqual(retas.tolist(), [[0.0, 0.0, 10.0, 0.0]])
        self.assertEqual(pontas.tolist(), [[10.0, 5.0, 10.0, 5.0], [10.0, 9.0, 10.0, 9.0]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
