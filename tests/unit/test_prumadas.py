"""Prumadas verticais (core/prumadas.py): trechos, eletrodutos pela ocupação, esquema, planta e 3D."""
import math
import re
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import ocupacao
from freecad.Circuits.core import prumadas as p


def predio(andares=6, unidades=4):
    return [p.andar("Térreo", 0, 0)] + [p.andar(f"{i}º Pavimento", 3000 * i, unidades) for i in range(1, andares + 1)]


class TestDimensionar(unittest.TestCase):
    def test_trechos_levam_as_unidades_de_cima(self):
        r = p.dimensionar(predio())
        energia = r["sistemas"]["energia"]
        self.assertEqual([t["dutos"] for t in energia["trechos"]], [24, 20, 16, 12, 8, 4])  # um por unidade
        self.assertEqual(energia["trechos"][0]["cabos"], 24 * 4)
        self.assertEqual(energia["trechos"][0]["comprimento"], 3.0)
        self.assertEqual(len(energia["derivacoes"]), 6)
        # o eletroduto de cada alimentador comporta os 4 cabos de 16 mm² pela taxa de 40 %
        nominal = energia["trechos"][0]["nominal"]
        self.assertTrue(ocupacao.comporta(nominal, [ocupacao.diametro_do_cabo(16)] * 4))

    def test_dados_e_interfone_repartem_em_eletrodutos_do_tamanho_escolhido(self):
        r = p.dimensionar(predio())
        dados = r["sistemas"]["dados"]["trechos"]
        self.assertEqual(dados[0]["cabos"], 48)
        self.assertTrue(all(t["nominal"] == "1 1/2" for t in dados))
        self.assertGreater(dados[0]["dutos"], dados[-1]["dutos"])
        self.assertTrue(all(t["taxa"] <= ocupacao.TAXA_TRES_OU_MAIS + 1e-9 for t in dados))
        interfone = r["sistemas"]["interfone"]["trechos"]
        self.assertEqual(interfone[0]["cabos"], 24)

    def test_emergencia_vai_a_todos_os_andares(self):
        andares = predio(3) + [p.andar("Cobertura", 12000, 0)]
        r = p.dimensionar(andares)
        emergencia = r["sistemas"]["emergencia"]
        self.assertEqual(len(emergencia["trechos"]), 4)  # até a cobertura, mesmo sem unidades
        self.assertEqual(emergencia["trechos"][0]["nominal"], "3/4")
        self.assertEqual(len(r["sistemas"]["energia"]["trechos"]), 3)  # a energia para no último com unidades

    def test_energia_em_eletrocalha(self):
        r = p.dimensionar(predio(), {"forma_energia": "Eletrocalha"})
        larguras = [t["eletrocalha"] for t in r["sistemas"]["energia"]["trechos"]]
        self.assertEqual(larguras, sorted(larguras, reverse=True))
        self.assertTrue(all(t["taxa"] <= p.TAXA_ELETROCALHA + 1e-9 for t in r["sistemas"]["energia"]["trechos"]))
        self.assertIn("Eletrocalha", p.descricao_trecho(r["sistemas"]["energia"]["trechos"][0]))

    def test_sistemas_escolhidos_e_poucos_andares(self):
        r = p.dimensionar(predio(), {"sistemas": ["interfone", "dados"]})
        self.assertEqual(list(r["sistemas"]), ["dados", "interfone"])  # na ordem de ORDEM
        self.assertTrue(p.dimensionar([p.andar("Térreo", 0, 4)])["avisos"])

    def test_materiais(self):
        linhas = p.materiais(p.dimensionar(predio()))
        itens = {(l[0], l[1]): l[3] for l in linhas}
        energia = p.SISTEMAS["energia"][0]
        self.assertAlmostEqual(itens[(energia, 'Eletroduto rígido Ø1"')], (24 + 20 + 16 + 12 + 8 + 4) * 3.0)
        self.assertEqual(itens[(energia, "Caixa de passagem do andar")], 6)
        # cabo: 4 condutores × (altura até o andar + 3 m de folga) × unidades
        esperado = 4 * sum((3.0 * i + 3.0) * 4 for i in range(1, 7))
        self.assertAlmostEqual(itens[(energia, "Cabo 16 mm² 750 V")], esperado)
        self.assertIn((p.SISTEMAS["emergencia"][0], "Cabo 2,5 mm² 750 V"), itens)


class TestDesenhos(unittest.TestCase):
    def test_esquema_vertical(self):
        r = p.dimensionar(predio(3))
        e = p.esquema(r)
        textos = [t[2] for t in e["textos"]]
        self.assertIn("ESQUEMA VERTICAL DAS PRUMADAS", textos)
        for origem in ("Centro de medição", "DG de telecomunicações", "Central de portaria"):
            self.assertIn(origem, textos)
        self.assertIn("+3,00", textos)
        self.assertTrue(any(t.startswith('12 × Ø') for t in textos))  # energia no primeiro trecho
        self.assertEqual(sum(1 for t in textos if t == "4 unid."), 3)  # rótulo de cada andar
        for ap in ("101", "104", "201", "304"):  # uma bolinha por apartamento em cada um dos 3 sistemas
            self.assertEqual(textos.count(ap), 3, ap)
        self.assertEqual(len(e["circulos"]), 4 * 3 * 3)

    def test_cabo_da_eletrica_no_texto_do_trecho(self):
        r = p.dimensionar(predio(3), {"secao_alimentador": 10.0})
        energia, dados, emergencia = (r["sistemas"][c]["trechos"] for c in ("energia", "dados", "emergencia"))
        self.assertTrue(p.descricao_trecho(energia[0]).endswith(" · 12 × (4 × 10 mm²)"))
        self.assertTrue(p.descricao_trecho(emergencia[0]).endswith(" · 3 × 2,5 mm²"))
        self.assertTrue(p.descricao_trecho(dados[0]).endswith("(24 cabos)"))
        self.assertIn(p.descricao_trecho(energia[0]), [t[2] for t in p.esquema(r)["textos"]])
        self.assertTrue(any("12 × (4 × 10 mm²) sobe" in t[2] for t in p.simbolo_planta(r, 0)["textos"]))
        calha = p.dimensionar(predio(3), {"forma_energia": "Eletrocalha"})["sistemas"]["energia"]["trechos"][0]
        self.assertTrue(p.descricao_trecho(calha).endswith("· 12 × (4 × 16 mm²)"))

    def test_memorial_mostra_o_cabo(self):
        from freecad.Circuits.core import memorial
        r = p.dimensionar(predio(3))
        _, blocos, _ = memorial._secao_prumadas({"prumadas": [{"nome": "P", "resultado": r, "materiais": [],
                                                              "esquema": p.esquema(r)}]})
        tabela = next(b for b in blocos if b[0] == "tabela")
        self.assertEqual(tabela[2][0][2], "12 × (4 × 16 mm²)")
        self.assertNotIn("mm²", tabela[2][0][3])

    def test_numeracao_dos_apartamentos(self):
        def numeros(*nomes, unidades=2):
            return list(p.numeracao([p.andar(n, i * 3000.0, unidades) for i, n in enumerate(nomes)]).values())
        self.assertEqual(numeros("Subsolo 2", "Subsolo 1", "Térreo", "1º Pavimento", "2º Pavimento"),
                         [["B201", "B202"], ["B101", "B102"], ["01", "02"], ["101", "102"], ["201", "202"]])
        # sem número no nome, vale a posição a partir do térreo
        self.assertEqual([n[0] for n in numeros("Subsubsolo", "Subsolo", "Terreo", "Tipo A", "Tipo B", "Cobertura")],
                         ["B201", "B101", "01", "101", "201", "301"])
        # o número do nome manda, e o mezanino não repete o do 1º pavimento
        self.assertEqual([n[0] for n in numeros("Térreo", "Mezanino", "1º Pavimento", "Pavimento 12")],
                         ["01", "M01", "101", "1201"])
        self.assertEqual([n[0] for n in numeros("1º Pavimento", "2º Pavimento")], ["101", "201"])
        self.assertEqual(p.numeracao([p.andar("Térreo", 0, 0)]), {"Térreo": []})
        self.assertEqual(p.numeracao([p.andar("Porão", -3000, 1), p.andar("Rua", 0, 1)]),
                         {"Porão": ["B101"], "Rua": ["01"]})

    def test_pavimento_mais_baixo_com_unidades_tambem_ganha_bolinhas(self):
        r = p.dimensionar([p.andar("Subsolo 1", -3000, 2), p.andar("Térreo", 0, 2), p.andar("1º Pavimento", 3000, 2)])
        textos = [t[2] for t in p.esquema(r)["textos"]]
        for ap in ("B101", "B102", "01", "02", "101", "102"):
            self.assertEqual(textos.count(ap), 3, ap)
        self.assertIn("B101", [t[2] for t in p.simbolo_planta(r, 0)["textos"]])

    def _bolinhas_certas(self, desenho, minimo):
        """Bolinhas sem se tocar, com o número dentro e sem linha por cima do número."""
        circulos = desenho["circulos"]
        for i, (x, y, r) in enumerate(circulos):
            for x2, y2, r2 in circulos[i + 1:]:
                self.assertGreater(math.hypot(x - x2, y - y2), r + r2)
        for x1, y1, x2, y2 in desenho["linhas"]:  # nenhuma ponta de seta em cima de uma bolinha
            for x, y, r in circulos:
                if r != p.RAIO_SIMBOLO_MM:
                    self.assertGreaterEqual(min(math.hypot(x1 - x, y1 - y), math.hypot(x2 - x, y2 - y)), r - 1e-6)
        for x, y, texto, altura, _ in desenho["textos"]:
            if not re.fullmatch(r"B?\d{2,4}", texto):
                continue
            self.assertGreaterEqual(altura, minimo)
            largura = len(texto) * altura * p.LARGURA_LETRA
            self.assertTrue(any(all(math.hypot(px - cx, py - cy) <= r for px in (x, x + largura)
                                    for py in (y, y + altura * 0.8)) for cx, cy, r in circulos), texto)
            for x1, y1, x2, y2 in desenho["linhas"]:
                if y1 == y2 and min(x1, x2) < x + largura and max(x1, x2) > x:
                    self.assertFalse(y < y1 < y + altura * 0.8, texto)

    def test_apartamentos_dos_dois_lados_da_prumada(self):
        self.assertEqual(p.dividir_lados(["101"]), ([], ["101"]))
        self.assertEqual(p.dividir_lados(["101", "102", "103"]), (["101"], ["102", "103"]))
        muitos = [str(i) for i in range(101, 141)]
        self.assertEqual(p.dividir_lados(muitos), ([], muitos))  # a faixa "101 a 140" fica inteira
        r = p.dimensionar(predio(2), {"sistemas": ["energia"]})
        e = p.esquema(r)
        eixo = next(x1 for x1, y1, x2, y2 in e["linhas"] if x1 == x2 and abs(y2 - y1) > 1500) + 20.0
        x = {t[2]: t[0] for t in e["textos"]}
        self.assertTrue(max(x["101"], x["102"]) < eixo < min(x["103"], x["104"]))
        x = {t[2]: t[0] for t in p.simbolo_planta(r, 1)["textos"]}
        self.assertTrue(max(x["101"], x["102"]) < x["E"] < min(x["103"], x["104"]))
        # o símbolo continua ao lado do shaft, sem passar por cima dele
        self.assertGreaterEqual(p.simbolo_girado(r, 1, 0.0)["limites"][0], 300.0)

    def test_bolinhas_do_esquema_fora_dos_outros_textos(self):
        for unidades in (4, 24):
            e = p.esquema(p.dimensionar(predio(3, unidades)))
            for x, y, texto, altura, _ in e["textos"]:
                if re.fullmatch(r"\d{3}", texto):
                    continue
                largura = len(texto) * altura * p.LARGURA_LETRA
                for cx, cy, raio in e["circulos"]:
                    dx = max(x - cx, 0.0, cx - x - largura)
                    dy = max(y - cy, 0.0, cy - y - altura)
                    self.assertGreaterEqual(math.hypot(dx, dy), raio, texto)

    def test_bolinhas_sem_sobrepor(self):
        for unidades in (1, 2, 3, 4, 8, 13, 24):
            r = p.dimensionar([p.andar("Subsolo 1", -3000, unidades), p.andar("Térreo", 0, 0),
                               p.andar("1º Pavimento", 3000, unidades), p.andar("12º Pavimento", 6000, unidades)])
            self._bolinhas_certas(p.esquema(r), 45.0)
            self._bolinhas_certas(p.simbolo_planta(r, 3), 45.0)

    def test_textos_do_esquema_nao_se_sobrepoem(self):
        e = p.esquema(p.dimensionar(predio(4)))

        def caixa(t):
            x, y, texto, altura, _ = t
            return x, y, x + len(texto) * altura * p.LARGURA_LETRA, y + altura
        caixas = [caixa(t) for t in e["textos"]]
        for i, (a0, b0, a1, b1) in enumerate(caixas):
            for c0, d0, c1, d1 in caixas[i + 1:]:
                self.assertFalse(a0 < c1 and c0 < a1 and b0 < d1 and d0 < b1, (e["textos"][i],))

    def test_leque_de_setas(self):
        rotulos = ["101", "102", "103", "104"]
        linhas, circulos, textos = p.leque_de_setas(0.0, 0.0, rotulos, 700.0, 80.0)
        self.assertEqual([t[2] for t in textos], rotulos)
        self.assertEqual(len({t[1] for t in textos}), 4)
        self.assertEqual((len(linhas), len(circulos)), (4 * 4, 4))
        muitas = p.leque_de_setas(0, 0, [str(i) for i in range(101, 141)], 700, 80)
        self.assertEqual(([t[2] for t in muitas[2]], muitas[1]), (["101 a 140"], []))
        self.assertEqual(p.leque_de_setas(0, 0, [], 700, 80), ([], [], []))

    def test_simbolo_em_planta_com_apartamentos(self):
        r = p.dimensionar(predio(3))
        andar = p.simbolo_planta(r, 2)
        self.assertEqual([t[2] for t in andar["textos"] if t[2].isdigit()], ["201", "202", "203", "204"])
        self.assertFalse([t for t in p.simbolo_planta(r, 0)["textos"] if t[2].isdigit()])  # origem sem unidades

    def test_simbolo_em_planta_por_andar(self):
        r = p.dimensionar(predio(3))
        base, meio, topo = (p.simbolo_planta(r, i) for i in (0, 2, 3))
        self.assertEqual(len(base["circulos"]), 4)
        self.assertTrue(any(t[2].endswith("sobe") for t in base["textos"]))
        self.assertTrue(any(t[2].endswith("passa") for t in meio["textos"]))
        self.assertTrue(any(t[2].endswith("chega") for t in topo["textos"]))
        self.assertEqual(p.simbolo_planta(r, 9)["circulos"], [])

    def test_pecas_3d(self):
        r = p.dimensionar(predio(2))
        pecas = p.pecas_3d(r)
        dutos = [x for x in pecas if x["tipo"] == "eletroduto" and x["cor_tipo"] == "energia"]
        self.assertEqual(len(dutos), 8 + 4)
        self.assertTrue(all(x["eixo"] == (0.0, 0.0, 1.0) and x["comprimento"] == 3000.0 for x in dutos))
        caixas = [x for x in pecas if x["tipo"] == "caixa"]
        self.assertEqual(len(caixas), 4 * 2)
        self.assertEqual(caixas[0]["origem"][2], 3000.0 + p.ALTURA_CAIXA_MM)
        xs = sorted({x["origem"][0] for x in caixas})
        self.assertEqual(len(xs), 4)  # um sistema ao lado do outro


if __name__ == "__main__":
    unittest.main()


class TestSimboloGirado(unittest.TestCase):
    def setUp(self):
        from freecad.Circuits.core import prumadas as p
        self.p = p
        andares = [p.andar("Térreo", 0, 0), p.andar("1º", 3000, 4), p.andar("2º", 6000, 4)]
        self.r = p.dimensionar(andares, {})

    def test_sem_rotacao_so_desloca(self):
        base = self.p.simbolo_planta(self.r, 0)
        girado = self.p.simbolo_girado(self.r, 0, 0.0)
        dx, dy = self.p.AFASTAMENTO_SIMBOLO_MM
        self.assertAlmostEqual(girado["circulos"][0][0], base["circulos"][0][0] + dx)
        self.assertAlmostEqual(girado["circulos"][0][1], base["circulos"][0][1] + dy)

    def test_noventa_graus_gira_o_afastamento_e_os_circulos(self):
        girado = self.p.simbolo_girado(self.r, 0, 90.0)
        dx, dy = self.p.AFASTAMENTO_SIMBOLO_MM
        x, y, _ = girado["circulos"][0]
        self.assertAlmostEqual(x, -dy, places=6)
        self.assertAlmostEqual(y, dx, places=6)
        segundo = girado["circulos"][1]
        self.assertAlmostEqual(segundo[0], x, places=6)  # o próximo sistema vai para +y
        self.assertGreater(segundo[1], y)
        self.assertTrue(all(abs(t[4] - 90.0) < 1e-9 for t in girado["textos"]))

    def test_texto_nunca_de_cabeca_para_baixo(self):
        for angulo in (135.0, 180.0, 225.0, -120.0):
            for t in self.p.simbolo_girado(self.r, 0, angulo)["textos"]:
                self.assertTrue(-90.0 <= t[4] <= 90.0, (angulo, t[4]))

    def test_texto_virado_ocupa_o_mesmo_lugar(self):
        desenho = {"linhas": [], "circulos": [], "textos": [(0.0, 0.0, "ABCD", 10.0, 0.0)], "limites": (0, 0, 1, 1)}
        x, y, _, _, angulo = self.p.girar(desenho, 180.0)["textos"][0]
        self.assertAlmostEqual(angulo, 0.0)
        self.assertAlmostEqual(x, -4 * 10.0 * self.p.LARGURA_LETRA)
        self.assertAlmostEqual(y, -10.0)
