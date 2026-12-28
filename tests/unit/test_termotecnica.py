"""Famílias da Termotécnica no SPDA (core.termotecnica): barra chata, conexões, fixação e os materiais."""
import math
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import detalhes as d
from freecad.Circuits.core import spda as s
from freecad.Circuits.core import termotecnica as t

RETANGULO = [(0, 0), (20000, 0), (20000, 12000), (0, 12000)]


def projeto(**dados):
    return s.dimensionar(RETANGULO, 9000, 0, dict({"classe": "III", "material": "Alumínio"}, **dados), bep=(5000, -3000))


def por_codigo(itens):
    """{código TEL: quantidade}, pela especificação."""
    resultado = {}
    for item in itens:
        if "Tel " in item["especificacao"]:
            codigo = item["especificacao"].split("Tel ")[1].split(",")[0]
            resultado[codigo] = resultado.get(codigo, 0) + item["quantidade"]
    return resultado


class TestFamilias(unittest.TestCase):
    def test_barra_pela_secao_e_pela_fixacao(self):
        self.assertEqual(t.codigo_da_barra(70, t.PARAFUSO), "771")
        self.assertEqual(t.codigo_da_barra(120, t.PARAFUSO), "770")
        self.assertEqual(t.codigo_da_barra(70, t.ISOLADOR), "776")  # sem furos, 6 m
        self.assertEqual(t.codigo_da_barra(120, t.ISOLADOR), "770")  # não há 3/4" x 1/4" sem furos
        self.assertEqual(t.comprimento_da_barra("776"), 6.0)
        self.assertEqual(t.medidas_da_barra(70), (22.2, 3.2))
        self.assertEqual(t.medidas_da_barra(120), (19.05, 6.35))

    def test_cabo_so_se_atende_a_secao(self):
        self.assertEqual(t.codigo_do_cabo("Cobre", 35), "5735")
        self.assertEqual(t.codigo_do_cabo("Cobre nu", 50), "5750")
        self.assertEqual(t.codigo_do_cabo("Aço galvanizado a fogo", 50), "5738")
        self.assertIsNone(t.codigo_do_cabo("Aço galvanizado a fogo", 80))

    def test_emendas_dos_trechos(self):
        self.assertEqual(t.emendas([3.0, 3.1, 12.0, 0.5], 3.0), 0 + 1 + 3 + 0)

    def test_fixacao_por_metro(self):
        horizontal = dict(t.fixacao(10, s.CAPTACAO, "Alumínio", t.PARAFUSO))
        self.assertEqual(horizontal["5333"], 10)
        self.assertEqual(horizontal["5306"], 10)
        self.assertEqual(horizontal["5305"], 10)
        self.assertNotIn("740", horizontal)  # a barra furada dispensa a presilha
        cabo = dict(t.fixacao(10, s.CAPTACAO, "Cobre", t.PARAFUSO))
        self.assertEqual(cabo["744"], 10)
        isolador = dict(t.fixacao(10, s.DESCIDA, "Alumínio", t.ISOLADOR))
        self.assertEqual((isolador["726"], isolador["5306"]), (10, 20))  # dois parafusos (vêm com ele) e buchas
        self.assertNotIn("5333", isolador)
        colado = dict(t.fixacao(41, s.CAPTACAO, "Alumínio", t.ISOLADOR_COLADO))
        self.assertEqual((colado["726"], colado["5904"]), (41, 2))
        self.assertNotIn("5306", colado)
        telha = dict(t.fixacao(21, s.CAPTACAO, "Alumínio", t.ADERIBASE))
        self.assertEqual((telha["757"], telha["740"], telha["5907"]), (21, 21, 2))

    def test_mastro_do_captor(self):
        kit = dict(t.kit_do_captor(3000.0))
        self.assertEqual([kit[c] for c in ("010", "470", "452", "075", "808")], [1] * 5)
        self.assertEqual((kit["5346"], kit["5303"], kit["5308"]), (10, 10, 10))
        self.assertEqual(dict(t.kit_do_captor(3000.0, 1, "Cobre")).get("805"), 1)  # com o conector para o cabo
        alto = dict(t.kit_do_captor(9000.0))
        self.assertEqual((alto["500"], alto["451"], alto["415"], alto["5346"]), (1, 1, 1, 16))
        self.assertEqual(dict(t.kit_do_captor(20000.0))["501"], 1)  # o mais alto da família


class TestProjetoEmAluminio(unittest.TestCase):
    def test_barra_chata_ate_a_transicao_e_cobre_no_solo(self):
        r = projeto()
        self.assertEqual(r["transicao"], 2500.0)  # altura do conector: 0,5 m enterrado do eletroduto de 3 m
        self.assertAlmostEqual(r["descida_m"], 6 * (9.0 - 2.5))
        self.assertAlmostEqual(r["descida_cobre_m"], 6 * (2.5 + 0.5))
        cobre = s.dimensionar(RETANGULO, 9000, 0, {"classe": "III"})
        self.assertEqual(cobre["descida_cobre_m"], 0.0)

    def test_resumo_e_planta_dizem_barra_chata(self):
        texto = " ".join(s.resumo(projeto()))
        self.assertIn("barra chata de alumínio 7/8\" x 1/8\" (70 mm²)", texto)
        self.assertIn("76,0 m de barra chata", texto)
        self.assertIn("FIXATEL", " ".join(s.resumo(projeto(fixacao=t.ISOLADOR))))
        nota = " ".join(x[2] for x in s.desenho_2d(projeto())["cobertura"]["textos"])
        self.assertIn("barra chata de alumínio", nota)

    def test_3d_em_barra(self):
        pecas = s.pecas_3d(projeto())
        captacao = [p for p in pecas if p["cor_tipo"] == "captacao_aluminio"]
        self.assertTrue(captacao)
        self.assertTrue(all(p["forma"] == "barra" and (p["largura"], p["espessura"]) == (22.2, 3.2) for p in captacao))
        self.assertEqual(captacao[0]["normal"], (0.0, 0.0, 1.0))  # deitada na cobertura
        descidas = [p for p in pecas if p["cor_tipo"] == "descida_aluminio"]
        self.assertEqual(len(descidas), 6)
        for p in descidas:  # face na fachada: normal horizontal, para fora
            self.assertAlmostEqual(math.hypot(p["normal"][0], p["normal"][1]), 1.0)
            self.assertEqual(p["normal"][2], 0.0)
            self.assertAlmostEqual(p["comprimento"], 6500.0)
        self.assertEqual(sum(1 for p in pecas if p["cor_tipo"] == "descida"), 6)  # o cabo de cobre até o anel
        self.assertEqual(sum(1 for p in pecas if p["cor_tipo"] == "inspecao"), 6)
        self.assertEqual(sum(1 for p in pecas if p["cor_tipo"] == "protecao"), 6)
        self.assertTrue(any(p["cor_tipo"] == "conexao" for p in pecas))

    def test_materiais_com_barra_furada(self):
        r = projeto()  # perímetro de 64 m e uma reta de 12 m no meio (malha de 15 m)
        self.assertAlmostEqual(r["captacao_m"], 76.0)
        q = por_codigo(s.materiais(r))
        self.assertEqual(q["771"], math.ceil((76.0 + 39.0) * 1.1 / 3.0))
        emendas = (6 + 3 + 6 + 3 + 3) + 6 * 2  # lados de 20 e 12 m e a reta; seis descidas de 6,5 m
        curvas = 4 + 6  # os cantos da cobertura e a passagem de cada descida para a fachada
        parafusos = 2 * (emendas + 2 * curvas) + len(r["minicaptores"])
        self.assertEqual(q["5321"], parafusos)
        self.assertEqual(q["5313"], parafusos)
        self.assertEqual((q["781"], q["778"]), (4, 6))
        self.assertEqual(q["723"], 2 + 6)  # as duas pontas da reta e a derivação de cada descida
        self.assertEqual((q["722"], q["541"], q["5501"], q["5510"]), (6, 6, 6, 12))
        self.assertEqual(q["942"], len(r["minicaptores"]))
        fixacoes = 76 + 26  # a cada 1 m na horizontal e 1,5 m na vertical
        self.assertGreaterEqual(q["5333"], fixacoes)
        self.assertEqual(q["5305"], fixacoes)
        self.assertIn("5906", q)
        self.assertAlmostEqual(q["5750"], round((r["descida_cobre_m"] + r["anel_m"] + r["bep_m"]) * 1.1, 1), delta=0.11)
        self.assertFalse(any("cabo de captação" in i["item"].lower() for i in s.materiais(r)))

    def test_materiais_com_isolador(self):
        q = por_codigo(s.materiais(projeto(fixacao=t.ISOLADOR)))
        self.assertEqual(q["776"], math.ceil((76.0 + 39.0) * 1.1 / 6.0))
        self.assertEqual(q["726"], 76 + 26)
        self.assertNotIn("781", q)
        self.assertEqual(q["784"], 4)  # curva sem furos
        self.assertNotIn("5321", q)  # as emendas são por grampo
        self.assertGreater(q["723"], 8)

    def test_barra_de_120(self):
        r = projeto(barra=t.BARRAS[120]["nome"])
        self.assertEqual(r["secoes"]["captacao"], 120)
        q = por_codigo(s.materiais(r))
        self.assertIn("770", q)
        self.assertIn("779", q)
        self.assertIn("782", q)

    def test_nenhum_item_repetido_nem_codigo_desconhecido(self):
        for material in s.MATERIAIS:
            for fixacao in t.FIXACOES:
                for metodo in s.METODOS:
                    itens = s.materiais(projeto(material=material, fixacao=fixacao, metodo=metodo))
                    chaves = [(i["item"], i["especificacao"]) for i in itens]
                    self.assertEqual(len(chaves), len(set(chaves)))
                    self.assertTrue(set(por_codigo(itens)) <= set(t.PRODUTOS), material)

    def test_cobre_ganha_os_codigos(self):
        q = por_codigo(s.materiais(projeto(material="Cobre")))
        self.assertIn("5735", q)
        self.assertEqual((q["560"], q["541"]), (6, 6))
        self.assertEqual(q["725"], 2 + 6)
        self.assertNotIn("771", q)


class TestCondutoresAMao(unittest.TestCase):
    def test_secao_120_e_barra(self):
        self.assertIn("120", s.SECOES_CONDUTOR)
        self.assertTrue(s.eh_barra(s.CAPTACAO, "Alumínio"))
        self.assertTrue(s.eh_barra(s.DESCIDA, "Alumínio"))
        self.assertFalse(s.eh_barra(s.ANEL, "Alumínio"))  # enterrado: cobre
        self.assertFalse(s.eh_barra(s.CAPTACAO, "Cobre"))

    def test_secao_sem_barra_avisa(self):
        self.assertTrue(any("barra chata" in a for a in s.avisos_do_condutor(s.CAPTACAO, "Alumínio", 95)))
        self.assertEqual(s.avisos_do_condutor(s.CAPTACAO, "Alumínio", 120), [])

    def test_materiais_pelos_trechos_e_curvas(self):
        q = por_codigo(s.materiais_desenhados(
            [(s.CAPTACAO, "Alumínio", 70, 30.0, {"trechos": [10.0, 5.0, 10.0, 5.0], "curvas": 4,
                                                "fixacao": t.PARAFUSO})], {}))
        self.assertEqual(q["771"], 11)
        self.assertEqual(q["781"], 4)
        self.assertEqual(q["5321"], 2 * (3 + 1 + 3 + 1 + 2 * 4))
        self.assertEqual(q["5305"], 30)

    def test_descida_desenhada_segue_o_material(self):
        q = por_codigo(s.materiais_desenhados([], {}, [9.5], material_descida="Alumínio"))
        self.assertEqual(q["771"], math.ceil(6.5 * 1.1 / 3))
        self.assertAlmostEqual(q["5750"], 3.3)

    def test_acessorios_dos_simbolos(self):
        q = por_codigo(s.materiais_desenhados([], {"captor_franklin": 2, "protecao_descida": 3, "conector_medicao": 3},
                                              so_acessorios=True))
        self.assertEqual((q["470"], q["5510"], q["541"]), (2, 6, 3))
        self.assertNotIn("010", q)  # o próprio símbolo já é contado com os pontos da planta


class TestDetalhes(unittest.TestCase):
    NOVOS = ("spda_fixacao", "spda_emenda", "spda_conexao", "spda_curva", "spda_transicao")

    @staticmethod
    def textos(chave, **dados):
        return " ".join(x[2] for x in d.desenho(chave, dados)["textos"])

    def test_detalhes_da_barra_com_os_codigos(self):
        dados = {"material": "Alumínio", "secao": 70, "fixacao": t.PARAFUSO}
        fixacao = self.textos("spda_fixacao", **dados)
        for codigo in ("Tel 771", "Tel 5333", "Tel 5305", "Tel 5306", "Tel 5905"):
            self.assertIn(codigo, fixacao)
        emenda = self.textos("spda_emenda", **dados)
        for codigo in ("Tel 5321", "Tel 5313"):
            self.assertIn(codigo, emenda)
        self.assertIn("Tel 723", self.textos("spda_conexao", **dados))
        curva = self.textos("spda_curva", **dados)
        self.assertIn("Tel 781", curva)
        self.assertIn("Tel 778", curva)
        transicao = self.textos("spda_transicao", **dados)
        for codigo in ("Tel 541", "Tel 722", "Tel 5750", "Tel 5501", "Tel 5510"):
            self.assertIn(codigo, transicao)

    def test_variantes(self):
        isolador = {"material": "Alumínio", "secao": 70, "fixacao": t.ISOLADOR_COLADO}
        self.assertIn("Tel 726", self.textos("spda_fixacao", **isolador))
        self.assertIn("Tel 5904", self.textos("spda_fixacao", **isolador))
        self.assertIn("Tel 723", self.textos("spda_emenda", **isolador))
        self.assertIn("Tel 757", self.textos("spda_fixacao", material="Alumínio", secao=70, fixacao=t.ADERIBASE))
        cobre = {"material": "Cobre", "secao": 35, "fixacao": t.PARAFUSO}
        self.assertIn("Tel 744", self.textos("spda_fixacao", **cobre))
        self.assertIn("Tel 725", self.textos("spda_conexao", **cobre))
        self.assertIn("Tel 560", self.textos("spda_transicao", **cobre))
        self.assertIn("Tel 942", self.textos("spda_terminal", **{"material": "Alumínio", "secao": 70}))
        self.assertIn("Tel 470", self.textos("spda_captor", altura_mastro=3000.0))

    def test_chamadas_nao_se_sobrepoem(self):
        for chave in self.NOVOS + ("spda_captor", "spda_terminal", "spda_descida"):
            for material, secao in (("Alumínio", 70), ("Cobre", 35)):
                for fixacao in t.FIXACOES:
                    caixas = []
                    for x, y, texto, h, angulo in d.desenho(
                            chave, {"material": material, "secao": secao, "fixacao": fixacao})["textos"]:
                        if angulo:
                            continue
                        caixa = (x, y, x + len(texto) * 0.6 * h, y + h)
                        for outra, outro in caixas:
                            sobrepoe = (caixa[0] < outra[2] and outra[0] < caixa[2]
                                        and caixa[1] < outra[3] and outra[1] < caixa[3])
                            self.assertFalse(sobrepoe, (chave, material, fixacao, texto, outro))
                        caixas.append((caixa, texto))

    def test_quais_detalhes_o_spda_usa(self):
        self.assertEqual(d.detalhes_do_spda("Alumínio"), list(self.NOVOS))
        self.assertEqual(d.detalhes_do_spda("Cobre"), ["spda_fixacao", "spda_conexao", "spda_transicao"])


if __name__ == "__main__":
    unittest.main()
