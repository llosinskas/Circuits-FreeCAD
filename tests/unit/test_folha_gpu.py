"""Folha GPU (protótipo): do SVG das vistas do TechDraw aos blocos da placa de vídeo (core/folha_gpu.py)."""
import math
import unittest

import numpy as np

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import folha_gpu as f
from freecad.Circuits.core import folhas, tabelas_folha

SVG = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:freecad="http://x" xmlns:xlink="http://www.w3.org/1999/xlink">%s</svg>'


def ler(corpo, matriz=f.IDENTIDADE, **extra):
    return f.ler_svg(SVG % corpo, matriz, **extra)


def area(triangulos):
    t = np.array(triangulos, float).reshape(-1, 3, 2)
    a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    return float(np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2)


class TestRecorteNaFace(unittest.TestCase):
    """Hachura do TechDraw: os ladrilhos passam da face e são cortados pelo contorno dela."""
    QUADRADO = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
    FURO = [(4, 4), (6, 4), (6, 6), (4, 6), (4, 4)]

    def _linhas(self, pontos, contornos):
        forma = {"tipo": "linha", "linhas": [(pontos, False)], "cor": (0, 0, 0, 1), "largura": 0.1, "traco": (), "ponta": "butt"}
        return [linha for corte in f.recortar_na_face([forma], contornos) for linha, _ in corte["linhas"]]

    def test_linha_cortada_na_borda_e_no_furo(self):
        partes = self._linhas([(-5, 5), (15, 5)], [self.QUADRADO, self.FURO])
        self.assertEqual([[round(x, 6) for x, _ in p] for p in partes], [[0, 4], [6, 10]])

    def test_linha_de_fora_some_e_de_dentro_fica(self):
        self.assertEqual(self._linhas([(20, 0), (30, 5)], [self.QUADRADO]), [])
        self.assertEqual(self._linhas([(1, 1), (2, 3), (3, 1)], [self.QUADRADO]), [[(1, 1), (2, 3), (3, 1)]])

    def test_area_pelo_centro(self):
        def area(x):
            return {"tipo": "area", "contornos": [[(x, 1), (x + 1, 1), (x + 1, 2), (x, 1)]], "cor": (0, 0, 0, 1), "regra": "nonzero"}
        self.assertEqual(f.recortar_na_face([area(1), area(20)], [self.QUADRADO]), [area(1)])


class TestLerSvg(unittest.TestCase):
    def test_caminho_com_fundo_e_contorno(self):
        fundo, traco = ler('<path d="M 0 0 L 10 0 L 10 5 L 0 5 Z" fill="#ff0000" stroke="#000000" stroke-width="0.5"/>')
        self.assertEqual((fundo["tipo"], fundo["cor"]), ("area", (1.0, 0.0, 0.0, 1.0)))
        self.assertEqual(traco["tipo"], "linha")
        self.assertEqual(traco["largura"], 0.5)
        pontos, fechada = traco["linhas"][0]
        self.assertTrue(fechada)
        self.assertEqual(pontos, [(0, 0), (10, 0), (10, 5), (0, 5), (0, 0)])

    def test_estilo_vale_mais_que_o_atributo_e_desce_dos_grupos(self):
        traco, = ler('<g style="stroke:#0000ff;fill:none"><path d="M0,0 H4" stroke-width="8 px" '
                     'style="stroke-width:2;stroke-dasharray:3,1;stroke-linecap:square"/></g>')
        self.assertEqual((traco["cor"][:3], traco["largura"], traco["traco"], traco["ponta"]),
                         ((0, 0, 1), 2.0, (3.0, 1.0), "square"))

    def test_transformacoes_encadeadas(self):
        traco, = ler('<g transform="scale(10)"><g transform ="scale(1,-1)"><path d="M 1 2 L 3 2" stroke="black" '
                     'fill="none" stroke-width="0.1"/></g></g>', (0.1, 0, 0, -0.1, 100, 50))
        self.assertTrue(np.allclose(traco["linhas"][0][0], [(101, 52), (103, 52)]))
        self.assertAlmostEqual(traco["largura"], 0.1)

    def test_formas_simples(self):
        fundo, traco = ler('<rect x="1" y="2" width="3" height="4" style="fill:#fff;stroke:#000;stroke-width:0.35"/>')
        self.assertEqual(traco["linhas"][0][0], [(1, 2), (4, 2), (4, 6), (1, 6), (1, 2)])
        self.assertEqual(fundo["cor"], (1, 1, 1, 1))
        traco, = ler('<circle cx="5" cy="5" r="2" stroke="#000" stroke-width="0.1" fill="none"/>')
        for x, y in traco["linhas"][0][0]:
            self.assertAlmostEqual(math.hypot(x - 5, y - 5), 2)
        traco, = ler('<line x1="0" y1="1" x2="2" y2="3" stroke="#000"/>')
        self.assertEqual(traco["linhas"][0], ([(0, 1), (2, 3)], False))

    def test_curvas(self):
        arco, = ler('<path d="M 10 0 A 10 10 0 0 1 0 10" stroke="#000" fill="none"/>')
        pontos = arco["linhas"][0][0]
        self.assertGreater(len(pontos), 10)
        for x, y in pontos:
            self.assertAlmostEqual(math.hypot(x, y), 10, places=5)
        curva, = ler('<path d="m 0 0 c 0 5 10 5 10 0 q 5 -5 10 0" stroke="#000" fill="none"/>')
        pontos = curva["linhas"][0][0]
        self.assertAlmostEqual(max(y for _, y in pontos), 3.75, places=2)
        self.assertAlmostEqual(min(y for _, y in pontos), -2.5, places=2)
        self.assertTrue(np.allclose(pontos[-1], (20, 0)))

    def test_varios_contornos_e_comandos_relativos(self):
        fundo, = ler('<path d="M0,0 h10 v10 h-10 z m2,2 l0,6 6,0 0,-6 z" fill="#000" fill-rule="evenodd"/>')
        self.assertEqual(fundo["regra"], "evenodd")
        self.assertEqual(fundo["contornos"][1][0], (2, 2))

    def test_sem_pintura_nao_vira_nada(self):
        self.assertEqual(ler('<path d="M0 0 L1 1" fill="none" stroke="none"/><defs><path d="M0 0 L9 9" stroke="#000"/>'
                             '</defs><path d="" stroke="#000"/>'), [])

    def test_texto(self):
        t, = ler('<g transform="scale(1,-1)"><text stroke-width="0" stroke="none" fill="#00ff00" font-size="2.5" '
                 'font-weight="bold" style="text-anchor:middle;font-family:sans" '
                 'transform="rotate(90,3,4) translate(3,4) scale(1,-1)">\nA &amp;  B</text></g>', (1, 0, 0, -1, 0, 0))
        self.assertEqual((t["texto"], t["ancora"], t["altura"]), ("A & B", "middle", 2.5))
        self.assertEqual(t["fonte"], "sans|negrito")
        a, b, c, d, x, y = t["matriz"]
        self.assertTrue(np.allclose((x, y), (3, 4)))
        self.assertTrue(np.allclose((a, b), (0, 1)))  # o texto sobe

    def test_campo_editavel_recebe_o_texto_da_folha(self):
        corpo = ('<text freecad:editable="Projeto" x="1" y="2" style="font-size:5px"><tspan> </tspan></text>'
                 '<text freecad:editable="Obra" x="1" y="9"><tspan>antigo</tspan></text>')
        textos = ler(corpo, valores={"Projeto": "Casa <1>"})
        self.assertEqual([t["texto"] for t in textos], ["Casa <1>", "antigo"])
        self.assertEqual(textos[0]["matriz"][4:], (1, 2))

    def test_imagem(self):
        i, = ler('<image x="1" y="2" width="30" height="10" xlink:href="data:image/png;base64,QUJD"/>')
        self.assertEqual((i["tipo"], i["dados"]), ("imagem", b"ABC"))
        self.assertEqual(i["matriz"], (30, 0, 0, 10, 1, 2))

    def test_modelo_da_bancada(self):
        svg = folhas.modelo_svg("A3")
        largura, altura, matriz = f.pagina(svg)
        self.assertEqual((largura, altura), (420, 297))
        formas = f.ler_svg(svg, matriz, {"Projeto": "Obra"})
        x0, y0, x1, y1 = f.limites([i for i in formas if i["tipo"] == "linha"])
        self.assertTrue(np.allclose((x0, y0, x1, y1), (25, 7, 413, 290)))  # Y para cima
        self.assertIn("Obra", [i["texto"] for i in formas if i["tipo"] == "texto"])

    def test_pagina_com_outra_unidade(self):
        largura, altura, matriz = f.pagina('<svg width="100mm" height="50mm" viewBox="0 0 1000 500"/>')
        self.assertEqual((largura, altura), (100, 50))
        self.assertTrue(np.allclose(f.aplicar(matriz, 1000, 500), (100, 0)))

    def test_svg_quebrado(self):
        self.assertEqual(f.ler_svg("<svg><path", f.IDENTIDADE), [])
        self.assertEqual(f.ler_svg("", f.IDENTIDADE), [])

    def test_tabela_dividida(self):
        celula = dict(texto="Cabo", negrito=False, fundo="#ffee00", alinhamento="esquerda")
        tabela = {"larguras": [20.0], "linhas": [{"altura": 6.0, "celulas": [celula]}]}
        formas = ler(tabelas_folha.svg(tabela, [[(0, False)]]))
        self.assertEqual({i["tipo"] for i in formas}, {"area", "linha", "texto"})


class TestTriangular(unittest.TestCase):
    def test_convexo(self):
        self.assertAlmostEqual(area(f.triangular([[(0, 0), (10, 0), (10, 5), (0, 5), (0, 0)]])), 50)

    def test_concavo(self):
        self.assertAlmostEqual(area(f.triangular([[(0, 0), (10, 0), (10, 10), (5, 2), (0, 10)]])), 60)

    def test_furo(self):
        fora = [(0, 0), (10, 0), (10, 10), (0, 10)]
        furo = [(2, 2), (8, 2), (8, 8), (2, 8)]
        self.assertAlmostEqual(area(f.triangular([fora, furo], "evenodd")), 64)
        self.assertAlmostEqual(area(f.triangular([fora, furo], "nonzero")), 100)
        self.assertAlmostEqual(area(f.triangular([fora, furo[::-1]], "nonzero")), 64)

    def test_sem_area(self):
        self.assertEqual(len(f.triangular([[(0, 0), (10, 0), (10, 0), (0, 0)]])), 0)
        self.assertEqual(len(f.triangular([[(0, 0), (1, 1)]])), 0)


class TestTracejar(unittest.TestCase):
    def test_os_tracos_seguem_pelos_cantos(self):
        partes = f.tracejar([(0, 0), (4, 0), (4, 4)], (3, 2))
        self.assertEqual(partes, [[(0, 0), (3, 0)], [(4, 1), (4, 4)]])
        self.assertEqual(f.tracejar([(0, 0), (4, 0), (4, 4)], (5, 1)), [[(0, 0), (4, 0), (4, 1)], [(4, 2), (4, 4)]])

    def test_linha_cheia(self):
        self.assertEqual(f.tracejar([(0, 0), (4, 0)], ()), [[(0, 0), (4, 0)]])
        self.assertEqual(f.tracejar([(0, 0), (4, 0)], (0, 0)), [[(0, 0), (4, 0)]])


class TestRecortar(unittest.TestCase):
    CAIXA = (0, 0, 10, 10)

    def test_linha(self):
        linha = {"tipo": "linha", "linhas": [([(-5, 5), (5, 5), (5, 15), (20, 15)], False)], "cor": (0, 0, 0, 1),
                 "largura": 1, "traco": (), "ponta": "butt"}
        cortada, = f.recortar([linha], self.CAIXA)
        self.assertEqual(cortada["linhas"], [([(0, 5), (5, 5), (5, 10)], False)])

    def test_area(self):
        fundo = {"tipo": "area", "contornos": [[(-5, -5), (5, -5), (5, 5), (-5, 5)]], "cor": (0, 0, 0, 1), "regra": "evenodd"}
        cortado, = f.recortar([fundo], self.CAIXA)
        self.assertAlmostEqual(area(f.triangular(cortado["contornos"])), 25)
        fora = dict(fundo, contornos=[[(20, 20), (30, 20), (30, 30)]])
        self.assertEqual(f.recortar([fora], self.CAIXA), [])


MEDIDAS = {("sans", "ab"): (100.0, 50.0, 40.0, (0.0, 0.0, 1.0, 1.0))}


def tracos(cena):
    """As linhas das vistas, sem a borda do papel (número 0)."""
    return cena["linhas"][cena["linhas"]["ident"] > 0]


def texto(**extra):
    return dict({"tipo": "texto", "texto": "ab", "fonte": "sans", "altura": 4.0, "ancora": "start",
                 "cor": (0, 0, 0, 1), "matriz": (1, 0, 0, -1, 10, 20)}, **extra)


class TestMontar(unittest.TestCase):
    def linha(self, **extra):
        return dict({"tipo": "linha", "linhas": [([(0, 0), (10, 0)], False)], "cor": (0, 0, 0, 1), "largura": 0.5,
                     "traco": (), "ponta": "square"}, **extra)

    def fundo(self):
        return {"tipo": "area", "contornos": [[(0, 0), (10, 0), (10, 10), (0, 10)]], "cor": (1, 0, 0, 1), "regra": "evenodd"}

    def test_o_que_vem_depois_fica_por_cima(self):
        cena = f.montar([(1, [self.linha(), self.fundo(), self.linha()])], (100, 50), {}, 48)
        z = tracos(cena)["p0"][:, 2]
        fundo = cena["vertices"][cena["vertices"]["ident"] == 1]["pos"][:, 2]
        self.assertLess(z[0], fundo.min())
        self.assertLess(fundo.max(), z[1])
        papel = cena["vertices"][cena["vertices"]["ident"] == 0]
        self.assertLess(papel["pos"][:, 2].max(), z[0])
        self.assertEqual(cena["limites"][0][:2], (0, 0))
        self.assertEqual(cena["limites"][1][:2], (100, 50))
        self.assertEqual(cena["centro"][:2], (50, 25))
        self.assertEqual(cena["opacos"], len(cena["indices"]))

    def test_espessura_em_mm_e_ponta_reta(self):
        cena = f.montar([(1, [self.linha(ponta="butt")])], (100, 50), {}, 48)
        l = tracos(cena)[0]
        self.assertAlmostEqual(float(l["largura"]), 0.5)
        # a placa estica a linha meia espessura em cada ponta: a ponta reta começa antes
        self.assertTrue(np.allclose((l["p0"][0] + 50, l["p1"][0] + 50), (0.25, 9.75)))
        quadrada = f.montar([(1, [self.linha()])], (100, 50), {}, 48)
        quadrada = tracos(quadrada)[0]
        self.assertTrue(np.allclose((quadrada["p0"][0] + 50, quadrada["p1"][0] + 50), (0, 10)))

    def test_tracejado(self):
        cena = f.montar([(1, [self.linha(traco=(3, 2))])], (100, 50), {}, 48)
        self.assertEqual(len(tracos(cena)), 2)
        self.assertTrue((cena["linhas"]["traco"] == 0).all())

    def test_texto_na_linha_de_base(self):
        cena = f.montar([(3, [texto(ancora="middle")])], (100, 50), MEDIDAS, 50)
        t = cena["textos"][0]
        self.assertEqual(int(t["ident"]), 3)
        self.assertTrue(np.allclose(t["lado"][:2], (8, 0)))
        self.assertTrue(np.allclose(t["alto"][:2], (0, 4)))
        self.assertTrue(np.allclose(t["pos"][:2] + (50, 25), (10 - 4, 20 - 0.8)))

    def test_texto_recortado(self):
        solto, = f.recortar([texto()], (0, 0, 14, 21))
        cena = f.montar([(1, [solto])], (100, 50), MEDIDAS, 50)
        t = cena["textos"][0]
        self.assertAlmostEqual(float(t["lado"][0]), 4)  # metade da largura
        self.assertTrue(np.allclose(t["uv"], (0, (23.2 - 21) / 4, 0.5, 1), atol=1e-5))
        fora, = f.recortar([texto()], (50, 0, 60, 21))
        self.assertEqual(len(f.montar([(1, [fora])], (100, 50), MEDIDAS, 50)["textos"]), 0)

    def test_imagem_em_faixas_da_mesma_cor(self):
        pixels = np.array([[[255, 0, 0, 255]] * 3 + [[0, 0, 255, 255]], [[255, 255, 255, 0]] * 4], "u1")
        i = {"tipo": "imagem", "dados": b"", "matriz": (4, 0, 0, -2, 10, 20), "pixels": pixels}
        cena = f.montar([(1, [i])], (100, 50), {}, 48)
        v = cena["vertices"][cena["vertices"]["ident"] == 1]
        self.assertEqual(len(v), 12)  # duas faixas; o transparente não é desenhado
        self.assertEqual(sorted({tuple(c) for c in v["cor"][:, :3].tolist()}), [(0, 0, 255), (255, 0, 0)])
        x, y = v["pos"][:, 0] + 50, v["pos"][:, 1] + 25
        self.assertTrue(np.allclose((x.min(), x.max(), y.min(), y.max()), (10, 14, 19, 20)))

    def test_molduras_das_vistas(self):
        cena = f.montar([(1, [])], (100, 50), {}, 48, molduras=[(2, (10, 10, 30, 20))])
        self.assertEqual(tracos(cena)["ident"].tolist(), [2] * 4)

    def test_folha_vazia(self):
        cena = f.montar([], (100, 50), {}, 48)
        self.assertEqual((len(tracos(cena)), len(cena["textos"])), (0, 0))
        self.assertGreater(len(cena["indices"]), 0)


class TestVistas(unittest.TestCase):
    def test_a_menor_vista_sob_o_cursor(self):
        caixas = {1: (0, 0, 100, 100), 2: (10, 10, 20, 20)}
        self.assertEqual(f.vista_no_ponto(caixas, 15, 15), 2)
        self.assertEqual(f.vista_no_ponto(caixas, 50, 50), 1)
        self.assertEqual(f.vista_no_ponto(caixas, 150, 50), 0)

    def test_matriz_da_vista(self):
        """O TechDraw põe o centro do desenho no X, Y da vista, com Y para cima na folha."""
        m = f.matriz_da_vista((100, 200, 40, 20), 0.5, 300, 150)
        self.assertTrue(np.allclose(f.aplicar(m, 120, 210), (300, 150)))
        self.assertTrue(np.allclose(f.aplicar(m, 100, 200), (290, 155)))
        girada = f.matriz_da_vista((0, 0, 0, 0), 1, 0, 0, 90)
        self.assertTrue(np.allclose(f.aplicar(girada, 1, 0), (0, 1)))


if __name__ == "__main__":
    unittest.main()
