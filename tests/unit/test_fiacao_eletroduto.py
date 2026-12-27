"""Simbologia da fiação nos eletrodutos: um grupo de marcas por circuito, com o número (core/fiacao_eletroduto.py)."""
import math
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import fiacao_eletroduto as fe


def cabos(circuito, secao, funcoes):
    return [{"secao": secao, "funcao": f, "circuito": circuito} for f in funcoes]


TOMADA = cabos("C2", 2.5, ["fase", "neutro", "terra"])
LUZ = cabos("C1", 1.5, ["fase", "retorno", "retorno"])


def trecho(de, ate, condutores, dono="E1", **extra):
    comprimento = math.hypot(ate[0] - de[0], ate[1] - de[1]) / 1000.0
    return dict({"dono": dono, "tipo": "eletroduto", "comprimento": comprimento, "condutores": condutores,
                 "de": de, "ate": ate}, **extra)


def tracos(item, altura):
    """Os traços dos condutores do desenho: os segmentos com a altura inteira do traço."""
    h = altura * fe.ALTURA_TRACO
    return [s for s in item["segmentos"] if abs(math.hypot(s[2] - s[0], s[3] - s[1]) - h) < 1e-6]


class TestGrupos(unittest.TestCase):
    def test_um_grupo_por_circuito_com_o_numero_e_a_secao(self):
        self.assertEqual(
            fe.grupos(TOMADA + LUZ),
            [{"circuito": "C1", "condutores": ["F", "R", "R"], "linhas": ["C1", "#1,5"]},
             {"circuito": "C2", "condutores": ["F", "N", "T"], "linhas": ["C2", "#2,5"]}])

    def test_circuitos_em_ordem_numerica(self):
        condutores = cabos("C10", 2.5, ["fase"]) + cabos("C2", 2.5, ["fase"]) + cabos("QD2 C1", 2.5, ["fase"])
        self.assertEqual([g["circuito"] for g in fe.grupos(condutores)], ["C2", "C10", "QD2 C1"])

    def test_secoes_diferentes_do_mesmo_circuito_ficam_separadas(self):
        condutores = cabos("C1", 4, ["fase", "neutro"]) + cabos("C1", 1.5, ["retorno"])
        self.assertEqual([(g["condutores"], g["linhas"]) for g in fe.grupos(condutores)],
                         [(["R"], ["C1", "#1,5"]), (["F", "N"], ["C1", "#4"])])

    def test_sem_circuito_so_a_secao(self):
        self.assertEqual(fe.grupos(cabos("", 1.5, ["retorno"]))[0]["linhas"], ["#1,5"])

    def test_sem_condutores(self):
        self.assertEqual(fe.grupos([]), [])


class TestDesenhoNaLinha(unittest.TestCase):
    def test_marcas_cruzam_o_eletroduto_separadas_por_circuito(self):
        item, = fe.desenhar([trecho((0, 0), (4000, 0), TOMADA + LUZ)], altura=100)
        self.assertFalse(item["chamada"])
        linhas = tracos(item, 100)
        self.assertEqual(len(linhas), 6)  # 3 condutores de cada circuito
        for x1, y1, x2, y2 in linhas:  # perpendiculares ao eletroduto e centrados nele
            self.assertAlmostEqual(x1, x2)
            self.assertAlmostEqual(y1 + y2, 0.0)
        xs = sorted(s[0] for s in linhas)
        dentro, entre = xs[1] - xs[0], xs[3] - xs[2]
        self.assertGreater(entre, 2 * dentro)  # os circuitos não se confundem
        self.assertAlmostEqual((item["textos"][0]["x"]), (xs[0] + xs[2]) / 2)  # o número embaixo das marcas dele
        self.assertAlmostEqual((item["textos"][1]["x"]), (xs[3] + xs[5]) / 2)
        self.assertEqual([t["linhas"] for t in item["textos"]], [["C1", "#1,5"], ["C2", "#2,5"]])

    def test_no_meio_do_trecho_e_texto_do_lado_direito(self):
        item, = fe.desenhar([trecho((0, 0), (4000, 0), TOMADA)], altura=100)
        texto = item["textos"][0]
        self.assertAlmostEqual(texto["x"], 2000.0)
        self.assertLess(texto["y"] + 100, -50)  # o topo do texto abaixo dos traços (o Ø fica em cima)
        self.assertEqual(texto["angulo"], 0.0)

    def test_marca_de_cada_funcao_e_a_da_simbologia(self):
        item, = fe.desenhar([trecho((0, 0), (4000, 0), TOMADA)], altura=100)
        self.assertEqual(len(item["segmentos"]), 5)  # F: traço; N: traço e barra; T: traço e barra
        self.assertEqual(item["condutores"], "F+N+T")
        self.assertEqual(item["circuitos"], ["C2"])

    def test_desenhado_ao_contrario_fica_legivel(self):
        ida, = fe.desenhar([trecho((0, 0), (4000, 0), TOMADA)])
        volta, = fe.desenhar([trecho((4000, 0), (0, 0), TOMADA)])
        self.assertEqual(ida["textos"], volta["textos"])
        self.assertEqual(ida["segmentos"], volta["segmentos"])

    def test_trecho_vertical_na_planta_le_de_baixo_para_cima(self):
        item, = fe.desenhar([trecho((0, 4000), (0, 0), TOMADA)], altura=100)
        self.assertEqual(item["textos"][0]["angulo"], 90.0)
        self.assertGreater(item["textos"][0]["x"], 50)  # à direita da linha
        for x1, y1, x2, y2 in tracos(item, 100):
            self.assertAlmostEqual(y1, y2)

    def test_um_desenho_por_conteudo_no_trecho_mais_longo(self):
        itens = fe.desenhar([trecho((0, 0), (1000, 0), TOMADA), trecho((1000, 0), (6000, 0), TOMADA),
                             trecho((6000, 0), (9000, 0), LUZ), trecho((0, 0), (0, 3000), [], dono="E2")])
        self.assertEqual([(i["circuitos"], round(i["textos"][0]["x"])) for i in itens], [(["C2"], 3500), (["C1"], 7500)])

    def test_eletrocalha_nao_tem_marcas(self):
        self.assertEqual(fe.desenhar([dict(trecho((0, 0), (4000, 0), TOMADA), tipo="bandeja")]), [])

    def test_foge_do_obstaculo_no_meio(self):
        meio = fe.retangulo(1900, -400, 2100, 400)
        item, = fe.desenhar([trecho((0, 0), (6000, 0), TOMADA), ], altura=100,
                            obstaculos={"": [fe.retangulo(2900, -400, 3100, 400)]})
        self.assertFalse(item["chamada"])
        self.assertGreater(abs(item["textos"][0]["x"] - 3000), 200)
        outro, = fe.desenhar([trecho((0, 0), (6000, 0), TOMADA, pavimento="1º Pavimento")], altura=100,
                             obstaculos={"Térreo": [meio]})
        self.assertAlmostEqual(outro["textos"][0]["x"], 3000)  # o obstáculo é de outro pavimento


class TestChamada(unittest.TestCase):
    CURTO = [trecho((0, 0), (500, 0), TOMADA + LUZ)]

    def test_trecho_curto_leva_a_fiacao_para_uma_chamada(self):
        item, = fe.desenhar(self.CURTO, altura=100)
        self.assertTrue(item["chamada"])
        inclinada, prateleira = item["segmentos"][:2]
        self.assertEqual(inclinada[:2], (250.0, 0.0))  # sai do meio do eletroduto
        self.assertEqual(inclinada[2:], prateleira[:2])
        self.assertAlmostEqual(prateleira[1], prateleira[3])  # horizontal
        for x1, y1, x2, y2 in tracos(item, 100):  # as marcas cruzam a prateleira, não o eletroduto
            self.assertAlmostEqual((y1 + y2) / 2, prateleira[1])
            self.assertTrue(min(prateleira[0], prateleira[2]) < x1 < max(prateleira[0], prateleira[2]))
        self.assertEqual([t["linhas"][0] for t in item["textos"]], ["C1", "C2"])  # da esquerda para a direita
        self.assertLess(item["textos"][0]["x"], item["textos"][1]["x"])

    def test_chamada_vai_para_o_lado_livre(self):
        parede = [fe.retangulo(-3000, 100, 3000, 3000)]
        embaixo, = fe.desenhar(self.CURTO, altura=100, obstaculos={"": parede})
        self.assertLess(embaixo["segmentos"][1][1], 0)
        em_cima, = fe.desenhar(self.CURTO, altura=100, obstaculos={"": [fe.retangulo(-3000, -3000, 3000, -100)]})
        self.assertGreater(em_cima["segmentos"][1][1], 0)

    def test_duas_chamadas_vizinhas_nao_se_cobrem(self):
        itens = fe.desenhar([trecho((0, 0), (500, 0), TOMADA + LUZ), trecho((0, 250), (500, 250), TOMADA + LUZ, dono="E2")],
                            altura=100)
        a, b = [i["area"] for i in itens]
        self.assertFalse(fe.cruzam(a, b))


class TestGeometria(unittest.TestCase):
    def test_cruzam(self):
        a = fe.retangulo(0, 0, 10, 10)
        self.assertTrue(fe.cruzam(a, fe.retangulo(5, 5, 20, 20)))
        self.assertFalse(fe.cruzam(a, fe.retangulo(11, 0, 20, 10)))
        self.assertTrue(fe.cruzam(a, [(-5, 5), (15, 5)]))  # segmento que atravessa
        self.assertFalse(fe.cruzam(a, [(12, -5), (25, 12)]))  # caixas envolventes separadas
        self.assertFalse(fe.cruzam(a, [(8, 20), (20, 8)]))  # as caixas envolventes se tocam, o segmento não

    def test_caixa_do_texto_girado(self):
        reto = fe.caixa_do_texto(0, 0, 0, ["C1 · 100 VA", "#2,5"], 100)
        self.assertEqual(min(p[0] for p in reto), 0)
        self.assertGreater(max(p[0] for p in reto), 500)
        self.assertLess(min(p[1] for p in reto), -90)  # a segunda linha fica embaixo da primeira
        girado = fe.caixa_do_texto(0, 0, 90, ["Ø3/4\""], 100)
        self.assertGreater(max(p[1] for p in girado), 200)


if __name__ == "__main__":
    unittest.main()
