"""Edição de 2026 da NBR 5419 no SPDA: nível de proteção, Tabelas 7 e 8 e as exigências novas."""
import unittest

from tests import ROOT  # noqa: F401  (configura o caminho do pacote)
from freecad.Circuits.core import memorial
from freecad.Circuits.core import spda as s
from freecad.Circuits.core import termotecnica as t

ZINCADO = "Aço galvanizado a fogo"  # o nome gravado nos projetos; na norma de 2026, aço zincado a quente


def projeto(**dados):
    return s.dimensionar([(0, 0), (20000, 0), (20000, 12000), (0, 12000)], 9000, 0, dados)


class TestNivelDeProtecao(unittest.TestCase):
    def test_textos_falam_em_nivel_de_protecao(self):
        r = projeto(classe="II")
        textos = " ".join(s.resumo(r) + r["avisos"] + [str(s.desenho_2d(r))])
        self.assertIn("Nível de proteção II (NP II)", s.resumo(r)[0])
        self.assertIn("SPDA NP II", textos)
        self.assertNotIn("lasse", textos)

    def test_nivel_desconhecido(self):
        with self.assertRaisesRegex(ValueError, "Nível de proteção"):
            projeto(classe="V")


class TestMateriais(unittest.TestCase):
    def test_secoes_das_tabelas_7_e_8(self):
        for material, captacao, descida, anel in (("Cobre", 35, 35, 50), ("Alumínio", 70, 70, 50),
                                                  ("Aço cobreado", 35, 35, 50), (ZINCADO, 50, 50, 74)):
            self.assertEqual([s.secao_padrao(f, material) for f in (s.CAPTACAO, s.DESCIDA, s.ANEL)],
                             [captacao, descida, anel], material)
        self.assertIn("74", s.SECOES_CONDUTOR)
        self.assertEqual(s.material_do_condutor(s.ANEL, "Aço cobreado"), "Aço cobreado")

    def test_aco_cobreado_usa_as_pecas_do_cobre(self):
        self.assertIsNone(t.codigo_do_cabo("Aço cobreado", 35))  # o catálogo tem só 50 e 70 mm²
        self.assertEqual(t.codigo_do_cabo("Aço cobreado", 50), "5650")
        self.assertEqual(t.codigo_da_presilha("Aço cobreado", 35), t.codigo_da_presilha("Cobre", 35))
        self.assertEqual(t.codigo_da_medicao("Aço cobreado"), t.codigo_da_medicao("Cobre"))
        itens = {i["item"]: i["especificacao"] for i in s.materiais(projeto(material="Aço cobreado"))}
        self.assertTrue(itens["Cabo de captação (aço cobreado)"].startswith("35 mm², inclui"))
        self.assertIn("Tel 5650", itens["Cabo do anel de aterramento (aço cobreado)"])

    def test_zincado_a_quente_no_texto_com_o_nome_gravado_mantido(self):
        self.assertIn(ZINCADO, s.MATERIAIS)
        self.assertEqual(s.descricao_do_condutor(s.CAPTACAO, ZINCADO, 50), "aço zincado a quente 50 mm²")
        r = projeto(material=ZINCADO)
        self.assertNotIn("galvanizado", str(s.resumo(r)) + str(s.desenho_2d(r)))
        itens = {i["item"]: i["especificacao"] for i in s.materiais(r)}
        self.assertIn("Tel 5776", itens["Cabo do anel de aterramento (aço zincado a quente)"])
        self.assertIn("aço zincado a quente", s.avisos_do_condutor(s.CAPTACAO, ZINCADO, 35)[0])


class TestExigenciasNovas(unittest.TestCase):
    def test_mastro_acima_de_1_m_pede_o_vento(self):
        alto = " ".join(projeto(metodo=s.CAPTORES, altura_captor=3000.0)["avisos"])
        baixo = " ".join(projeto(metodo=s.CAPTORES, altura_captor=1000.0)["avisos"])
        self.assertIn("NBR 6123", alto)
        self.assertNotIn("NBR 6123", baixo + " ".join(projeto()["avisos"]))

    def test_zincado_nao_passa_do_concreto_ao_solo(self):
        self.assertIn("concreto", " ".join(projeto(material=ZINCADO)["avisos"]))
        self.assertNotIn("concreto", " ".join(projeto()["avisos"]))

    def test_memorial_cita_a_edicao_e_as_prescricoes(self):
        _, blocos, _ = memorial._secao_spda({"spda": [projeto(material="Alumínio")]})
        texto = str(blocos)
        for trecho in ("NBR 5419-3:2026", "nível de proteção III", "anexo F", "plano de inspeção", "continuidade",
                       "10 cm", "DPS classe I", "50 % IACS", "NBR 16785"):
            self.assertIn(trecho, texto)
        self.assertNotIn("SPDA externo classe", texto)
        self.assertNotIn("IACS", str(memorial._secao_spda({"spda": [projeto()]})[1]))
        self.assertTrue(any("NBR 5419:2026" in n for n in memorial.NORMAS))


if __name__ == "__main__":
    unittest.main()
