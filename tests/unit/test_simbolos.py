"""Catálogo e geometria dos símbolos de pontos elétricos."""
import os
import unittest

from tests import ROOT
from freecad.Circuits.core import simbolos


class TestCatalogo(unittest.TestCase):
    def test_todo_simbolo_tem_geometria_dentro_de_limites_razoaveis(self):
        for chave in simbolos.CATALOGO:
            with self.subTest(chave):
                self.assertTrue(simbolos.geometria(chave))
                xmin, ymin, xmax, ymax = simbolos.limites(chave)
                self.assertGreaterEqual(xmin, -0.85)
                self.assertLessEqual(xmax, 1.2)
                self.assertLessEqual(ymax - ymin, 1.2)

    def test_dados_eletricos_sao_validos(self):
        for chave, dados in simbolos.CATALOGO.items():
            with self.subTest(chave):
                self.assertIn(dados["ligacao"], simbolos.LIGACOES)
                if dados["categoria"] == simbolos.COMANDO:  # comanda um ponto de iluminação, sem carga própria
                    self.assertEqual((dados["potencia_va"], dados["tipo_circuito"]), (0, simbolos.ILUM))
                    continue
                if dados["categoria"] in simbolos.SEM_CARGA:  # quadro, passagem e aterramento não são circuito
                    self.assertEqual((dados["potencia_va"], dados["tipo_circuito"]), (0, None))
                    continue
                self.assertGreater(dados["potencia_va"], 0)
                self.assertTrue(0 < dados["fator_potencia"] <= 1)
                self.assertIn(dados["tensao"], (127, 220, 380))
                self.assertIn(dados["ligacao"], simbolos.LIGACOES)
                self.assertIn(dados["tipo_circuito"], (simbolos.ILUM, simbolos.TUG, simbolos.TUE))
                self.assertIn(dados["categoria"], (simbolos.TOMADA, simbolos.ENERGIA, simbolos.ILUMINACAO))

    def test_campainha_comando_passagem_e_aterramento(self):
        categorias = {chave: simbolos.CATALOGO[chave]["categoria"] for chave in (
            "campainha", "botao_campainha", "fotocelula", "caixa_passagem", "haste_aterramento", "caixa_inspecao", "bep")}
        self.assertEqual(categorias, {
            "campainha": simbolos.ENERGIA, "botao_campainha": simbolos.COMANDO, "fotocelula": simbolos.COMANDO,
            "caixa_passagem": simbolos.PASSAGEM, "haste_aterramento": simbolos.ATERRAMENTO,
            "caixa_inspecao": simbolos.ATERRAMENTO, "bep": simbolos.ATERRAMENTO,
        })
        self.assertEqual(simbolos.CATALOGO["campainha"]["tipo_circuito"], simbolos.ILUM)  # comandada pelo botão
        self.assertLess(simbolos.CATALOGO["haste_aterramento"]["altura_mm"], 0)  # abaixo do piso
        self.assertEqual(set(simbolos.SEM_CARGA),
                         {simbolos.QUADRO, simbolos.COMANDO, simbolos.PASSAGEM, simbolos.ATERRAMENTO, simbolos.SPDA})

    def test_componentes_do_spda(self):
        spda = [chave for chave, dados in simbolos.CATALOGO.items() if dados["categoria"] == simbolos.SPDA]
        self.assertEqual(spda, ["captor_franklin", "terminal_aereo", "descida_spda", "conector_medicao",
                                "conector_cruzamento", "suporte_cabo", "protecao_descida"])
        self.assertEqual(simbolos.CATALOGO["bel"]["categoria"], simbolos.ATERRAMENTO)
        for chave in spda:
            self.assertTrue(simbolos.geometria(chave, 100))
        self.assertEqual(simbolos.CATALOGO["captor_franklin"]["caixa_mm"][2], 3000.0)  # mastro de 3 m

    def test_quadros_tem_sigla_e_medidores(self):
        siglas = {chave: dados["descricao"] for chave, dados in simbolos.CATALOGO.items()
                  if dados["categoria"] == simbolos.QUADRO}
        self.assertEqual(siglas, {"quadro_distribuicao": "QD", "quadro_comando": "QC",
                                  "quadro_medicao": "QM", "medicao_agrupada": "CM", "gerador": "GMG",
                                  "qta": "QTA"})
        self.assertEqual(simbolos.CATALOGO["quadro_medicao"]["medidores"], 1)
        self.assertGreater(simbolos.CATALOGO["medicao_agrupada"]["medidores"], 1)
        self.assertNotIn("medidores", simbolos.CATALOGO["quadro_distribuicao"])

    def test_geometria_escala_com_o_tamanho(self):
        self.assertEqual(simbolos.geometria("luz_teto", 200)[0], ("circulo", 0, 0, 100.0))
        # Os ângulos do arco não mudam com a escala.
        self.assertEqual(simbolos.geometria("campainha", 200)[0], ("arco", 0, 0, 90.0, -90, 90))

    def test_tomadas_se_distinguem_pela_hachura(self):
        baixa, media, alta = (len(simbolos.geometria(f"tomada_{t}")) for t in ("baixa", "media", "alta"))
        self.assertEqual(baixa, 4)
        self.assertGreater(media, baixa)
        self.assertGreater(alta, baixa)

    def test_interruptores_tem_o_desenho_do_objeto_switch(self):
        simples = simbolos.geometria_interruptor("Simples", 200)
        self.assertEqual(simples, [("circulo", 0, 0, 80.0), ("linha", 80.0, 0, 120.0, 0)])  # raio 80, linha de 40
        self.assertEqual(len(simbolos.geometria_interruptor("Paralelo", 200)), 3)
        self.assertEqual(len(simbolos.geometria_interruptor("Intermediário", 200)), 4)
        self.assertEqual(simbolos.limites_de(simples), (-80.0, -80.0, 120.0, 80.0))
        self.assertEqual(set(simbolos.INTERRUPTORES), {"Simples", "Paralelo", "Intermediário"})

    def test_simbolo_desconhecido(self):
        with self.assertRaises(KeyError):
            simbolos.geometria("nao_existe")

    def test_todo_simbolo_tem_icone(self):
        pasta = os.path.join(ROOT, "freecad", "Circuits", "Resources", "Icons", "simbologia")
        for chave in simbolos.CATALOGO:
            self.assertTrue(os.path.exists(os.path.join(pasta, f"{chave}.svg")), chave)


class TestCorDaTensao(unittest.TestCase):
    def test_tensao_do_texto(self):
        for texto, volts in (("127V", 127), ("220V", 220), ("380V", 380), ("Bifásica", 220), ("220", 220),
                             ("254V", 254), ("", None), ("x", None)):
            self.assertEqual(simbolos.tensao_em_volts(texto), volts, texto)

    def test_so_as_cargas_tem_cor(self):
        self.assertEqual(simbolos.tensao_do_simbolo("tomada_baixa", "220V"), 220)
        self.assertEqual(simbolos.tensao_do_simbolo("", "127V"), 127)  # Outlet: sem Simbolo
        for chave in ("quadro_distribuicao", "caixa_passagem", "haste_aterramento", "fotocelula"):
            self.assertIsNone(simbolos.tensao_do_simbolo(chave, "127V"), chave)

    def test_quem_nao_e_carga_tem_a_cor_do_tipo(self):
        cor = simbolos.cor_do_simbolo
        self.assertEqual(cor("fotocelula", "127V"), simbolos.COR_INTERRUPTOR)
        self.assertEqual(cor("captor_franklin", "127V"), cor("haste_aterramento", "127V"))
        self.assertIsNone(cor("caixa_passagem", "127V"))
        self.assertEqual(cor("chuveiro", "220V"), simbolos.cor_da_tensao(220))
        usadas = {cor(s, "") for s in ("quadro_distribuicao", "fotocelula", "bep")}
        usadas |= {simbolos.cor_da_tensao(v) for v in (127, 220, 380)}
        self.assertEqual(len(usadas), 6)

    def test_tomada_pela_altura(self):
        for altura, tomada in ((0, "baixa"), (300, "baixa"), (799, "baixa"), (800, "media"), (1100, "media"),
                               (1300, "media"), (1650, "alta"), (2000, "alta"), (2400, "alta")):
            for simbolo in simbolos.TOMADAS_DE_PAREDE:
                self.assertEqual(simbolos.tomada_pela_altura(simbolo, altura), f"tomada_{tomada}", altura)
        for simbolo in simbolos.TOMADAS_DE_PAREDE:  # a altura do catálogo cai na própria faixa
            self.assertEqual(simbolos.tomada_pela_altura(simbolo, simbolos.CATALOGO[simbolo]["altura_mm"]), simbolo)
        self.assertEqual(simbolos.tomada_pela_altura("tomada_piso", 2000), "tomada_piso")
        self.assertEqual(simbolos.tomada_pela_altura("chuveiro", 300), "chuveiro")

    def test_dica_com_as_alturas_da_planta(self):
        dica = simbolos.dica_da_tomada
        self.assertEqual(dica("tomada_baixa", [300.0]), simbolos.CATALOGO["tomada_baixa"]["dica"])
        self.assertEqual(dica("tomada_media", [1300.0, 1100.0, 1100.0]), "Tomada a 1,10 e 1,30 m do piso")
        self.assertEqual(dica("tomada_baixa", [300.0, 400.0, 600.0]), "Tomada a 0,30 a 0,60 m do piso")
        self.assertEqual(dica("chuveiro", [2100.0]), simbolos.CATALOGO["chuveiro"]["dica"])

    def test_cores_diferentes(self):
        cores = [simbolos.cor_da_tensao(v) for v in (127, 220, 380, None)]
        self.assertEqual(len(set(cores)), 4)
        for fn, ff in ((115, 230), (127, 220), (220, 380), (254, 440)):  # os sistemas do Novo projeto
            self.assertNotEqual(simbolos.cor_da_tensao(fn), simbolos.cor_da_tensao(ff))


if __name__ == "__main__":
    unittest.main(verbosity=2)
