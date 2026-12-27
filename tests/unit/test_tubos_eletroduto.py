"""Tubos 3D de caixa a caixa (core.tubos_eletroduto): a caixa é a passagem, cada eletroduto entra nela."""
import math
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import tubos_eletroduto as t

RAIO = 13.45


def tubo(nome, pontos, altura=2800.0, curva=80.0):
    return {"nome": nome, "pontos": pontos, "altura": altura, "raio": RAIO, "raio_curva": curva}


def tomada(id_="T", x=3000.0, y=0.0, altura=300.0, angulo=0.0):
    """Na parede: 100 mm ao longo dela (y), 50 mm para dentro (−x)."""
    return {"id": id_, "x": x, "y": y, "altura": altura, "angulo": angulo, "local": (-50, -50, -50, 50, 100, 100)}


def luz(id_="L", x=0.0, y=0.0, altura=2800.0):
    return {"id": id_, "x": x, "y": y, "altura": altura, "angulo": 0.0, "local": (-50, -50, -25, 100, 100, 50)}


def pontas(tramo):
    return tramo["elementos"][0][1], tramo["elementos"][-1][-1]


def bbox(tramo):
    pts = [p for e in tramo["elementos"] for p in e[1:]]
    return [(min(c), max(c)) for c in zip(*pts)]


class TestEntrada(unittest.TestCase):
    def test_do_teto_ate_a_tomada_entra_pelo_topo_no_meio_da_profundidade(self):
        (tr,), _ = t.tracar([tubo("A", [(0, 0), (3000, 0)])], [luz(), tomada()])
        a, b = pontas(tr)
        self.assertAlmostEqual(a[0], 50 - t.PENETRACAO_MM)  # para na parede da caixa da luz, não no centro
        self.assertEqual(a[2], 2800)
        self.assertAlmostEqual(b[0], 2975)  # dentro da parede, e não na frente da caixa
        self.assertAlmostEqual(b[2], 350 - t.PENETRACAO_MM)
        self.assertEqual([e[0] for e in tr["elementos"]], ["linha", "arco", "linha"])
        self.assertFalse(tr["viva"])

    def test_do_piso_entra_pela_base(self):
        (tr,), _ = t.tracar([tubo("A", [(0, 0), (3000, 0)], -50)], [tomada()])
        self.assertAlmostEqual(pontas(tr)[1][2], 250 + t.PENETRACAO_MM)

    def test_caixa_girada(self):
        (tr,), _ = t.tracar([tubo("A", [(0, 0), (3000, 0)])], [tomada(angulo=90)])
        self.assertAlmostEqual(pontas(tr)[1][0], 3000)
        self.assertAlmostEqual(pontas(tr)[1][1], -25)


class TestPassagem(unittest.TestCase):
    def test_vertice_na_caixa_vira_dois_tubos_que_descem_lado_a_lado(self):
        tramos, _ = t.tracar([tubo("A", [(0, 0), (3000, 0), (3000, 3000)])], [tomada()])
        self.assertEqual([tr["nome"] for tr in tramos], ["A", "A"])
        entra, sai = pontas(tramos[0])[1], pontas(tramos[1])[0]
        self.assertAlmostEqual(entra[2], sai[2])
        self.assertGreaterEqual(math.dist(entra, sai), 2 * RAIO)  # não se sobrepõem
        self.assertGreater(sai[1], entra[1])  # o que vai para +y fica do lado de +y: não se cruzam

    def test_tres_no_quadro_cada_um_com_a_sua_descida(self):
        quadro = {"id": "Q", "x": 0, "y": 0, "altura": 1500, "angulo": 0, "local": (-180, -60, -250, 360, 120, 500)}
        tramos, _ = t.tracar([tubo("A", [(0, 0), (3000, 0)]), tubo("B", [(0, 0), (-3000, 0)]),
                              tubo("C", [(0, 3000), (0, 0)])], [quadro])
        chegadas = [pontas(tramos[0])[0], pontas(tramos[1])[0], pontas(tramos[2])[1]]
        self.assertTrue(all(abs(p[2] - (1750 - t.PENETRACAO_MM)) < 1e-6 for p in chegadas))
        for i in range(3):
            for j in range(i):
                self.assertGreaterEqual(math.dist(chegadas[i], chegadas[j]), 2 * RAIO)
        self.assertLess(chegadas[1][0], chegadas[2][0])
        self.assertLess(chegadas[2][0], chegadas[0][0])

    def test_muitos_eletrodutos_ficam_dentro_da_caixa(self):
        n = 12
        caminhos = [tubo(str(i), [(3000, 0), (3000 + 2000 * math.cos(i), 2000 * math.sin(i))]) for i in range(n)]
        tramos, _ = t.tracar(caminhos, [tomada()])
        pos = {(round(pontas(tr)[0][0], 3), round(pontas(tr)[0][1], 3)) for tr in tramos}
        self.assertEqual(len(pos), n)
        self.assertTrue(all(2950 <= x <= 3000 and -50 <= y <= 50 for x, y in pos))

    def test_ponta_de_outro_sobre_o_trecho_na_caixa_divide_o_trecho(self):
        tramos, _ = t.tracar([tubo("A", [(-3000, 0), (3000, 0)]), tubo("B", [(0, 0), (0, 2000)])], [luz()])
        self.assertEqual(sorted(tr["nome"] for tr in tramos), ["A", "A", "B"])

    def test_cruzar_por_cima_da_caixa_sem_vertice_nao_liga(self):
        tramos, _ = t.tracar([tubo("A", [(-3000, 0), (3000, 0)])], [luz()])
        self.assertEqual(len(tramos), 1)
        self.assertEqual(bbox(tramos[0])[0], (-3000, 3000))


class TestSobrepostas(unittest.TestCase):
    def test_tomada_embaixo_do_interruptor_na_mesma_posicao(self):
        # o eletroduto do teto entra na de cima, e um tubo liga as duas
        tramos, ligacoes = t.tracar([tubo("A", [(0, 0), (3000, 0)])], [tomada("T", altura=300), tomada("S", altura=1100)])
        self.assertAlmostEqual(pontas(tramos[0])[1][2], 1150 - t.PENETRACAO_MM)
        self.assertEqual(len(ligacoes), 1)
        a, b = pontas(ligacoes[0])
        self.assertEqual(sorted((round(a[2]), round(b[2]))), sorted((round(350 - t.PENETRACAO_MM), round(1050 + t.PENETRACAO_MM))))
        self.assertEqual(ligacoes[0]["caixas"], ("S", "T"))


class TestCurvas(unittest.TestCase):
    def test_ponta_livre_encurtada_para_a_curva_da_descida(self):
        tramos, _ = t.tracar([tubo("A", [(0, 0), (3000, 0)])], [], {"A": [(3000, 0, 80.0)]})
        self.assertAlmostEqual(pontas(tramos[0])[1][0], 2920)

    def test_raio_diminui_para_caber(self):
        r = t.tramo([(0, 0, 0), (100, 0, 0), (100, 100, 0), (200, 100, 0)], 500, RAIO)
        self.assertFalse(r["viva"])
        self.assertAlmostEqual(math.dist(r["elementos"][0][1], (0, 0, 0)), 0)

    def test_sem_espaco_para_a_curva_fica_quina_viva(self):
        self.assertTrue(t.tramo([(0, 0, 0), (1000, 0, 0), (1000, 5, 0), (2000, 5, 0)], 80, RAIO)["viva"])

    def test_pontos_alinhados_e_repetidos_nao_viram_curva(self):
        r = t.tramo([(0, 0, 0), (100, 0, 0), (100, 0, 0), (300, 0, 0)], 80, RAIO)
        self.assertEqual(r["elementos"], [("linha", (0, 0, 0), (300, 0, 0))])

    def test_arco_tangente_e_continuo(self):
        e = t.tramo([(0, 0, 0), (1000, 0, 0), (1000, 0, 1000)], 80, RAIO)["elementos"]
        self.assertEqual(e[0][2], e[1][1])
        self.assertEqual(e[1][3], e[2][1])
        self.assertAlmostEqual(e[1][1][0], 920)
        self.assertAlmostEqual(math.dist(e[1][2], (920, 0, 80)), 80)


if __name__ == "__main__":
    unittest.main()
