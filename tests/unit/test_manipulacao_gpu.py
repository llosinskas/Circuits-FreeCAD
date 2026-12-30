"""Vista GPU: mover com snap, ponto sob o cursor e os rastreadores das ferramentas (core/manipulacao_gpu.py)."""
import unittest

import numpy as np

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import cena_gpu, manipulacao_gpu as m

ALVOS = {"vertices": [(1000, 0)], "meios": [(500, 0)], "segmentos": [((0, 0), (1000, 0))]}


class TestPontoSobOCursor(unittest.TestCase):
    def _camera(self, vista):
        camera = cena_gpu.Camera()
        camera.vista(vista)
        camera.altura = 1000.0
        return camera

    def test_na_planta(self):
        ponto = m.ponto_no_plano(self._camera("topo"), 0.5, -1.0, 2.0, 30.0)
        self.assertTrue(np.allclose(ponto, (500, -500, 30)))

    def test_na_isometrica_continua_no_plano(self):
        camera = self._camera("iso")
        x, y, z = m.ponto_no_plano(camera, 0.2, 0.3, 1.5, 100.0)
        self.assertAlmostEqual(z, 100.0)
        no_recorte = camera.matriz(1.5) @ np.array([x, y, z, 1.0])
        self.assertTrue(np.allclose(no_recorte[:2], (0.2, 0.3)))

    def test_de_lado_nao_ha_plano(self):
        self.assertIsNone(m.ponto_no_plano(self._camera("frente"), 0, 0, 1.0, 0.0))


class TestLugarNaVistaNormal(unittest.TestCase):
    def test_diferente_a_cada_ponto(self):
        # o Draft encerra a linha quando dois cliques caem no mesmo pixel
        lugares = {m.lugar_na_vista(x, 40, (1300, 700)) for x in range(0, 900, 10)}
        self.assertEqual(len(lugares), 90)

    def test_fora_do_cubo_de_navegacao(self):
        # o cubo, num dos quatro cantos, fica com os cliques que caem nele
        for tamanho in ((1300, 700), (400, 300), (700, 300)):
            for x in range(0, 2000, 37):
                for y in range(0, 1200, 41):
                    px, py = m.lugar_na_vista(x, y, tamanho)
                    na_ponta = [min(p, lado - 1 - p) < 140 for p, lado in zip((px, py), tamanho)]
                    self.assertFalse(all(na_ponta), (tamanho, px, py))
                    self.assertTrue(m.BORDA_PX <= px < tamanho[0] - m.BORDA_PX and m.BORDA_PX <= py < tamanho[1] - m.BORDA_PX)

    def test_vista_minuscula(self):
        self.assertEqual(m.lugar_na_vista(500, 500, (20, 10)), (10, 5))


class TestArraste(unittest.TestCase):
    def _arraste(self, **extra):
        return m.Arraste((100, 100), (110, 105), ALVOS, **extra)

    def test_leva_a_base_pelo_mesmo_deslocamento_do_cursor(self):
        a = self._arraste()
        a.mover((310, 405), 10)
        self.assertEqual((a.dx, a.dy), (200, 300))
        self.assertIsNone(a.tipo)

    def test_prende_a_base_no_vertice_e_no_meio(self):
        a = self._arraste()
        a.mover((1015, 8), 10)  # a base iria para (1005, 3)
        self.assertEqual((100 + a.dx, 100 + a.dy, a.tipo), (1000, 0, "vertice"))
        a.mover((507, 5), 10)
        self.assertEqual((100 + a.dx, 100 + a.dy, a.tipo), (500, 0, "meio"))

    def test_alinha_com_o_vizinho(self):
        a = self._arraste(referencias=[(700, 2000)])
        a.mover((714, 905), 10)
        self.assertEqual((100 + a.dx, 100 + a.dy, a.tipo), (700, 900, "alinhado"))

    def test_shift_mantem_o_eixo(self):
        a = self._arraste()
        a.mover((310, 125), 10, eixo=True)
        self.assertEqual((a.dx, a.dy), (200, 0))
        a.mover((120, 405), 10, eixo=True)
        self.assertEqual((a.dx, a.dy), (0, 300))

    def test_teclas_do_snap(self):
        a = self._arraste()
        self.assertIn("desligado", a.tecla("S"))
        a.mover((1015, 8), 10)
        self.assertEqual((100 + a.dx, 100 + a.dy), (1005, 3))
        self.assertIn("ligada", a.tecla("G"))
        a.mover((1015, 8), 10)
        self.assertEqual((100 + a.dx, 100 + a.dy, a.tipo), (1000, 0, "grade"))
        self.assertIn("desligado", a.tecla("L"))
        self.assertIsNone(a.tecla("X"))
        self.assertIn("90°", a.tecla("R"))
        self.assertIn("135°", a.tecla("R", shift=True))
        self.assertEqual(a.graus, 135)


class TestDesenhoPorCima(unittest.TestCase):
    def test_marcador_do_tamanho_da_tela(self):
        camera = cena_gpu.Camera()
        camera.vista("topo")
        linhas = m.marcador((10, 20, 0), camera, 2.0)
        pontos = np.array([p for par in linhas for p in par])
        self.assertAlmostEqual(np.ptp(pontos[:, 0]), 2 * m.MARCADOR_PX * 2.0)
        self.assertTrue(np.allclose(pontos.mean(axis=0), (10, 20, 0)))

    def test_cada_snap_tem_um_desenho_do_mesmo_tamanho(self):
        camera = cena_gpu.Camera()
        camera.vista("topo")
        vistos = {}
        for tipo in m.NOMES_SNAP:
            linhas = m.marcador((10, 20, 0), camera, 2.0, tipo)
            pontos = np.array([p for par in linhas for p in par])
            self.assertLessEqual(np.abs(pontos - (10, 20, 0)).max(), m.MARCADOR_PX * 2.0 + 1e-6, tipo)
            self.assertGreaterEqual(np.ptp(pontos[:, :2], axis=0).max(), m.MARCADOR_PX * 2.0, tipo)
            vistos.setdefault(m.NOMES_SNAP[tipo], set()).add(str(np.round(pontos, 3).tolist()))
        self.assertTrue(all(len(v) == 1 for v in vistos.values()))  # o mesmo nome, o mesmo desenho
        self.assertEqual(len({min(v) for v in vistos.values()}), len(vistos))  # nomes diferentes, desenhos diferentes

    def test_snaps_do_draft_e_da_bancada_tem_nome(self):
        draft = {"passive", "extension", "parallel", "grid", "endpoint", "midpoint", "perpendicular", "angle",
                 "center", "ortho", "intersection", "special"}
        self.assertLessEqual(draft | set(m.ROTULOS), set(m.NOMES_SNAP))

    def test_lugar_do_nome_ao_lado_do_cursor_dentro_da_aba(self):
        self.assertEqual(m.lugar_do_nome((100, 100), (60, 18), (800, 600)), (100 + m.AFASTAMENTO_NOME_PX,
                                                                              100 + m.AFASTAMENTO_NOME_PX))
        for cursor in ((795, 595), (795, 5), (3, 595)):
            x, y = m.lugar_do_nome(cursor, (60, 18), (800, 600))
            self.assertTrue(0 <= x <= 740 and 0 <= y <= 582, (x, y))
            self.assertFalse(x <= cursor[0] <= x + 60 and y <= cursor[1] <= y + 18)  # não cobre o cursor

    def test_linhas_para_a_placa_sem_o_centro(self):
        bloco = m.bloco([{"linhas": [((1, 2, 3), (4, 5, 6))], "cor": (1, 0, 0), "largura": 2.0}], (1, 2, 3))
        self.assertEqual(bloco.dtype, cena_gpu.LINHA)
        self.assertTrue(np.allclose(bloco["p0"][0], 0))
        self.assertTrue(np.allclose(bloco["p1"][0], 3))
        self.assertEqual((tuple(bloco["cor"][0]), int(bloco["ident"][0]), float(bloco["largura"][0])), ((255, 0, 0, 255), 0, 2.0))
        self.assertEqual(len(m.bloco([], (0, 0, 0))), 0)

    def test_arestas_do_objeto_deslocado(self):
        peca = {"pontos": np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0)], "f4"), "segmentos": np.array([(0, 1), (1, 2)]),
                "triangulos": np.zeros((0, 3), "i4")}
        linhas = m.arestas(peca, (10, 20, 0))
        self.assertTrue(np.allclose(linhas, [((10, 20, 0), (11, 20, 0)), ((11, 20, 0), (11, 21, 0))]))

    def test_arestas_do_objeto_girado_em_volta_da_base(self):
        peca = {"pontos": np.array([(10, 10, 0), (12, 10, 0)], "f4"), "segmentos": np.array([(0, 1)])}
        self.assertTrue(np.allclose(m.arestas(peca, (0, 0, 5), 90, (10, 10)), [((10, 10, 5), (10, 12, 5))]))

    def test_solido_sem_arestas_vira_a_caixa_dele(self):
        peca = {"pontos": np.array([(0, 0, 0), (1, 2, 3), (1, 0, 0)], "f4"), "segmentos": np.zeros((0, 2), "i4"),
                "triangulos": np.array([(0, 1, 2)])}
        linhas = np.array(m.arestas(peca, (0, 0, 0)))
        self.assertEqual(linhas.shape, (12, 2, 3))
        self.assertTrue(np.allclose(linhas.reshape(-1, 3).max(axis=0), (1, 2, 3)))


class TestSobOCursor(unittest.TestCase):
    def test_fica_na_linha_do_cursor_na_profundidade_do_ponto(self):
        # o vértice achado pode estar a alguns pixels do cursor; o giro é em volta do que está debaixo dele
        camera = cena_gpu.Camera()
        camera.vista("topo")
        camera.centro, camera.altura = np.array([0.0, 0.0, 0.0]), 200.0
        lugar = m.sob_o_cursor(camera, 0.5, 0.0, 2.0, np.array([97.0, 3.0, 40.0]))
        np.testing.assert_allclose(lugar, (100, 0, 40), atol=1e-9)


class TestCubo(unittest.TestCase):
    def test_lugar_no_canto_escolhido(self):
        # 0 a 3: em cima à esquerda, em cima à direita, embaixo à esquerda, embaixo à direita
        lado = m.FOLGA_CUBO_PX + 132
        self.assertEqual(m.lugar_do_cubo(1, 132, 800, 600), (800 - lado, 0, lado, lado))
        self.assertEqual(m.lugar_do_cubo(0, 132, 800, 600)[:2], (0, 0))
        self.assertEqual(m.lugar_do_cubo(2, 132, 800, 600)[:2], (0, 600 - lado))
        self.assertEqual(m.lugar_do_cubo(3, 132, 800, 600)[:2], (800 - lado, 600 - lado))
        self.assertEqual(m.lugar_do_cubo(1, 132, 100, 90), (0, 0, 100, 90))  # aba menor que o cubo


if __name__ == "__main__":
    unittest.main()
