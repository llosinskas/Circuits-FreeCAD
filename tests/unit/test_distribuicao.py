"""Alimentadores: árvore de quadros, queda de tensão do medidor ao último ponto e cabo que atende."""
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import curto
from freecad.Circuits.core import distribuicao as d
from freecad.Circuits.core import memorial, nbr5410, rede, unifilar
from freecad.Circuits.core import disjuntor_geral

PROJETO = {"tensao_fn": 127.0, "tensao_ff": 220.0, "queda_terminal": 4.0, "queda_total": 7.0,
           "isolacao": "PVC", "temperatura_ambiente": 30.0, "material": "cobre"}


def circuito(numero, corrente=10.0, cabo=2.5, comprimento="", destino="Tomadas", fases="R", tensao=127):
    return {"N_circuito": str(numero), "Destino": destino, "Potencia": str(corrente * tensao), "Tensao": str(tensao),
            "Corrente": str(corrente), "Cabo": str(cabo), "Disjuntor": "16", "Curva": "C", "Neutro": "True",
            "Terra": "True", "Comprimento": str(comprimento), "Queda": "", **{f"Fase_{f}": str(f in fases) for f in "RST"}}


def quadro(nome, origem="Medidor", kw=22.86, secao="16", geral="63", comprimento=0, circuitos=(), fases="3", **extra):
    """Trifásico em 127/220 V: 22,86 kW são 60 A por fase."""
    dados = {"indentificacao_painel": nome, "origem": origem, "numero_fases": fases, "tensao": "127", "neutro": "True",
             "terra": "True", "potencia_demanda": str(kw), "corrente_nominal_disjuntor": geral, "bitola": secao}
    return dict({"id": nome, "nome": nome, "nomes": {nome}, "origem": origem, "dados": dados,
                 "circuitos": list(circuitos), "circuito": "", "comprimento": comprimento, "rede": None,
                 "comprimentos": {}}, **extra)


def calcular(*quadros, **parametros):
    resultado = d.calcular(list(quadros), dict(PROJETO, **parametros))
    return resultado, {a["id"]: a for a in resultado["alimentadores"]}


class TestArvore(unittest.TestCase):
    def test_pais_pela_origem_sem_diferenca_de_maiusculas(self):
        pais, avisos = d.arvore([quadro("QD2", " qgbt "), quadro("QGBT"), quadro("QD3", "QD2")])
        self.assertEqual(pais, {"QD2": "QGBT", "QGBT": None, "QD3": "QD2"})
        self.assertEqual(avisos, [])

    def test_ciclo_e_origem_errada_avisam(self):
        pais, avisos = d.arvore([quadro("QD1", "QD2"), quadro("QD2", "QD1"), quadro("QD3", "QD9")])
        self.assertEqual(sum(p is None for p in pais.values()), 2)  # um dos dois do ciclo e o QD3 vão para a entrada
        self.assertIsNone(pais["QD3"])
        self.assertTrue(any("ciclo" in a for a in avisos) and any("QD9" in a for a in avisos), avisos)

    def test_ele_mesmo_como_origem_e_ciclo(self):
        pais, avisos = d.arvore([quadro("QD1", "QD1")])
        self.assertEqual((pais, len(avisos)), ({"QD1": None}, 1))

    def test_de_cima_para_baixo(self):
        resultado, _ = calcular(quadro("QD3", "QD2"), quadro("QD2", "QGBT"), quadro("QGBT"))
        self.assertEqual([(a["nome"], a["nivel"]) for a in resultado["alimentadores"]],
                         [("QGBT", 0), ("QD2", 1), ("QD3", 2)])


class TestQueda(unittest.TestCase):
    def test_trifasico_pela_corrente_de_demanda(self):
        _, a = calcular(quadro("QD1", comprimento=30))
        self.assertAlmostEqual(a["QD1"]["corrente"], 60.0, places=1)
        self.assertAlmostEqual(a["QD1"]["queda"], nbr5410.queda_tensao(60, 30, 16, 220, 3), places=1)

    def test_cabo_grande_conta_a_reatancia(self):
        self.assertAlmostEqual(d.queda(100, 50, 240, 3, 220.0, PROJETO),
                               nbr5410.queda_tensao(100, 50, 240, 220, 3, fator_potencia=0.92))

    def test_monofasico_e_bifasico(self):
        self.assertEqual(d.base_da_queda({"tensao": "127", "neutro": "True"}, 1, PROJETO), (1, 127.0, 1.0))
        self.assertEqual(d.base_da_queda({"tensao": "127", "neutro": "True"}, 2, PROJETO), (1, 127.0, 0.75))
        n, tensao, fator = d.base_da_queda({"tensao": "127", "neutro": "N"}, 2, PROJETO)
        self.assertEqual((n, round(tensao), fator), (1, 220, 1.0))

    def test_soma_do_medidor_ao_ultimo_ponto(self):
        qgbt = quadro("QGBT", comprimento=20, secao="25")
        qd = quadro("QD1", "QGBT", comprimento=25, kw=11.43, circuitos=[circuito(1, 10, 2.5, 20), circuito(2, 10, 2.5, 5)])
        _, a = calcular(qgbt, qd)
        terminal = nbr5410.queda_tensao(10, 20, 2.5, 127)
        self.assertAlmostEqual(a["QD1"]["acumulada"], a["QGBT"]["queda"] + a["QD1"]["queda"])
        self.assertEqual((a["QD1"]["pior"]["numero"], a["QD1"]["pior"]["suposta"]), ("1", False))
        self.assertAlmostEqual(a["QD1"]["total"], a["QD1"]["acumulada"] + terminal)

    def test_sem_comprimento_nos_circuitos_supoe_o_limite_terminal(self):
        _, a = calcular(quadro("QD1", comprimento=10, circuitos=[circuito(1)]))
        self.assertTrue(a["QD1"]["pior"]["suposta"])
        self.assertAlmostEqual(a["QD1"]["total"], a["QD1"]["acumulada"] + 4.0)
        self.assertEqual(a["QD1"]["sem_comprimento"], ["1"])

    def test_quadro_que_so_alimenta_quadros_nao_conta_circuito(self):
        _, a = calcular(quadro("QGBT", comprimento=20), quadro("QD1", "QGBT", comprimento=5))
        self.assertEqual(a["QGBT"]["pior"]["queda"], 0.0)
        self.assertAlmostEqual(a["QGBT"]["total"], a["QGBT"]["queda"])
        self.assertEqual(d.linhas_do_unifilar(a["QGBT"])[1:], [])
        self.assertEqual(d.tabela(calcular(quadro("QGBT"), quadro("QD1", "QGBT"))[0])[0][9:11], ["só quadros", ""])

    def test_comprimento_digitado_antes_do_da_rede(self):
        _, a = calcular(quadro("QD1", comprimento=12, rede=30.0), quadro("QD2", rede=30.0))
        self.assertEqual((a["QD1"]["comprimento"], a["QD1"]["fonte"]), (12.0, "digitado"))
        self.assertEqual((a["QD2"]["comprimento"], a["QD2"]["fonte"]), (30.0, "rede"))

    def test_comprimento_da_rede_segue_a_origem(self):
        distancias = {None: 40.0, "QGBT": 12.0}
        _, a = calcular(quadro("QGBT"), quadro("QD1", "QGBT", rede=distancias), quadro("QD2", "Medidor", rede=distancias))
        self.assertEqual((a["QD1"]["comprimento"], a["QD2"]["comprimento"]), (12.0, 40.0))

    def test_sem_comprimento_fica_a_conferir_tambem_embaixo(self):
        _, a = calcular(quadro("QGBT"), quadro("QD1", "QGBT", comprimento=10))
        self.assertIsNone(a["QGBT"]["queda"])
        self.assertEqual((a["QGBT"]["ok"], a["QD1"]["ok"]), (None, None))
        self.assertEqual(d.situacao(a["QGBT"]), "Falta o comprimento")
        self.assertIn("QGBT", d.situacao(a["QD1"], {"QGBT": "QGBT"}))

    def test_o_que_ja_passa_do_limite_nao_atende_mesmo_incompleto(self):
        _, a = calcular(quadro("QGBT"), quadro("QD1", "QGBT", comprimento=150))
        self.assertIs(a["QD1"]["ok"], False)


class TestCorrente(unittest.TestCase):
    def test_quadro_de_cima_soma_os_de_baixo(self):
        _, a = calcular(quadro("QGBT", kw=11.43, circuitos=[circuito(1)]), quadro("QD1", "QGBT"))
        self.assertAlmostEqual(a["QGBT"]["corrente"], 90.0, places=1)

    def test_nao_soma_duas_vezes_o_quadro_que_ja_e_circuito(self):
        for extra, destino in (({}, "Alimentador do QD1"), ({"circuito": "7"}, "Subida")):
            _, a = calcular(quadro("QGBT", kw=34.29, geral="100", secao="35", circuitos=[circuito(7, destino=destino)]),
                            quadro("QD1", "QGBT", **extra))
            self.assertAlmostEqual(a["QGBT"]["corrente"], 90.0, places=1, msg=destino)
            self.assertEqual(a["QD1"]["por_circuito"], "7")
            self.assertEqual(a["QGBT"]["sem_comprimento"], [])  # não é circuito terminal

    def test_nome_parecido_nao_conta(self):
        _, a = calcular(quadro("QGBT", circuitos=[circuito(7, destino="QD10")]), quadro("QD1", "QGBT"))
        self.assertEqual(a["QD1"]["por_circuito"], "")

    def test_demanda_digitada_no_geral_sem_circuitos_ja_e_a_total(self):
        _, a = calcular(quadro("QGBT", kw=34.29), quadro("QD1", "QGBT"))
        self.assertAlmostEqual(a["QGBT"]["corrente"], 90.0, places=1)

    def test_avisa_o_disjuntor_geral_menor_que_a_soma(self):
        resultado, _ = calcular(quadro("QGBT", kw=11.43, circuitos=[circuito(1)]), quadro("QD1", "QGBT"))
        self.assertTrue(any("QGBT" in a and "63 A" in a for a in resultado["avisos"]), resultado["avisos"])

    def test_avisa_o_cabo_do_circuito_diferente_do_cabo_de_entrada(self):
        resultado, a = calcular(quadro("QGBT", circuitos=[circuito(7, cabo=10, comprimento=18, destino="QD1")]),
                                quadro("QD1", "QGBT", secao="16"))
        self.assertTrue(any("C7" in x and "10 mm²" in x for x in resultado["avisos"]), resultado["avisos"])
        self.assertEqual((a["QD1"]["comprimento"], a["QD1"]["fonte"]), (18.0, "circuito"))


class TestSugestao(unittest.TestCase):
    def test_atende_nao_muda(self):
        _, a = calcular(quadro("QD1", comprimento=10))
        self.assertEqual((a["QD1"]["ok"], a["QD1"]["sugerida"]), (True, 16.0))

    def test_aumenta_ate_atender_e_nao_mais(self):
        _, a = calcular(quadro("QD1", comprimento=60))  # 4 % nos circuitos: sobram 3 % para o alimentador
        linha = a["QD1"]
        self.assertIs(linha["ok"], False)
        self.assertGreater(linha["sugerida"], 16)
        self.assertLessEqual(linha["total_sugerido"], 7.0)
        anterior = max(s for s in disjuntor_geral.SECOES_ENTRADA if s < linha["sugerida"])
        self.assertGreater(d.queda(60, 60, anterior, 3, 220.0, PROJETO) + 4, 7)

    def test_atende_todos_os_quadros_da_arvore(self):
        resultado, a = calcular(quadro("QGBT", kw=60, geral="160", secao="70", comprimento=40),
                                quadro("QD1", "QGBT", comprimento=40), quadro("QD2", "QD1", comprimento=30))
        self.assertFalse(all(x["ok"] for x in resultado["alimentadores"]))
        self.assertTrue(all(x["total_sugerido"] <= 7.0 for x in resultado["alimentadores"]))

    def test_quadro_de_cima_que_prejudica_os_de_baixo_diz(self):
        _, a = calcular(quadro("QGBT", comprimento=60), quadro("QD1", "QGBT", comprimento=5))
        self.assertIs(a["QGBT"]["ok"], True)
        self.assertGreater(a["QGBT"]["sugerida"], 16)
        self.assertEqual(d.situacao(a["QGBT"]), "Atende, mas os quadros abaixo não")

    def test_cabo_que_nao_suporta_o_disjuntor(self):
        _, a = calcular(quadro("QD1", secao="6", comprimento=1))
        self.assertEqual(a["QD1"]["sugerida"], 16.0)
        self.assertIn("disjuntor", d.situacao(a["QD1"]))

    def test_geral_em_branco_sai_da_soma_dos_quadros(self):
        automatico = {"geral_automatico": True, "bitola_automatica": True}
        geral = quadro("QGBT", kw="", geral="", secao="", comprimento=10, **automatico)
        resultado, a = calcular(geral, quadro("QD1", "QGBT", comprimento=5), quadro("QD2", "QGBT", kw=11.43, comprimento=5))
        self.assertEqual((a["QGBT"]["disjuntor"], a["QGBT"]["secao"]), (100, 35.0))  # 60 + 30 A
        self.assertEqual(d.disjuntores_a_gravar(resultado), {"QGBT": 100})
        self.assertIsNotNone(a["QGBT"]["queda"])
        self.assertEqual(resultado["avisos"], [])

    def test_geral_em_branco_fica_acima_do_disjuntor_do_quadro_de_baixo(self):
        _, a = calcular(quadro("QGBT", kw="", geral="", geral_automatico=True), quadro("QD1", "QGBT", kw=11.43, geral="63"))
        self.assertEqual(a["QGBT"]["disjuntor"], 70)

    def test_geral_automatico_sem_quadros_embaixo_e_o_do_quadro(self):
        resultado, a = calcular(quadro("QD1", geral="63", geral_automatico=True))
        self.assertEqual((a["QD1"]["disjuntor"], d.disjuntores_a_gravar(resultado)), (63, {}))

    def test_falta_o_cabo(self):
        _, a = calcular(quadro("QD1", kw="", geral="", secao="", comprimento=10))
        self.assertEqual(d.situacao(a["QD1"]), "Falta o cabo")

    def test_circuito_ruim_nao_engrossa_o_alimentador(self):
        resultado, a = calcular(quadro("QD1", comprimento=10, circuitos=[circuito(1, 16, 1.5, 60)]))
        self.assertIs(a["QD1"]["ok"], False)
        self.assertEqual(a["QD1"]["sugerida"], 16.0)
        self.assertTrue(any("C1" in x for x in resultado["avisos"]))

    def test_impossivel_avisa(self):
        resultado, a = calcular(quadro("QD1", comprimento=5000))
        self.assertGreater(a["QD1"]["total_sugerido"], 7)
        self.assertTrue(any("QD1" in x for x in resultado["avisos"]))

    def test_mudancas_so_do_que_aumenta(self):
        resultado, _ = calcular(quadro("QD1", comprimento=60), quadro("QD2", comprimento=5))
        self.assertEqual([m[0] for m in d.mudancas(resultado)], ["QD1"])


class TestSaidas(unittest.TestCase):
    def setUp(self):
        self.resultado, self.a = calcular(quadro("QD1", comprimento=60, circuitos=[circuito(1, 10, 2.5, 28)]))

    def test_tabela(self):
        linhas = d.tabela(self.resultado)
        self.assertEqual(len(linhas[0]), len(d.COLUNAS))
        self.assertEqual(linhas[0][0], "QD1")

    def test_linhas_do_unifilar(self):
        texto = d.linhas_do_unifilar(self.a["QD1"])
        self.assertIn("60 m", texto[0])
        self.assertIn("C1", texto[1])
        dados = {"material_quadro": "Aço", "linhas_alimentador": texto}
        self.assertEqual(unifilar.linhas_do_quadro(dados)[-2:], texto)

    def test_unifilar_sem_comprimento_nao_mostra_nada(self):
        _, a = calcular(quadro("QD1"))
        self.assertEqual(d.linhas_do_unifilar(a["QD1"]), [])

    def test_secao_do_memorial(self):
        titulo, blocos, avisos = memorial._secao_alimentadores({"alimentadores": self.resultado})
        self.assertIn("Alimentadores", titulo)
        self.assertTrue(any(b[0] == "tabela" for b in blocos))
        self.assertTrue(any("NÃO ATENDE" in str(b) for b in blocos))
        self.assertTrue(avisos)
        self.assertIsNone(memorial._secao_alimentadores({})[0])

    def test_condutores_para_o_quantitativo(self):
        fios = d.condutores(self.a["QD1"])
        self.assertEqual(fios, {(16.0, "fase"): 180.0, (16.0, "neutro"): 60.0, (16.0, "terra"): 60.0})
        _, a = calcular(quadro("QD1"))
        self.assertEqual(d.condutores(a["QD1"]), {})


class TestCurto(unittest.TestCase):
    def test_comprimento_do_alimentador_no_estudo(self):
        linhas = curto.linhas_dos_quadros([("QGBT", "", "25", 12.5), ("QD1", "QGBT", "16")])
        self.assertEqual([x["comprimento"] for x in linhas[1:]], ["12.5", curto.COMPRIMENTO_PADRAO_M])


class TestCaboDeEntrada(unittest.TestCase):
    def test_acima_de_120(self):
        self.assertEqual(disjuntor_geral._cabo_de_entrada(250, 3, PROJETO), 150)


class TestComprimentoEntreQuadros(unittest.TestCase):
    @staticmethod
    def _c(id_, x, y, altura, pavimento=""):
        return {"id": id_, "x": x, "y": y, "altura": altura, "pavimento": pavimento}

    def test_horizontal_mais_as_descidas(self):
        caminhos = [{"pontos": [(0, 0), (10000, 0)], "altura": 2800.0, "diametro": "1"}]
        r = rede.comprimentos_entre(caminhos, [self._c("a", 0, 0, 1500), self._c("b", 10000, 0, 1300)])
        self.assertAlmostEqual(r[("a", "b")], 10 + 1.3 + 1.5)
        self.assertAlmostEqual(r[("b", "a")], r[("a", "b")])

    def test_caixa_no_caminho_e_mudanca_de_altura(self):
        caminhos = [{"pontos": [(0, 0), (5000, 0)], "altura": 2800.0, "diametro": "1"},
                    {"pontos": [(5000, 0), (10000, 0)], "altura": 2500.0, "diametro": "1"}]
        pontas = [self._c("a", 0, 0, 2800), self._c("b", 10000, 0, 2500)]
        self.assertAlmostEqual(rede.comprimentos_entre(caminhos, pontas)[("a", "b")], 10.3)
        passagem = [{"x": 5000, "y": 0, "altura": 300.0, "pavimento": ""}]
        self.assertAlmostEqual(rede.comprimentos_entre(caminhos, pontas, passagem)[("a", "b")], 10 + 2.5 + 2.2)

    def test_sem_ligacao(self):
        caminhos = [{"pontos": [(0, 0), (5000, 0)], "altura": 2800.0, "diametro": "1"}]
        self.assertEqual(rede.comprimentos_entre(caminhos, [self._c("a", 0, 0, 1500), self._c("b", 10000, 0, 1300)]), {})

    def test_pela_subida_entre_pavimentos(self):
        caminhos = [{"pontos": [(0, 0), (4000, 0)], "altura": 2800.0, "diametro": "1", "pavimento": "T"},
                    {"pontos": [(4000, 0), (9000, 0)], "altura": 300.0, "diametro": "1", "pavimento": "1"}]
        subida = {"nome": "S", "tipo": "eletroduto", "pontos": [("T", (4000, 0), 2800.0), ("1", (4000, 0), 300.0)],
                  "comprimentos": [500.0]}
        r = rede.comprimentos_entre(caminhos, [self._c("a", 0, 0, 1800, "T"), self._c("b", 9000, 0, 1300, "1")],
                                    ligacoes=[subida])
        self.assertAlmostEqual(r[("a", "b")], 1 + 4 + 0.5 + 5 + 1)


if __name__ == "__main__":
    unittest.main()
