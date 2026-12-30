"""Vista GPU (protótipo): montagem dos blocos e câmera (core/cena_gpu.py)."""
import unittest

import numpy as np

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import cena_gpu as c


def quadrado(ident, dx=0.0, **extra):
    pontos = np.array([[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]], "f4") + np.array([dx, 0, 0], "f4")
    dados = dict(ident=ident, pontos=pontos, normais=np.tile(np.array([0, 0, 1], "f4"), (4, 1)),
                 triangulos=np.array([[0, 1, 2], [0, 2, 3]]), segmentos=np.array([[0, 1], [1, 2]]),
                 cores=[(1, 0, 0, 1)], partes=[2], cor_linha=(0, 0, 0, 1), largura=2.0)
    return dict(dados, **extra)


class TestLeitura(unittest.TestCase):
    def test_campo_do_coin(self):
        self.assertEqual(c.ler_campo("[ 0 0 -2.5e-3,\n    1 2 3 ]", "f4", 3).shape, (2, 3))
        self.assertEqual(c.ler_campo("0 0 0", "f4", 3).tolist(), [[0, 0, 0]])
        self.assertEqual(c.ler_campo("[ 1, 0, 4, -1,\n 7 ]", "i4").tolist(), [1, 0, 4, -1, 7])
        self.assertEqual(c.ler_campo("[  ]", "i4").tolist(), [])

    def test_indices(self):
        self.assertEqual(c.triangulos(np.array([1, 0, 4, -1, 2, 3, 5, -1])).tolist(), [[1, 0, 4], [2, 3, 5]])
        self.assertEqual(c.triangulos(np.array([-1])).tolist(), [])
        self.assertEqual(c.segmentos(np.array([0, 1, 2, -1, 5, 6, -1])).tolist(), [[0, 1], [1, 2], [5, 6]])
        self.assertEqual(c.segmentos(np.array([], "i4")).tolist(), [])

    def test_a_aresta_de_cada_segmento(self):
        self.assertEqual(c.arestas_dos_segmentos(np.array([0, 1, 2, -1, 5, 6, -1])).tolist(), [0, 0, 1])
        self.assertEqual(c.arestas_dos_segmentos(np.array([], "i4")).tolist(), [])


class TestMontar(unittest.TestCase):
    def test_tudo_em_um_bloco_com_o_numero_de_cada_objeto(self):
        cena = c.montar([quadrado(1), quadrado(2, dx=100)])
        self.assertEqual(cena["indices"].tolist(), [0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7])
        self.assertEqual(cena["vertices"]["ident"].tolist(), [1] * 4 + [2] * 4)
        self.assertEqual(cena["linhas"]["ident"].tolist(), [1, 1, 2, 2])
        self.assertEqual(cena["limites"], ((0, 0, 0), (110, 10, 0)))
        # os pontos ficam em volta do centro: coordenada grande perde precisão na GPU
        self.assertEqual(cena["centro"], (55, 5, 0))
        self.assertEqual(cena["vertices"]["pos"][0].tolist(), [-55, -5, 0])
        self.assertEqual((cena["vertices"].itemsize, cena["linhas"].itemsize, c.TEXTO.itemsize), (32, 40, 60))

    def test_transparentes_depois_dos_opacos(self):
        cena = c.montar([quadrado(1, cores=[(1, 1, 1, 0.3)]), quadrado(2)])
        self.assertEqual(cena["opacos"], 6)
        self.assertEqual(cena["indices"].tolist(), [4, 5, 6, 4, 6, 7, 0, 1, 2, 0, 2, 3])

    def test_uma_cor_por_face(self):
        pontos = np.zeros((6, 3), "f4")
        peca = dict(quadrado(1), pontos=pontos, normais=pontos, triangulos=np.array([[0, 1, 2], [3, 4, 5]]),
                    partes=[1, 1], cores=[(1, 0, 0, 1), (0, 0, 1, 1)])
        self.assertEqual(c.montar([peca])["vertices"]["cor"].tolist(), [[255, 0, 0, 255]] * 3 + [[0, 0, 255, 255]] * 3)

    def test_vazia(self):
        cena = c.montar([])
        self.assertEqual((len(cena["indices"]), len(cena["linhas"]), cena["centro"]), (0, 0, (0, 0, 0)))


    def test_tracejado_da_linha(self):
        cena = c.montar([quadrado(1), quadrado(2, tracejado="Dashed"), quadrado(3, tracejado="Dotted")])
        self.assertEqual(cena["linhas"]["traco"].tolist(), [0, 0, 1, 1, 2, 2])


class TestTextos(unittest.TestCase):
    def test_atlas_em_fileiras_sem_encostar(self):
        lugares, tamanho = c.arrumar_atlas([(100, 20), (120, 20), (60, 30)], 256)
        self.assertEqual(lugares, [(8, 8), (116, 8), (8, 36)])
        self.assertEqual(tamanho, (256, 80))  # múltiplo de 16, para os níveis menores

    def test_texto_do_draft_vira_um_retangulo_por_linha(self):
        texto = {"ident": 7, "linhas": ["C1", "", "#2,5"], "matriz": np.eye(4), "altura": 100.0, "passo": 100.0,
                 "cor": (0, 0, 0), "alinhamento": "Left", "fonte": "Sans"}
        medidas = {("Sans", "C1"): (24.0, 48.0, 36.0, (0, 0, 1, 1)), ("Sans", "#2,5"): (48.0, 48.0, 36.0, (0, 0, 1, 1))}
        ret = c.retangulos_dos_textos([texto], medidas, 48)
        self.assertEqual(ret["ident"].tolist(), [7, 7])
        self.assertEqual(ret["lado"].tolist(), [[50, 0, 0], [100, 0, 0]])
        self.assertEqual(ret["alto"].tolist(), [[0, 100, 0]] * 2)
        self.assertEqual(ret["pos"].tolist(), [[0, -25, 0], [0, -225, 0]])  # a base das letras em y = 0 e -200
        centro = c.retangulos_dos_textos([dict(texto, alinhamento="Center")], medidas, 48)
        self.assertEqual(centro["pos"][0].tolist(), [-25, -25, 0])
        direita = c.retangulos_dos_textos([dict(texto, alinhamento="Right")], medidas, 48)
        self.assertEqual(direita["pos"][0].tolist(), [-50, -25, 0])

    def test_texto_girado(self):
        m = np.array([[0, -1, 0, 10], [1, 0, 0, 20], [0, 0, 1, 30], [0, 0, 0, 1]], float)
        texto = {"ident": 1, "linhas": ["A"], "matriz": m, "altura": 48.0, "passo": 48.0, "cor": (1, 0, 0),
                 "alinhamento": "Left", "fonte": ""}
        ret = c.retangulos_dos_textos([texto], {("", "A"): (30.0, 48.0, 48.0, (0, 0, 1, 1))}, 48)
        self.assertEqual((ret["pos"][0].tolist(), ret["lado"][0].tolist()), ([10, 20, 30], [0, 30, 0]))


class TestCamera(unittest.TestCase):
    def ndc(self, cam, p):
        q = cam.matriz(2.0) @ np.array([*p, 1.0])
        return np.round(q[:3], 3).tolist()

    def test_de_cima_e_de_frente(self):
        cam = c.Camera()
        cam.enquadrar(((-10, -5, 0), (10, 5, 0)), 2.0)
        cam.vista("topo")
        x, y, z = self.ndc(cam, (0, 1, 0))
        self.assertEqual(x, 0)
        self.assertGreater(y, 0)
        self.assertLess(self.ndc(cam, (0, 0, 3))[2], self.ndc(cam, (0, 0, 0))[2])  # o mais alto, mais perto
        cam.vista("frente")
        self.assertGreater(self.ndc(cam, (0, 0, 1))[1], 0)
        self.assertLess(self.ndc(cam, (0, -3, 0))[2], self.ndc(cam, (0, 0, 0))[2])

    def test_enquadrar_mostra_tudo(self):
        cam = c.Camera()
        for vista in ("topo", "iso", "frente"):
            cam.vista(vista)
            cam.enquadrar(((-100, -30, 0), (100, 30, 50)), 2.0)
            for x in (-100, 100):
                for y in (-30, 30):
                    for z in (0, 50):
                        px, py, pz = self.ndc(cam, (x, y, z))
                        self.assertTrue(abs(px) <= 1 and abs(py) <= 1 and 0 <= pz <= 1, (vista, px, py, pz))

    def test_aproximar_mantem_o_ponto_sob_o_cursor(self):
        cam = c.Camera()
        cam.vista("topo")
        cam.enquadrar(((-10, -5, 0), (10, 5, 0)), 2.0)
        antes = self.ndc(cam, (4, 2, 0))
        cam.aproximar(0.5, antes[0], antes[1], 2.0)
        self.assertEqual(self.ndc(cam, (4, 2, 0))[:2], antes[:2])

    def test_mover_acompanha_o_mouse(self):
        cam = c.Camera()
        cam.vista("topo")
        cam.enquadrar(((-10, -5, 0), (10, 5, 0)), 2.0)
        antes = self.ndc(cam, (0, 0, 0))
        cam.mover(100, 50, 400)  # janela de 800 x 400 px
        depois = self.ndc(cam, (0, 0, 0))
        self.assertAlmostEqual(depois[0] - antes[0], 0.25, 3)
        self.assertAlmostEqual(depois[1] - antes[1], -0.25, 3)


    def test_orientacao_qualquer_vinda_da_navegacao(self):
        # a navegação do FreeCAD também tomba a vista; os eixos dela têm de voltar iguais
        for giro, inclinacao, torcao in ((30, 20, 0), (200, -50, 35), (310, 89, -120), (45, 90, 0), (10, -90, 0),
                                         (75, 0, 180), (0, 60, 90)):
            origem, cam = c.Camera(), c.Camera()
            origem.giro, origem.inclinacao, origem.torcao = giro, inclinacao, torcao
            direita, cima, frente = origem.eixos()
            np.testing.assert_allclose(np.cross(direita, cima), -frente, atol=1e-9)
            cam.orientar(direita, frente)
            for a, b in zip(cam.eixos(), origem.eixos()):
                np.testing.assert_allclose(a, b, atol=1e-6)

    def test_planta_girada_fica_de_pe(self):
        # em planta, girar em volta de z é giro, e não vista tombada
        cam = c.Camera()
        cam.orientar(np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, -1.0]))
        self.assertAlmostEqual(cam.giro, 90.0)
        self.assertAlmostEqual(cam.torcao, 0.0)

    def test_vista_pronta_nao_fica_tombada(self):
        cam = c.Camera()
        cam.torcao = 30.0
        cam.vista("topo")
        self.assertEqual(cam.torcao, 0.0)

    def test_centro_na_altura_do_modelo(self):
        cam = c.Camera()
        cam.vista("topo")
        cam.abranger(np.array([-10.0, -5.0, 0.0]), np.array([10.0, 5.0, 4.0]))
        cam.olhar_para(np.array([3.0, 1.0, 9000.0]))  # de cima, só o x e o y importam
        np.testing.assert_allclose(cam.centro, (3, 1, 2), atol=1e-9)


class TestSoOQueEstaNaTela(unittest.TestCase):
    """Os blocos fora da janela não vão para a placa."""

    def setUp(self):
        self.cena = c.montar([quadrado(i + 1, dx=100.0 * i) for i in range(50)])
        self.blocos = c.blocos(self.cena, tamanho=2)
        self.cam = c.Camera()
        self.cam.vista("topo")
        self.cam.enquadrar(self.cena["limites"], 1.0)

    def ver(self, x, altura, **k):
        self.cam.olhar_para(np.array([x, 5.0, 0.0]) - self.cena["centro"])
        self.cam.altura = altura
        return c.na_tela(self.blocos, self.cam.matriz(1.0), **k)

    def test_tudo_na_tela_vai_numa_chamada_so(self):
        vistos = self.ver(2455, 6000)
        self.assertEqual(vistos["linhas"], [(0, 100)])
        self.assertEqual(vistos["indices"], [(0, 300)])

    def test_de_perto_so_o_objeto_mostrado(self):
        vistos = self.ver(1005, 30)
        self.assertEqual(vistos["linhas"], [(20, 22)])
        self.assertEqual(vistos["indices"], [(60, 66)])

    def test_fora_do_desenho_nada(self):
        vistos = self.ver(-90000, 30)
        self.assertEqual((vistos["linhas"], vistos["indices"], vistos["textos"]), ([], [], []))

    def test_a_folga_guarda_a_linha_grossa_na_borda(self):
        self.assertEqual(self.ver(1036, 50)["linhas"], [])
        self.assertEqual(self.ver(1036, 50, folga=(0.1, 0.1))["linhas"], [(20, 22)])

    def test_a_mira_do_cursor_ve_so_em_volta_dele(self):
        mira = (0.0, 0.0, 100.0, 100.0)  # 1 % da janela
        self.assertEqual(self.ver(1005, 1500, mira=mira)["indices"], [(60, 66)])

    def test_objeto_maior_que_a_janela_aparece(self):
        grande = c.montar([quadrado(1), quadrado(2, dx=5.0)])
        self.cam.olhar_para(np.array([3.0, 5.0, 0.0]) - grande["centro"])
        self.cam.altura = 0.5
        self.assertTrue(c.na_tela(c.blocos(grande, tamanho=2), self.cam.matriz(1.0))["indices"])

    def test_opacos_e_transparentes_nao_se_misturam(self):
        cena = c.montar([quadrado(1), quadrado(2, dx=20, cores=[(1, 1, 1, 0.3)])])
        self.cam.olhar_para(np.zeros(3))
        self.cam.altura = 1000
        vistos = c.na_tela(c.blocos(cena, tamanho=64), self.cam.matriz(1.0))
        self.assertEqual((vistos["indices"], vistos["vidros"]), ([(0, 6)], [(6, 12)]))

    def test_texto_pelo_retangulo_inteiro(self):
        t = np.zeros(1, c.TEXTO)
        t["pos"], t["lado"], t["alto"] = (0, 0, 0), (1000, 0, 0), (0, 10, 0)
        blocos = c.blocos(c.montar([], t))
        self.cam.olhar_para(np.array([400.0, 0.0, 0.0]))
        self.cam.altura = 50
        self.assertEqual(c.na_tela(blocos, self.cam.matriz(1.0))["textos"], [(0, 1)])

    def test_cena_vazia(self):
        self.assertEqual(c.na_tela(c.blocos(c.montar([])), np.eye(4)),
                         {"indices": [], "vidros": [], "linhas": [], "textos": []})


class TestAlvo(unittest.TestCase):
    def test_o_mais_perto_do_cursor(self):
        imagem = np.zeros((5, 5), "u4")
        self.assertEqual(c.mais_perto_do_centro(imagem), 0)
        imagem[0, 0], imagem[2, 3] = 7, 9
        self.assertEqual(c.mais_perto_do_centro(imagem), 9)


if __name__ == "__main__":
    unittest.main()
