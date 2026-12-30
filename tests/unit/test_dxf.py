"""Leitura de desenhos DXF (core/dxf.py)."""
import math
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import dxf


def pares(*itens):
    return "".join(f"{codigo}\n{valor}\n" for codigo, valor in itens)


def arquivo(entidades, camadas="", blocos="", unidade=None, codigo="utf-8", versao="AC1027"):
    cabecalho = pares((9, "$ACADVER"), (1, versao), (9, "$DWGCODEPAGE"), (3, "ANSI_1252"))
    if unidade is not None:
        cabecalho += pares((9, "$INSUNITS"), (70, unidade))
    texto = "".join(pares((0, "SECTION"), (2, nome)) + corpo + pares((0, "ENDSEC")) for nome, corpo in (
        ("HEADER", cabecalho), ("TABLES", pares((0, "TABLE"), (2, "LAYER")) + camadas + pares((0, "ENDTAB"))),
        ("BLOCKS", blocos), ("ENTITIES", entidades))) + pares((0, "EOF"))
    return texto.encode(codigo)


def linha(camada, x0, y0, x1, y1):
    return pares((0, "LINE"), (8, camada), (10, x0), (20, y0), (11, x1), (21, y1))


def bloco(nome, corpo, x=0, y=0):
    return pares((0, "BLOCK"), (8, "0"), (2, nome), (10, x), (20, y)) + corpo + pares((0, "ENDBLK"))


class Base(unittest.TestCase):
    def perto(self, a, b):
        self.assertEqual(len(a), len(b))
        for p, q in zip(a, b):
            self.assertAlmostEqual(p[0], q[0], 6)
            self.assertAlmostEqual(p[1], q[1], 6)


class TestFormas(Base):
    def formas(self, entidades, camada="A", **k):
        return dxf.ler(arquivo(entidades, **k))["formas"].get(camada, [])

    def test_linha_na_camada_dela(self):
        self.assertEqual(self.formas(linha("A", 0, 0, 10, 5)), [("linha", [(0.0, 0.0), (10.0, 5.0)])])

    def test_polilinha_fechada_com_arco(self):
        formas = self.formas(pares((0, "LWPOLYLINE"), (8, "A"), (90, 3), (70, 1), (10, 0), (20, 0), (10, 10), (20, 0),
                                   (42, 1), (10, 10), (20, 10)))
        self.assertEqual([f[0] for f in formas], ["linha", "arco", "linha"])
        self.perto(formas[1][1], [(10, 0), (15, 5), (10, 10)])  # meia-volta à direita de quem sobe (anti-horário)
        self.perto(formas[2][1], [(10, 10), (0, 0)])

    def test_polilinha_antiga(self):
        vertices = "".join(pares((0, "VERTEX"), (8, "A"), (10, x), (20, 0)) for x in (0, 5, 9))
        formas = self.formas(pares((0, "POLYLINE"), (8, "A"), (66, 1), (70, 0)) + vertices + pares((0, "SEQEND")))
        self.assertEqual(formas, [("linha", [(0.0, 0.0), (5.0, 0.0), (9.0, 0.0)])])

    def test_arco_e_circulo(self):
        formas = self.formas(pares((0, "ARC"), (8, "A"), (10, 0), (20, 0), (40, 2), (50, 270), (51, 90)) +
                             pares((0, "CIRCLE"), (8, "A"), (10, 1), (20, 1), (40, 3)))
        self.perto(formas[0][1], [(0, -2), (2, 0), (0, 2)])
        self.assertEqual(formas[1], ("circulo", (1.0, 1.0), 3.0))

    def test_arco_espelhado_pela_normal(self):
        formas = self.formas(pares((0, "ARC"), (8, "A"), (10, 0), (20, 0), (40, 2), (50, 0), (51, 90), (230, -1)))
        self.perto(formas[0][1], [(-2, 0), (-math.sqrt(2), math.sqrt(2)), (0, 2)])

    def test_elipse_e_spline(self):
        elipse = self.formas(pares((0, "ELLIPSE"), (8, "A"), (10, 0), (20, 0), (11, 4), (21, 0), (40, 0.5), (41, 0),
                                   (42, math.tau)))[0][1]
        self.assertAlmostEqual(max(y for _, y in elipse), 2.0, 2)
        self.perto([elipse[0], elipse[-1]], [(4, 0), (4, 0)])
        nos = [(40, v) for v in (0, 0, 0, 0, 1, 1, 1, 1)]
        spline = self.formas(pares((0, "SPLINE"), (8, "A"), (71, 3), *nos, (10, 0), (20, 0), (10, 0), (20, 4), (10, 4),
                                   (20, 4), (10, 4), (20, 0)))[0][1]
        self.perto([spline[0], spline[len(spline) // 2], spline[-1]], [(0, 0), (2, 3), (4, 0)])

    def test_solido_e_linha_dupla(self):
        solido = self.formas(pares((0, "SOLID"), (8, "A"), (10, 0), (20, 0), (11, 2), (21, 0), (12, 0), (22, 1),
                                   (13, 2), (23, 1)))
        self.perto(solido[0][1], [(0, 0), (2, 0), (2, 1), (0, 1), (0, 0)])
        dupla = self.formas(pares((0, "MLINE"), (8, "A"), (71, 0), (72, 2), (73, 2), (10, 0), (20, 0),
                                  (11, 0), (21, 0), (12, 1), (22, 0), (13, 0), (23, 1), (74, 1), (41, 5), (75, 0),
                                  (74, 1), (41, -5), (75, 0),
                                  (11, 100), (21, 0), (12, 1), (22, 0), (13, 0), (23, 1), (74, 1), (41, 5), (75, 0),
                                  (74, 1), (41, -5), (75, 0)))
        self.perto(dupla[0][1], [(0, 5), (100, 5)])
        self.perto(dupla[1][1], [(0, -5), (100, -5)])

    def test_espaco_do_papel_e_invisiveis_ficam_de_fora(self):
        self.assertEqual(self.formas(pares((0, "LINE"), (8, "A"), (67, 1), (10, 0), (20, 0), (11, 1), (21, 1)) +
                                     pares((0, "LINE"), (8, "A"), (60, 1), (10, 0), (20, 0), (11, 1), (21, 1))), [])

    def test_bloco_girado_na_camada_da_insercao(self):
        blocos = bloco("P", linha("0", 1, 0, 3, 0) + linha("B", 1, 0, 1, 1), x=1)
        entidades = pares((0, "INSERT"), (8, "A"), (2, "p"), (10, 10), (20, 20), (41, 2), (42, 2), (50, 90))
        lido = dxf.ler(arquivo(entidades, blocos=blocos))
        self.perto(lido["formas"]["A"][0][1], [(10, 20), (10, 24)])
        self.perto(lido["formas"]["B"][0][1], [(10, 20), (8, 20)])

    def test_bloco_repetido_em_grade_e_bloco_dentro_de_bloco(self):
        blocos = bloco("X", linha("0", 0, 0, 1, 0)) + bloco("Y", pares((0, "INSERT"), (8, "0"), (2, "X"), (10, 5),
                                                                       (20, 0)))
        formas = self.formas(pares((0, "INSERT"), (8, "A"), (2, "Y"), (10, 0), (20, 0), (70, 2), (71, 2), (44, 10),
                                   (45, 20)), blocos=blocos)
        self.assertEqual(sorted(f[1][0] for f in formas), [(5.0, 0.0), (5.0, 20.0), (15.0, 0.0), (15.0, 20.0)])

    def test_bloco_que_se_contem_nao_trava(self):
        blocos = bloco("X", pares((0, "INSERT"), (8, "0"), (2, "X")) + linha("0", 0, 0, 1, 0))
        self.assertTrue(self.formas(pares((0, "INSERT"), (8, "A"), (2, "X")), blocos=blocos))

    def test_circulo_deformado_vira_linha(self):
        blocos = bloco("C", pares((0, "CIRCLE"), (8, "0"), (10, 0), (20, 0), (40, 1)))
        tipo, pontos = self.formas(pares((0, "INSERT"), (8, "A"), (2, "C"), (41, 3), (42, 1)), blocos=blocos)[0]
        self.assertEqual(tipo, "linha")
        self.assertAlmostEqual(max(x for x, _ in pontos), 3.0, 6)

    def test_cota_sai_do_bloco_dela(self):
        blocos = bloco("*D1", linha("0", 7, 7, 8, 8))
        self.assertEqual(len(self.formas(pares((0, "DIMENSION"), (8, "A"), (2, "*D1"), (10, 50), (20, 50)),
                                         blocos=blocos)), 1)

    def test_o_que_nao_e_lido_e_contado(self):
        lido = dxf.ler(arquivo(pares((0, "HATCH"), (8, "A")) * 2 + pares((0, "AEC_WALL"), (8, "A"))))
        self.assertEqual(lido["ignorados"], {"HATCH": 2, "AEC_WALL": 1})


class TestTextos(Base):
    def texto(self, *itens, **k):
        return dxf.ler(arquivo(pares(*itens), **k))["textos"][0]

    def test_texto_simples(self):
        t = self.texto((0, "TEXT"), (8, "A"), (10, 1), (20, 2), (40, 3), (1, "%%c25 90%%d"), (50, 30))
        self.assertEqual((t["linhas"], t["altura"], t["alinhamento"]), (["Ø25 90°"], 3.0, "Left"))
        self.assertAlmostEqual(t["angulo"], 30.0)

    def test_texto_no_meio_usa_o_segundo_ponto(self):
        t = self.texto((0, "TEXT"), (8, "A"), (10, 0), (20, 0), (11, 10), (21, 10), (40, 2), (72, 1), (73, 2), (1, "X"))
        self.assertEqual((t["x"], t["y"], t["alinhamento"]), (10.0, 9.0, "Center"))

    def test_mtext(self):
        t = self.texto((0, "MTEXT"), (8, "A"), (10, 0), (20, 0), (40, 2), (71, 1), (3, "{\\fArial|b0;Quarto}\\P"),
                       (1, "12 m\\S2^; \\{a\\}"))
        self.assertEqual(t["linhas"], ["Quarto", "12 m2 {a}"])
        self.assertEqual((t["x"], t["y"]), (0.0, -2.0))  # preso pelo alto: a base da 1ª linha fica uma altura abaixo

    def test_atributo_do_bloco(self):
        t = self.texto((0, "INSERT"), (8, "A"), (66, 1), (2, "X"), (0, "ATTRIB"), (8, "0"), (10, 4), (20, 5), (40, 1),
                       (1, "P1"), (0, "SEQEND"), blocos=bloco("X", ""))
        self.assertEqual((t["linhas"], t["x"], t["camada"]), (["P1"], 4.0, "A"))

    def test_acentos_de_arquivo_antigo(self):
        itens = ((0, "TEXT"), (8, "A"), (10, 0), (20, 0), (40, 1), (1, "Salão \\U+00B2"))
        self.assertEqual(self.texto(*itens, codigo="cp1252", versao="AC1015")["linhas"], ["Salão ²"])


class TestCamadasEMedidas(Base):
    def test_cor_e_visibilidade(self):
        camadas = "".join(pares((0, "LAYER"), (2, nome), (70, marca), (62, cor)) for nome, marca, cor in (
            ("A", 0, 1), ("B", 1, 3), ("C", 0, -5), ("D", 0, 7)))
        lidas = dxf.ler(arquivo("", camadas=camadas))["camadas"]
        self.assertEqual({n: c["visivel"] for n, c in lidas.items()}, {"A": True, "B": False, "C": False, "D": True})
        self.assertEqual(lidas["A"]["cor"], (1.0, 0.0, 0.0))
        self.assertEqual(lidas["D"]["cor"], (0.0, 0.0, 0.0))  # branco do CAD, sobre o fundo claro

    def test_cores_da_tabela(self):
        self.assertEqual(dxf.cor_aci(5), (0.0, 0.0, 1.0))
        self.assertEqual(dxf.cor_aci(10), (1.0, 0.0, 0.0))
        self.assertAlmostEqual(dxf.cor_aci(252)[0], 0.51, 1)

    def test_linha_solta_no_arquivo_nao_perde_o_resto(self):
        """O LibreDWG parte um texto comprido sem repetir o código dele."""
        solto = pares((0, "MTEXT"), (8, "A"), (40, 1), (1, "começo")) + "resto do texto\n"
        self.assertEqual(len(dxf.ler(arquivo(solto + linha("B", 0, 0, 1, 1)))["formas"]["B"]), 1)

    def test_limites_e_ajuste(self):
        lido = dxf.ler(arquivo(linha("A", 100, 50, 108, 56) + pares((0, "TEXT"), (8, "A"), (10, 101), (20, 51), (40, .2),
                                                                      (1, "x"))))
        self.assertEqual(dxf.limites(lido), (100.0, 50.0, 108.0, 56.0))
        novo = dxf.ajustar(lido, 1000.0, (100.0, 50.0))
        self.assertEqual(novo["formas"]["A"], [("linha", [(0.0, 0.0), (8000.0, 6000.0)])])
        self.assertEqual((novo["textos"][0]["x"], novo["textos"][0]["altura"]), (1000.0, 200.0))

    def test_limites_so_das_camadas_pedidas(self):
        lido = dxf.ler(arquivo(linha("A", 0, 0, 1, 1) + linha("B", 0, 0, 9, 9)))
        self.assertEqual(dxf.limites(lido, {"A"}), (0.0, 0.0, 1.0, 1.0))
        self.assertIsNone(dxf.limites(lido, set()))

    def test_unidade_sugerida(self):
        self.assertEqual(dxf.sugerir_unidade(6, 8, 6), "m")
        self.assertEqual(dxf.sugerir_unidade(4, 8000, 6000), "mm")
        self.assertEqual(dxf.sugerir_unidade(4, 8, 6), "m")  # diz mm, mas daria uma casa de 8 mm
        self.assertEqual(dxf.sugerir_unidade(None, 800, 600), "cm")
        self.assertEqual(dxf.sugerir_unidade(0, 8000, 6000), "mm")

    def test_camada_com_outra_grafia_e_a_mesma(self):
        camadas = pares((0, "LAYER"), (2, "Paredes"), (70, 0), (62, 1))
        lido = dxf.ler(arquivo(linha("PAREDES", 0, 0, 1, 1), camadas=camadas))
        self.assertEqual((list(lido["formas"]), list(lido["camadas"])), (["Paredes"], ["Paredes"]))

    def test_origem_sugerida(self):
        perto, longe = (0.0, 0.0, 8.0, 6.0), (300000.0, 7000000.0, 300008.0, 7000006.0)
        self.assertEqual(dxf.origem_sugerida(perto, 1000.0), "arquivo")
        self.assertEqual(dxf.origem_sugerida(longe, 1000.0), "canto")  # coordenadas de topografia: a vista treme

    def test_camada_grande_dividida_em_regioes(self):
        formas = [("linha", [(x * 10.0, y * 10.0), (x * 10.0 + 5, y * 10.0)]) for x in range(40) for y in range(10)]
        regioes = dxf.regioes(formas, limite=100)
        self.assertEqual(sorted(map(repr, sum(regioes, []))), sorted(map(repr, formas)))  # nada some nem se repete
        self.assertEqual([len(r) for r in regioes], [100] * 4)
        for r in regioes:  # cada uma ocupa só o pedaço dela, não o desenho inteiro
            xs = [f[1][0][0] for f in r]
            self.assertLess(max(xs) - min(xs), 100)

    def test_camada_pequena_fica_inteira(self):
        formas = [("linha", [(0, 0), (1, 0)]), ("circulo", (5, 5), 2.0)]
        self.assertEqual(dxf.regioes(formas), [formas])
        self.assertEqual(dxf.regioes([]), [])

    def test_regioes_contam_os_trechos_e_nao_repartem_uma_polilinha(self):
        comprida = ("linha", [(i, 0) for i in range(500)])
        self.assertEqual(dxf.regioes([comprida], limite=100), [[comprida]])
        iguais = [("circulo", (0, 0), 1.0)] * 9
        self.assertLessEqual(max(len(r) for r in dxf.regioes(iguais, limite=dxf.TRECHOS_DO_CIRCULO * 2)), 2)

    def test_arquivos_que_nao_da_para_ler(self):
        with self.assertRaisesRegex(ValueError, "binário"):
            dxf.ler(b"AutoCAD Binary DXF\r\n\x1a\x00")
        with self.assertRaisesRegex(ValueError, "não é um DXF"):
            dxf.ler(b"AC1027 qualquer coisa")


if __name__ == "__main__":
    unittest.main()
