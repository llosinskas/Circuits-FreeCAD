"""Vista GPU: face, aresta ou vértice sob o cursor (core/selecao_gpu.py)."""
import unittest

import numpy as np

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import cena_gpu, selecao_gpu as s


def caixa(lado=100.0):
    """Cubo como o Part desenha: cada face com os quatro pontos dela, as arestas e os vértices no fim."""
    cantos = np.array([(x, y, z) for x in (0, lado) for y in (0, lado) for z in (0, lado)], "f4")
    faces = [(0, 2, 6, 4), (1, 3, 7, 5), (0, 1, 5, 4), (2, 3, 7, 6), (0, 1, 3, 2), (4, 5, 7, 6)]  # baixo, cima...
    pontos = [cantos[i] for face in faces for i in face]
    tri = [(4 * f + a, 4 * f + b, 4 * f + c) for f in range(6) for a, b, c in ((0, 1, 2), (0, 2, 3))]
    pares = [(a, a | bit) for a in range(8) for bit in (1, 2, 4) if not a & bit]
    inicio = len(pontos)
    return {"ident": 1, "pontos": np.array(pontos + list(cantos), "f4"), "triangulos": np.array(tri),
            "normais": np.zeros((inicio + 8, 3), "f4"), "partes": [2] * 6,
            "segmentos": np.array(pares) + inicio, "arestas": np.arange(12), "vertices": inicio}


def olhar(peca, x, y, vista="topo", altura=400.0):
    """O elemento da peça no pixel (x, y) contado do meio de uma janela de 400 x 400 centrada no cubo."""
    camera = cena_gpu.Camera()
    camera.vista(vista)
    camera.altura = altura
    centro = np.array([50.0, 50.0, 50.0])
    return s.elemento(peca, camera, centro, x / 200.0, y / 200.0, 1.0, altura / 400.0)


class TestElemento(unittest.TestCase):
    def test_face_de_cima_e_o_ponto_clicado(self):
        nome, ponto = olhar(caixa(), 10, -20)
        self.assertEqual(nome, "Face2")
        np.testing.assert_allclose(ponto, (60, 30, 100), atol=1e-3)

    def test_aresta_de_cima_e_nao_a_de_baixo(self):
        # em planta, a aresta de cima e a de baixo ficam no mesmo lugar da tela
        nome, ponto = olhar(caixa(), 48, 10)
        peca = caixa()
        a, b = peca["pontos"][peca["segmentos"][int(nome[4:]) - 1]]
        self.assertTrue(nome.startswith("Edge"))
        self.assertEqual({float(a[2]), float(b[2])}, {100.0})
        self.assertEqual({float(a[0]), float(b[0])}, {100.0})
        np.testing.assert_allclose(ponto, (100, 60, 100), atol=1e-3)

    def test_vertice_ganha_da_aresta(self):
        nome, ponto = olhar(caixa(), 48, 49)
        self.assertEqual(nome, "Vertex8")
        np.testing.assert_allclose(ponto, (100, 100, 100), atol=1e-3)

    def test_aresta_escondida_atras_da_face_nao_conta(self):
        # de frente e de cima, a aresta do fundo embaixo aparece no meio da face da frente ou da de cima
        nomes = {olhar(caixa(), x, y, "iso", 200.0)[0] for x in range(-60, 61, 6) for y in range(-60, 61, 6)
                 if olhar(caixa(), x, y, "iso", 200.0)}
        fundo = {f"Edge{n + 1}" for n, (a, b) in enumerate(caixa()["segmentos"] - 24) if 2 in (a, b)}  # (0, 100, 0)
        self.assertEqual(nomes & fundo, set())
        self.assertEqual({n for n in nomes if n.startswith("Face")}, {"Face2", "Face3", "Face6"})

    def test_longe_de_tudo(self):
        self.assertIsNone(olhar(caixa(), 100, 0))

    def test_fora_da_face_a_aresta_e_achada_de_mais_longe(self):
        # a placa acha o objeto a até 6 px na diagonal: sem a folga, o clique ali pegaria o objeto inteiro
        self.assertTrue(olhar(caixa(), 57, 10)[0].startswith("Edge"))
        self.assertEqual(olhar(caixa(), 43, 10)[0], "Face2")

    def test_aresta_de_varios_segmentos(self):
        linha = {"pontos": np.array([(0, 0, 0), (50, 0, 0), (100, 0, 0), (100, 100, 0), (0, 0, 0), (100, 0, 0),
                                     (100, 100, 0)], "f4"), "triangulos": np.zeros((0, 3), "i4"), "partes": [],
                 "segmentos": np.array([(0, 1), (1, 2), (2, 3)]), "arestas": np.array([0, 0, 1]), "vertices": 4}
        self.assertEqual(olhar(linha, 30, -50)[0], "Edge1")
        self.assertEqual(olhar(linha, 50, 20)[0], "Edge2")
        self.assertEqual(olhar(linha, 0, -50)[0], "Edge1")  # o ponto do meio da curva não é vértice
        self.assertEqual(olhar(linha, 50, -50)[0], "Vertex2")

    def test_peca_sem_elementos(self):
        self.assertIsNone(olhar(dict(caixa(), vertices=None, arestas=None), 0, 0))


class TestDesenho(unittest.TestCase):
    def test_o_que_e_pintado(self):
        linhas, faces = s.desenho(caixa(), "Face2")
        self.assertEqual((len(linhas), faces["pos"].shape), (0, (6, 3)))
        self.assertEqual(set(faces["pos"][:, 2].tolist()), {100.0})
        linhas, faces = s.desenho(caixa(), "Edge1")
        self.assertEqual((len(linhas), len(faces)), (1, 0))
        linhas, faces = s.desenho(caixa(), "Vertex8")
        self.assertEqual([tuple(p) for p in linhas[0]], [(100, 100, 100)] * 2)  # sem comprimento: um quadrado na tela

    def test_elemento_que_nao_existe_mais(self):
        for nome in ("Face7", "Edge13", "Vertex9", "Face0", "Wire1", "", "Edge"):
            linhas, faces = s.desenho(caixa(), nome)
            self.assertEqual((len(linhas), len(faces)), (0, 0), nome)


    def test_blocos_para_a_placa(self):
        linhas, faces = s.destaque([(caixa(), "Face2"), (caixa(), "Edge1"), (caixa(), "Vertex8")], (1, 0, 0),
                                   (50, 50, 50))
        self.assertEqual((len(linhas), len(faces)), (2, 6))
        self.assertEqual(set(faces["pos"][:, 2].tolist()), {50.0})  # já sem o centro da cena
        self.assertEqual(faces["cor"][0].tolist(), [255, 0, 0, 255])
        self.assertGreater(linhas["largura"][1], linhas["largura"][0])  # o vértice, maior que a aresta
        self.assertEqual([len(b) for b in s.destaque([], (1, 0, 0), (0, 0, 0))], [0, 0])


def linha(ident, a, b):
    return {"ident": ident, "pontos": np.array([a, b], "f4"), "triangulos": np.zeros((0, 3), int),
            "segmentos": np.array([(0, 1)])}


class TestArea(unittest.TestCase):
    """Janela de 400 x 400 mm vista de cima, com o meio no ponto (50, 50); o cubo vai de 0 a 100."""

    def na_area(self, pecas, x0, y0, x1, y1, tocar, textos=None):
        camera = cena_gpu.Camera()
        camera.vista("topo")
        camera.altura = 400.0
        cantos = [((x - 50.0) / 200.0, (y - 50.0) / 200.0) for x, y in ((x0, y0), (x1, y1))]
        return s.na_area(pecas, textos, camera, (50.0, 50.0, 50.0), *cantos, 1.0, tocar)

    def test_inteiro_dentro(self):
        self.assertEqual(self.na_area([caixa()], -10, -10, 110, 110, tocar=False), {1})
        self.assertEqual(self.na_area([caixa()], 110, 110, -10, -10, tocar=False), {1})  # a ordem não importa
        self.assertEqual(self.na_area([caixa()], -10, -10, 90, 110, tocar=False), set())

    def test_basta_tocar(self):
        self.assertEqual(self.na_area([caixa()], -10, -10, 10, 10, tocar=True), {1})
        self.assertEqual(self.na_area([caixa()], -30, -30, -10, -10, tocar=True), set())

    def test_area_dentro_de_uma_face(self):
        self.assertEqual(self.na_area([caixa()], 60, 20, 70, 30, tocar=True), {1})

    def test_linha_que_atravessa_sem_ponta_dentro(self):
        diagonal = linha(2, (-100, -100, 0), (200, 200, 0))
        self.assertEqual(self.na_area([diagonal], 40, 40, 60, 60, tocar=True), {2})
        self.assertEqual(self.na_area([diagonal], 40, 80, 60, 100, tocar=True), set())  # passa ao lado do canto
        self.assertEqual(self.na_area([diagonal], 40, 40, 60, 60, tocar=False), set())

    def test_objeto_de_varias_pecas_so_entra_com_todas(self):
        partes = [linha(3, (0, 0, 0), (10, 0, 0)), linha(3, (90, 0, 0), (100, 0, 0))]
        self.assertEqual(self.na_area(partes, -5, -5, 50, 5, tocar=False), set())
        self.assertEqual(self.na_area(partes, -5, -5, 105, 5, tocar=False), {3})
        self.assertEqual(self.na_area(partes, -5, -5, 50, 5, tocar=True), {3})

    def test_textos(self):
        textos = np.zeros(1, cena_gpu.TEXTO)  # já sem o centro da cena: de (50, 50) a (90, 60)
        textos["lado"], textos["alto"], textos["ident"] = (40, 0, 0), (0, 10, 0), 4
        self.assertEqual(self.na_area([], 45, 45, 95, 65, False, textos), {4})
        self.assertEqual(self.na_area([], 45, 45, 80, 65, False, textos), set())
        self.assertEqual(self.na_area([], 60, 52, 62, 54, True, textos), {4})


class TestClique(unittest.TestCase):
    """O que o clique faz com a seleção, como na vista normal: [(objeto, elementos; vazio = inteiro)]."""

    def test_sem_ctrl(self):
        self.assertEqual(s.clique({}, "A", "Edge1", False), ("so", "Edge1"))
        self.assertEqual(s.clique({"A": ["Edge2"]}, "A", "Edge1", False), ("so", "Edge1"))
        self.assertEqual(s.clique({"A": ["Edge1"]}, "A", "Edge1", False), ("so", ""))  # de novo: o objeto inteiro
        self.assertEqual(s.clique({"A": []}, "A", "Edge1", False), ("so", "Edge1"))
        self.assertEqual(s.clique({"A": []}, "A", "", False), ("so", ""))

    def test_com_ctrl(self):
        self.assertEqual(s.clique({"A": ["Edge2"]}, "A", "Edge1", True), ("soma", "Edge1"))
        self.assertEqual(s.clique({"A": ["Edge1", "Edge2"]}, "A", "Edge1", True), ("tira", "Edge1"))
        self.assertEqual(s.clique({"A": []}, "A", "Edge1", True), ("tira", ""))
        self.assertEqual(s.clique({"B": []}, "A", "", True), ("soma", ""))
        self.assertEqual(s.clique({"A": ["Edge1"]}, "A", "", True), ("tira", ""))


if __name__ == "__main__":
    unittest.main()
