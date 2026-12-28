"""SPDA externo pela NBR 5419 (core.spda) e a seção do memorial."""
import math
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import memorial
from freecad.Circuits.core import spda as s

RETANGULO = [(0, 0), (20000, 0), (20000, 12000), (0, 12000)]
EM_L = [(0, 0), (20000, 0), (20000, 6000), (8000, 6000), (8000, 14000), (0, 14000)]


class TestPoligono(unittest.TestCase):
    def test_normalizar_fecha_e_orienta(self):
        horario = list(reversed(RETANGULO)) + [RETANGULO[-1]]  # ponto repetido no fim
        pontos = s.normalizar(horario)
        self.assertEqual(len(pontos), 4)
        self.assertGreater(s.area(pontos), 0)  # anti-horário
        with self.assertRaisesRegex(ValueError, "forma fechada"):
            s.normalizar([(0, 0), (1000, 0)])

    def test_anel_deslocado_para_fora(self):
        anel = s.deslocar(s.normalizar(RETANGULO), 1000.0)
        self.assertEqual(sorted(anel), sorted([(-1000.0, -1000.0), (21000.0, -1000.0), (21000.0, 13000.0),
                                               (-1000.0, 13000.0)]))
        anel_l = s.deslocar(s.normalizar(EM_L), 1000.0)
        self.assertAlmostEqual(s.perimetro(anel_l) - s.perimetro(s.normalizar(EM_L)), 8 * 1000.0 - 0.0, delta=1.0)

    def test_descidas_nos_cantos_e_espacadas(self):
        pontos = s.pontos_na_borda(s.normalizar(RETANGULO), 10000.0)
        for canto in RETANGULO:
            self.assertIn((float(canto[0]), float(canto[1])), pontos)
        self.assertEqual(len(pontos), 8)  # 4 cantos e um no meio de cada lado (20 m e 12 m passam de 10 m)
        borda = pontos + pontos[:1]
        self.assertLessEqual(max(math.dist(a, b) for a, b in zip(borda, borda[1:])), 10000.0 + 1e-6)
        self.assertEqual(len(s.pontos_na_borda(s.normalizar(EM_L), 10000.0)), 9)  # seis cantos e três no meio

    def test_malha_com_o_perimetro_e_os_cruzamentos(self):
        segmentos, cruzamentos = s.malha(s.normalizar(RETANGULO), 5000.0)
        verticais = [g for g in segmentos[4:] if g[0] == g[2]]
        horizontais = [g for g in segmentos[4:] if g[1] == g[3]]
        self.assertEqual((len(verticais), len(horizontais)), (3, 2))  # 20/5 - 1 e ceil(12/5) - 1
        self.assertEqual(cruzamentos, 6)
        _, cruzamentos_l = s.malha(s.normalizar(EM_L), 5000.0)
        segmentos_l, _ = s.malha(s.normalizar(EM_L), 5000.0)
        for x1, y1, x2, y2 in segmentos_l:  # nenhum condutor fora da cobertura em L
            self.assertTrue(s.dentro(((x1 + x2) / 2 + 1e-3, (y1 + y2) / 2 + 1e-3), s.normalizar(EM_L))
                            or (x1 == x2 or y1 == y2))
        self.assertGreater(cruzamentos_l, 0)

    def test_captores_cobrem_a_cobertura(self):
        raio = s.raio_protegido(3000.0, 30.0)
        self.assertAlmostEqual(raio, math.sqrt(3000.0 * (2 * 30000.0 - 3000.0)))
        self.assertEqual(s.raio_protegido(70000.0, 60.0), 60000.0)  # mastro acima do raio: o próprio raio
        pontos = s.normalizar(EM_L)
        captores = s.captores(pontos, raio)
        for x in range(0, 20001, 1000):
            for y in range(0, 14001, 1000):
                if s.dentro((x + 0.5, y + 0.5), pontos):
                    self.assertTrue(any(math.dist((x, y), c) <= raio + 1e-6 for c in captores), (x, y))


class TestNorma(unittest.TestCase):
    def test_area_de_exposicao_e_nd(self):
        ad = s.area_de_exposicao(20.0, 12.0, 9.0)
        self.assertAlmostEqual(ad, 20 * 12 + 2 * 27 * 32 + math.pi * 27 ** 2)
        self.assertAlmostEqual(s.frequencia_de_descargas(5.0, ad, 0.5), 5.0 * ad * 0.5e-6)

    def test_comprimento_minimo_do_eletrodo(self):
        self.assertEqual([s.comprimento_minimo_eletrodo(c, 300) for c in s.CLASSES], [5.0] * 4)
        self.assertAlmostEqual(s.comprimento_minimo_eletrodo("I", 3000), 80.0)
        self.assertEqual(s.comprimento_minimo_eletrodo("III", 3000), 5.0)

    def test_parametros_por_classe(self):
        self.assertEqual([s.RAIO_ESFERA[c] for c in s.CLASSES], [20, 30, 45, 60])
        self.assertEqual([s.MALHA[c] for c in s.CLASSES], [5, 10, 15, 20])
        self.assertEqual([s.ESPACAMENTO_DESCIDAS[c] for c in s.CLASSES], [10, 10, 15, 20])


class TestDimensionar(unittest.TestCase):
    def test_projeto_completo_em_malha(self):
        r = s.dimensionar(RETANGULO, 9000, 0, {"classe": "III"}, bep=(5000, -3000))
        self.assertEqual(len(r["descidas"]), 6)
        self.assertEqual(len(r["hastes"]), 6)
        self.assertAlmostEqual(r["descida_m"], 6 * 9.5)  # altura + profundidade do anel
        self.assertAlmostEqual(r["anel_m"], 2 * (22 + 14) + 6 * 1.0)
        self.assertEqual(len(r["ligacao_bep"]), 1)
        self.assertGreater(r["re"], r["l1"])
        self.assertEqual(r["avisos"], [])
        q = {i["item"]: i["quantidade"] for i in s.materiais(r)}
        self.assertEqual(q["Caixa de inspeção do aterramento"], 6)
        self.assertEqual(q["Haste de aterramento"], 6)
        self.assertAlmostEqual(q["Cabo de descida (cobre)"], round(57.0 * 1.1, 1))
        self.assertEqual(q["Conexão do aterramento (solda exotérmica ou conector)"], 6 + 6 + 1)

    def test_captores_e_avisos(self):
        r = s.dimensionar(RETANGULO, 9000, 0, {"classe": "II", "metodo": s.CAPTORES, "minicaptores": False})
        self.assertEqual(len(r["captores"]), 2)
        self.assertEqual(r["minicaptores"], [])
        self.assertTrue(any("BEP" in a for a in r["avisos"]))
        r1 = s.dimensionar(EM_L, 6000, 0, {"classe": "I", "resistividade": 1500})
        self.assertTrue(any("l1" in a for a in r1["avisos"]))
        self.assertAlmostEqual(r1["comprimento_haste_minimo"], (35.0 - r1["re"]) / 2 * 1000.0)
        alto = s.dimensionar(RETANGULO, 70000, 0, {"classe": "III"})
        self.assertTrue(any("fachadas" in a for a in alto["avisos"]))
        with self.assertRaisesRegex(ValueError, "acima do terreno"):
            s.dimensionar(RETANGULO, 0, 0)

    def test_3d_e_planta(self):
        r = s.dimensionar(RETANGULO, 9000, 0, {"classe": "III", "metodo": s.CAPTORES})
        pecas = s.pecas_3d(r)
        tipos = [p["cor_tipo"] for p in pecas]
        self.assertEqual(tipos.count("captor"), len(r["captores"]))
        self.assertEqual(tipos.count("caixa"), len(r["descidas"]))
        self.assertEqual(tipos.count("haste"), len(r["hastes"]))
        descidas = [p for p in pecas if p["cor_tipo"] == "descida"]
        self.assertAlmostEqual(descidas[0]["comprimento"], 9500.0)
        desenho = s.desenho_2d(r)
        self.assertEqual(len(desenho["terreno"]["tracejadas"]), 4)  # o anel
        self.assertEqual(sum(1 for t in desenho["cobertura"]["tracejadas"] if t[0] == "circulo"), len(r["captores"]))
        self.assertIn("D1", [t[2] for t in desenho["terreno"]["textos"]])

    def test_resumo(self):
        linhas = s.resumo(s.dimensionar(RETANGULO, 9000, 0))
        self.assertTrue(linhas[0].startswith("Nível de proteção III (NP III): esfera rolante de 45 m"))
        self.assertIn("Cd = 0,5", linhas[1])


class TestComponentesDesenhados(unittest.TestCase):
    def test_secao_minima_e_material_pela_funcao(self):
        self.assertEqual(s.secao_padrao(s.CAPTACAO, "Cobre"), 35)
        self.assertEqual(s.secao_padrao(s.DESCIDA, "Alumínio"), 70)
        self.assertEqual(s.secao_padrao(s.ANEL, "Cobre"), 50)
        self.assertEqual(s.secao_padrao(s.EQUIPOTENCIALIZACAO, "Aço galvanizado a fogo"), 16)
        self.assertEqual(s.material_do_condutor(s.ANEL, "Cobre"), "Cobre nu")
        self.assertEqual(s.material_do_condutor(s.CAPTACAO, "Alumínio"), "Alumínio")
        self.assertEqual(s.avisos_do_condutor(s.CAPTACAO, "Cobre", 35), [])
        self.assertIn("abaixo dos 35 mm²", s.avisos_do_condutor(s.CAPTACAO, "Cobre", 25)[0])
        self.assertEqual(s.cota_do_condutor(s.ANEL, 0.0), -s.PROFUNDIDADE_ANEL_MM)
        self.assertEqual(s.cota_do_condutor(s.CAPTACAO, 9000.0), 9000.0)
        self.assertEqual(set(s.ESTILOS_CONDUTOR), set(s.FUNCOES_CONDUTOR))

    def test_materiais_dos_condutores_e_das_descidas(self):
        itens = s.materiais_desenhados(
            [(s.CAPTACAO, "Cobre", 35, 40.0), (s.ANEL, "Cobre", 50, 60.0), (s.CAPTACAO, "Cobre", 35, 10.0)],
            {"captor_franklin": 2, "conector_medicao": 4}, [s.comprimento_da_descida(9000.0, 0.0)])
        q = {(i["item"], i["especificacao"].split(",")[0]): i["quantidade"] for i in itens}
        self.assertEqual(q[("Cabo de captação (cobre)", "35 mm²")], 55.0)  # 50 m + 10 %
        self.assertEqual(q[("Cabo do anel de aterramento (cobre nu)", "50 mm²")], 66.0)
        self.assertEqual(q[("Cabo de descida (cobre)", "35 mm²")], round(9.5 * 1.1, 1))
        self.assertEqual(q[("Presilha para cabo", "latão")], 50 + 5)  # a cada 1 m; 6,5 m a cada 1,5 m
        self.assertEqual(q[("Mastro para captor", "3 m x Ø 2\"")], 2)
        self.assertTrue(all(i["grupo"] == s.GRUPO for i in itens))

    def test_legenda_dos_condutores(self):
        itens = s.itens_de_legenda({s.ANEL, s.CAPTACAO}, 100.0)
        self.assertEqual([i[0] for i in itens], ["spda_captacao", "spda_aterramento"])
        self.assertEqual(len(itens[0][1]), 1)  # captação: linha cheia
        self.assertGreater(len(itens[1][1]), 1)  # anel: tracejada


class TestElementosSoltos(unittest.TestCase):
    def test_malha_explodida(self):
        r = s.dimensionar(RETANGULO, 9000, 0, {"classe": "I"}, bep=(5000, -3000))  # malha de 5 m
        self.assertEqual(r["cruzamentos"], 6)
        soltos = s.elementos_soltos(r)
        conta = {}
        for simbolo, _, _, onde in soltos["simbolos"]:
            conta[(simbolo, onde)] = conta.get((simbolo, onde), 0) + 1
        self.assertEqual(conta[("conector_cruzamento", "cobertura")], r["cruzamentos"])
        self.assertEqual(conta[("descida_spda", "cobertura")], len(r["descidas"]))
        self.assertEqual(conta[("conector_medicao", "terreno")], len(r["descidas"]))
        self.assertEqual(conta[("caixa_inspecao", "terreno")], len(r["hastes"]))
        self.assertEqual(conta[("terminal_aereo", "cobertura")], len(r["minicaptores"]))
        funcoes = [c[0] for c in soltos["condutores"]]
        self.assertEqual(funcoes.count(s.EQUIPOTENCIALIZACAO), 1)
        perimetro, anel = soltos["condutores"][0], [c for c in soltos["condutores"] if c[0] == s.ANEL and c[3]][0]
        self.assertTrue(perimetro[3] and perimetro[0] == s.CAPTACAO and len(perimetro[2]) == 4)
        self.assertEqual(anel[1], r["secoes"]["aterramento"])
        # os mesmos metros de cabo do projeto gerado
        captacao = sum(math.dist(a, b) for f, _, p, fechado, _ in soltos["condutores"] if f == s.CAPTACAO
                       for a, b in zip(p, p[1:] + (p[:1] if fechado else [])))
        self.assertAlmostEqual(captacao / 1000.0, r["captacao_m"])
        enterrado = sum(math.dist(a, b) for f, _, p, fechado, _ in soltos["condutores"] if f == s.ANEL
                        for a, b in zip(p, p[1:] + (p[:1] if fechado else [])))
        self.assertAlmostEqual(enterrado / 1000.0, r["anel_m"], delta=0.01)

    def test_captores_e_suportes_desenhados(self):
        r = s.dimensionar(RETANGULO, 9000, 0, {"classe": "II", "metodo": s.CAPTORES})
        soltos = s.elementos_soltos(r)
        self.assertEqual(sum(1 for x in soltos["simbolos"] if x[0] == "captor_franklin"), len(r["captores"]))
        self.assertEqual(s.pontos_de_cruzamento(r["captacao"]), [])
        com = s.materiais_desenhados([(s.CAPTACAO, "Cobre", 35, 40.0)], {}, suportes_desenhados=True)
        self.assertFalse(any("Presilha" in i["item"] or "Bucha" in i["item"] for i in com))


class TestMemorial(unittest.TestCase):
    def test_secao_do_spda(self):
        self.assertEqual(memorial._secao_spda({}), (None, [], []))
        r = s.dimensionar(RETANGULO, 9000, 0, {"classe": "I", "resistividade": 1500})
        titulo, blocos, avisos = memorial._secao_spda({"spda": [r]})
        self.assertIn("SPDA", titulo)
        formulas = [b[1] for b in blocos if b[0] == "formula"]
        self.assertTrue(any(f.startswith("Nd = Ng·Ad·Cd") for f in formulas))
        self.assertTrue(any("NÃO ATENDE" in f for f in formulas))
        self.assertEqual(avisos, r["avisos"])


if __name__ == "__main__":
    unittest.main()
